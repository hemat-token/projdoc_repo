"""Analyzer Lua: function (global/local/method), require."""
from __future__ import annotations

import re

from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params
from ..utils import clip
from ._common import Node, collect_imports, finish, indent_end


RE_LUA_FUNC = re.compile(r"(?m)^[ \t]*(local[ \t]+)?function[ \t]+([\w.:]+)[ \t]*\(")
RE_LUA_ASSIGN = re.compile(r"(?m)^[ \t]*(local[ \t]+)?([\w.]+)[ \t]*=[ \t]*function[ \t]*\(")


def analyze_lua(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for rx in (RE_LUA_FUNC, RE_LUA_ASSIGN):
        for mt in rx.finditer(m):
            loc, name = mt.groups()
            op = mt.end() - 1
            cl = match_close(m, op, "(", ")")
            if cl < 0:
                continue
            start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
            end = indent_end(m, start)
            sig = f"{'local ' if loc else ''}function {name}({render_params(src, op + 1, cl)})"
            nodes.append(Node("fun", name, clip(sig, 160), start, max(end, mt.end()), src.line_of(start),
                              src.doc_before(start), [], "private" if loc else ""))
    finish(src, fi, nodes, opts)
    collect_imports(re.findall(r"""\brequire\s*\(?\s*['"]([^'"\n]+)['"]""", nc), "Require", fi)
