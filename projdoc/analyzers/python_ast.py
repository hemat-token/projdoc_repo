"""Analyzer Python berbasis modul ast (route Flask/FastAPI, parameter, docstring)."""
from __future__ import annotations

import ast
import warnings
import re
from pathlib import Path

from ..config import HTTP_VERBS, SECRET_NAME, URL_RE
from ..models import Decl, FileInfo, Route
from ..parsing.masking import clean_doc
from ..parsing.urls import add_api
from ..utils import clip, squash


ROUTE_DECOS = {"route", "get", "post", "put", "delete", "patch", "head", "options", "websocket", "api_route"}


_SOURCE = ""  # teks file yang sedang dianalisis (fallback Python 3.8 yang belum punya ast.unparse)


def _unp(n):
    try:
        return ast.unparse(n)
    except AttributeError:  # Python 3.8
        try:
            return squash(ast.get_source_segment(_SOURCE, n) or "")
        except Exception:
            return ""
    except Exception:
        return ""


def _fmt_args(a: ast.arguments, drop_self: bool) -> str:
    out = []
    pos = list(a.posonlyargs) + list(a.args)
    defs = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for i, (arg, d) in enumerate(zip(pos, defs)):
        if i == 0 and drop_self and arg.arg in ("self", "cls"):
            continue
        s = arg.arg
        if arg.annotation is not None:
            s += ": " + clip(_unp(arg.annotation), 40)
        if d is not None:
            s += (" = " if arg.annotation is not None else "=") + clip(_unp(d), 30)
        out.append(s)
        if a.posonlyargs and i == len(a.posonlyargs) - 1:
            out.append("/")
    if a.vararg:
        out.append("*" + a.vararg.arg)
    elif a.kwonlyargs:
        out.append("*")
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        s = arg.arg
        if arg.annotation is not None:
            s += ": " + clip(_unp(arg.annotation), 40)
        if d is not None:
            s += " = " + clip(_unp(d), 30)
        out.append(s)
    if a.kwarg:
        out.append("**" + a.kwarg.arg)
    return ", ".join(out)


def _doc1(node) -> str:
    try:
        d = ast.get_docstring(node)
    except Exception:
        d = None
    if not d:
        return ""
    first = d.strip().split("\n\n")[0]
    return clean_doc("# " + squash(first)) if first else ""


def analyze_python(text: str, fi: FileInfo, opts):
    global _SOURCE
    _SOURCE = text
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # jangan ikut mencetak SyntaxWarning milik file yang dianalisis
        tree = ast.parse(text)
    fi.desc_auto = _doc1(tree)
    decls = []
    fn_ranges = []
    cli = []

    def visit(body, level, in_class):
        for st in body:
            if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = st.name
                decos = [_unp(d) for d in st.decorator_list]
                head = ("async " if isinstance(st, ast.AsyncFunctionDef) else "") + "def"
                is_prop = any(d in ("property", "cached_property") or d.endswith(".setter") for d in decos)
                sig = f"{head} {name}({_fmt_args(st.args, in_class)})"
                if st.returns is not None:
                    sig += " -> " + clip(_unp(st.returns), 40)
                shown = [d for d in decos if not re.match(r"^\w+\.(route|get|post|put|delete|patch)\(", d)
                         and d not in ("property",)]
                if shown:
                    sig = " ".join("@" + clip(d, 24) for d in shown[:2]) + " " + sig
                d = Decl("constructor" if in_class and name == "__init__" else "def", name, sig,
                         st.lineno, _doc1(st), level, [], False)
                if name.startswith("_") and not (name.startswith("__") and name.endswith("__")) and not opts.private:
                    d.hidden = True
                    fi.hidden_count += 1
                if is_prop:
                    d.flags.append("property")
                if name.startswith("test_") or name.startswith("Test"):
                    d.flags.append("test")
                    fi.is_test = True
                # route dari dekorator
                for dec in st.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) \
                            and dec.func.attr in ROUTE_DECOS and dec.args \
                            and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
                        method = dec.func.attr.upper()
                        if dec.func.attr in ("route", "api_route"):
                            methods = []
                            for kw in dec.keywords:
                                if kw.arg == "methods":
                                    methods = [c.value for c in getattr(kw.value, "elts", [])
                                               if isinstance(c, ast.Constant)]
                            method = "/".join(methods) if methods else "GET"
                        fi.routes.append(Route("http", method, dec.args[0].value, name, fi.path, st.lineno))
                        d.sig += f"  [{method} {dec.args[0].value}]"
                decls.append(d)
                fn_ranges.append((st.lineno, getattr(st, "end_lineno", st.lineno), name))
            elif isinstance(st, ast.ClassDef):
                bases = ", ".join(clip(_unp(b), 30) for b in st.bases)
                decos = [_unp(d) for d in st.decorator_list]
                sig = ("@" + decos[0] + " " if decos else "") + f"class {st.name}" + (f"({bases})" if bases else "")
                fields = []
                for s2 in st.body:
                    if isinstance(s2, ast.AnnAssign) and isinstance(s2.target, ast.Name):
                        fields.append(f"{s2.target.id}: {clip(_unp(s2.annotation), 20)}")
                if fields and (decos or any(x in bases for x in ("NamedTuple", "TypedDict", "BaseModel", "Enum"))):
                    sig += " {" + clip(", ".join(fields[:10]), 120) + "}"
                d = Decl("class", st.name, sig, st.lineno, _doc1(st), level, [], False)
                if st.name.startswith("_") and not opts.private:
                    d.hidden = True
                    fi.hidden_count += 1
                decls.append(d)
                # Field class: dataclass, Enum, TypedDict, NamedTuple, BaseModel, dll.
                for member in st.body:
                    if isinstance(member, ast.AnnAssign) and isinstance(member.target, ast.Name):
                        nm = member.target.id
                        typ = clip(_unp(member.annotation), 65)
                        val = ""
                        if member.value is not None:
                            raw_val = _unp(member.value)
                            val = " = ***" if SECRET_NAME.search(nm) else f" = {clip(raw_val, 45)}"
                        fd = Decl("field", nm, f"{nm}: {typ}{val}", member.lineno,
                                  _doc1(member), level + 1, [], False)
                        if nm.startswith("_") and not opts.private:
                            fd.hidden = True
                            fi.hidden_count += 1
                        decls.append(fd)
                    elif isinstance(member, ast.Assign):
                        for target in member.targets:
                            if isinstance(target, ast.Name) and (target.id.isupper() or any(x in decos for x in ("dataclass", "enum.Enum", "Enum"))):
                                nm = target.id
                                raw_val = _unp(member.value)
                                shown = "***" if SECRET_NAME.search(nm) else clip(raw_val, 55)
                                decls.append(Decl("field", nm, f"{nm} = {shown}", member.lineno,
                                                  "", level + 1, [], False))
                visit(st.body, level + 1, True)
            elif isinstance(st, (ast.If, ast.Try, ast.With, ast.For, ast.While)):
                if isinstance(st, ast.If) and "__name__" in _unp(st.test):
                    fi.entry.append(f"__main__ (L{st.lineno})")
                for fld in ("body", "orelse", "finalbody"):
                    visit(getattr(st, fld, []) or [], level, in_class)
                for h in getattr(st, "handlers", []) or []:
                    visit(h.body, level, in_class)
            elif isinstance(st, ast.Assign) and level == 0 and not in_class:
                for t in st.targets:
                    if isinstance(t, ast.Name) and t.id.isupper() and isinstance(st.value, (ast.Constant, ast.JoinedStr, ast.Dict, ast.List, ast.Tuple)):
                        v = "***" if SECRET_NAME.search(t.id) else clip(_unp(st.value), 70)
                        decls.append(Decl("const", t.id, f"{t.id} = {v}", st.lineno, "", 0, ["const"], False))

    visit(tree.body, 0, False)
    fi.decls = decls

    def ctx(line):
        best = None
        for a, b, n in fn_ranges:
            if a <= line <= b and (best is None or (b - a) < (best[1] - best[0])):
                best = (a, b, n)
        return best[2] if best else ""

    seen_urls = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute):
                recv = _unp(f.value)
                if f.attr.lower() in HTTP_VERBS + ("request", "urlopen", "Request", "stream") and re.search(
                        r"(?i)requests|httpx|session|client|http|aiohttp|urllib|\bapi\b", recv):
                    arg0 = node.args[0] if node.args else None
                    method = f.attr.upper() if f.attr.lower() in HTTP_VERBS else ""
                    if f.attr == "request" and node.args and isinstance(node.args[0], ast.Constant):
                        method = str(node.args[0].value).upper()
                        arg0 = node.args[1] if len(node.args) > 1 else None
                    if arg0 is None:
                        for kw in node.keywords:
                            if kw.arg == "url":
                                arg0 = kw.value
                    if arg0 is not None:
                        add_api(fi, "http-call", method, clip(_unp(arg0), 110), node.lineno, ctx(node.lineno))
                if f.attr == "add_argument":
                    cli += [a.value for a in node.args if isinstance(a, ast.Constant) and isinstance(a.value, str)
                            and a.value.startswith("-")]
            elif isinstance(f, ast.Name) and f.id in ("urlopen",) and node.args:
                add_api(fi, "http-call", "", clip(_unp(node.args[0]), 110), node.lineno, ctx(node.lineno))
            # Django urls
            if isinstance(f, ast.Name) and f.id in ("path", "re_path", "url") and node.args \
                    and Path(fi.path).name.startswith("urls") and isinstance(node.args[0], ast.Constant):
                tgt = _unp(node.args[1]) if len(node.args) > 1 else ""
                fi.routes.append(Route("http", "", "/" + str(node.args[0].value), clip(tgt, 60), fi.path, node.lineno))
        elif isinstance(node, (ast.Constant, ast.JoinedStr)):
            s = node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else (
                _unp(node) if isinstance(node, ast.JoinedStr) else "")
            mu = URL_RE.search(s or "")
            if mu and s not in seen_urls and len(s) < 300:
                seen_urls.add(s)
                add_api(fi, "url", "", clip(s if isinstance(node, ast.JoinedStr) else mu.group(0), 120),
                        node.lineno, ctx(node.lineno))
    if cli:
        fi.extras.append("CLI: " + ", ".join(dict.fromkeys(cli)))
