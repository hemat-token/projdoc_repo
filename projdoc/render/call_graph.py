"""Render peta pemanggilan fungsi ke Markdown."""
from __future__ import annotations

from collections import defaultdict

from ..i18n import t
from ..utils import code, esc


def render_call_graph_md(graph: dict, project_name: str) -> str:
    """Render call graph as a human-readable file-by-file report."""
    calls = graph.get("calls", [])
    declarations = graph.get("declarations", [])

    by_file = defaultdict(list)
    for call in calls:
        by_file[call.get("call_file", t("cg.unknown_file"))].append(call)

    out = [
        t("cg.title", name=project_name),
        "",
        t("cg.intro"),
        "",
        t("cg.summary_h"),
        "",
        t("cg.n_decl", n=len(declarations)),
        t("cg.n_calls", n=len(calls)),
        t("cg.n_files", n=len(by_file)),
        "",
        t("cg.list_h"),
        "",
    ]

    if not calls:
        out += [t("cg.none"), ""]

    number = 0
    for file_path in sorted(by_file):
        file_calls = sorted(by_file[file_path], key=lambda x: x.get("call_line", 0))
        out += [f"### `{file_path}`", ""]
        for call in file_calls:
            number += 1
            out += [
                f"**{number}. `{call.get('callee', '?')}()`**",
                "",
                t("cg.called_at", loc=f"{file_path}:{call.get('call_line', '?')}"),
                t("cg.caller", caller=call.get("caller", "?"),
                  loc=f"{call.get('caller_file', file_path)}:{call.get('caller_line', '?')}"),
            ]
            targets = call.get("targets", [])
            if targets:
                out.append(t("cg.targets"))
                for target in targets:
                    signature = target.get("signature") or target.get("kind", t("cg.kind_default"))
                    out.append(f"  - `{target.get('file', '?')}:{target.get('line', '?')}` — `{signature}`")
            else:
                out.append(t("cg.no_target"))
            out += [t("cg.resolution", r=call.get("resolution", t("cg.unknown"))), ""]
        out.append("---")
        out.append("")

    out += [t("cg.how_h"), "", t("cg.how1"), t("cg.how2"), t("cg.how3"), t("cg.how4"), "", t("cg.limits_h"), ""]
    out.extend(f"- {item}" for item in graph.get("limitations", []))
    out += [t("cg.limit_ref"), t("cg.limit_kotlin"), ""]
    return "\n".join(out)


def _short_locs(items, limit):
    """[(file, line)] -> `file:1,2,3` per file, dipotong `limit` lokasi pertama."""
    by_file = {}
    for f, ln in items:
        by_file.setdefault(f, []).append(ln)
    parts, shown = [], 0
    total = sum(len(v) for v in by_file.values())
    for f in sorted(by_file):
        lines = sorted(set(by_file[f]))
        room = limit - shown
        if room <= 0:
            break
        take = lines[:room]
        shown += len(take)
        parts.append(code(f"{f}:{','.join(map(str, take))}"))
    more = total - shown
    return ", ".join(parts) + (" " + t("cg.c_more", n=more) if more > 0 else "")


def render_call_graph_compact_md(graph: dict, project_name: str) -> str:
    """Satu baris per fungsi: di mana dideklarasikan dan dari mana dipanggil (jauh lebih ringkas dari mode full)."""
    calls = graph.get("calls", [])
    declarations = graph.get("declarations", [])
    by_callee = {}
    for c in calls:  # nama sama di bahasa berbeda dipisah menjadi baris sendiri
        lang = (c.get("targets") or [{}])[0].get("language", "")
        by_callee.setdefault((c.get("callee", "?"), lang), []).append(c)
    out = [t("cg.title", name=project_name), "", t("cg.intro"), "", t("cg.summary_h"), "",
           t("cg.n_decl", n=len(declarations)), t("cg.n_calls", n=len(calls)),
           t("cg.n_files", n=len({c.get("call_file") for c in calls})), "", t("cg.c_hint"), ""]
    if not calls:
        out += [t("cg.none"), ""]
    else:
        out += [t("cg.c_cols"), "|---|---|---|"]
        for name, lang in sorted(by_callee):
            group = by_callee[(name, lang)]
            decls, seen = [], set()
            for c in group:
                for tg in c.get("targets", []):
                    key = (tg.get("file"), tg.get("line"))
                    if key not in seen:
                        seen.add(key)
                        decls.append(key)
            decl_txt = _short_locs([(f, ln) for f, ln in decls], 3) if decls else t("cg.c_none_decl")
            sites = _short_locs([(c.get("call_file", "?"), c.get("call_line", 0)) for c in group], 10)
            out.append(f"| {esc(code(name + '()'))} | {esc(decl_txt)} | {esc(sites)} |")
        out.append("")
    out += [t("cg.limits_h"), ""]
    out.extend(f"- {item}" for item in graph.get("limitations", []))
    out += [t("cg.limit_ref"), t("cg.limit_kotlin"), ""]
    return "\n".join(out)
