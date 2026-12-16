"""Terjemahan keluaran: `t(key, **kw)` mengembalikan teks Indonesia ("id") atau Inggris ("en").

Bahasa dipilih lewat `--lang {auto,id,en}`; `auto` memakai env `PROJDOC_LANG`, lalu locale sistem
(`id*` -> Indonesia), selain itu Inggris. Katalog pesan ada di `messages.py`.
"""
from __future__ import annotations

import os

from .messages import CATALOG

LANGS = ("id", "en")
_lang = "id"


def resolve_lang(value=None) -> str:
    v = (value or "auto").lower()
    if v in LANGS:
        return v
    env = os.environ.get("PROJDOC_LANG", "").lower()
    if env in LANGS:
        return env
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(var, "")
        if val:
            return "id" if val.lower().startswith("id") else "en"
    return "en"


def set_lang(value=None) -> str:
    global _lang
    _lang = resolve_lang(value)
    return _lang


def get_lang() -> str:
    return _lang


def _plural_suffixes(kw: dict) -> None:
    """Untuk tiap argumen angka `x` sediakan `{x_s}` ("" / "s") dan `{x_ies}` ("y" / "ies") bagi teks Inggris."""
    for k, v in list(kw.items()):
        try:
            n = int(str(v).replace(",", "").replace(".", "").replace("\u00a0", ""))
        except ValueError:
            continue
        kw.setdefault(k + "_s", "" if n == 1 else "s")
        kw.setdefault(k + "_ies", "y" if n == 1 else "ies")


def t(key: str, **kw) -> str:
    if _lang == "id":
        text = CATALOG[key][0]
    else:
        text = CATALOG[key][1]
        _plural_suffixes(kw)
    return text.format(**kw) if kw else text
