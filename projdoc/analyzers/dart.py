"""Analyzer Dart/Flutter: class/mixin/enum/extension, fungsi/method, field, route (GoRouter, routes map, shelf_router), widget."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import add_api
from ..utils import clip, squash
from ._common import Node, dedupe_urls, add_http_route, collect_imports, enum_entries, finish, innermost


_ANN = r"((?:@\w+(?:\([^)\n]*\))?[ \t]*\n?[ \t]*)*)"
RE_DT_TYPE = re.compile(
    r"(?m)^[ \t]*" + _ANN + r"((?:(?:abstract|base|final|sealed|interface|mixin)[ \t]+)*)(class|mixin|enum|extension(?:[ \t]+type)?)[ \t]+(\w+)?(<[^>\n]*>)?([^{;\n]*)")
_TYPE = r"[\w.]+(?:<[^>\n]*>)?\??"
RE_DT_FUNC = re.compile(
    r"(?m)^[ \t]*" + _ANN + r"((?:(?:static|external|abstract|override|operator)[ \t]+)*)(" + _TYPE + r")[ \t]+(\w+)[ \t]*(<[^>\n]*>)?[ \t]*\(")
RE_DT_CTOR = re.compile(r"(?m)^[ \t]*" + _ANN + r"((?:(?:const|factory|external)[ \t]+)*)(\w+)(?:\.(\w+))?[ \t]*\(")
RE_DT_GETSET = re.compile(r"(?m)^[ \t]*" + _ANN + r"((?:(?:static|external|abstract|override)[ \t]+)*)(" + _TYPE + r")?[ \t]*\b(get|set)[ \t]+(\w+)")
RE_DT_FIELD = re.compile(
    r"(?m)^[ \t]*((?:(?:static|late|final|const|external|covariant)[ \t]+)*)(" + _TYPE + r")[ \t]+(\w+)[ \t]*(?:=[ \t]*([^;\n]+))?;")
RE_DT_FIELD2 = re.compile(r"(?m)^[ \t]*((?:static[ \t]+|late[ \t]+)*(?:final|const|var))[ \t]+(\w+)[ \t]*=[ \t]*([^;\n]+);")
DT_KW = {"return", "await", "if", "for", "while", "switch", "new", "throw", "else", "in", "is", "as", "case", "do", "try",
         "catch", "on", "yield", "assert", "super", "this", "var", "final", "const", "late", "void_", "get", "set"}
RE_DT_GOROUTE = re.compile(r"\bGoRoute\(\s*(?:name:\s*['\"][^'\"]*['\"]\s*,\s*)?path:\s*['\"]([^'\"]+)['\"]")
RE_DT_ROUTEMAP = re.compile(r"['\"](/[\w/\-:.]*)['\"]\s*:\s*\(\s*\w*\s*\)\s*(?:=>|\{\s*return)\s*(?:const\s+)?(\w+)")
RE_DT_SHELF = re.compile(r"\b(\w+)\.(get|post|put|delete|patch|all)\(\s*['\"](/[^'\"]*)['\"]\s*,\s*([\w.]+)?")
RE_DT_HTTP = re.compile(r"\bhttp\.(get|post|put|delete|patch)\(\s*Uri\.(?:parse|https?)\(\s*['\"]([^'\"]+)['\"]")
RE_DT_TEST = re.compile(r"\b(?:test|testWidgets|group|blocTest)\(\s*['\"]([^'\"\n]+)['\"]")


def analyze_dart(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    widgets = []
    for mt in RE_DT_TYPE.finditer(m):
        anns, mods, kw, name, gen, tail = mt.groups()
        if not name and not kw.startswith("extension"):
            continue
        name = name or "(unnamed)"
        bo, ch = scan_to_body(m, mt.end() - len(tail))
        if ch != "{":  # mis. `class A = B with C;` (mixin application) tidak punya badan
            continue
        end = match_close(m, bo, "{", "}")
        base = squash(m[mt.end() - len(tail):bo])
        sig = f"{' '.join(mods.split())} {kw} {name}{gen or ''}{(' ' + base) if base else ''}".strip()
        if kw == "enum" and end > bo:
            ent = enum_entries(m[bo + 1:end].split(";", 1)[0])
            if ent:
                sig += " { " + ent + " }"
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node(kw.split()[0], name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start),
                          [], "private" if name.startswith("_") else "", container=True))
        if re.search(r"\b(?:Stateless|Stateful|Consumer|Hook|ConsumerStateful)Widget\b", base):
            widgets.append(name)
    types = ("class", "mixin", "enum", "extension")

    def host_of(pos):
        return innermost(nodes, pos, types)

    handled = set()
    for mt in RE_DT_GETSET.finditer(m):
        anns, mods, typ, kind, name = mt.groups()
        bo, ch = scan_to_body(m, mt.end())
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        handled.add(mt.start())
        nodes.append(Node("property", name, f"{' '.join(mods.split())} {(typ or '').strip()} {kind} {name}".replace("  ", " ").strip(),
                          start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                          "private" if name.startswith("_") else ""))
    for mt in RE_DT_FUNC.finditer(m):
        anns, mods, ret, name, gen = mt.groups()
        if name in DT_KW or ret in DT_KW or ret.split("<")[0] in DT_KW or mt.start() in handled:
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        if bo < 0:
            continue
        gap = m[cl + 1:bo]
        if "=" in gap and "=>" not in gap:
            continue
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        sig = f"{' '.join(mods.split())} {ret} {name}{gen or ''}({render_params(src, op + 1, cl)})".strip()
        if re.match(r"\s*(async\*?|sync\*)", gap):
            sig += " " + gap.strip().split()[0]
        nd = Node("fun", name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                  "private" if name.startswith("_") else "")
        if name == "main" and host_of(mt.start()) is None:
            nd.flags.append("entry")
            fi.entry.append(f"main (L{nd.line})")
        nodes.append(nd)
    for mt in RE_DT_CTOR.finditer(m):
        anns, mods, name, named = mt.groups()
        host = host_of(mt.start())
        if host is None or host.name != name or host.kind not in ("class",):
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nm = name + (f".{named}" if named else "")
        nodes.append(Node("constructor", nm, f"{' '.join(mods.split())} {nm}({render_params(src, op + 1, cl)})".strip(),
                          start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                          "private" if (named or "").startswith("_") else ""))
    for mt in RE_DT_FIELD.finditer(m):
        mods, typ, name, val = mt.groups()
        host = host_of(mt.start())
        if host is None or typ in DT_KW or name in DT_KW or host.kind == "enum":
            continue
        shown = ""
        if val and squash(val):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(nc[mt.start(4):mt.end(4)]), 55)
        kind = "const" if "const" in mods.split() or ("static" in mods.split() and "final" in mods.split()) else "field"
        nodes.append(Node(kind, name, f"{' '.join(mods.split())} {typ} {name}{shown}".strip(), mt.start(), mt.end(),
                          src.line_of(mt.start()), src.doc_before(mt.start()), [], "private" if name.startswith("_") else ""))
    for mt in RE_DT_FIELD2.finditer(m):
        mods, name, val = mt.groups()
        shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(nc[mt.start(3):mt.end(3)]), 55)
        nodes.append(Node("const", name, f"{' '.join(mods.split())} {name}{shown}", mt.start(), mt.end(),
                          src.line_of(mt.start()), src.doc_before(mt.start()), [], "private" if name.startswith("_") else ""))
    finish(src, fi, nodes, opts)

    if widgets:
        fi.extras.append("Widget: " + ", ".join(widgets[:12]) + ("…" if len(widgets) > 12 else ""))
    if fi.is_test:
        names = [x.group(1) for x in RE_DT_TEST.finditer(nc)]
        if names:
            fi.extras.append(f"{len(names)} test case: " + "; ".join(clip(n, 40) for n in names[:6]) + ("…" if len(names) > 6 else ""))
    for mt in RE_DT_GOROUTE.finditer(nc):
        if src.in_code(mt.start()):
            fi.routes.append(Route("nav", "", mt.group(1), "GoRouter", fi.path, src.line_of(mt.start()), "GoRoute"))
    for mt in RE_DT_ROUTEMAP.finditer(nc):
        if src.in_code(mt.start()):
            fi.routes.append(Route("nav", "", mt.group(1), "routes map", fi.path, src.line_of(mt.start()), mt.group(2)))
    if re.search(r"shelf_router|dart_frog|package:shelf", nc):
        for mt in RE_DT_SHELF.finditer(nc):
            if src.in_code(mt.start()):
                add_http_route(fi, src, mt.start(), "ANY" if mt.group(2) == "all" else mt.group(2), mt.group(3), mt.group(4) or "")
    for mt in RE_DT_HTTP.finditer(nc):
        if src.in_code(mt.start()):
            add_api(fi, "http-call", mt.group(1).upper(), mt.group(2), src.line_of(mt.start()))
    collect_imports([i for i in re.findall(r"(?m)^[ \t]*(?:import|export)[ \t]+['\"]([^'\"]+)['\"]", nc) if i.startswith("package:")],
                    "Import", fi)
    dedupe_urls(fi)
