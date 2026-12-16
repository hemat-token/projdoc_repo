"""Analyzer Java (versi sederhana: pola Kotlin untuk class + regex untuk method)."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import match_close, render_params, scan_to_body, split_top
from ..parsing.urls import add_api, scan_urls
from ..utils import clip, squash
from ._common import spring_routes


RE_JAVA_CLASS = re.compile(
    r"(?m)^[ \t]*((?:(?:public|private|protected|static|final|abstract|sealed)\s+)*)"
    r"(class|interface|enum|record)\s+(\w+)([^{;\n]*)")
RE_JAVA_METHOD = re.compile(
    r"(?m)^[ \t]*((?:@\w+(?:\([^)\n]*\))?\s+)*)((?:(?:public|private|protected|static|final|abstract|"
    r"synchronized|native|default)\s+)*)(?:<[^>\n]+>\s+)?([\w.<>\[\]?,]+(?:\s*<[^>\n]*>)?)\s+(\w+)\s*\(")
RE_JAVA_FIELD = re.compile(
    r"(?m)^[ \t]*((?:(?:public|private|protected|static|final|transient|volatile)\s+)*)"
    r"([\w.$<>?,\[\]]+)\s+(\w+)\s*(?:=\s*([^;]+))?;")
JAVA_KW = {"if", "for", "while", "switch", "catch", "return", "new", "else", "throw", "synchronized"}


def analyze_java(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    mt = re.search(r"(?m)^\s*package\s+([\w.]+)", m)
    fi.package = mt.group(1) if mt else ""
    nodes = []
    for mt in RE_JAVA_CLASS.finditer(m):
        mods, kw, name, tail = mt.groups()
        bopen = m.find("{", mt.end() - len(tail))
        end = match_close(m, bopen, "{", "}") if bopen >= 0 else mt.end()
        sig = f"{' '.join(mods.split())} {kw} {name}{(' ' + squash(tail)) if squash(tail) else ''}".strip()
        if kw == "enum" and bopen >= 0 and end > bopen:
            enum_body = m[bopen + 1:end].split(";", 1)[0]
            entries = []
            for a, b in split_top(enum_body, 0, len(enum_body)):
                em = re.match(r"\s*(\w+)", enum_body[a:b])
                if em:
                    entries.append(em.group(1))
            if entries:
                sig += " { " + clip(", ".join(entries), 110) + " }"
        nodes.append(Node(kw, name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start()), [], "private" if "private" in mods else "",
                          container=True))
    for mt in RE_JAVA_METHOD.finditer(m):
        anns, mods, ret, name = mt.groups()
        if name in JAVA_KW or ret in JAVA_KW or ret in ("new", "return", "else", "throw"):
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        idx, ch = scan_to_body(m, cl + 1)
        if idx < 0:
            continue
        # harus method: setelah ')' hanya boleh throws ... lalu { atau ;
        if re.search(r"[=]", m[cl + 1:idx]):
            continue
        end = match_close(m, idx, "{", "}") if ch == "{" else idx
        params = render_params(src, op + 1, cl)
        sig = f"{' '.join(mods.split())} {ret} {name}({params})".strip()
        is_ctor = any(c.kind in ("class", "record") and c.name == ret and c.start < mt.start() < c.end
                      for c in nodes)
        nd = Node("constructor" if is_ctor else "fun", name, sig, mt.start(), max(end, mt.end()),
                  src.line_of(mt.start()), src.doc_before(mt.start()), [], "private" if "private" in mods else "")
        if "@Test" in anns:
            nd.flags.append("test")
        nodes.append(nd)
        gm = re.search(r"@(GET|POST|PUT|DELETE|PATCH)\(\s*\"([^\"]*)\"", nc[max(0, mt.start() - 10):mt.end()])
        if gm:
            add_api(fi, "retrofit", gm.group(1), gm.group(2), src.line_of(mt.start()), name)
    # Class fields; variabel lokal akan diabaikan karena parent method bukan container.
    for mt in RE_JAVA_FIELD.finditer(m):
        mods, typ, name, value = mt.groups()
        if name in JAVA_KW or typ in ("package", "import", "return", "throw", "new", "else", "case"):
            continue
        shown = " = ***" if SECRET_NAME.search(name) and value else (f" = {clip(squash(value), 55)}" if squash(value) else "")
        sig = f"{' '.join(mods.split())} {typ} {name}{shown}".strip()
        nodes.append(Node("field", name, sig, mt.start(), mt.end(), src.line_of(mt.start()),
                          src.doc_before(mt.start()), [], "private" if "private" in mods else ""))
    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)
    scan_urls(src, fi)
    spring_routes(src, fi)
    fi.desc_auto = src.header_comment() or next((d.doc for d in fi.decls if d.doc), "")
