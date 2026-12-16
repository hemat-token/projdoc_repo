"""Baris daftar file di dokumen: decl_lines, render_row_table, render_row_list."""
from __future__ import annotations

from ..i18n import t
from ..models import FileInfo
from ..utils import clip, code, esc


def decl_lines(fi: FileInfo, opts):
    vis = [d for d in fi.decls if not d.hidden]
    if fi.is_test and opts.tests == "brief":
        tests = [d.name for d in vis if "test" in d.flags]
        out = []
        if tests:
            out.append(t("row.tests", n=len(tests)) + ", ".join(code(t) for t in tests[:5]) + (" …" if len(tests) > 5 else ""))
        else:
            out += [code(d.name) for d in vis[:5]]
        return out
    lines = []
    for d in vis[: opts.max_members]:
        pad = "· " * d.level
        txt = code(clip(d.sig, opts.max_sig))
        if d.doc and d.kind not in ("const",):
            txt += " — " + clip(d.doc, 90)
        lines.append(pad + txt)
    if len(vis) > opts.max_members:
        lines.append(t("row.more_decl", n=len(vis) - opts.max_members))
    return lines


def render_row_table(fi, desc, opts, name_in_dir):
    cell_file = code(name_in_dir) + (t("row.lines_cell", n=fi.lines) if fi.lines else "")
    parts = []
    if desc:
        parts.append(esc(desc))
    for e in fi.extras[: opts.max_extras]:
        parts.append(esc(clip(e, 400)))
    if len(fi.extras) > opts.max_extras:
        parts.append(t("row.more_lines", n=len(fi.extras) - opts.max_extras))
    parts += [esc(l) for l in decl_lines(fi, opts)]
    if fi.hidden_count and not (fi.is_test and opts.tests == "brief"):
        parts.append(t("row.hidden", n=fi.hidden_count))
    return f"| {cell_file} | {'<br>'.join(parts) if parts else '—'} |"


def render_row_list(fi, desc, opts, name_in_dir):
    head = f"- {code(name_in_dir)}" + (f" — {desc}" if desc else "") + (t("row.lines_list", n=fi.lines) if fi.lines else "")
    out = [head]
    for e in fi.extras[: opts.max_extras]:
        out.append(f"  - {clip(e, 400)}")
    for l in decl_lines(fi, opts):
        out.append(f"  - {l}")
    return "\n".join(out)
