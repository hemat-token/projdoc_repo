"""Deteksi URL/API di dalam source (add_api, scan_urls)."""
from __future__ import annotations

from ..config import SKIP_URL_HOSTS, URL_RE
from ..models import ApiRef, FileInfo
from ..utils import clean_url
from .masking import Src


def add_api(fi, kind, method, url, line, context=""):
    url = clean_url(url)
    if any(h in url for h in SKIP_URL_HOSTS):
        return
    fi.apis.append(ApiRef(kind, method, url, fi.path, line, context))


def scan_urls(src: Src, fi: FileInfo, ctx_fn=None):
    seen = set()
    for mt in URL_RE.finditer(src.nc):
        u = clean_url(mt.group(0))
        if u in seen or len(u) < 10:
            continue
        seen.add(u)
        ln = src.line_of(mt.start())
        add_api(fi, "url", "", u, ln, ctx_fn(mt.start()) if ctx_fn else "")
