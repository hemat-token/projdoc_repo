"""Analyzer JS/TS: function, arrow, class, interface, route Express, fetch/axios/XHR."""
from __future__ import annotations

import re

from ..config import TEST_FILE_RE
from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.nodes import Node, build_parents, nodes_to_decls
from ..parsing.scanning import match_close, render_params, scan_to_body, split_top
from ..parsing.urls import add_api, scan_urls
from ..utils import clip, squash


RE_JS_FUNC = re.compile(r"(?m)^[ \t]*(?:export\s+(?:default\s+)?)?(async\s+)?function\s*\*?\s*(\w+)\s*\(")
RE_JS_ARROW = re.compile(
    r"(?m)^[ \t]*(?:export\s+(?:default\s+)?)?(?:const|let|var)\s+(\w+)\s*(?::[^=\n]+)?=\s*(async\s+)?"
    r"(?:function\s*\*?\s*\w*\s*\(|(\()|(\w+)\s*=>)")
RE_JS_INTERFACE = re.compile(r"(?m)^[ \t]*(?:export\s+)?interface\s+(\w+)([^\n{]*)\s*\{")
RE_TS_TYPE = re.compile(r"(?m)^[ \t]*(?:export\s+)?type\s+(\w+)(?:<[^>\n]+>)?\s*=\s*([^;\n]+);?")
RE_JS_FIELD = re.compile(r"(?m)^[ \t]+(?:(?:public|private|protected|static|readonly|override|declare)\s+)*(#?\w+)(?:\??\s*:\s*([^=;\n]+))?(?:\s*=\s*([^;\n]+))?;")
RE_JS_CLASS = re.compile(
    r"(?m)^[ \t]*(?:export\s+(?:default\s+)?)?(?:abstract\s+)?class\s+(\w+)(?:\s+extends\s+([\w.]+))?")
RE_JS_METHOD = re.compile(
    r"(?m)^[ \t]+(?:(?:public|private|protected|static|readonly|override)\s+)*(async\s+)?(?:get\s+|set\s+)?\*?(#?\w+)\s*\(")
RE_JS_EXPORTS = re.compile(
    r"(?m)^[ \t]*(?:module\.)?exports\.(\w+)\s*=\s*(async\s+)?(?:function\s*\w*\s*\(|(\())")
RE_JS_ROUTE = re.compile(
    r"\b(\w+)\.(get|post|put|delete|patch|all|use)\s*\(\s*(['\"`])(/[^'\"`\n]*)\3(?:\s*,\s*(\w+))?")
RE_JS_FETCH = re.compile(r"\b(fetch|axios(?:\.(?:get|post|put|delete|patch))?|\$\.(?:ajax|get|post|getJSON)|"
                         r"\$http\.(?:get|post|put|delete|patch)|http\.(?:get|post|put|delete|patch)|ky\.(?:get|post))\s*\(")
RE_JS_XHR = re.compile(r"\.open\(\s*['\"](GET|POST|PUT|DELETE|PATCH)['\"]\s*,\s*([^,)\n]+)")
JS_KW = {"if", "for", "while", "switch", "catch", "function", "return", "else", "with", "constructor_", "super", "typeof", "await"}


def analyze_js(src: Src, fi: FileInfo, opts, base_off: int = 0):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_JS_CLASS.finditer(m):
        name, ext = mt.groups()
        bo, ch = scan_to_body(m, mt.end())
        end = match_close(m, bo, "{", "}") if ch == "{" else mt.end()
        nodes.append(Node("class", name, f"class {name}" + (f" extends {ext}" if ext else ""),
                          mt.start(), max(end, mt.end()), src.line_of(mt.start()), src.doc_before(mt.start()),
                          container=True))
    for mt in RE_JS_INTERFACE.finditer(m):
        name, ext = mt.groups()
        bo = mt.end() - 1
        end = match_close(m, bo, "{", "}")
        nodes.append(Node("interface", name, f"interface {name}{squash(ext)}", mt.start(),
                          max(end, mt.end()), src.line_of(mt.start()), src.doc_before(mt.start()), container=True))
    for mt in RE_TS_TYPE.finditer(m):
        nodes.append(Node("typealias", mt.group(1), f"type {mt.group(1)} = {clip(squash(mt.group(2)), 90)}",
                          mt.start(), mt.end(), src.line_of(mt.start()), src.doc_before(mt.start())))
    for mt in RE_JS_FUNC.finditer(m):
        is_async, name = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        end = match_close(m, bo, "{", "}") if ch == "{" else cl
        sig = f"{'async ' if is_async else ''}function {name}({render_params(src, op + 1, cl)})"
        nodes.append(Node("fun", name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start())))
    for mt in RE_JS_ARROW.finditer(m):
        name, is_async, paren, single = mt.groups()
        if single:
            params = single
            end = m.find("\n", mt.end())
            end = len(m) if end < 0 else end
            bo = mt.end()
            while bo < len(m) and m[bo] in " \t":
                bo += 1
            if m[bo:bo + 1] == "{":
                bc = match_close(m, bo, "{", "}")
                end = bc if bc > 0 else end
        else:
            op = mt.end() - 1
            cl = match_close(m, op, "(", ")")
            if cl < 0:
                continue
            if not paren:  # function expression
                bo, ch = scan_to_body(m, cl + 1)
                end = match_close(m, bo, "{", "}") if ch == "{" else cl
            else:
                tail = re.match(r"\s*(?::[^=\n]+)?=>", m[cl + 1:cl + 160])
                if not tail:
                    continue
                bo = cl + 1 + tail.end()
                while bo < len(m) and m[bo] in " \t\n":
                    bo += 1
                if m[bo:bo + 1] == "{":
                    bc = match_close(m, bo, "{", "}")
                    end = bc if bc > 0 else cl
                else:
                    end = m.find("\n", cl)
                    end = len(m) if end < 0 else end
            params = render_params(src, op + 1, cl)
        sig = f"{'async ' if is_async else ''}{name} = ({params}) =>" if (paren or single) else \
            f"{'async ' if is_async else ''}function {name}({params})"
        nodes.append(Node("fun", name, sig, mt.start(), max(end, mt.end()), src.line_of(mt.start()),
                          src.doc_before(mt.start())))
    for mt in RE_JS_EXPORTS.finditer(m):
        name, is_async, paren = mt.groups()
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        nodes.append(Node("fun", name, f"exports.{name}({render_params(src, op + 1, cl)})", mt.start(),
                          cl + 1, src.line_of(mt.start()), src.doc_before(mt.start())))
    # method class
    class_nodes = [n for n in nodes if n.kind == "class"]
    for mt in RE_JS_METHOD.finditer(m):
        is_async, name = mt.groups()
        if name in JS_KW or name.lstrip("#") in JS_KW:
            continue
        pos = mt.start()
        host = next((c for c in class_nodes if c.start < pos < c.end), None)
        if host is None:
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        if cl < 0:
            continue
        bo, ch = scan_to_body(m, cl + 1)
        if ch != "{" or bo - cl > 80:
            continue
        end = match_close(m, bo, "{", "}")
        nodes.append(Node("constructor" if name == "constructor" else "fun", name,
                          f"{'async ' if is_async else ''}{name}({render_params(src, op + 1, cl)})",
                          pos, max(end, mt.end()), src.line_of(pos), src.doc_before(pos)))
    # Field class dan property interface TypeScript.
    for mt in RE_JS_FIELD.finditer(m):
        pos = mt.start()
        host = next((c for c in nodes if c.kind in ("class", "interface") and c.start < pos < c.end), None)
        if host is None:
            continue
        name, typ, value = mt.groups()
        sig = name + (f": {clip(squash(typ), 55)}" if typ else "")
        if value and squash(value):
            sig += " = " + clip(squash(value), 45)
        nodes.append(Node("field", name.lstrip("#"), sig, pos, mt.end(), src.line_of(pos), src.doc_before(pos)))
    # hindari duplikat (arrow vs func)
    uniq, seen = [], set()
    for nd in sorted(nodes, key=lambda n: n.start):
        key = (nd.start, nd.name)
        if key in seen:
            continue
        seen.add(key)
        uniq.append(nd)
    nodes = uniq
    order = build_parents(nodes)
    fi.decls = nodes_to_decls(nodes, order, opts, fi)

    def enclosing_name(pos):
        best = None
        for nd in nodes:
            if nd.start <= pos <= nd.end and (best is None or (nd.end - nd.start) < (best.end - best.start)):
                best = nd
        return best.name if best else ""

    for mt in RE_JS_ROUTE.finditer(nc):
        recv, verb, _q, path, handler = mt.groups()
        if not src.in_code(mt.start()) or recv in ("map", "cache", "params", "headers", "searchParams", "localStorage"):
            continue
        if verb == "use" and path == "/":
            continue
        fi.routes.append(Route("http", verb.upper() if verb != "use" else "USE", path, handler or "",
                               fi.path, src.line_of(mt.start()) + base_off))
    for mt in RE_JS_FETCH.finditer(nc):
        if not src.in_code(mt.start()):
            continue
        op = mt.end() - 1
        cl = match_close(m, op, "(", ")")
        seg = nc[op + 1:cl] if cl > 0 else nc[op + 1:op + 160]
        parts = split_top(m, op + 1, cl) if cl > 0 else []
        a0 = squash(nc[parts[0][0]:parts[0][1]]) if parts else squash(seg)
        method = ""
        fn = mt.group(1)
        vm = re.search(r"\.(get|post|put|delete|patch)$", fn)
        if vm:
            method = vm.group(1).upper()
        mm = re.search(r"(?:method|type)\s*:\s*['\"](\w+)['\"]", seg)
        if mm:
            method = mm.group(1).upper()
        if fn.endswith("ajax") and a0.startswith("{"):
            um = re.search(r"url\s*:\s*([^,}\n]+)", seg)
            a0 = squash(um.group(1)) if um else a0
        if fn.startswith("fetch") and not method:
            method = "GET"
        add_api(fi, "http-call", method, clip(a0, 110), src.line_of(mt.start()) + base_off, enclosing_name(mt.start()))
    for mt in RE_JS_XHR.finditer(nc):
        if src.in_code(mt.start()):
            add_api(fi, "http-call", mt.group(1), clip(squash(mt.group(2)), 110),
                    src.line_of(mt.start()) + base_off, enclosing_name(mt.start()))
    scan_urls(src, fi, enclosing_name)
    fi.desc_auto = fi.desc_auto or src.header_comment() or next((d.doc for d in fi.decls if d.doc), "")
    if re.search(r"\b(describe|it|test)\s*\(", m) and TEST_FILE_RE.search(fi.path):
        fi.is_test = True
