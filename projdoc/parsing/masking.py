"""Masking komentar & string agar parser berbasis regex tidak tertipu; kelas Src."""
from __future__ import annotations

import bisect
import re

from ..utils import clip


_NO_BLOCK = None

CFG = {
    "kotlin": dict(line=["//"], block=("/*", "*/"), nested=True, quotes=["\"", "'"],
                   triples=['\"\"\"'], interp=('"', '\"\"\"')),
    "java": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
                 triples=['\"\"\"'], interp=()),
    "js": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'", "`"],
               triples=[], interp=("`",)),
    "php": dict(line=["//", "#"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
                triples=[], interp=()),
    "c": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
              triples=[], interp=()),
    # --- bahasa tambahan -------------------------------------------------- #
    "go": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'", "`"],
               triples=[], interp=(), raw=("`",)),
    "rust": dict(line=["//"], block=("/*", "*/"), nested=True, quotes=["\""],
                 triples=[], interp=(), charlit=re.compile(r"'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|.)|[^\\'\n])'")),
    "csharp": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
                   triples=['\"\"\"'], interp=()),
    "swift": dict(line=["//"], block=("/*", "*/"), nested=True, quotes=["\""],
                  triples=['\"\"\"'], interp=()),
    "dart": dict(line=["//"], block=("/*", "*/"), nested=True, quotes=["\"", "'"],
                 triples=['\"\"\"', "'''"], interp=("\"", "'", '\"\"\"', "'''")),
    "ruby": dict(line=["#"], block=_NO_BLOCK, nested=False, quotes=["\"", "'"],
                 triples=[], interp=('"',), ipol="#{", line_ws=True),
    "scala": dict(line=["//"], block=("/*", "*/"), nested=True, quotes=["\"", "'"],
                  triples=['\"\"\"'], interp=()),
    "lua": dict(line=["--"], block=("--[[", "]]"), nested=False, quotes=["\"", "'"],
                triples=[], interp=(), block_first=True),
    "proto": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
                  triples=[], interp=()),
    "sh": dict(line=["#"], block=_NO_BLOCK, nested=False, quotes=["\"", "'"],
               triples=[], interp=(), line_ws=True),
}

_C_LIKE = dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"], triples=[], interp=())
CFG.update({
    "objc": dict(_C_LIKE),
    "solidity": dict(_C_LIKE),
    "groovy": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"],
                   triples=['\"\"\"', "'''"], interp=('"', '\"\"\"')),
    "css": dict(line=[], block=("/*", "*/"), nested=False, quotes=["\"", "'"], triples=[], interp=()),
    "scss": dict(line=["//"], block=("/*", "*/"), nested=False, quotes=["\"", "'"], triples=[], interp=(), line_ws=True),
    "zig": dict(line=["//"], block=None, nested=False, quotes=["\""], triples=[], interp=()),
    "hcl": dict(line=["#", "//"], block=("/*", "*/"), nested=False, quotes=["\""], triples=[], interp=()),
    "powershell": dict(line=["#"], block=("<#", "#>"), nested=False, quotes=["\"", "'"], triples=[], interp=(),
                       raw=('"', "'")),
    "perl": dict(line=["#"], block=None, nested=False, quotes=["\"", "'"], triples=[], interp=(), line_ws=True),
    "r": dict(line=["#"], block=None, nested=False, quotes=["\"", "'"], triples=[], interp=()),
    "elixir": dict(line=["#"], block=None, nested=False, quotes=["\"", "'"], triples=['\"\"\"', "'''"],
                   interp=('"', '\"\"\"'), ipol="#{"),
    "haskell": dict(line=["--"], block=("{-", "-}"), nested=True, quotes=["\""], triples=[], interp=()),
    "clojure": dict(line=[";"], block=None, nested=False, quotes=["\""], triples=[], interp=()),
    "fsharp": dict(line=["//"], block=("(*", "*)"), nested=True, quotes=["\""], triples=['\"\"\"'], interp=()),
    "julia": dict(line=["#"], block=("#=", "=#"), nested=True, quotes=["\""], triples=['\"\"\"'], interp=(),
                  block_first=True),
    "vb": dict(line=["'"], block=None, nested=False, quotes=["\""], triples=[], interp=(), raw=('"',)),
    "pascal": dict(line=["//"], block=("{", "}"), nested=False, quotes=["'"], triples=[], interp=(), raw=("'",)),
    "fortran": dict(line=["!"], block=None, nested=False, quotes=["\"", "'"], triples=[], interp=(), raw=('"', "'")),
    "matlab": dict(line=["%"], block=("%{", "%}"), nested=False, quotes=["\""], triples=[], interp=(), block_first=True),
    "erlang": dict(line=["%"], block=None, nested=False, quotes=["\""], triples=[], interp=()),
    "nim": dict(line=["#"], block=("#[", "]#"), nested=True, quotes=["\""], triples=['\"\"\"'], interp=(),
                block_first=True),
    "graphql": dict(line=["#"], block=None, nested=False, quotes=["\""], triples=['\"\"\"'], interp=()),
})

_WS_BEFORE_COMMENT = " \t\n\r;&|"
_CODE_RX = {}
_STR_RX = {}


def _code_rx(lang, cfg):
    rx = _CODE_RX.get(lang)
    if rx is None:
        chars = set("{}")
        for lc in cfg["line"]:
            chars.add(lc[0])
        if cfg["block"]:
            chars.add(cfg["block"][0][0])
        for t in cfg["triples"]:
            chars.add(t[0])
        chars.update(q[0] for q in cfg["quotes"])
        if cfg.get("charlit"):
            chars.add("'")
        rx = _CODE_RX[lang] = re.compile("[" + re.escape("".join(sorted(chars))) + "]")
    return rx


def _str_rx(delim):
    rx = _STR_RX.get(delim)
    if rx is None:
        chars = {delim[0], "\\", "\n", "$", "#"}
        rx = _STR_RX[delim] = re.compile("[" + re.escape("".join(sorted(chars))) + "]")
    return rx


def _blank_ranges(text: str, ranges) -> str:
    """Ganti isi tiap rentang (a, b) dengan spasi, newline dipertahankan. Rentang boleh tumpang tindih."""
    if not ranges:
        return text
    n = len(text)
    ranges.sort()
    out, pos = [], 0
    for a, b in ranges:
        b = min(b, n)
        if b <= pos:
            continue
        if a < pos:
            a = pos
        out.append(text[pos:a])
        seg = text[a:b]
        out.append(" " * len(seg) if "\n" not in seg else "\n".join(" " * len(x) for x in seg.split("\n")))
        pos = b
    out.append(text[pos:])
    return "".join(out)


def mask_source(text: str, lang: str):
    """Return (masked, nocomment, comments).
    masked    : komentar + isi string diganti spasi (posisi & newline tetap)
    nocomment : hanya komentar yang diganti spasi
    comments  : list (start, end, kind, raw)
    """
    cfg = CFG[lang]
    n = len(text)
    m_ranges = []   # rentang yang dikosongkan untuk `masked`
    c_ranges = []   # rentang komentar untuk `nocomment`
    comments = []
    line_marks = cfg["line"]
    block = cfg["block"]
    nested = cfg["nested"]
    triples = cfg["triples"]
    quotes = cfg["quotes"]
    interp = cfg["interp"]
    ipol = cfg.get("ipol", "${")
    raw_delims = cfg.get("raw", ())
    charlit = cfg.get("charlit")
    line_ws = cfg.get("line_ws", False)
    block_first = cfg.get("block_first", False)
    code_rx = _code_rx(lang, cfg)
    find_code = code_rx.search

    i = 0
    mode = "code"
    delim = ""
    s_start = 0
    depth = 0
    stack = []  # (delim, depth_sebelum, indeks_mulai_interpolasi)
    str_rx = None
    while i < n:
        if mode == "code":
            mt = find_code(text, i)
            if mt is None:
                break
            i = mt.start()
            c = text[i]
            hit = None
            for lc in (() if block_first and block and text.startswith(block[0], i) else line_marks):
                if text.startswith(lc, i):
                    if line_ws and i > 0 and text[i - 1] not in _WS_BEFORE_COMMENT:
                        continue
                    hit = lc
                    break
            if hit:
                j = text.find("\n", i)
                j = n if j == -1 else j
                comments.append((i, j, "line", text[i:j]))
                m_ranges.append((i, j))
                c_ranges.append((i, j))
                i = j
                continue
            if block and text.startswith(block[0], i):
                bstart, bend = block
                j = i + len(bstart)
                d = 1
                if nested:
                    while j < n and d > 0:
                        if text.startswith(bstart, j):
                            d += 1
                            j += len(bstart)
                        elif text.startswith(bend, j):
                            d -= 1
                            j += len(bend)
                        else:
                            j += 1
                else:
                    k = text.find(bend, j)
                    j = n if k < 0 else k + len(bend)
                comments.append((i, j, "block", text[i:j]))
                m_ranges.append((i, j))
                c_ranges.append((i, j))
                i = j
                continue
            tri = next((t for t in triples if text.startswith(t, i)), None)
            if tri:
                mode, delim, i = "str", tri, i + 3
                s_start = i
                str_rx = _str_rx(delim)
                continue
            if charlit is not None and c == "'":
                cm = charlit.match(text, i)
                if cm:
                    m_ranges.append((i + 1, cm.end() - 1))
                    i = cm.end()
                else:
                    i += 1
                continue
            if c in quotes:
                mode, delim, i = "str", c, i + 1
                s_start = i
                str_rx = _str_rx(delim)
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if stack and depth == stack[-1][1]:
                    delim, _, istart = stack.pop()
                    m_ranges.append((istart, i + 1))
                    mode = "str"
                    s_start = i + 1
                    str_rx = _str_rx(delim)
                    i += 1
                    continue
            i += 1
        else:  # string
            mt = str_rx.search(text, i)
            if mt is None:
                i = n
                break
            i = mt.start()
            c = text[i]
            if c == "\n" and len(delim) == 1 and delim != "`":
                m_ranges.append((s_start, i))
                mode = "code"
                continue
            if c == "\\" and delim not in triples and delim not in raw_delims:
                i += 2
                continue
            if text.startswith(delim, i):
                m_ranges.append((s_start, i))
                mode = "code"
                i += len(delim)
                continue
            if delim in interp and text.startswith(ipol, i):
                m_ranges.append((s_start, i + len(ipol)))
                stack.append((delim, depth, i + len(ipol)))
                depth += 1
                mode = "code"
                i += len(ipol)
                continue
            i += 1
    if mode == "str":
        m_ranges.append((s_start, n))
    masked = _blank_ranges(text, m_ranges)
    nocomment = _blank_ranges(text, c_ranges)
    return masked, nocomment, comments


class Src:
    def __init__(self, text: str, lang: str):
        self.text = text
        self.lang = lang
        self.masked, self.nc, self.comments = mask_source(text, lang)
        self.cends = [c[1] for c in self.comments]
        self.line_starts = [0]
        for mt in re.finditer("\n", text):
            self.line_starts.append(mt.end())
        self.mlines = self.masked.split("\n")

    def line_of(self, pos: int) -> int:
        return bisect.bisect_right(self.line_starts, pos)

    def in_code(self, pos: int) -> bool:
        return 0 <= pos < len(self.masked) and self.masked[pos] == self.text[pos]

    def doc_before(self, pos: int) -> str:
        i = bisect.bisect_right(self.cends, pos) - 1
        chunks, anchor = [], pos
        while i >= 0:
            s, e, kind, raw = self.comments[i]
            between = self.text[e:anchor]
            if between.strip() or between.count("\n") > 1:
                break
            if kind == "block":
                if not chunks:
                    chunks.append(raw)
                break
            chunks.insert(0, raw)
            anchor = s
            i -= 1
        return clean_doc("\n".join(chunks)) if chunks else ""

    def header_comment(self) -> str:
        m = re.search(r"\S", self.masked)
        first = m.start() if m else len(self.masked)
        for s, e, kind, raw in self.comments:
            if s >= first:
                break
            if raw.startswith("#!") or re.search(r"copyright|license|spdx|all rights", raw, re.I):
                continue
            d = clean_doc(raw)
            if d:
                return d
        return ""


_BLOCK_PAIRS = (("{-", "-}"), ("(*", "*)"), ("<#", "#>"), ("%{", "%}"), ("#[", "]#"), ("#=", "=#"), ("{", "}"))
_BLOCK_OPEN = tuple(o for o, _ in _BLOCK_PAIRS)


def clean_doc(raw: str) -> str:
    t = raw.strip()
    if t.startswith("--[") :
        t = re.sub(r"^--\[=*\[|\]=*\]\s*$", "", t)
        lines = t.split("\n")
    elif t.startswith(_BLOCK_OPEN):
        for o, c in _BLOCK_PAIRS:
            if t.startswith(o):
                t = t[len(o):]
                t = t.rstrip()[:-len(c)] if t.rstrip().endswith(c) else t
                break
        lines = t.split("\n")
    elif t.startswith("/*"):
        t = re.sub(r"^/\*[*!]*", "", t)
        t = re.sub(r"\*+/\s*$", "", t)
        lines = [re.sub(r"^\s*\*+ ?", "", l) for l in t.split("\n")]
    else:
        lines = [re.sub(r"^\s*(//+!?|#+|--+(?:[ \t]*[|^])?|;+|%+|!+|'+)\s?", "", l) for l in t.split("\n")]
    out = []
    for l in lines:
        s = l.strip()
        if s.startswith("@") or s.lower().startswith(("region", "endregion", "eslint", "noinspection")):
            if out:
                break
            continue
        if not s:
            if out:
                break
            continue
        out.append(s)
    text = " ".join(out)
    text = re.sub(r"\[([^\]]+)\]", r"\1", text).replace("`", "")
    if not re.search(r"[A-Za-z0-9]", text):
        return ""
    mt = re.search(r"(?<=[.!?])\s", text)
    if mt and mt.start() >= 25:
        text = text[: mt.start()]
    return clip(text.strip(), 160)
