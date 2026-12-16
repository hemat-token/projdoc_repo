"""Helper bersama untuk analyzer bahasa (bukan analyzer bahasa tersendiri)."""
from __future__ import annotations

import re

from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import split_top
from ..parsing.urls import scan_urls
from ..utils import clip, squash


def finish(src: Src, fi: FileInfo, nodes, opts) -> None:
    """Bangun pohon deklarasi, pindai URL, dan isi deskripsi otomatis (langkah penutup tiap analyzer)."""
    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)
    scan_urls(src, fi)
    fi.desc_auto = src.header_comment() or next((d.doc for d in fi.decls if d.doc), "")


def dedupe_urls(fi: FileInfo) -> None:
    """Buang entri `url` polos bila URL yang sama sudah tercatat sebagai panggilan (punya method/konteks)."""
    called = {a.url for a in fi.apis if a.kind != "url"}
    if called:
        fi.apis = [a for a in fi.apis if not (a.kind == "url" and a.url in called)]


def innermost(nodes, pos, kinds=None):
    """Node container terdalam yang membungkus `pos` (atau None)."""
    best = None
    for c in nodes:
        if c.container and c.start < pos < c.end and (kinds is None or c.kind in kinds):
            if best is None or c.start >= best.start:
                best = c
    return best


def enum_entries(body: str, pick=r"\s*(\w+)") -> str:
    """Daftar nama entri enum dari isi `{ ... }` (dipotong agar ringkas)."""
    names = []
    for a, b in split_top(body, 0, len(body)):
        em = re.match(pick, re.sub(r"#\[[^\]]*\]|@\w+(?:\([^)]*\))?", "", body[a:b]))
        if em:
            names.append(em.group(1))
    return clip(", ".join(names), 110)


_SPRING_RX = re.compile(
    r'@(Get|Post|Put|Delete|Patch|Request)Mapping(?:\(\s*(?:(?:value|path)\s*=\s*)?(?:\{\s*)?(?:"([^"]*)")?([^)]*)\))?')
_SPRING_CLASS_RX = re.compile(r'@RequestMapping\(\s*(?:(?:value|path)\s*=\s*)?(?:\{\s*)?"([^"]*)"')
_CLASS_AFTER_RX = re.compile(r"(?:\s*@\w+(?:\([^)]*\))?)*\s*(?:(?:public|open|abstract|final|data|internal)\s+)*(?:class|interface)\b")
_KTOR_RX = re.compile(r'\b(get|post|put|delete|patch|head|options)\(\s*"(/[^"\n]*)"\s*\)\s*\{')
_KTOR_ROUTE_RX = re.compile(r'\broute\(\s*"(/[^"\n]*)"')


def spring_routes(src: Src, fi: FileInfo) -> None:
    """Route server Spring MVC (`@GetMapping` dst., prefiks `@RequestMapping` di kelas) untuk Java/Kotlin."""
    nc = src.nc
    class_pos = [mt.start() for mt in re.finditer(r"\b(?:class|interface)\s+\w+", nc)]
    for mt in _SPRING_RX.finditer(nc):
        if not src.in_code(mt.start()):
            continue
        verb, path, rest = mt.group(1), mt.group(2), mt.group(3) or ""
        if _CLASS_AFTER_RX.match(nc, mt.end()):
            continue  # anotasi tingkat kelas: hanya dipakai sebagai prefiks
        before = [p for p in class_pos if p < mt.start()]
        window = nc[max(0, before[-1] - 300):before[-1]] if before else ""
        pre = _SPRING_CLASS_RX.findall(window)
        prefix = pre[-1].strip("/") if pre else ""
        if verb == "Request":
            mm = re.search(r"RequestMethod\.(\w+)", rest)
            method = mm.group(1) if mm else "ANY"
        else:
            method = verb.upper()
        full = "/" + "/".join(x for x in (prefix, (path or "").strip("/")) if x)
        h = re.search(r"\bfun\s+(\w+)|\b(\w+)\s*\([^)]*\)\s*(?:throws[^{]*)?\{", nc[mt.end():mt.end() + 400])
        add_http_route(fi, src, mt.start(), method, full, (h.group(1) or h.group(2)) if h else "")


def ktor_routes(src: Src, fi: FileInfo) -> None:
    """Route server Ktor: `get("/x") { }` di dalam `routing { }` (menghormati prefiks `route("/api") { }`)."""
    nc, m = src.nc, src.masked
    if not re.search(r"\brouting\b|io\.ktor", nc):
        return
    from ..parsing.scanning import match_close
    scopes = []
    for rm in _KTOR_ROUTE_RX.finditer(nc):
        bo = m.find("{", rm.end())
        if bo > 0:
            cl = match_close(m, bo, "{", "}")
            scopes.append((bo, cl if cl > 0 else len(m), rm.group(1)))
    for mt in _KTOR_RX.finditer(nc):
        if src.in_code(mt.start()):
            prefix = "".join(p.rstrip("/") for b, e, p in sorted(scopes) if b < mt.start() < e)
            add_http_route(fi, src, mt.start(), mt.group(1), (prefix + mt.group(2)) or "/", "")


def indent_end(m: str, pos: int, closer=r"end\b") -> int:
    """Akhir blok berbasis indentasi (Ruby): baris `end` pertama dengan indentasi sama seperti baris `pos`."""
    ls = m.rfind("\n", 0, pos) + 1
    indent = len(m[ls:]) - len(m[ls:].lstrip(" \t"))
    rx = re.compile(r"(?m)^[ \t]{%d}%s" % (indent, closer))
    mt = rx.search(m, m.find("\n", pos) + 1 if m.find("\n", pos) >= 0 else len(m))
    return mt.end() if mt else len(m)


def add_http_route(fi: FileInfo, src: Src, pos: int, method: str, path: str, target: str = "", limit: int = 60):
    fi.routes.append(Route("http", method.upper(), path, squash(target)[:limit], fi.path, src.line_of(pos)))


def collect_imports(items, label: str, fi: FileInfo, limit: int = 12) -> None:
    uniq = list(dict.fromkeys(i for i in items if i))
    if uniq:
        fi.extras.append(f"{label}: " + ", ".join(uniq[:limit]) + ("…" if len(uniq) > limit else ""))


__all__ = ["Node", "finish", "dedupe_urls", "spring_routes", "ktor_routes", "innermost", "enum_entries", "indent_end", "add_http_route",
           "collect_imports", "clip", "squash"]
