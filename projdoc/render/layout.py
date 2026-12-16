"""Pengelompokan direktori dan pohon: group_key, common_prefix, build_tree, merge_group, loc_str."""
from __future__ import annotations

from ..i18n import t
from ..utils import clip, code


def group_key(rel: str):
    parts = rel.split("/")
    if len(parts) == 1:
        return "(root)"
    for i in range(min(3, len(parts) - 1)):
        if parts[i] == "src" and i + 1 < len(parts) - 1:
            return "/".join(parts[:i + 2])
    return parts[0]


def common_prefix(dirs):
    if len(dirs) < 2:
        return ""
    sp = [d.split("/") if d else [] for d in dirs]
    pre = []
    for tup in zip(*sp):
        if len(set(tup)) == 1:
            pre.append(tup[0])
        else:
            break
    return "/".join(pre)


def build_tree(files, notes, depth_limit):
    root = {}
    for f in files:
        node = root
        for part in f.split("/")[:-1]:
            node = node.setdefault(part, {})
        node["\0files"] = node.get("\0files", 0) + 1

    def total(n):
        return n.get("\0files", 0) + sum(total(v) for k, v in n.items() if k != "\0files")

    lines = []

    def rec(n, prefix, path, depth):
        kids = sorted(k for k in n if k != "\0files")
        for idx, k in enumerate(kids):
            node, name, p = n[k], k, (path + "/" + k) if path else k
            while True:  # kompres rantai direktori tunggal tanpa file
                sub = [x for x in node if x != "\0files"]
                if len(sub) == 1 and not node.get("\0files"):
                    name += "/" + sub[0]
                    p += "/" + sub[0]
                    node = node[sub[0]]
                else:
                    break
            last = idx == len(kids) - 1
            note = (notes.get(p + "/") or "").strip()
            lines.append(f"{prefix}{'└── ' if last else '├── '}{name}/  " + t("doc.tree_dir", n=total(node))
                         + (f"  # {clip(note, 70)}" if note else ""))
            if depth + 1 < depth_limit:
                rec(node, prefix + ("    " if last else "│   "), p, depth + 1)
            elif any(x != "\0files" for x in node):
                lines.append(f"{prefix}{'    ' if last else '│   '}└── …")

    rec(root, "", "", 0)
    rootfiles = root.get("\0files", 0)
    return lines, rootfiles


def merge_group(items):
    """items: list (key, Route/ApiRef) -> tampil gabungan lokasi."""
    d = {}
    for key, it in items:
        d.setdefault(key, []).append(it)
    return d


def loc_str(its, limit=3):
    locs = [f"{i.file}:{i.line}" for i in its]
    s = ", ".join(code(x) for x in locs[:limit])
    return s + (f" +{len(locs) - limit}" if len(locs) > limit else "")
