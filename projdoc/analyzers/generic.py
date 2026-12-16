"""Mesin analyzer berbasis aturan: satu spesifikasi deklaratif per bahasa (regex + gaya akhir blok).

Dipakai untuk bahasa tambahan (Objective-C, PowerShell, Groovy, Perl, R, CSS/SCSS, Elixir, Haskell, Clojure,
F#, Julia, Zig, Solidity, Terraform, VB.NET, Pascal, Fortran, MATLAB, Erlang, Nim, GraphQL).
Menambah bahasa baru cukup menulis `Spec(...)` di `SPECS` + konfigurasi komentar/string di `masking.CFG`.

Gaya akhir blok (`Rule.end`): line | brace | indent | until | paren.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..config import SECRET_NAME
from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.scanning import match_close, scan_to_body
from ..utils import clip, squash
from ._common import Node, collect_imports, dedupe_urls, finish, indent_end

M, I = re.M, re.I


@dataclass
class Rule:
    kind: str                         # "$kw" = ambil dari grup `kw`
    rx: "re.Pattern"
    end: str = "line"
    closer: str = ""                  # untuk indent/until
    container: bool = False
    private: Optional[Callable] = None   # fn(header, groups) -> bool
    on_nc: bool = False               # cocokkan pada teks dengan string utuh (bukan yang di-mask)
    unique: bool = False
    flags: tuple = ()
    name: str = "{n}"
    sig: str = ""


@dataclass
class Spec:
    rules: list
    package: str = ""                 # regex (grup 1) -> fi.package
    imports: list = field(default_factory=list)   # [(label, regex)] (grup 1)
    routes: list = field(default_factory=list)    # [(regex, method|None, path_grp, target_grp, guard)]
    entry_names: tuple = ()
    post: Optional[Callable] = None
    secret_values: bool = True


def R(kind, pat, rf=M, **kw):
    return Rule(kind, re.compile(pat, rf), **kw)


def _priv_word(h, g):
    return bool(re.search(r"\bprivate\b", h, re.I))


def _underscore(h, g):
    return g.get("n", "").startswith("_")


# --------------------------------------------------------------------------- #
# Post-processing khusus bahasa
# --------------------------------------------------------------------------- #
def _post_objc(src, fi, nodes, opts):
    from .c_cpp import analyze_c
    sub = FileInfo(fi.path, fi.ext, "c")
    analyze_c(src, sub, opts)
    have = {(n.name, n.line) for n in nodes}
    for d in sub.decls:
        if d.kind == "fun" and d.level == 0 and (d.name, d.line) not in have:
            nodes.append(Node("fun", d.name, d.sig, 0, 0, d.line, d.doc, list(d.flags), "private" if d.hidden else ""))
    fi.entry += sub.entry
    # node C hasil analyze_c tidak punya rentang; beri rentang satu baris agar tidak saling bersarang
    for n in nodes:
        if n.start == 0 and n.end == 0:
            n.start = src.line_starts[n.line - 1]
            n.end = n.start + 1


def _post_erlang(src, fi, nodes, opts):
    exported = set()
    for blk in re.findall(r"-export\(\[(.*?)\]\)", src.nc, re.S):
        exported.update(re.findall(r"(\w+)\s*/\s*\d+", blk))
    for n in nodes:
        if n.kind == "fun" and n.name not in exported:
            n.vis = "private"


def _post_graphql(src, fi, nodes, opts):
    nc = src.nc
    for c in [n for n in nodes if n.container]:
        body = nc[nc.find("{", c.start) + 1:c.end]
        base = nc.find("{", c.start) + 1
        for mt in re.finditer(r"(?m)^[ \t]+(?P<n>\w+)(?:\([^)]*\))?[ \t]*:[ \t]*(?P<t>[^\n#]+)", body):
            pos = base + mt.start("n")
            nodes.append(Node("field", mt.group("n"), clip(squash(mt.group(0)), 120), pos, pos + len(mt.group("n")),
                              src.line_of(pos), src.doc_before(pos)))
            if c.name in ("Query", "Mutation", "Subscription") and c.kind == "type":
                fi.routes.append(Route("http", c.name.upper(), f"/graphql#{mt.group('n')}", squash(mt.group("t"))[:50],
                                       fi.path, src.line_of(pos)))


def _post_r(src, fi, nodes, opts):
    for mt in re.finditer(r"#\*[ \t]*@(get|post|put|delete|patch)[ \t]+(/\S*)", src.text, re.I):
        fi.routes.append(Route("http", mt.group(1).upper(), mt.group(2), "plumber", fi.path, src.line_of(mt.start())))


def _post_entry_names(spec):
    def run(src, fi, nodes, opts):
        for n in nodes:
            if n.kind == "fun" and n.name in spec.entry_names and "entry" not in n.flags:
                n.flags.append("entry")
                fi.entry.append(f"{n.name} (L{n.line})")
    return run


def _post_pascal(src, fi, nodes, opts):
    mt = re.search(r"(?mi)^[ \t]*program[ \t]+(\w+)", src.nc)
    if mt:
        fi.entry.append(f"program {mt.group(1)} (L{src.line_of(mt.start())})")


def _post_fortran(src, fi, nodes, opts):
    for n in nodes:
        if n.kind == "program":
            fi.entry.append(f"program {n.name} (L{n.line})")


def _post_vb(src, fi, nodes, opts):
    for n in nodes:
        if n.kind == "sub" and n.name.lower() == "main":
            fi.entry.append(f"Main (L{n.line})")


def _post_hcl(src, fi, nodes, opts):
    mods = re.findall(r'source\s*=\s*"([^"\n]+)"', src.nc)
    collect_imports(mods, "Source", fi)


def _post_fsharp(src, fi, nodes, opts):
    for mt in re.finditer(r"\[<EntryPoint>\]\s*\n\s*let\s+(?:rec\s+)?(\w+)", src.nc):
        fi.entry.append(f"EntryPoint {mt.group(1)} (L{src.line_of(mt.start())})")


def _post_nim(src, fi, nodes, opts):
    if re.search(r"(?m)^when\s+isMainModule", src.nc):
        fi.entry.append("when isMainModule")


def _post_tests(label, rx):
    def run(src, fi, nodes, opts):
        if fi.is_test:
            names = re.findall(rx, src.nc, re.M)
            if names:
                fi.extras.append(f"{len(names)} test case: " + "; ".join(clip(n, 40) for n in names[:6]) + ("…" if len(names) > 6 else ""))
    return run


def _chain(*fns):
    def run(src, fi, nodes, opts):
        for f in fns:
            f(src, fi, nodes, opts)
    return run


# --------------------------------------------------------------------------- #
# Spesifikasi bahasa
# --------------------------------------------------------------------------- #
_CSS_RULES = [
    R("at", r"^[ \t]*@(?:media|supports|keyframes|font-face|layer|container|-webkit-keyframes)[ \t]*(?P<n>[^{\n]*?)[ \t]*\{",
      end="brace", container=True),
    R("rule", r"^[ \t]*(?P<n>[^\s@{}/;:$-][^{};\n]*?)[ \t]*\{", end="brace"),
    R("const", r"^[ \t]*(?P<n>--[\w-]+)[ \t]*:[^;\n]+", on_nc=True),
]

SPECS = {
    "objc": Spec(
        rules=[
            R("class", r"^[ \t]*@(?:interface|implementation)[ \t]+(?P<n>\w+)[^\n]*", end="until", closer=r"^[ \t]*@end\b", container=True),
            R("protocol", r"^[ \t]*@protocol[ \t]+(?P<n>\w+)(?![ \t]*;)[^\n]*", end="until", closer=r"^[ \t]*@end\b", container=True),
            R("fun", r"^[ \t]*[-+][ \t]*\([^)\n]*\)[ \t]*(?P<n>\w+)[^;{\n]*(?=\s*\{)", end="brace"),
        ],
        imports=[("Import", r"(?m)^[ \t]*#[ \t]*(?:import|include)[ \t]*[<\"]([^>\"\n]+)[>\"]"), ("Import", r"(?m)^[ \t]*@import[ \t]+([\w.]+)")],
        post=_post_objc),
    "powershell": Spec(
        rules=[
            R("fun", r"^[ \t]*(?:function|filter|workflow)[ \t]+(?P<n>[\w\-:.]+)", I | M, end="brace"),
            R("class", r"^[ \t]*class[ \t]+(?P<n>\w+)[^\n{]*", I | M, end="brace", container=True),
            R("enum", r"^[ \t]*enum[ \t]+(?P<n>\w+)", I | M, end="brace"),
        ],
        imports=[("Import", r"(?mi)^[ \t]*(?:Import-Module|using[ \t]+module)[ \t]+['\"]?([\w.\-\\/:]+)")]),
    "groovy": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?:@\w+(?:\([^)\n]*\))?[ \t]+)*(?:(?:public|private|protected|static|final|abstract)[ \t]+)*(?P<kw>class|interface|trait|enum)[ \t]+(?P<n>\w+)[^{\n]*",
              end="brace", container=True, private=_priv_word),
            R("fun", r"^[ \t]*(?:@\w+(?:\([^)\n]*\))?[ \t]+)*(?:(?:public|private|protected|static|final|abstract|synchronized)[ \t]+)*(?!return\b|new\b|else\b|if\b|for\b|while\b|switch\b|catch\b)(?:def|void|[\w.<>\[\],?]+)[ \t]+(?P<n>\w+)[ \t]*\([^)\n]*\)[^{;=\n]*\{",
              end="brace", private=_priv_word),
            R("stage", r"^[ \t]*stage[ \t]*\([ \t]*['\"](?P<n>[^'\"\n]+)['\"]", on_nc=True),
        ],
        package=r"(?m)^[ \t]*package[ \t]+([\w.]+)",
        imports=[("Import", r"(?m)^[ \t]*import[ \t]+(?:static[ \t]+)?([\w.*]+)")]),
    "perl": Spec(
        rules=[
            R("class", r"^[ \t]*package[ \t]+(?P<n>[\w:]+)[ \t]*[;{]?"),
            R("fun", r"^[ \t]*sub[ \t]+(?P<n>\w+)", end="brace", private=_underscore),
        ],
        package=r"(?m)^[ \t]*package[ \t]+([\w:]+)",
        imports=[("Use", r"(?m)^[ \t]*(?:use|require)[ \t]+([A-Z][\w:]*)")],
        routes=[(re.compile(r"""^[ \t]*(get|post|put|del|delete|patch|any)[ \t]+['"](/[^'"\n]*)['"]""", M), None, 2, 0, None)]),
    "r": Spec(
        rules=[
            R("fun", r"^[ \t]*(?P<n>[\w.]+)[ \t]*(?:<-|=)[ \t]*function[ \t]*\(", end="brace", private=lambda h, g: g["n"].startswith(".")),
            R("class", r"^[ \t]*(?P<n>\w+)[ \t]*<-[ \t]*R6Class\(", end="paren", container=False),
        ],
        imports=[("Library", r"(?m)^[ \t]*(?:library|require|requireNamespace)\([ \t]*['\"]?([\w.]+)")],
        post=_post_r),
    "css": Spec(rules=_CSS_RULES, imports=[("Import", r"(?m)^[ \t]*@import[ \t]+(?:url\()?['\"]?([^'\")\s;]+)")]),
    "scss": Spec(rules=_CSS_RULES + [
        R("fun", r"^[ \t]*@(?P<kw>mixin|function)[ \t]+(?P<n>[\w-]+)", end="brace", sig="@{kw} {n}"),
        R("const", r"^[ \t]*(?P<n>[$@][\w-]+)[ \t]*:[^;\n]+;", on_nc=True),
    ], imports=[("Import", r"(?m)^[ \t]*@(?:import|use|forward)[ \t]+['\"]([^'\"]+)['\"]")]),
    "elixir": Spec(
        rules=[
            R("class", r"^[ \t]*defmodule[ \t]+(?P<n>[\w.]+)[ \t]+do", end="indent", closer=r"end\b", container=True),
            R("fun", r"^[ \t]*(?P<kw>defp?|defmacrop?|defguardp?|defdelegate)[ \t]+(?P<n>[\w?!]+)[^\n]*", end="indent", closer=r"end\b",
              unique=True, private=lambda h, g: g["kw"].endswith("p")),
        ],
        package=r"(?m)^[ \t]*defmodule[ \t]+([\w.]+)",
        imports=[("Use", r"(?m)^[ \t]*(?:use|import|alias|require)[ \t]+([A-Z][\w.]*)")],
        routes=[(re.compile(r"""^[ \t]*(get|post|put|patch|delete)[ \t]+"(/[^"\n]*)"[ \t]*,[ \t]*([\w.]+)[ \t]*,[ \t]*:(\w+)""", M), None, 2, 4, None)],
        post=_post_tests("test", r'^[ \t]*test[ \t]+"([^"\n]+)"')),
    "haskell": Spec(
        rules=[
            R("module", r"^module[ \t]+(?P<n>[\w.]+)"),
            R("$kw", r"^(?P<kw>data|newtype|type|class|instance)[ \t]+(?:[^\n=]*=>[ \t]*)?(?P<n>[A-Z][\w']*)"),
            R("fun", r"^(?P<n>[a-z_][\w']*)[ \t]*::", unique=True),
        ],
        package=r"(?m)^module[ \t]+([\w.]+)",
        imports=[("Import", r"(?m)^import[ \t]+(?:qualified[ \t]+)?([\w.]+)")],
        entry_names=("main",)),
    "clojure": Spec(
        rules=[
            R("$kw", r"^\((?P<kw>defprotocol|defrecord|deftype|definterface)[ \t]+(?P<n>[^\s()\[\]{}]+)", end="paren", container=False),
            R("fun", r"^\((?P<kw>defn-?|defmacro|defmulti|defmethod|defonce|def)[ \t]+(?:\^[\w:.]+[ \t]+)*(?P<n>[^\s()\[\]{}]+)",
              end="paren", private=lambda h, g: g["kw"] == "defn-" or "^:private" in h),
        ],
        package=r"(?m)^\(ns[ \t]+([^\s()\[\]{}]+)",
        imports=[("Require", r"\[([\w.\-]+)[ \t\n]+:(?:as|refer)")],
        routes=[(re.compile(r'\((GET|POST|PUT|DELETE|PATCH|ANY)[ \t]+"(/[^"\n]*)"', M), None, 2, 0, None)],
        entry_names=("-main",)),
    "fsharp": Spec(
        rules=[
            R("module", r"^[ \t]*(?:module|namespace)[ \t]+(?P<n>[\w.]+)"),
            R("type", r"^[ \t]*type[ \t]+(?:private[ \t]+|internal[ \t]+)?(?P<n>\w+)[^=\n]*="),
            R("fun", r"^[ \t]*(?:let|member|override|abstract|and)[ \t]+(?:(?:static|inline|private|internal|rec|mutable|public)[ \t]+)*(?:\w+\.)?(?P<n>[\w']+)[^=\n]*=",
              private=lambda h, g: bool(re.search(r"\bprivate\b", h))),
        ],
        package=r"(?m)^[ \t]*(?:module|namespace)[ \t]+([\w.]+)",
        imports=[("Open", r"(?m)^[ \t]*open[ \t]+([\w.]+)")],
        post=_post_fsharp),
    "julia": Spec(
        rules=[
            R("module", r"^[ \t]*(?:bare)?module[ \t]+(?P<n>\w+)", end="indent", closer=r"end\b", container=True),
            R("struct", r"^[ \t]*(?:mutable[ \t]+)?struct[ \t]+(?P<n>\w+)[^\n]*", end="indent", closer=r"end\b", container=False),
            R("fun", r"^[ \t]*function[ \t]+(?:\w+\.)?(?P<n>[\w!]+)", end="indent", closer=r"end\b", private=_underscore),
            R("fun", r"^(?P<n>[\w!]+)\([^)\n]*\)[ \t]*=", unique=True, private=_underscore),
            R("const", r"^const[ \t]+(?P<n>\w+)"),
        ],
        package=r"(?m)^[ \t]*(?:bare)?module[ \t]+(\w+)",
        imports=[("Using", r"(?m)^[ \t]*(?:using|import)[ \t]+([\w.]+)")]),
    "zig": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?:pub[ \t]+)?const[ \t]+(?P<n>\w+)[ \t]*=[ \t]*(?:packed[ \t]+|extern[ \t]+)?(?P<kw>struct|enum|union)\b[^\n]*",
              end="brace", container=True, private=lambda h, g: not h.startswith("pub")),
            R("fun", r"^[ \t]*(?:pub[ \t]+)?(?:export[ \t]+|inline[ \t]+|extern[ \t]+)*fn[ \t]+(?P<n>\w+)", end="brace",
              private=lambda h, g: not h.startswith("pub")),
            R("fun", r'^[ \t]*test[ \t]+"(?P<n>[^"\n]+)"', end="brace", on_nc=True, flags=("test",)),
        ],
        imports=[("Import", r'@import\("([^"\n]+)"\)')],
        entry_names=("main",)),
    "solidity": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?:abstract[ \t]+)?(?P<kw>contract|interface|library)[ \t]+(?P<n>\w+)[^{\n]*", end="brace", container=True),
            R("fun", r"^[ \t]*(?P<kw>function|modifier|constructor|fallback|receive)[ \t]*(?P<n>\w*)[ \t]*\(", end="brace",
              name="{n}", private=lambda h, g: bool(re.search(r"\b(private|internal)\b", h))),
            R("$kw", r"^[ \t]*(?P<kw>event|error|struct|enum)[ \t]+(?P<n>\w+)", end="brace"),
        ],
        imports=[("Import", r"(?m)^[ \t]*import[ \t]+(?:[^\"'\n]*from[ \t]+)?[\"']([^\"'\n]+)[\"']"),
                 ("Pragma", r"(?m)^[ \t]*pragma[ \t]+solidity[ \t]+([^;\n]+)")]),
    "hcl": Spec(
        rules=[
            R("resource", r'^[ \t]*(?P<kw>resource|data)[ \t]+"(?P<a>[^"\n]+)"[ \t]+"(?P<b>[^"\n]+)"', end="brace", on_nc=True,
              name="{a}.{b}", sig="{kw} {a} {b}"),
            R("$kw", r'^[ \t]*(?P<kw>variable|output|module|provider)[ \t]+"(?P<n>[^"\n]+)"', end="brace", on_nc=True, sig="{kw} {n}"),
        ],
        post=_post_hcl),
    "vb": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?:(?:Public|Private|Friend|Partial|MustInherit|NotInheritable|Shared)[ \t]+)*(?P<kw>Class|Module|Interface|Structure|Enum)[ \t]+(?P<n>\w+)",
              I | M, end="until", closer=r"^[ \t]*End[ \t]+(?:Class|Module|Interface|Structure|Enum)\b", container=True, private=_priv_word),
            R("$kw", r"^[ \t]*(?:(?:Public|Private|Friend|Protected|Shared|Overrides|Overridable|Async|MustOverride|Static)[ \t]+)*(?P<kw>Sub|Function)[ \t]+(?P<n>\w+)",
              I | M, end="until", closer=r"^[ \t]*End[ \t]+(?:Sub|Function)\b", private=_priv_word),
            R("property", r"^[ \t]*(?:(?:Public|Private|Friend|Protected|Shared|ReadOnly|WriteOnly|Overrides)[ \t]+)*Property[ \t]+(?P<n>\w+)",
              I | M, end="until", closer=r"^[ \t]*End[ \t]+Property\b", private=_priv_word),
        ],
        package=r"(?mi)^[ \t]*Namespace[ \t]+([\w.]+)",
        imports=[("Imports", r"(?mi)^[ \t]*Imports[ \t]+([\w.]+)")],
        post=_post_vb),
    "pascal": Spec(
        rules=[
            R("class", r"^[ \t]*(?P<n>[A-Z]\w*)[ \t]*=[ \t]*(?:class|record|interface|object)\b[^\n;]*", I | M, end="until", closer=r"^[ \t]*end;", container=True),
            R("$kw", r"^[ \t]*(?:class[ \t]+)?(?P<kw>procedure|function|constructor|destructor)[ \t]+(?:\w+\.)?(?P<n>\w+)", I | M),
        ],
        package=r"(?mi)^[ \t]*(?:unit|program|library)[ \t]+(\w+)",
        imports=[("Uses", r"(?mi)^[ \t]*uses[ \t]+([\w., \n]+?);")],
        post=_post_pascal),
    "fortran": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?P<kw>program|module)[ \t]+(?P<n>\w+)\b(?![ \t]+procedure)", I | M, end="until",
              closer=r"^[ \t]*end[ \t]*(?:program|module)\b", container=True),
            R("$kw", r"^[ \t]*(?:(?:pure|elemental|recursive|impure)[ \t]+)*(?:(?:integer|real|double[ \t]+precision|logical|character|complex|type\([^)]*\))(?:\([^)]*\))?[ \t]+)?(?P<kw>subroutine|function)[ \t]+(?P<n>\w+)",
              I | M, end="until", closer=r"^[ \t]*end[ \t]*(?:subroutine|function)\b"),
            R("type", r"^[ \t]*type[ \t]*(?:,[^:\n]*)?(?:::)?[ \t]*(?P<n>\w+)[ \t]*$", I | M, end="until", closer=r"^[ \t]*end[ \t]*type\b"),
        ],
        imports=[("Use", r"(?mi)^[ \t]*use[ \t]+(?:,[ \t]*\w+[ \t]*::[ \t]*)?(\w+)")],
        post=_post_fortran),
    "matlab": Spec(
        rules=[
            R("fun", r"^[ \t]*function[ \t]+(?:[\[\w, \]]+=[ \t]*)?(?P<n>[\w.]+)"),
            R("class", r"^[ \t]*classdef[ \t]+(?:\([^)]*\)[ \t]*)?(?P<n>\w+)[^\n]*", end="indent", closer=r"end\b", container=False),
        ]),
    "erlang": Spec(
        rules=[
            R("module", r"^-module\((?P<n>\w+)\)"),
            R("record", r"^-record\((?P<n>\w+)"),
            R("fun", r"^(?P<n>[a-z]\w*)\(", unique=True),
        ],
        package=r"(?m)^-module\((\w+)\)",
        imports=[("Include", r"(?m)^-include(?:_lib)?\(\"([^\"\n]+)\"\)"), ("Behaviour", r"(?m)^-behaviou?r\((\w+)\)")],
        post=_post_erlang),
    "nim": Spec(
        rules=[
            R("$kw", r"^[ \t]*(?P<kw>proc|func|method|iterator|template|macro|converter)[ \t]+`?(?P<n>[\w=<>+\-*/\[\]]+?)`?(?P<star>\*)?[ \t]*[\[(:=]",
              private=lambda h, g: not g["star"]),
            R("$kw", r"^[ \t]*(?P<n>\w+)(?P<star>\*)?[ \t]*(?:\[[^\]\n]*\])?[ \t]*=[ \t]*(?:ref[ \t]+|ptr[ \t]+)?(?P<kw>object|enum|tuple|concept|distinct)\b",
              private=lambda h, g: not g["star"]),
        ],
        imports=[("Import", r"(?m)^[ \t]*(?:import|from)[ \t]+([\w/.]+)")],
        post=_post_nim),
    "graphql": Spec(
        rules=[R("$kw", r"^[ \t]*(?:extend[ \t]+)?(?P<kw>type|input|interface|enum|union|scalar|directive)[ \t]+@?(?P<n>\w+)[^{=\n]*",
                 end="brace", container=True)],
        post=_post_graphql),
}


# --------------------------------------------------------------------------- #
# Mesin
# --------------------------------------------------------------------------- #
_TRAIL = re.compile(r"\s*(?:\{|\bdo|\bthen|->|=|:|;)\s*$")


def _end_of(rule, m, start, mt_end, line_end):
    if rule.end == "brace":
        bo, ch = (mt_end - 1, "{") if m[mt_end - 1] == "{" else scan_to_body(m, mt_end)  # regex sudah memakan "{"
        if ch == "{" and bo >= 0 and m.count("\n", mt_end, bo) <= 3:
            e = match_close(m, bo, "{", "}")
            return e if e > 0 else line_end
        return line_end
    if rule.end == "indent":
        return indent_end(m, start, rule.closer or r"end\b")
    if rule.end == "until":
        mt = re.compile(rule.closer, I | M).search(m, line_end)
        return mt.end() if mt else len(m)
    if rule.end == "paren":
        op = m.find("(", start)
        e = match_close(m, op, "(", ")") if op >= 0 else -1
        return e if e > 0 else line_end
    return line_end


def run_spec(spec: Spec, src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes, seen = [], set()
    for rule in spec.rules:
        text = nc if rule.on_nc else m
        for mt in rule.rx.finditer(text):
            gd = {k: (v or "") for k, v in mt.groupdict().items()}
            name = rule.name.format(**gd)
            if not name:
                continue
            kind = gd.get("kw", "").lower() if rule.kind == "$kw" else rule.kind
            if rule.unique:
                if (kind, name) in seen:
                    continue
                seen.add((kind, name))
            raw = mt.group(0)
            start = mt.start() + (len(raw) - len(raw.lstrip()))
            nl = m.find("\n", mt.end())
            line_end = len(m) if nl < 0 else nl
            header = squash(nc[start:line_end])
            end = max(_end_of(rule, m, start, mt.end(), line_end), mt.end())
            if rule.sig:
                sig = rule.sig.format(**gd)
            else:
                cut = header.split("{", 1)[0].strip() if rule.end == "brace" and "{" in header[3:] else header
                sig = _TRAIL.sub("", cut or header)
            if SECRET_NAME.search(name) and kind == "const":
                sig = re.sub(r"(:|=)\s*.+$", r"\1 ***", sig)
            vis = "private" if rule.private and rule.private(header, gd) else ""
            nd = Node(kind, name, clip(sig, 140), start, end, src.line_of(start), src.doc_before(start),
                      list(rule.flags), vis, container=rule.container and end > line_end)
            nodes.append(nd)
    if spec.package:
        mt = re.search(spec.package, nc)
        fi.package = mt.group(1) if mt else ""
    if spec.entry_names:
        _post_entry_names(spec)(src, fi, nodes, opts)
    if spec.post:
        spec.post(src, fi, nodes, opts)
    # route
    for rx, method, pg, tg, guard in spec.routes:
        for mt in rx.finditer(nc):
            if src.in_code(mt.start()):
                verb = (method or mt.group(1)).upper()
                fi.routes.append(Route("http", "DELETE" if verb == "DEL" else verb, mt.group(pg),
                                       squash(mt.group(tg) if tg else "")[:60], fi.path, src.line_of(mt.start())))
    finish(src, fi, nodes, opts)
    for label, rx in spec.imports:
        collect_imports([squash(x) for x in re.findall(rx, nc)], label, fi)
    dedupe_urls(fi)


def analyzer_for(lang: str):
    spec = SPECS[lang]

    def analyze(src: Src, fi: FileInfo, opts):
        run_spec(spec, src, fi, opts)

    analyze.__name__ = f"analyze_{lang}"
    return analyze
