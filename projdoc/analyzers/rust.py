"""Analyzer Rust: struct/enum/trait/impl/mod, fn, const/static, route (actix, rocket, axum), crate yang dipakai."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import add_api
from ..utils import clip, squash
from ._common import Node, dedupe_urls, add_http_route, collect_imports, enum_entries, finish, innermost


_ATTR = r"((?:[ \t]*#!?\[[^\n]*\][ \t]*\n)*)"
_VIS = r"(pub(?:\([^)\n]*\))?[ \t]+)?"
RE_RS_ITEM = re.compile(
    r"(?m)^" + _ATTR + r"[ \t]*" + _VIS + r"(struct|enum|union|trait|mod|type)[ \t]+(\w+)([^{;\n]*)")
RE_RS_IMPL = re.compile(r"(?m)^" + _ATTR + r"[ \t]*(?:unsafe[ \t]+)?impl(<[^>\n]*>)?[ \t]+([^{;\n]+)")
RE_RS_FN = re.compile(
    r"(?m)^" + _ATTR + r"[ \t]*" + _VIS + r"((?:(?:default|const|async|unsafe|extern(?:[ \t]+\"[^\"\n]*\")?)[ \t]+)*)"
    r"fn[ \t]+(\w+)[ \t]*(<[^>(){}\n]*>)?[ \t]*\(")
RE_RS_CONST = re.compile(r"(?m)^[ \t]*" + _VIS + r"(const|static)[ \t]+(?:mut[ \t]+)?(\w+)[ \t]*:[ \t]*([^=;\n]+)(?:=[ \t]*([^;\n]+))?;")
RE_RS_ACTIX = re.compile(r'#\[(get|post|put|delete|patch|head|options)\(\s*"([^"]+)"')
RE_RS_AXUM = re.compile(r'\.route\(\s*"([^"]+)"\s*,\s*((?:(?:get|post|put|delete|patch|head|options|any)\([\w:]+\)\.?)+)')
RE_RS_AXUM_M = re.compile(r"(get|post|put|delete|patch|head|options|any)\(([\w:]+)\)")
RE_RS_CALL = re.compile(r'\b(?:reqwest::)?(?:blocking::)?(get|post|put|delete|patch)\(\s*"(https?://[^"]+)"')


def _vis(v, host_kind=""):
    if host_kind in ("trait", "impl-trait"):
        return ""
    return "" if v else "private"


def analyze_rust(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_RS_ITEM.finditer(m):
        attrs, vis, kw, name, tail = mt.groups()
        p = mt.end()
        bo, ch = scan_to_body(m, p - len(tail)) if kw != "type" else (-1, "")
        if (kw in ("struct", "union") and ch == ";") or kw == "type" or (kw == "mod" and ch != "{"):
            end = mt.end()
            ch = ";"
        else:
            end = match_close(m, bo, "{", "}") if ch == "{" else mt.end()
        sig = f"{'pub ' if vis else ''}{kw} {name}{(' ' + squash(tail)) if squash(tail) else ''}"
        if kw == "type":
            sig = clip(squash(f"{'pub ' if vis else ''}type {name}{tail} " + nc[mt.end():m.find(';', mt.end()) if m.find(';', mt.end()) > 0 else mt.end()]), 140)
        if kw == "enum" and ch == "{" and end > bo:
            ent = enum_entries(m[bo + 1:end])
            if ent:
                sig += " { " + ent + " }"
        nodes.append(Node(kw, name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start() + len(attrs)),
                          src.doc_before(mt.start() + len(attrs)), [], "" if vis else "private",
                          container=kw in ("struct", "enum", "union", "trait", "mod") and ch == "{"))
    for mt in RE_RS_IMPL.finditer(m):
        attrs, gen, head = mt.groups()
        bo, ch = scan_to_body(m, mt.end() - len(head))
        if ch != "{":
            continue
        end = match_close(m, bo, "{", "}")
        head = squash(m[mt.end() - len(head):bo].split(" where ")[0])
        is_trait = " for " in f" {head} "
        nodes.append(Node("impl-trait" if is_trait else "impl", head, f"impl{gen or ''} {head}", mt.start(), max(end, bo),
                          src.line_of(mt.start() + len(attrs)), src.doc_before(mt.start() + len(attrs)),
                          [], "", container=True))
    # field struct (isi { ... } per baris)
    for c in [n for n in nodes if n.kind in ("struct", "union") and n.container]:
        body = m[m.find("{", c.start):c.end]
        base = m.find("{", c.start)
        for lm in re.finditer(r"(?m)^[ \t]*(pub(?:\([^)\n]*\))?[ \t]+)?(\w+)[ \t]*:[ \t]*([^,\n]+),?[ \t]*$", body):
            pos = base + lm.start(2)
            nodes.append(Node("field", lm.group(2), f"{'pub ' if lm.group(1) else ''}{lm.group(2)}: {clip(squash(nc[base + lm.start(3):base + lm.end(3)]), 70)}",
                              pos, pos + len(lm.group(2)), src.line_of(pos), src.doc_before(pos), [], "" if lm.group(1) else "private"))
    for mt in RE_RS_FN.finditer(m):
        attrs, vis, quals, name, gen = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else (bo if bo > 0 else cl)
        ret = squash(nc[cl + 1:bo]) if bo > 0 else ""
        ret = re.split(r"\bwhere\b", ret)[0].strip()
        host = innermost(nodes, mt.start(), ("trait", "impl", "impl-trait", "mod"))
        start = mt.start() + len(attrs)
        sig = f"{'pub ' if vis else ''}{' '.join(quals.split()) + ' ' if quals.strip() else ''}fn {name}{gen or ''}({render_params(src, op + 1, cl)})" \
              + (f" {clip(ret, 70)}" if ret else "")
        nd = Node("fun", name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                  _vis(vis, host.kind if host else ""))
        if re.search(r"#\[(?:\w+::)*(?:test|bench)\b", attrs):
            nd.flags.append("test")
        if name == "main" and host is None:
            nd.flags.append("entry")
            fi.entry.append(f"main (L{nd.line})")
        nodes.append(nd)
    for mt in RE_RS_CONST.finditer(nc):
        if not src.in_code(mt.start()):
            continue
        vis, kw, name, typ, val = mt.groups()
        shown = ""
        if val and squash(val):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(val), 55)
        nodes.append(Node("const", name, f"{'pub ' if vis else ''}{kw} {name}: {squash(typ)}{shown}", mt.start(), mt.end(),
                          src.line_of(mt.start()), src.doc_before(mt.start()), [], "" if vis else "private"))
    finish(src, fi, nodes, opts)

    for mt in RE_RS_ACTIX.finditer(nc):
        if src.in_code(mt.start()):
            fn = re.search(r"\bfn\s+(\w+)", m[mt.end():mt.end() + 400])
            add_http_route(fi, src, mt.start(), mt.group(1), mt.group(2), fn.group(1) if fn else "")
    for mt in RE_RS_AXUM.finditer(nc):
        if src.in_code(mt.start()):
            for verb, handler in RE_RS_AXUM_M.findall(mt.group(2)):
                add_http_route(fi, src, mt.start(), verb, mt.group(1), handler)
    for mt in RE_RS_CALL.finditer(nc):
        if src.in_code(mt.start()):
            add_api(fi, "http-call", mt.group(1).upper(), mt.group(2), src.line_of(mt.start()))
    crates = re.findall(r"(?m)^[ \t]*(?:pub[ \t]+)?use[ \t]+(?:::)?(\w+)", nc) + \
        re.findall(r"(?m)^[ \t]*extern[ \t]+crate[ \t]+(\w+)", nc)
    collect_imports([c for c in crates if c not in ("std", "core", "alloc", "crate", "self", "super")], "Crate", fi)
    dedupe_urls(fi)
