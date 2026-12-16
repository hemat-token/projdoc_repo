"""Analyzer Protocol Buffers: message, enum, service/rpc."""
from __future__ import annotations

import re

from ..models import FileInfo, Route
from ..parsing.masking import Src
from ..parsing.scanning import match_close
from ..utils import clip, squash
from ._common import Node, collect_imports, finish


RE_PB_TYPE = re.compile(r"(?m)^[ \t]*(message|enum|service|oneof)[ \t]+(\w+)[ \t]*\{")
RE_PB_RPC = re.compile(r"(?m)^[ \t]*rpc[ \t]+(\w+)[ \t]*\(\s*(stream[ \t]+)?([\w.]+)\s*\)[ \t]*returns[ \t]*\(\s*(stream[ \t]+)?([\w.]+)\s*\)")
RE_PB_FIELD = re.compile(r"(?m)^[ \t]*((?:repeated|optional|required)[ \t]+)?([\w.]+|map<[^>]+>)[ \t]+(\w+)[ \t]*=[ \t]*(\d+)")


def analyze_proto(src: Src, fi: FileInfo, opts):
    m, nc = src.masked, src.nc
    pk = re.search(r"(?m)^[ \t]*package[ \t]+([\w.]+)", m)
    fi.package = pk.group(1) if pk else ""
    nodes = []
    for mt in RE_PB_TYPE.finditer(m):
        kw, name = mt.groups()
        bo = mt.end() - 1
        end = match_close(m, bo, "{", "}")
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        sig = f"{kw} {name}"
        if kw == "enum" and end > bo:
            ent = ", ".join(re.findall(r"(\w+)\s*=\s*-?\d+", m[bo + 1:end]))
            if ent:
                sig += " { " + clip(ent, 110) + " }"
        nodes.append(Node(kw, name, sig, start, max(end, bo), src.line_of(start), src.doc_before(start), [], "", container=kw != "enum"))
    for mt in RE_PB_FIELD.finditer(m):
        pos = mt.start()
        if not any(n.container and n.start < pos < n.end for n in nodes):
            continue
        rep, typ, name, num = mt.groups()
        nodes.append(Node("field", name, f"{(rep or '').strip()} {typ} {name} = {num}".strip(), pos, mt.end(),
                          src.line_of(pos), src.doc_before(pos)))
    for mt in RE_PB_RPC.finditer(m):
        name, s1, req, s2, res = mt.groups()
        svc = next((n for n in nodes if n.kind == "service" and n.start < mt.start() < n.end), None)
        sig = f"rpc {name}({'stream ' if s1 else ''}{req}) returns ({'stream ' if s2 else ''}{res})"
        start = mt.start() + (len(mt.group(0)) - len(mt.group(0).lstrip()))
        nodes.append(Node("fun", name, sig, start, mt.end(), src.line_of(start), src.doc_before(start)))
        path = f"/{fi.package + '.' if fi.package else ''}{svc.name if svc else ''}/{name}"
        fi.routes.append(Route("http", "RPC", path, clip(squash(f"{req} -> {res}"), 60), fi.path, src.line_of(start)))
    finish(src, fi, nodes, opts)
    collect_imports(re.findall(r'(?m)^[ \t]*import[ \t]+(?:public[ \t]+)?"([^"\n]+)"', nc), "Import", fi)
