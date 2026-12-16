"""Perakit dokumen STRUCTURE.md utama (render)."""
from __future__ import annotations

import datetime
from collections import Counter, defaultdict
from pathlib import Path

from ..config import CODE_LANGS, LANG_LABEL
from ..i18n import t
from ..notes import file_desc
from ..utils import clip, code, esc
from ..version import VERSION
from .layout import build_tree, common_prefix, group_key, loc_str, merge_group
from .rows import render_row_list, render_row_table


def render(root_name, files_info, notes, opts, root_label):
    L = []
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    code_files = [f for f in files_info if f.lang in CODE_LANGS]
    title = notes.get("_title") or opts.title or root_name
    L.append("# " + t("doc.title", title=title))
    L.append("")
    L.append(t("doc.generated", v=VERSION, now=now))
    intro = notes.get("_intro")
    if intro:
        L.append("")
        L.append("\n".join(intro) if isinstance(intro, list) else str(intro))
    L.append("")
    L.append("---")
    L.append("")
    # ------------------------------------------------------------------ 1
    L.append(t("doc.summary_h"))
    L.append("")
    langs = Counter()
    langlines = Counter()
    for f in files_info:
        if f.lang and not f.is_asset:
            langs[f.lang] += 1
            langlines[f.lang] += f.lines
    assets = sum(1 for f in files_info if f.is_asset)
    L.append(t("doc.total", n=len(files_info), a=assets))
    top = ", ".join(t("doc.lang_item", label=LANG_LABEL.get(k, k), n=v, lines=langlines[k]) for k, v in langs.most_common(14))
    L.append(t("doc.langs", top=top))
    pk = Counter(f.package for f in files_info if f.package and not f.is_test)
    if pk:
        L.append(t("doc.pkg") + ", ".join(code(p) for p, _ in pk.most_common(3)))
    entries = [(f.path, e) for f in files_info for e in f.entry]
    if entries:
        L.append(t("doc.entry") + ", ".join(f"{code(p)} → {e}" for p, e in entries[:8]))
    ndoc = sum(1 for f in code_files if (notes.get(f.path) or "").strip())
    nauto = sum(1 for f in code_files if f.desc_auto)
    L.append(t("doc.desc", m=ndoc, a=nauto, c=len(code_files)))
    L.append("")
    L.append(t("doc.tree_h"))
    L.append("")
    tree_lines, rootfiles = build_tree([f.path for f in files_info], notes, opts.tree_depth)
    L.append("```")
    L.append(f"{root_name}/" + (t("doc.tree_root", n=rootfiles) if rootfiles else ""))
    L += tree_lines
    L.append("```")
    L.append("")
    # ------------------------------------------------------------------ 2
    L.append(t("doc.deps_h"))
    L.append("")
    bf = [f for f in files_info if f.deps or (f.lang == "gradle")]
    if not bf:
        L.append(t("doc.deps_none"))
        L.append("")
    for f in bf:
        L.append(f"**{code(f.path)}**")
        for e in f.extras:
            L.append(f"- {e}")
        for blk, lst in f.deps.items():
            shown = lst if len(lst) <= opts.max_deps else lst[: opts.max_deps]
            L.append(f"- `{blk}`: " + ", ".join(code(x) for x in shown)
                     + (f" … +{len(lst) - len(shown)}" if len(lst) > len(shown) else ""))
        L.append("")
    # ------------------------------------------------------------------ 3
    L.append(t("doc.routes_h"))
    L.append("")
    nav = [(r.path, r) for f in files_info for r in f.routes if r.kind in ("nav", "const")]
    http = [((r.method, r.path), r) for f in files_info for r in f.routes if r.kind == "http"]
    L.append(t("doc.nav_h"))
    L.append("")
    if nav:
        L.append(t("doc.nav_cols"))
        L.append("|---|---|---|---|")
        for path, its in merge_group(nav).items():
            r0 = its[0]
            L.append(f"| {code(path)} | {esc(r0.target)} | {esc(code(clip(r0.note, 90))) if r0.note else ''} | {loc_str(its)} |")
        L.append("")
    else:
        L.append(t("doc.nav_none"))
        L.append("")
    L.append(t("doc.http_h"))
    L.append("")
    if http:
        L.append(t("doc.http_cols"))
        L.append("|---|---|---|---|")
        for (meth, path), its in merge_group(http).items():
            L.append(f"| {meth} | {code(path)} | {esc(its[0].target)} | {loc_str(its)} |")
        L.append("")
    else:
        L.append(t("doc.http_none"))
        L.append("")
    # ------------------------------------------------------------------ 4
    L.append(t("doc.api_h"))
    L.append("")
    apis = [((a.kind, a.method, a.url), a) for f in files_info for a in f.apis if not (f.is_test and not opts.api_tests)]
    if apis:
        L.append(t("doc.api_cols"))
        L.append("|---|---|---|---|---|")
        grouped = merge_group(apis)
        order_kind = {"retrofit": 0, "http-call": 1, "endpoint-file": 2, "url": 3}
        for (kind, meth, url), its in sorted(grouped.items(), key=lambda kv: (order_kind.get(kv[0][0], 9), kv[0][2])):
            ctxs = ", ".join(dict.fromkeys(i.context for i in its if i.context))
            L.append(f"| {kind} | {meth} | {esc(code(clip(url, 120)))} | {esc(clip(ctxs, 60))} | {loc_str(its)} |")
        L.append("")
    else:
        L.append(t("doc.api_none"))
        L.append("")
    # ------------------------------------------------------------------ 5
    L.append(t("doc.decl_h"))
    L.append("")
    L.append(t("doc.decl_intro"))
    L.append("")
    groups = defaultdict(list)
    for f in files_info:
        groups[group_key(f.path)].append(f)
    sec = 0
    for gk in sorted(groups, key=lambda k: (k == "(root)", k)):
        gfiles = groups[gk]
        sec += 1
        base = "" if gk == "(root)" else gk
        dirs = sorted({str(Path(f.path).parent.as_posix()) if "/" in f.path else "" for f in gfiles})
        rels = {}
        for f in gfiles:
            d = Path(f.path).parent.as_posix() if "/" in f.path else ""
            rels[f.path] = d
        inner = [d[len(base) + 1:] if base and d.startswith(base + "/") else ("" if d == base else d) for d in dirs]
        pre = common_prefix([i for i in inner if i != ""]) if len([i for i in inner if i]) > 1 else ""
        L.append(f"### 5.{sec} `{gk}`" + (t("doc.prefix", pre=pre) if pre else ""))
        note = (notes.get(gk + "/") or "").strip()
        if note:
            L.append("")
            L.append(note)
        L.append("")
        bydir = defaultdict(list)
        for f in gfiles:
            bydir[rels[f.path]].append(f)
        for d in sorted(bydir):
            rel_in_group = d[len(base) + 1:] if base and d.startswith(base + "/") else ("" if d == base else d)
            shown = rel_in_group[len(pre) + 1:] if pre and rel_in_group.startswith(pre) else rel_in_group
            shown = shown if shown else "."
            dfiles = bydir[d]
            pk = {f.package for f in dfiles if f.package}
            L.append(f"#### `{shown}/`" + (f"  — package `{next(iter(pk))}`" if len(pk) == 1 else ""))
            dn = (notes.get(d + "/") or "").strip() if d else ""
            if dn:
                L.append("")
                L.append(dn)
            L.append("")
            codefiles = [f for f in dfiles if not f.is_asset]
            assetfiles = [f for f in dfiles if f.is_asset]
            if opts.tests == "hide":
                codefiles = [f for f in codefiles if not f.is_test]
            if codefiles:
                if opts.layout == "table":
                    L.append(t("doc.files_cols"))
                    L.append("|---|---|")
                for f in codefiles:
                    row = render_row_table if opts.layout == "table" else render_row_list
                    L.append(row(f, file_desc(f, notes), opts, Path(f.path).name))
                L.append("")
            if assetfiles:
                cnt = Counter(f.ext or "?" for f in assetfiles)
                names = ", ".join(code(Path(f.path).name) for f in assetfiles[:8])
                L.append(t("doc.assets", items=", ".join(f"{v}×{k}" for k, v in cnt.most_common()), names=names)
                         + (" …" if len(assetfiles) > 8 else ""))
                L.append("")
    # ------------------------------------------------------------------ 6
    extra = notes.get("_notes")
    if extra:
        L.append("---")
        L.append("")
        L.append(t("doc.notes_h"))
        L.append("")
        L.append("\n".join(extra) if isinstance(extra, list) else str(extra))
        L.append("")
    return "\n".join(L).rstrip() + "\n"
