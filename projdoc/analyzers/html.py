"""Analyzer HTML (dan <script> inline lewat analyze_js)."""
from __future__ import annotations

import re

from ..i18n import t as tr
from ..models import FileInfo
from ..parsing.masking import Src
from ..utils import clip, squash
from .javascript import analyze_js


def analyze_html(text: str, fi: FileInfo, opts):
    t = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
    if t:
        fi.desc_auto = squash(re.sub(r"<[^>]+>", "", t.group(1)))
    scripts = re.findall(r"<script[^>]+src=[\"']([^\"']+)[\"']", text, re.I)
    css = re.findall(r"<link[^>]+href=[\"']([^\"']+\.css[^\"']*)[\"']", text, re.I)
    local = [s for s in scripts if not s.startswith(("http", "//"))]
    remote = [s for s in scripts if s.startswith(("http", "//"))]
    if local:
        fi.extras.append(tr("an.html_local") + ", ".join(local[:8]) + ("…" if len(local) > 8 else ""))
    if remote:
        fi.extras.append("Script CDN: " + ", ".join(clip(r, 60) for r in remote[:4]))
    if css:
        fi.extras.append("CSS: " + ", ".join(clip(c, 40) for c in css[:5]))
    forms = re.findall(r"<form[^>]*action=[\"']([^\"']+)[\"']", text, re.I)
    if forms:
        fi.extras.append("Form action: " + ", ".join(forms[:5]))
    inline = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", text, re.S | re.I)
    if inline:
        js = "\n".join(inline)
        try:
            sub = FileInfo(fi.path, ".js", "js")
            s = Src(js, "js")
            analyze_js(s, sub, opts)
            fi.apis += sub.apis
            fi.routes += sub.routes
            names = [d.name for d in sub.decls if d.level == 0 and not d.hidden]
            if names:
                fi.extras.append(tr("an.html_inline", n=len(inline)) + ", ".join(names[:15])
                                 + ("…" if len(names) > 15 else ""))
        except Exception:
            pass
