"""Analyzer C#: namespace, class/interface/struct/record/enum, method/property/field, route ASP.NET (controller & minimal API)."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close, render_params, scan_to_body
from ..parsing.urls import add_api
from ..utils import clip, squash
from ._common import Node, dedupe_urls, add_http_route, collect_imports, enum_entries, finish, innermost


_ATTRS = r"((?:[ \t]*\[[^\]\n]*\][ \t]*\n?)*)"
_MODS = r"((?:(?:public|private|protected|internal|static|abstract|sealed|partial|readonly|unsafe|new|file|virtual|override|async|extern|const|required)[ \t]+)*)"
RE_CS_TYPE = re.compile(
    r"(?m)^" + _ATTRS + r"[ \t]*" + _MODS + r"(class|interface|struct|enum|record[ \t]+struct|record[ \t]+class|record)[ \t]+(\w+)(<[^>\n]*>)?([^{;\n]*)")
RE_CS_METHOD = re.compile(
    r"(?m)^" + _ATTRS + r"[ \t]*" + _MODS + r"([\w.<>\[\]?,()]+(?:[ \t]*<[^>\n]*>)?)[ \t]+(\w+)(<[^>\n]*>)?[ \t]*\(")
RE_CS_CTOR = re.compile(r"(?m)^" + _ATTRS + r"[ \t]*" + _MODS + r"(\w+)[ \t]*\(")
RE_CS_PROP = re.compile(
    r"(?m)^" + _ATTRS + r"[ \t]*" + _MODS + r"([\w.<>\[\]?,]+(?:[ \t]*<[^>\n]*>)?)[ \t]+(\w+)[ \t]*(\{[ \t]*(?:(?:public|private|protected|internal)[ \t]+)?(?:get|set|init)\b[^}\n]*\}|=>)")
RE_CS_FIELD = re.compile(
    r"(?m)^[ \t]*" + _MODS + r"([\w.<>\[\]?,]+(?:[ \t]*<[^>\n]*>)?)[ \t]+(\w+)[ \t]*(?:=[ \t]*([^;\n]+))?;")
CS_KW = {"if", "for", "foreach", "while", "switch", "catch", "return", "new", "else", "throw", "using", "lock", "fixed",
         "await", "yield", "typeof", "nameof", "sizeof", "default", "checked", "unchecked", "when", "var", "base", "this",
         "case", "goto", "do", "try", "finally", "in", "out", "ref", "is", "as", "namespace", "get", "set", "init"}
RE_CS_HTTP_ATTR = re.compile(r'\[Http(Get|Post|Put|Delete|Patch|Head|Options)(?:\(\s*(?:"([^"]*)")?[^)\]]*\))?\][ \t]*(?:\[[^\]\n]*\][ \t]*)*\n?[ \t]*(?:[\w.<>\[\]?,()]+[ \t]+)+?(\w+)[ \t]*\(')
RE_CS_MINIMAL = re.compile(r'\.Map(Get|Post|Put|Delete|Patch)\(\s*"([^"]*)"(?:\s*,\s*([\w.]+))?')
RE_CS_HTTPCLIENT = re.compile(r'\.(Get|Post|Put|Delete|Patch)(?:String|Async|FromJsonAsync|AsJsonAsync)\(\s*\$?"([^"]+)"')
RE_CS_TESTATTR = re.compile(r"\[(?:Test|TestCase|Fact|Theory|TestMethod|DataTestMethod)\b")


def _vis(mods: str, host_kind: str = "") -> str:
    ml = mods.split()
    if "private" in ml and "protected" not in ml:
        return "private"
    if host_kind == "interface":
        return ""
    return ""


def analyze_csharp(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    mt = re.search(r"(?m)^[ \t]*namespace[ \t]+([\w.]+)", m)
    fi.package = mt.group(1) if mt else ""
    nodes = []
    for mt in RE_CS_TYPE.finditer(m):
        attrs, mods, kw, name, gen, tail = mt.groups()
        kw = " ".join(kw.split())
        bo, ch = scan_to_body(m, mt.end() - len(tail)) if "(" not in tail else scan_to_body(m, mt.end())
        end = match_close(m, bo, "{", "}") if ch == "{" else mt.end()
        base = squash(tail).rstrip("{").strip()
        sig = f"{' '.join(mods.split())} {kw} {name}{gen or ''}{(' ' + base) if base else ''}".strip()
        if kw == "enum" and ch == "{" and end > bo:
            ent = enum_entries(m[bo + 1:end])
            if ent:
                sig += " { " + ent + " }"
        start = mt.start() + len(attrs)
        nodes.append(Node(kw.split()[0], name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start),
                          [], _vis(mods), container=ch == "{"))

    def host_of(pos):
        return innermost(nodes, pos, ("class", "struct", "interface", "record", "enum"))

    seen_pos = set()
    for mt in RE_CS_PROP.finditer(m):
        attrs, mods, typ, name, acc = mt.groups()
        if typ in CS_KW or name in CS_KW or host_of(mt.start()) is None:
            continue
        accs = re.findall(r"\b(get|set|init)\b", acc) if acc != "=>" else ["get"]
        sig = f"{' '.join(mods.split())} {squash(typ)} {name} {{ {'; '.join(accs)}; }}".strip()
        start = mt.start() + len(attrs)
        seen_pos.add(mt.start())
        nodes.append(Node("property", name, sig, start, mt.end(), src.line_of(start), src.doc_before(start), [], _vis(mods)))
    for mt in RE_CS_METHOD.finditer(m):
        attrs, mods, ret, name, gen = mt.groups()
        if name in CS_KW or ret in CS_KW or ret.split("<")[0] in CS_KW or mt.start() in seen_pos:
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        if bo < 0 or re.search(r"[^=]=(?!=|>)", m[cl + 1:bo]) and "=>" not in m[cl + 1:bo]:
            continue
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        host = host_of(mt.start())
        if host is None and not mods.strip():
            continue
        start = mt.start() + len(attrs)
        sig = f"{' '.join(mods.split())} {squash(ret)} {name}{gen or ''}({render_params(src, op + 1, cl)})".strip()
        nd = Node("fun", name, sig, start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [],
                  _vis(mods, host.kind if host else ""))
        if RE_CS_TESTATTR.search(attrs):
            nd.flags.append("test")
        if name == "Main" and "static" in mods:
            nd.flags.append("entry")
            fi.entry.append(f"Main (L{nd.line})")
        nodes.append(nd)
    for mt in RE_CS_CTOR.finditer(m):
        attrs, mods, name = mt.groups()
        host = host_of(mt.start())
        if host is None or host.name != name or name in CS_KW:
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else bo
        start = mt.start() + len(attrs)
        nodes.append(Node("constructor", name, f"{' '.join(mods.split())} {name}({render_params(src, op + 1, cl)})".strip(),
                          start, max(end, mt.end()), src.line_of(start), src.doc_before(start), [], _vis(mods)))
    for mt in RE_CS_FIELD.finditer(m):
        mods, typ, name, val = mt.groups()
        host = host_of(mt.start())
        if host is None or typ in CS_KW or name in CS_KW or host.kind == "interface":
            continue
        if not mods.strip() and typ in ("return", "yield"):
            continue
        shown = ""
        if val and squash(val):
            shown = " = ***" if SECRET_NAME.search(name) else " = " + clip(squash(nc[mt.start(4):mt.end(4)]), 55)
        kind = "const" if "const" in mods.split() or ("static" in mods.split() and "readonly" in mods.split()) else "field"
        nodes.append(Node(kind, name, f"{' '.join(mods.split())} {squash(typ)} {name}{shown}".strip(), mt.start(), mt.end(),
                          src.line_of(mt.start()), src.doc_before(mt.start()), [], _vis(mods)))
    finish(src, fi, nodes, opts)

    # --- route -------------------------------------------------------------- #
    for mt in RE_CS_HTTP_ATTR.finditer(nc):
        cls = innermost(nodes, mt.start(), ("class",))
        prefix = ""
        if cls is not None:
            rm = None
            for rm in re.finditer(r'\[Route\(\s*"([^"]*)"', nc[max(0, cls.start - 400):cls.start]):
                pass
            if rm:
                prefix = rm.group(1).replace("[controller]", re.sub(r"Controller$", "", cls.name)).strip("/")
        sub = (mt.group(2) or "").strip("/")
        path = "/" + "/".join(x for x in (prefix, sub) if x)
        add_http_route(fi, src, mt.start(), mt.group(1), path, mt.group(3))
    for mt in RE_CS_MINIMAL.finditer(nc):
        if src.in_code(mt.start()):
            add_http_route(fi, src, mt.start(), mt.group(1), mt.group(2) or "/", mt.group(3) or "")
    for mt in RE_CS_HTTPCLIENT.finditer(nc):
        if src.in_code(mt.start()):
            add_api(fi, "http-call", mt.group(1).upper(), mt.group(2), src.line_of(mt.start()))
    collect_imports(re.findall(r"(?m)^[ \t]*(?:global[ \t]+)?using[ \t]+(?:static[ \t]+)?([\w.]+)[ \t]*;", nc), "Using", fi)
    dedupe_urls(fi)
