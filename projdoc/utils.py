"""Fungsi bantu murni: teks, escaping Markdown, format angka/durasi/ukuran."""
from __future__ import annotations

import re

from .config import SECRET_QUERY


def squash(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def clip(s: str, n: int) -> str:
    return s if len(s) <= n else s[: max(n - 1, 1)].rstrip() + "…"


def clean_url(u: str) -> str:
    u = u.rstrip(".,;)'\"")
    u = re.sub(r"//[^/@\s]+:[^/@\s]*@", "//***@", u)
    return SECRET_QUERY.sub(r"\1***", u)


def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def code(s: str) -> str:
    return "`" + s.replace("`", "'") + "`"


# --------------------------------------------------------------------------- #
# Tampilan terminal: banner, runbook per tahap, progress bar, spinner.
# Ditulis ke stderr, hanya pustaka standar. Otomatis menjadi log teks biasa bila
# output bukan terminal (pipe/CI) atau saat memakai --plain / NO_COLOR.
# --------------------------------------------------------------------------- #
def fmt_num(n) -> str:
    """Angka dengan pemisah ribuan sesuai bahasa keluaran (id: 1.234 / en: 1,234)."""
    from .i18n import get_lang
    s = f"{int(n):,}"
    return s.replace(",", ".") if get_lang() == "id" else s


def fmt_dur(sec: float) -> str:
    if sec < 60:
        return f"{sec:.1f}s"
    m, s = divmod(int(sec), 60)
    return f"{m}m {s:02d}s"


def fmt_size(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / 1024 / 1024:.1f} MB"
