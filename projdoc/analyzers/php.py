"""Analyzer PHP: class/function, route, input $_GET/$_POST, tabel SQL, include."""
from __future__ import annotations

import re
from collections import defaultdict

from ..config import SECRET_NAME
from ..i18n import t as tr
from ..models import ApiRef, FileInfo, Route
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import add_api, scan_urls
from ..utils import clip, squash


RE_PHP_CLASS = re.compile(
    r"(?m)^[ \t]*(?:(?:abstract|final)\s+)?(class|interface|trait|enum)\s+(\w+)"
    r"(?:\s+extends\s+([\w\\]+))?(?:\s+implements\s+([\w\\, ]+))?")
RE_PHP_FUNC = re.compile(
    r"(?m)^[ \t]*((?:(?:public|private|protected|static|abstract|final)\s+)*)function\s+&?(\w+)\s*\(")
RE_PHP_ROUTE = re.compile(
    r"(?:\$\w+|Route|\$this->\w+)(?:->|::)(get|post|put|delete|patch|any|match|group|resource|apiResource)\s*\(\s*"
    r"(?:\[[^\]]*\]\s*,\s*)?['\"]([^'\"\n]+)['\"](?:\s*,\s*([^)\n]{1,80}))?")
RE_PHP_ADDROUTE = re.compile(r"->addRoute\(\s*['\"]([A-Z|]+)['\"]\s*,\s*['\"]([^'\"\n]+)['\"]\s*,\s*([^)\n]{1,80})")
RE_PHP_INPUT = re.compile(r"\$_(GET|POST|REQUEST|FILES|COOKIE|SESSION)\s*\[\s*['\"]([\w\-]+)['\"]\s*\]")
RE_PHP_SQL = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE|TABLE)\s+`?([A-Za-z_]\w*)`?", re.I)
RE_PHP_INC = re.compile(r"\b(?:include|require)(?:_once)?\s*\(?\s*([^;\n]{3,90}?)\s*\)?\s*;")


def analyze_php(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_PHP_CLASS.finditer(m):
        kw, name, ext, impl = mt.groups()
        bo, ch = scan_to_body(m, mt.end())
        end = match_close(m, bo, "{", "}") if ch == "{" else mt.end()
        sig = f"{kw} {name}" + (f" extends {ext}" if ext else "") + (f" implements {squash(impl)}" if impl else "")
        nodes.append(Node(kw, name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start()), container=True))
    for mt in RE_PHP_FUNC.finditer(m):
        mods, name = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        ret = ""
        if bo > 0:
            rm = re.match(r"\s*:\s*([?\w\\|]+)", m[cl + 1:bo])
            ret = rm.group(1) if rm else ""
        end = match_close(m, bo, "{", "}") if ch == "{" else (bo if bo > 0 else cl)
        sig = f"{' '.join(mods.split())} function {name}({render_params(src, op + 1, cl, drop_first=False)})".strip() \
            + (f": {ret}" if ret else "")
        nodes.append(Node("constructor" if name == "__construct" else "fun", name, sig,
                          mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start()), [], "private" if "private" in mods else ""))
    # Property class PHP (public/protected/private/var/readonly).
    prop_rx = re.compile(r"(?m)^[ \t]*(?:(?:public|protected|private|static|readonly|var)\s+)+([?\\A-Za-z_][\\A-Za-z0-9_?|]*)?\s*\$([A-Za-z_]\w*)\s*(?:=\s*([^;]+))?;")
    for mt in prop_rx.finditer(m):
        pos = mt.start()
        host = next((c for c in nodes if c.kind in ("class", "trait", "enum") and c.start < pos < c.end), None)
        if host is None:
            continue
        typ, name, value = mt.groups()
        sig = "$" + name + (f": {clip(squash(typ), 55)}" if typ else "")
        if value and squash(value) and not re.search(r"[\"']", value):
            sig += " = " + ("***" if SECRET_NAME.search(name) else clip(squash(value), 45))
        nodes.append(Node("property", name, sig, pos, mt.end(), src.line_of(pos), src.doc_before(pos)))
    for mt in re.finditer(r"\bcase\s+(\w+)\s*(?:=\s*([^;]+))?;", m):
        pos = mt.start()
        host = next((c for c in nodes if c.kind == "enum" and c.start < pos < c.end), None)
        if host:
            name, value = mt.groups()
            sig = "case " + name + (f" = {clip(squash(value), 40)}" if value and squash(value) else "")
            nodes.append(Node("enum-entry", name, sig, pos, mt.end(), src.line_of(pos), src.doc_before(pos)))
    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)
    for mt in RE_PHP_ROUTE.finditer(nc):
        if src.in_code(mt.start()):
            fi.routes.append(Route("http", mt.group(1).upper(), mt.group(2), squash(mt.group(3) or "")[:60],
                                   fi.path, src.line_of(mt.start())))
    for mt in RE_PHP_ADDROUTE.finditer(nc):
        fi.routes.append(Route("http", mt.group(1), mt.group(2), squash(mt.group(3))[:60], fi.path,
                               src.line_of(mt.start())))
    inputs = defaultdict(list)
    for mt in RE_PHP_INPUT.finditer(nc):
        if src.in_code(mt.start()) and mt.group(2) not in inputs[mt.group(1)]:
            inputs[mt.group(1)].append(mt.group(2))
    is_endpoint = bool(inputs.get("GET") or inputs.get("POST") or inputs.get("REQUEST")) or \
        re.search(r"application/json|REQUEST_METHOD|php://input", nc) is not None
    if inputs:
        fi.extras.append("Input: " + "; ".join(f"`${k}` {', '.join(v[:12])}{'…' if len(v) > 12 else ''}"
                                               for k, v in inputs.items()))
    tables = []
    for mt in RE_PHP_SQL.finditer(nc):
        t = mt.group(1)
        if t.lower() not in ("select", "where", "set", "values", "dual", "if", "not", "exists") and t not in tables:
            tables.append(t)
    if tables:
        fi.extras.append(tr("an.php_tables") + ", ".join(tables[:15]) + ("…" if len(tables) > 15 else ""))
    cases = re.findall(r"case\s+['\"]([\w\-/]+)['\"]\s*:", nc)
    if is_endpoint and cases:
        fi.extras.append(tr("an.php_actions") + ", ".join(list(dict.fromkeys(cases))[:15]))
    incs = [squash(x) for x in RE_PHP_INC.findall(nc)]
    if incs:
        fi.extras.append("Include: " + ", ".join(clip(x, 45) for x in list(dict.fromkeys(incs))[:6]))
    if is_endpoint and not fi.routes:
        methods = sorted(set(re.findall(r"REQUEST_METHOD'\]\s*(?:===|==)\s*'(\w+)'", nc)))
        fi.apis.append(ApiRef("endpoint-file", "/".join(methods) or "", fi.path, fi.path, 1, tr("an.php_endpoint")))
    for mt in re.finditer(r"\b(curl_init|file_get_contents)\s*\(\s*([^)\n]{4,120})\)", nc):
        if src.in_code(mt.start()) and ("http" in mt.group(2) or "$" in mt.group(2)):
            add_api(fi, "http-call", "", clip(squash(mt.group(2)), 110), src.line_of(mt.start()))
    scan_urls(src, fi)
    fi.desc_auto = src.header_comment() or next((d.doc for d in fi.decls if d.doc), "")
