"""Analyzer Go: package, type (struct/interface), func & method, const/var, route (net/http, gin, echo, chi, fiber)."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import add_api
from ..utils import clip, squash
from ._common import Node, dedupe_urls, add_http_route, collect_imports, finish


RE_GO_PKG = re.compile(r"(?m)^\s*package\s+(\w+)")
RE_GO_TYPE = re.compile(r"(?m)^[ \t]*type[ \t]+(\w+)(\[[^\]\n]*\])?[ \t]+(=[ \t]*)?([^\n]*)")
RE_GO_TYPE_GRP = re.compile(r"(?m)^[ \t]+(\w+)(\[[^\]\n]*\])?[ \t]+(=[ \t]*)?([^\n]*)")
RE_GO_GROUP = re.compile(r"(?m)^(type|const|var|import)[ \t]*\(")
RE_GO_FUNC = re.compile(r"(?m)^func[ \t]*(?:\(([^)\n]*)\)[ \t]*)?(\w+)[ \t]*(\[[^\]\n]*\])?[ \t]*\(")
RE_GO_VAR1 = re.compile(r"(?m)^(const|var)[ \t]+(\w+)(?:[ \t]+([\w.\[\]*]+))?(?:[ \t]*=[ \t]*([^\n]+))?[ \t]*$")
RE_GO_VAR_GRP = re.compile(r"(?m)^[ \t]+(\w+)(?:[ \t]+([\w.\[\]*]+))?(?:[ \t]*=[ \t]*([^\n]+))?[ \t]*$")
RE_GO_HANDLE = re.compile(
    r'\b(\w+)\.(?:HandleFunc|Handle)\(\s*"(?:(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS)\s+)?(/[^"\s]*)"\s*(?:,\s*([\w.&*]+))?')
RE_GO_VERB = re.compile(
    r'\b(\w+)\.(GET|POST|PUT|DELETE|PATCH|HEAD|OPTIONS|Get|Post|Put|Delete|Patch|Head|Options|Any|Group|Mount|Route)'
    r'\(\s*"(/[^"\s]*)"\s*(?:,\s*([\w.&*]+))?')
RE_GO_HTTP_CALL = re.compile(r'\bhttp\.(Get|Post|Head|PostForm)\(\s*"([^"]+)"')
RE_GO_NEWREQ = re.compile(r'\bhttp\.NewRequest(?:WithContext)?\(\s*(?:\w+\s*,\s*)?(?:"(\w+)"|http\.Method(\w+))\s*,\s*"([^"]+)"')
GO_BODY_TYPES = ("interface", "struct")


def _exported(name: str) -> bool:
    return name[:1].isupper()


def _members(src, nodes, kind, bopen, end, owner_private):
    """Field struct / method interface dari satu baris per anggota."""
    nc = src.nc
    count = 0
    for lm in re.finditer(r"(?m)^[ \t]*(\S[^\n]*)$", nc[bopen + 1:end]):
        t = lm.group(1).strip()
        if t in ("{", "}") or t.startswith(("}", "//", "/*")):
            continue
        pos = bopen + 1 + lm.start(1)
        if kind == "interface":
            mm = re.match(r"(\w+)\s*(\(.*)", t)
            if mm:
                nodes.append(Node("fun", mm.group(1), clip(f"{mm.group(1)}{squash(mm.group(2))}", 120), pos, pos + len(t),
                                  src.line_of(pos), src.doc_before(pos), [], "private" if owner_private else ""))
            elif "|" not in t and "~" not in t:
                nodes.append(Node("field", t, f"embeds {clip(t, 80)}", pos, pos + len(t), src.line_of(pos), ""))
        else:
            mm = re.match(r"(\w+(?:\s*,\s*\w+)*)\s+([^`]+?)\s*(?:`[^`]*`)?\s*$", t)
            if mm and not mm.group(2).startswith(("{", "}")):
                for nm in re.split(r"\s*,\s*", mm.group(1)):
                    nodes.append(Node("field", nm, f"{nm} {clip(squash(mm.group(2)), 70)}", pos, pos + len(t),
                                      src.line_of(pos), src.doc_before(pos), [], "private" if not _exported(nm) else ""))
            elif re.match(r"\*?[\w.]+(?:\[.*\])?\s*(?:`[^`]*`)?$", t):
                nodes.append(Node("field", t.split()[0], f"embedded {clip(t.split()[0], 80)}", pos, pos + len(t),
                                  src.line_of(pos), ""))
        count += 1
        if count >= 200:
            break


def _add_type(src, nodes, name, gen, eq, tail, tail_start, start):
    m, nc = src.masked, src.nc
    tl = tail.lstrip()
    kw = next((k for k in GO_BODY_TYPES if tl.startswith(k)), "")
    bopen = m.find("{", tail_start) if kw else -1
    if kw and bopen >= 0 and m[tail_start:bopen].strip() == kw:
        end = match_close(m, bopen, "{", "}")
        sig = f"type {name}{gen or ''} {kw}"
        nodes.append(Node(kw, name, sig, start, max(end, bopen), src.line_of(start), src.doc_before(start),
                          [], "" if _exported(name) else "private", container=True))
        if end > bopen:
            _members(src, nodes, kw, bopen, end, not _exported(name))
        return
    rest = squash(nc[tail_start:tail_start + len(tail)])
    nodes.append(Node("type", name, clip(f"type {name}{gen or ''} {'= ' if eq else ''}{rest}", 140), start,
                      start + len(name), src.line_of(start), src.doc_before(start), [], "" if _exported(name) else "private"))


def analyze_go(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    mt = RE_GO_PKG.search(m)
    fi.package = mt.group(1) if mt else ""
    nodes = []
    groups = {"type": [], "const": [], "var": [], "import": []}
    for g in RE_GO_GROUP.finditer(m):
        cl = match_close(m, g.end() - 1, "(", ")")
        groups[g.group(1)].append((g.end(), cl if cl > 0 else len(m)))

    for t in RE_GO_TYPE.finditer(m):
        if t.group(1) == "(":
            continue
        _add_type(src, nodes, t.group(1), t.group(2), t.group(3), t.group(4), t.start(4), t.start())
    for a, b in groups["type"]:
        for t in RE_GO_TYPE_GRP.finditer(m, a, b):
            if t.group(1) in ("type",):
                continue
            _add_type(src, nodes, t.group(1), t.group(2), t.group(3), t.group(4), t.start(4), t.start(1))

    for f in RE_GO_FUNC.finditer(m):
        recv, name, gen = f.group(1), f.group(2), f.group(3)
        op = f.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        while ch == "{" and m[cl + 1:bo].rstrip().endswith(GO_BODY_TYPES):  # interface{} / struct{} pada tipe hasil
            inner = match_close(m, bo, "{", "}")
            if inner < 0:
                break
            bo, ch = scan_to_body(m, inner + 1)
        if bo < 0:
            bo, ch = cl + 1, ";"
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        ret = squash(nc[cl + 1:bo])
        params = render_params(src, op + 1, cl)
        sig = "func " + (f"({squash(recv)}) " if recv else "") + f"{name}{gen or ''}({params})" + (f" {clip(ret, 70)}" if ret else "")
        nd = Node("fun", name, sig, f.start(), max(end, f.end()), src.line_of(f.start()), src.doc_before(f.start()),
                  [], "" if _exported(name) else "private")
        if re.match(r"(Test|Benchmark|Fuzz|Example)\w*$", name) and fi.path.endswith("_test.go"):
            nd.flags.append("test")
        if name == "main" and not recv and fi.package == "main":
            nd.flags.append("entry")
            fi.entry.append(f"main (L{nd.line})")
        elif name == "init" and not recv:
            fi.entry.append(f"init (L{nd.line})")
        nodes.append(nd)

    def add_var(kind, name, typ, value, pos):
        if name == "_":
            return
        shown = ""
        if value and squash(value):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(value), 55)
        sig = f"{kind} {name}" + (f" {typ}" if typ else "") + shown
        nodes.append(Node("const", name, sig, pos, pos + len(name), src.line_of(pos), src.doc_before(pos), [],
                          "" if _exported(name) else "private"))

    for v in RE_GO_VAR1.finditer(nc):
        if src.in_code(v.start()):
            add_var(v.group(1), v.group(2), v.group(3), v.group(4), v.start())
    for kind in ("const", "var"):
        for a, b in groups[kind]:
            for v in list(RE_GO_VAR_GRP.finditer(nc, a, b))[:60]:
                if src.in_code(v.start(1)) and v.group(1) not in ("iota",):
                    add_var(kind, v.group(1), v.group(2), v.group(3), v.start(1))
    finish(src, fi, nodes, opts)

    # --- route server ------------------------------------------------------ #
    for r in RE_GO_HANDLE.finditer(nc):
        if src.in_code(r.start()):
            add_http_route(fi, src, r.start(), r.group(2) or "ANY", r.group(3), r.group(4) or "")
    for r in RE_GO_VERB.finditer(nc):
        if src.in_code(r.start()):
            add_http_route(fi, src, r.start(), r.group(2), r.group(3), r.group(4) or "")
    # --- panggilan HTTP keluar -------------------------------------------- #
    for c in RE_GO_HTTP_CALL.finditer(nc):
        if src.in_code(c.start()):
            add_api(fi, "http-call", "POST" if c.group(1).startswith("Post") else c.group(1).upper(), c.group(2), src.line_of(c.start()))
    for c in RE_GO_NEWREQ.finditer(nc):
        if src.in_code(c.start()):
            add_api(fi, "http-call", (c.group(1) or c.group(2)).upper(), c.group(3), src.line_of(c.start()))
    # --- import ------------------------------------------------------------ #
    imps = re.findall(r'(?m)^[ \t]*import[ \t]+(?:[\w.]+[ \t]+)?"([^"\n]+)"', nc)
    for a, b in groups["import"]:
        imps += re.findall(r'(?m)^[ \t]*(?:[\w.]+[ \t]+)?"([^"\n]+)"', nc[a:b])
    collect_imports(imps, "Import", fi)
    dedupe_urls(fi)
