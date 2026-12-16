"""Pemindai kurung/tanda kurung & parameter: match_close, split_top, render_params, scan_to_body."""
from __future__ import annotations

import re

from ..utils import clip, squash
from .masking import Src


def match_close(s: str, i: int, o: str, c: str) -> int:
    d = 0
    for k in range(i, len(s)):
        ch = s[k]
        if ch == o:
            d += 1
        elif ch == c:
            d -= 1
            if d == 0:
                return k
    return -1


def split_top(s: str, a: int, b: int):
    """Pisah koma level-atas pada s[a:b]; return list (start, end)."""
    parts, d, st, prev = [], 0, a, ""
    for k in range(a, b):
        ch = s[k]
        if ch in "([{<":
            d += 1
        elif ch in ")]}":
            d -= 1
        elif ch == ">" and prev not in "-=":
            d = max(d - 1, 0)
        if ch == "," and d <= 0:
            parts.append((st, k))
            st = k + 1
            d = 0
        prev = ch
    if s[st:b].strip():
        parts.append((st, b))
    return parts


def render_params(src: Src, a: int, b: int, maxlen: int = 70, drop_first: bool = False) -> str:
    out = []
    for (s, e) in split_top(src.masked, a, b):
        p = squash(src.nc[s:e])
        if p:
            out.append(clip(p, maxlen))
    if drop_first and out and re.match(r"^\$?(self|cls)\b", out[0]):
        out = out[1:]
    return ", ".join(out)


def scan_to_body(m: str, p: int):
    """Dari posisi p cari '{' atau ';' pertama di level paren 0. Return (idx, char)."""
    d = 0
    n = len(m)
    k = p
    while k < n:
        ch = m[k]
        if ch in "([":
            d += 1
        elif ch in ")]":
            d -= 1
        elif d <= 0 and ch in "{;":
            return k, ch
        k += 1
    return -1, ""
