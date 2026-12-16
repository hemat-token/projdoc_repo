"""Pohon deklarasi (Node) dan konversinya menjadi daftar Decl."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..models import Decl, FileInfo


def build_parents(nodes):
    """nodes: list objek dengan .start .end ; isi .parent (indeks atau -1)."""
    order = sorted(range(len(nodes)), key=lambda i: nodes[i].start)
    stack = []
    for i in order:
        nd = nodes[i]
        while stack and nodes[stack[-1]].end <= nd.start:
            stack.pop()
        nd.parent = stack[-1] if stack else -1
        if nd.end > nd.start:
            stack.append(i)
    return order


@dataclass
class Node:
    kind: str
    name: str
    sig: str
    start: int
    end: int
    line: int
    doc: str = ""
    flags: list = field(default_factory=list)
    vis: str = ""
    parent: int = -1
    container: bool = False


def nodes_to_decls(nodes, order, opts, fi: FileInfo):
    """Ubah Node -> Decl terurut sumber, tandai hidden (private/lokal/preview)."""
    decls = []
    for i in order:
        nd = nodes[i]
        par = nodes[nd.parent] if nd.parent >= 0 else None
        if par is not None and not par.container:
            fi.hidden_count += 1  # fungsi lokal
            continue
        level = 0
        p = nd.parent
        while p >= 0:
            level += 1
            p = nodes[p].parent
        hidden = False
        if nd.vis == "private" and not opts.private:
            hidden = True
        if "preview" in nd.flags and not opts.private:
            hidden = True
        # anak dari class private ikut tersembunyi
        p = nd.parent
        while p >= 0 and not hidden:
            if nodes[p].vis == "private" and not opts.private:
                hidden = True
            p = nodes[p].parent
        d = Decl(nd.kind, nd.name, nd.sig, nd.line, nd.doc, level, list(nd.flags), hidden)
        if hidden:
            fi.hidden_count += 1
        decls.append(d)
    return decls
