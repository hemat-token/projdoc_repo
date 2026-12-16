"""Analyzer Ruby: class/module, def, attr_*, konstanta, route Rails/Sinatra, require."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..utils import clip, squash
from ._common import Node, add_http_route, collect_imports, finish, indent_end, innermost


RE_RB_TYPE = re.compile(r"(?m)^[ \t]*(class|module)[ \t]+([\w:]+)(?:[ \t]*<[ \t]*([\w:]+))?")
RE_RB_DEF = re.compile(r"(?m)^[ \t]*(?:(private|protected|public|private_class_method)[ \t]+)?def[ \t]+(self\.)?([\w?!=\[\]<>+\-*/%]+)(?:[ \t]*\(([^)\n]*)\)|[ \t]+([^\n#;]+))?")
RE_RB_ATTR = re.compile(r"(?m)^[ \t]*(attr_accessor|attr_reader|attr_writer)[ \t]+([^\n#]+)")
RE_RB_CONST = re.compile(r"(?m)^[ \t]*([A-Z][A-Z0-9_]*)[ \t]*=[ \t]*([^\n]+)")
RE_RB_VIS = re.compile(r"(?m)^[ \t]*(private|protected|public)[ \t]*$")
RE_RB_ROUTE = re.compile(r"""(?m)^[ \t]*(get|post|put|patch|delete|options|head)[ \t]+['"]([^'"\n]+)['"](?:[ \t]*,[ \t]*(?:to:[ \t]*['"]([^'"\n]+)['"]|action:[ \t]*:?(\w+)))?""")
RE_RB_RESOURCES = re.compile(r"(?m)^[ \t]*(resources?|namespace|scope)[ \t]+:?['\"]?(\w+)")
RE_RB_REQUIRE = re.compile(r"""(?m)^[ \t]*require(?:_relative)?[ \t]*\(?[ \t]*['"]([^'"\n]+)['"]""")


def analyze_ruby(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_RB_TYPE.finditer(m):
        kw, name, base = mt.groups()
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        end = indent_end(m, start)
        sig = f"{kw} {name}" + (f" < {base}" if base else "")
        nodes.append(Node(kw, name, sig, start, end, src.line_of(start), src.doc_before(start), [], "", container=True))
    vis_marks = [(v.start(), v.group(1)) for v in RE_RB_VIS.finditer(m)]
    for mt in RE_RB_DEF.finditer(m):
        vis, selfp, name, par1, par2 = mt.groups()
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        params = squash(nc[mt.start(4):mt.end(4)]) if par1 is not None else (squash(nc[mt.start(5):mt.end(5)]) if par2 else "")
        one_liner = re.search(r"\bend\s*$", m[mt.end():m.find("\n", mt.end()) if m.find("\n", mt.end()) > 0 else len(m)]) or \
            (m.find("=", mt.end() - 1, mt.end() + 3) >= 0 and "=" in m[mt.end():mt.end() + 4])
        end = mt.end() if one_liner else indent_end(m, start)
        host = innermost(nodes, start, ("class", "module"))
        v = vis or ""
        if not v and host:
            prev = [x for x in vis_marks if host.start < x[0] < start]
            v = prev[-1][1] if prev else ""
        is_private = v in ("private", "protected")
        sig = f"def {selfp or ''}{name}" + (f"({clip(params, 90)})" if par1 is not None else (f" {clip(params, 90)}" if params else ""))
        nd = Node("constructor" if name == "initialize" else "fun", name, sig, start, max(end, mt.end()), src.line_of(start),
                  src.doc_before(start), [], "private" if is_private else "")
        if fi.is_test and name.startswith("test_"):
            nd.flags.append("test")
        nodes.append(nd)
    for mt in RE_RB_ATTR.finditer(m):
        for sym in re.findall(r":(\w+)", nc[mt.start(2):mt.end(2)]):
            nodes.append(Node("property", sym, f"{mt.group(1)} :{sym}", mt.start(), mt.end(), src.line_of(mt.start()),
                              src.doc_before(mt.start())))
    for mt in RE_RB_CONST.finditer(m):
        name = mt.group(1)
        val = squash(nc[mt.start(2):mt.end(2)])
        shown = "***" if SECRET_NAME.search(name) else clip(val, 55)
        nodes.append(Node("const", name, f"{name} = {shown}", mt.start(), mt.end(), src.line_of(mt.start()),
                          src.doc_before(mt.start())))
    finish(src, fi, nodes, opts)

    if not fi.is_test and (fi.path.endswith("routes.rb") or re.search(r"Sinatra|Rails\.application\.routes|Grape::API|Roda", nc)):
        for mt in RE_RB_ROUTE.finditer(nc):
            if src.in_code(mt.start()):
                add_http_route(fi, src, mt.start(), mt.group(1), mt.group(2), mt.group(3) or mt.group(4) or "")
        for mt in RE_RB_RESOURCES.finditer(nc):
            if src.in_code(mt.start()) and mt.group(1).startswith("resource"):
                add_http_route(fi, src, mt.start(), "RESOURCES" if mt.group(1) == "resources" else "RESOURCE",
                               "/" + mt.group(2), "")
    if fi.is_test:
        n = len(re.findall(r"(?m)^[ \t]*(?:it|specify|scenario|test)[ \t(]+['\"]", nc))
        if n:
            fi.extras.append(f"{n} test case/example")
    collect_imports([r for r in RE_RB_REQUIRE.findall(nc)], "Require", fi)
