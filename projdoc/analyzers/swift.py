"""Analyzer Swift: class/struct/enum/protocol/extension/actor, func/init, property, route Vapor, entry @main."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..utils import clip, squash
from ._common import Node, add_http_route, collect_imports, finish, innermost


_ATTRS = r"((?:@[\w.]+(?:\([^)\n]*\))?[ \t]*\n?[ \t]*)*)"
_MODS = r"((?:(?:public|open|internal|fileprivate|private|final|indirect|static|class|override|mutating|nonmutating|convenience|required|lazy|weak|unowned|dynamic|nonisolated|async|distributed)[ \t]+)*)"
RE_SW_TYPE = re.compile(
    r"(?m)^[ \t]*" + _ATTRS + _MODS + r"(class|struct|enum|protocol|extension|actor)[ \t]+([\w.]+)(<[^>\n]*>)?([^{\n]*)")
RE_SW_FUNC = re.compile(r"(?m)^[ \t]*" + _ATTRS + _MODS + r"func[ \t]+(\w+|[^\s\w(]{1,3})[ \t]*(<[^>\n]*>)?[ \t]*\(")
RE_SW_INIT = re.compile(r"(?m)^[ \t]*" + _ATTRS + _MODS + r"init[?!]?[ \t]*(?:<[^>\n]*>)?[ \t]*\(")
RE_SW_PROP = re.compile(
    r"(?m)^[ \t]*" + _ATTRS + _MODS + r"(let|var)[ \t]+(\w+)[ \t]*(?::[ \t]*([^=\{\n]+?))?[ \t]*(?:=[ \t]*([^\n]+))?$")
RE_SW_CASE = re.compile(r"(?:^|(?<=[{\n]))[ \t]*(?:indirect[ \t]+)?case[ \t]+([^\n]+)", re.M)
RE_SW_VAPOR = re.compile(r"\b(\w+)\.(get|post|put|delete|patch|on)\(\s*((?:\"[^\"]*\"[ \t]*,?[ \t]*)+)")


def _priv(mods: str) -> str:
    ml = mods.split()
    return "private" if ("private" in ml or "fileprivate" in ml) else ""


def analyze_swift(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_SW_TYPE.finditer(m):
        attrs, mods, kw, name, gen, tail = mt.groups()
        bo = m.find("{", mt.end() - len(tail))
        nl = m.find("\n", mt.end())
        if bo < 0 or (nl >= 0 and bo > nl + 200):
            continue
        end = match_close(m, bo, "{", "}")
        base = squash(tail).rstrip("{").strip()
        sig = f"{' '.join(mods.split())} {kw} {name}{gen or ''}{(' ' + base) if base else ''}".strip()
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node(kw, name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start),
                          [], _priv(mods), container=True))
        if re.search(r"\b(App)\b", base) and kw == "struct":
            fi.entry.append(f"App {name} (L{src.line_of(start)})")
        if "@main" in attrs or "@UIApplicationMain" in attrs or "@NSApplicationMain" in attrs:
            fi.entry.append(f"@main {name} (L{src.line_of(start)})")
    for mt in RE_SW_FUNC.finditer(m):
        attrs, mods, name, gen = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else (bo if bo > 0 else cl)
        tail = squash(nc[cl + 1:bo]) if bo > 0 else ""
        host = innermost(nodes, mt.start(), ("class", "struct", "enum", "protocol", "extension", "actor"))
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        sig = f"{' '.join(mods.split())} func {name}{gen or ''}({render_params(src, op + 1, cl)}){(' ' + clip(tail, 60)) if tail else ''}".strip()
        nd = Node("fun", name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                  "" if host and host.kind == "protocol" else _priv(mods))
        if name.startswith("test") and fi.is_test:
            nd.flags.append("test")
        nodes.append(nd)
    for mt in RE_SW_INIT.finditer(m):
        attrs, mods = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else (bo if bo > 0 else cl)
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node("constructor", "init", f"{' '.join(mods.split())} init({render_params(src, op + 1, cl)})".strip(),
                          start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [], _priv(mods)))
    for mt in RE_SW_PROP.finditer(m):
        attrs, mods, kw, name, typ, val = mt.groups()
        host = innermost(nodes, mt.start(), ("class", "struct", "enum", "protocol", "extension", "actor"))
        top = host is None
        shown = ""
        if val and squash(val) and not squash(val).startswith("{"):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(nc[mt.start(6):mt.end(6)]), 55)
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        sig = f"{' '.join(mods.split())} {kw} {name}{(': ' + squash(typ)) if typ else ''}{shown}".strip()
        nodes.append(Node("const" if (top and kw == "let") else "property", name, sig, start, mt.end(),
                          src.line_of(start), src.doc_before(start), [], _priv(mods)))
    # enum case (di luar badan fungsi; `case x:` milik switch dilewati)
    bodies = [n for n in nodes if n.kind in ("fun", "constructor")]
    for e in [n for n in nodes if n.kind == "enum"]:
        for cm in RE_SW_CASE.finditer(m, e.start, e.end):
            if any(b.start < cm.start() < b.end for b in bodies):
                continue
            text = nc[cm.start(1):cm.end(1)].strip()
            if text.endswith(":") or text.startswith("."):
                continue
            items = [x.strip() for x in re.split(r",(?![^(]*\))", text.rstrip("}").strip()) if x.strip()]
            base, cur = cm.start(1) + (len(nc[cm.start(1):cm.end(1)]) - len(nc[cm.start(1):cm.end(1)].lstrip())), 0
            for it in items[:30]:
                nm = re.match(r"(\w+)", it)
                if nm:
                    cur = text.find(it, cur)
                    pos = base + max(cur, 0)  # posisi unik per entri agar tidak saling bersarang
                    nodes.append(Node("enum-entry", nm.group(1), "case " + clip(squash(it), 80), pos, pos + len(nm.group(1)),
                                      src.line_of(pos), src.doc_before(cm.start())))
                    cur += len(it)
    finish(src, fi, nodes, opts)

    if re.search(r"\bimport\s+Vapor\b", nc):
        for mt in RE_SW_VAPOR.finditer(nc):
            if src.in_code(mt.start()):
                parts = re.findall(r'"([^"]*)"', mt.group(3))
                add_http_route(fi, src, mt.start(), mt.group(2), "/" + "/".join(p.strip("/") for p in parts if p), "")
    collect_imports(re.findall(r"(?m)^[ \t]*(?:@\w+[ \t]+)?import[ \t]+(?:class|struct|enum|protocol|func|var|let[ \t]+)?(\w+)", nc),
                    "Import", fi)
