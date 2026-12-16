"""Analyzer Shell (sh/bash/zsh): fungsi, variabel export, panggilan curl/wget."""
from __future__ import annotations

import re

from ..config import SECRET_NAME
from ..i18n import t
from ..models import FileInfo
from ..parsing.masking import Src
from ..parsing.scanning import match_close
from ..parsing.urls import add_api
from ..utils import clip
from ._common import Node, dedupe_urls, collect_imports, finish


RE_SH_FUNC = re.compile(r"(?m)^[ \t]*(?:function[ \t]+([\w:.\-]+)[ \t]*(?:\(\s*\))?|([\w:.\-]+)[ \t]*\(\s*\))[ \t\n]*\{")
RE_SH_EXPORT = re.compile(r"(?m)^[ \t]*export[ \t]+([A-Za-z_]\w*)(?:=([^\n]*))?")
RE_SH_CURL = re.compile(r"\b(?:curl|wget)\b[^\n|;&]*?(https?://[^\s\"'<>|;&)]+)")
RE_SH_CURL_X = re.compile(r"-X[ \t]+(GET|POST|PUT|DELETE|PATCH)")
RE_SH_SOURCE = re.compile(r"(?m)^[ \t]*(?:source|\.)[ \t]+([^\s;#]+)")


def analyze_sh(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    nodes = []
    for mt in RE_SH_FUNC.finditer(m):
        name = mt.group(1) or mt.group(2)
        bo = mt.end() - 1
        end = match_close(m, bo, "{", "}")
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node("fun", name, f"{name}()", start, max(end, bo), src.line_of(start), src.doc_before(start), [],
                          "private" if name.startswith("_") else ""))
    finish(src, fi, nodes, opts)
    first = nc.split("\n", 1)[0]
    if first.startswith("#!"):
        fi.extras.append("Shebang: " + clip(first[2:].strip(), 50))
    exports = []
    for mt in RE_SH_EXPORT.finditer(nc):
        if src.in_code(mt.start()):
            exports.append(mt.group(1) + ("=***" if SECRET_NAME.search(mt.group(1)) and mt.group(2) else ""))
    collect_imports(exports, "export", fi, 14)
    for mt in RE_SH_CURL.finditer(nc):
        if src.in_code(mt.start()):
            line_end = nc.find("\n", mt.start())
            xm = RE_SH_CURL_X.search(nc[mt.start():line_end if line_end > 0 else len(nc)])
            add_api(fi, "http-call", xm.group(1) if xm else "", mt.group(1), src.line_of(mt.start()), "curl/wget")
    collect_imports(RE_SH_SOURCE.findall(nc), "source", fi, 8)
    if not fi.desc_auto:
        fi.desc_auto = t("an.shell")
    dedupe_urls(fi)
