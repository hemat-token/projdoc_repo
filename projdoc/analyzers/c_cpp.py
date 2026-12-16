"""Analyzer C/C++/Arduino: class/struct/enum/fungsi, #include/#define, route server (.on)."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..i18n import t
from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import scan_urls
from ..utils import clip, squash


RE_C_CLASS = re.compile(r"(?m)^[ \t]*(?:typedef\s+)?(class|struct)\s+(\w+)(\s*:\s*[^{;\n]+)?\s*\{")
RE_C_ENUM = re.compile(r"(?m)^[ \t]*(?:typedef\s+)?enum(?:\s+class)?\s*(\w+)?\s*\{")
RE_C_FIELD = re.compile(r"(?m)^[ \t]+((?:(?:static|const|unsigned|signed|volatile|mutable)\s+)*[\w:<>,]+(?:\s*[*&]+)?)\s+(\w+)\s*(?:\[[^;]*\])?;")
RE_C_FUNC = re.compile(
    r"(?m)^[ \t]*(?:template\s*<[^>\n]*>\s*)?((?:(?:static|inline|virtual|extern|const|unsigned|signed|"
    r"constexpr|volatile|explicit|friend|IRAM_ATTR|ICACHE_RAM_ATTR)\s+)*[\w:<>\*&,]+(?:\s+[\*&]*|[\*&]+\s*))"
    r"(~?[A-Za-z_][\w:]*)\s*\(")
C_KW = {"if", "for", "while", "switch", "else", "return", "catch", "sizeof", "new", "delete", "throw",
        "goto", "case", "do", "defined"}
RE_C_SERVER_ON = re.compile(r"\b(\w+)\s*(?:\.|->)\s*on\s*\(\s*\"(/[^\"\n]*)\"\s*(?:,\s*(HTTP_\w+)\s*)?(?:,\s*([\w\[\]&=, ]{1,60}))?")
RE_C_INCLUDE = re.compile(r"(?m)^\s*#\s*include\s*[<\"]([^>\"]+)[>\"]")
RE_C_DEFINE = re.compile(r"(?m)^\s*#\s*define\s+(\w+)(?:[ \t]+([^\n]+))?")


def analyze_c(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_C_CLASS.finditer(m):
        kw, name, base = mt.groups()
        bo = mt.end() - 1
        end = match_close(m, bo, "{", "}")
        nodes.append(Node(kw, name, f"{kw} {name}{(' ' + squash(base)) if base else ''}", mt.start(),
                          max(end, mt.end()), src.line_of(mt.start()), src.doc_before(mt.start()), container=True))
    for mt in RE_C_ENUM.finditer(m):
        name = mt.group(1) or "(anonymous)"
        bo = mt.end() - 1
        end = match_close(m, bo, "{", "}")
        body = m[bo + 1:end] if end > bo else ""
        entries = [x.group(1) for x in re.finditer(r"(?:^|,)\s*(\w+)\s*(?:=\s*[^,]+)?", body)]
        sig = "enum " + name + (" { " + clip(", ".join(entries), 110) + " }" if entries else "")
        nodes.append(Node("enum", name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start()), container=True))
    # Field struct/class C/C++ (baris deklarasi sederhana, bukan local variable).
    for mt in RE_C_FIELD.finditer(m):
        pos = mt.start()
        host = next((c for c in nodes if c.kind in ("class", "struct") and c.start < pos < c.end), None)
        if host:
            typ, name = mt.groups()
            nodes.append(Node("field", name, f"{squash(typ)} {name}", pos, mt.end(), src.line_of(pos), src.doc_before(pos)))
    for mt in RE_C_FUNC.finditer(m):
        rtype, name = mt.groups()
        t0 = rtype.split()[-1].strip("*&") if rtype.split() else ""
        if name in C_KW or t0 in C_KW or rtype.split()[0] in C_KW or "=" in rtype:
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        if bo < 0 or re.search(r"[=,]", m[cl + 1:bo]):
            continue
        if ch == ";" and not fi.path.lower().endswith((".h", ".hpp")):
            continue
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        sig = f"{squash(rtype)} {name}({render_params(src, op + 1, cl)})"
        nd = Node("fun", name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()), src.doc_before(mt.start()), [], "")
        if name in ("setup", "loop") and fi.path.lower().endswith(".ino"):
            nd.flags.append("entry")
            fi.entry.append(f"{name} (L{nd.line})")
        nodes.append(nd)
    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)
    incs = RE_C_INCLUDE.findall(nc)
    if incs:
        fi.extras.append("Include: " + ", ".join(dict.fromkeys(incs)))
    defs = []
    for mt in RE_C_DEFINE.finditer(nc):
        name, val = mt.group(1), squash(mt.group(2) or "")
        if name.endswith("_H") or name.endswith("_H_") or name.startswith("_"):
            continue
        defs.append(f"{name}={'***' if SECRET_NAME.search(name) else clip(val, 24)}" if val else name)
    if defs:
        fi.extras.append("#define: " + ", ".join(defs[:25]) + ("…" if len(defs) > 25 else ""))
    for mt in RE_C_SERVER_ON.finditer(nc):
        if src.in_code(mt.start()):
            fi.routes.append(Route("http", (mt.group(3) or "HTTP_GET").replace("HTTP_", ""), mt.group(2),
                                   squash(mt.group(4) or "")[:50], fi.path, src.line_of(mt.start())))
    if re.search(r"\.onEvent\s*\(", nc):
        fi.extras.append(t("an.ws"))
    scan_urls(src, fi)
    fi.desc_auto = src.header_comment() or next((d.doc for d in fi.decls if d.doc), "")
