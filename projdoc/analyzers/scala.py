"""Analyzer Scala: class/trait/object/enum, def, val/var, import."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..utils import clip, squash
from ._common import Node, collect_imports, finish, innermost


_MODS = r"((?:(?:private|protected|final|sealed|abstract|case|implicit|lazy|override|inline|open|opaque|transparent)(?:\[[^\]\n]*\])?[ \t]+)*)"
RE_SC_TYPE = re.compile(r"(?m)^[ \t]*" + _MODS + r"(class|trait|object|enum)[ \t]+(\w+)(\[[^\]\n]*\])?([^{=\n]*)")
RE_SC_DEF = re.compile(r"(?m)^[ \t]*" + _MODS + r"def[ \t]+(\w+|[^\s\w(\[]{1,3})[ \t]*(\[[^\]\n]*\])?[ \t]*(?=[(:=\[ ])")
RE_SC_VAL = re.compile(r"(?m)^[ \t]*" + _MODS + r"(val|var|given)[ \t]+(\w+)[ \t]*(?::[ \t]*([^=\n]+?))?[ \t]*(?:=[ \t]*([^\n]+))?$")


def _priv(mods): return "private" if "private" in mods.split() else ""


def analyze_scala(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    mt = re.search(r"(?m)^[ \t]*package[ \t]+([\w.]+)", m)
    fi.package = mt.group(1) if mt else ""
    nodes = []
    for mt in RE_SC_TYPE.finditer(m):
        mods, kw, name, gen, tail = mt.groups()
        bo = m.find("{", mt.end() - len(tail))
        nl = m.find("\n", mt.end())
        has_body = bo >= 0 and (nl < 0 or bo <= nl + 1 or not m[mt.end():bo].strip())
        end = match_close(m, bo, "{", "}") if has_body else mt.end()
        # parameter konstruktor: class A(x: Int)
        sig = f"{' '.join(mods.split())} {kw} {name}{gen or ''}{(' ' + squash(tail)) if squash(tail) else ''}".strip()
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node(kw, name, clip(sig, 160), start, max(end, mt.end()), src.line_of(start), src.doc_before(start),
                          [], _priv(mods), container=has_body))
        if kw == "object" and re.search(r"\bextends\s+App\b", tail):
            fi.entry.append(f"App {name} (L{src.line_of(start)})")
    for mt in RE_SC_DEF.finditer(m):
        mods, name, gen = mt.groups()
        p = mt.end()
        groups = []
        while p < len(m) and m[p] in " \t(":
            if m[p] == "(":
                cl = match_close(m, p, "(", ")")
                if cl < 0:
                    break
                groups.append(render_params(src, p + 1, cl))
                p = cl + 1
            else:
                p += 1
        bo, ch = scan_to_body(m, p) if False else (m.find("\n", p) if m.find("\n", p) >= 0 else len(m), "")
        tail = squash(nc[p:bo])
        ret = re.match(r":\s*([^=]+)", tail)
        end = bo
        nxt = m.find("{", p, bo)
        if nxt >= 0 and "=" in m[p:nxt]:
            cl = match_close(m, nxt, "{", "}")
            end = cl if cl > 0 else bo
        elif nxt >= 0:
            cl = match_close(m, nxt, "{", "}")
            end = cl if cl > 0 else bo
        host = innermost(nodes, mt.start(), ("class", "trait", "object", "enum"))
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        sig = f"{' '.join(mods.split())} def {name}{gen or ''}" + "".join(f"({g})" for g in groups) + (f": {clip(ret.group(1).strip(), 60)}" if ret else "")
        nd = Node("fun", name, sig.strip(), start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [], _priv(mods))
        if name == "main" and host is not None and host.kind == "object":
            fi.entry.append(f"main (L{nd.line})")
        nodes.append(nd)
    for mt in RE_SC_VAL.finditer(m):
        mods, kw, name, typ, val = mt.groups()
        if innermost(nodes, mt.start(), ("class", "trait", "object", "enum")) is None and mt.group(0)[:1] in " \t":
            continue
        shown = ""
        if val and squash(val) and not squash(val).startswith("{"):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(nc[mt.start(5):mt.end(5)]), 55)
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node("property", name, f"{' '.join(mods.split())} {kw} {name}{(': ' + squash(typ)) if typ else ''}{shown}".strip(),
                          start, mt.end(), src.line_of(start), src.doc_before(start), [], _priv(mods)))
    finish(src, fi, nodes, opts)
    collect_imports(re.findall(r"(?m)^[ \t]*import[ \t]+([\w.]+)", nc), "Import", fi)
