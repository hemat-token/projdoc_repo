"""Orkestrasi pipeline: buka -> pindai -> analisis -> (call graph) -> render -> simpan."""
from __future__ import annotations

import datetime
import json
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from ..callgraph import build_call_graph
from ..i18n import set_lang, t
from ..notes import file_desc, load_notes
from ..project import resolve_root
from ..render.call_graph import render_call_graph_compact_md, render_call_graph_md
from ..render.document import render
from ..config import CODE_LANGS
from ..scanner import analyze_all, walk_project
from ..ui.term import Term
from ..utils import fmt_num, fmt_size
from ..version import VERSION
from .parser import build_parser, help_rows, invocation_name, peek_lang


def main(argv=None):
    set_lang(peek_lang(argv))
    ap = build_parser()
    opts = ap.parse_args(argv)
    set_lang(opts.lang)
    if opts.no_call_graph:
        opts.call_graph = "off"
    use_graph = opts.call_graph != "off"

    # Runbook: jumlah tahap tergantung opsi yang dipakai.
    if opts.todo:
        n_steps = 3
    else:
        n_steps = 5 + use_graph + bool(opts.init_notes) + bool(opts.json)
    ui = Term(n_steps, quiet=opts.quiet, plain=opts.plain)
    ui.banner(VERSION, [(t("cli.src"), str(opts.path))])

    # 1. Buka project ------------------------------------------------------- #
    with ui.step(t("cli.s_open")) as st:
        root, name, from_zip = resolve_root(Path(opts.path), lambda i, n, f: st.update(i, n, f))
        st.note(t("cli.zip_extracted") if from_zip else t("cli.folder", name=name))
    out = Path(opts.out) if opts.out else (Path.cwd() / "STRUCTURE.md" if from_zip else root / "STRUCTURE.md")
    notes_path = Path(opts.notes) if opts.notes else out.with_name("STRUCTURE.notes.json")
    notes = load_notes(notes_path)

    # 2. Pindai file -------------------------------------------------------- #
    with ui.step(t("cli.s_scan")) as st:
        paths = walk_project(root, opts.exclude, set())
        st.note(t("cli.found", n=fmt_num(len(paths))))

    # 3. Analisis kode ------------------------------------------------------ #
    with ui.step(t("cli.s_analyze"), total=len(paths)) as st:
        infos = analyze_all(root, paths, opts, lambda i, rel: st.update(i, detail=rel), opts.jobs)
        nl = sum(f.lines for f in infos)
        failed = [f for f in infos if f.error]
        st.note(t("cli.files_lines", n=fmt_num(len(infos)), l=fmt_num(nl)))

    def undocumented(f):
        return (not f.is_asset and not f.is_test and (f.lang in CODE_LANGS or f.lang == "html")
                and not file_desc(f, notes))

    todo = [f for f in infos if undocumented(f)]
    if opts.todo:
        for f in todo:
            print(f.path)
        print(t("cli.todo_count", n=len(todo)), file=sys.stderr)
        return 0

    # 4. Peta pemanggilan fungsi ------------------------------------------- #
    call_graph = None
    if use_graph:
        with ui.step(t("cli.s_graph")) as st:
            call_graph = build_call_graph(root, infos, opts.jobs)
            st.note(t("cli.fn_calls", d=fmt_num(len(call_graph["declarations"])), c=fmt_num(len(call_graph["calls"]))))

    # 5. Susun dokumen ------------------------------------------------------ #
    with ui.step(t("cli.s_render")) as st:
        md = render(name, infos, notes, opts, str(root))
        if call_graph is not None:
            graph_md = (render_call_graph_md if opts.call_graph == "full" else render_call_graph_compact_md)(call_graph, name)
            # Sisipkan isi peta fungsi ke dokumen utama; tidak membuat file terpisah.
            graph_section = graph_md.split("\n", 1)[1].strip()
            md = md.rstrip() + "\n\n---\n\n" + t("doc.callmap_h") + "\n\n" + graph_section + "\n"
        doc_lines = md.count("\n")
        st.note(t("cli.md_lines", n=fmt_num(doc_lines)))

    # 6. Simpan ------------------------------------------------------------- #
    with ui.step(t("cli.s_save")) as st:
        out.write_text(md, encoding="utf-8")
        doc_size = out.stat().st_size
        st.note(f"{out.name} {chr(183)} {fmt_size(doc_size)}")

    added = 0
    if opts.init_notes:
        with ui.step(t("cli.s_notes")) as st:
            n = dict(notes)
            n.setdefault("_title", "")
            n.setdefault("_intro", "")
            n.setdefault("_notes", "")
            for f in todo:
                if f.path not in n:
                    n[f.path] = ""
                    added += 1
            dirs = defaultdict(int)
            for f in infos:
                if not f.is_asset and "/" in f.path:
                    dirs[Path(f.path).parent.as_posix() + "/"] += 1
            for d, c in dirs.items():
                if c >= 2 and d not in n:
                    n[d] = ""
            ordered = {k: n[k] for k in sorted(n, key=lambda k: (not k.startswith("_"), k))}
            notes_path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            st.note(t("cli.notes_added", name=notes_path.name, n=added))

    if opts.json:
        with ui.step(t("cli.s_json")) as st:
            data = {"project": name, "generated": datetime.datetime.now().isoformat(timespec="seconds"),
                    "files": [asdict(f) for f in infos]}
            Path(opts.json).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            st.note(Path(opts.json).name)

    # Ringkasan akhir ------------------------------------------------------- #
    if opts.quiet:
        print(t("cli.done", out=out))
        return 0
    rows = [(t("cli.r_output"), str(out)),
            (t("cli.r_doc"), t("cli.v_doc", n=fmt_num(doc_lines), size=fmt_size(doc_size))),
            (t("cli.r_tokens"), t("cli.v_tokens", n=fmt_num(len(md) // 4))),
            (t("cli.r_project"), t("cli.v_project", n=fmt_num(len(infos)), l=fmt_num(nl)))]
    if call_graph is not None:
        rows.append((t("cli.r_graph"), t("cli.v_graph", n=fmt_num(len(call_graph["calls"])))))
    if opts.init_notes:
        rows.append(("Notes", t("cli.notes_added", name=notes_path, n=added)))
    if opts.json:
        rows.append(("JSON", str(opts.json)))
    rows.append((t("cli.r_desc"), t("cli.v_desc", n=fmt_num(len(todo)))))
    warnings = []
    if failed:
        sample = ", ".join(f.path for f in failed[:3]) + (" ..." if len(failed) > 3 else "")
        warnings.append(t("cli.warn_fail", n=len(failed), sample=sample))
    cmd = invocation_name()
    target = f'"{opts.path}"' if " " in str(opts.path) else str(opts.path)
    hint = None
    if todo and not opts.init_notes:
        hint = t("cli.hint", cmd=cmd, target=target, notes=notes_path.name)
    examples = [
        (f"{cmd} {target}", t("cli.ex1")),
        (f"{cmd} {target} --init-notes", t("cli.ex2")),
        (f"{cmd} {target} --todo", t("cli.ex3")),
        (f"{cmd} {target} -o docs/STRUCTURE.md --json data.json", t("cli.ex4")),
        (f"{cmd} {target} --exclude node_modules --exclude '*.generated.kt'", t("cli.ex5")),
        (f"{cmd} {target} --no-call-graph --tests hide --plain", t("cli.ex6")),
        (f"{cmd} {target} --lang en", t("cli.ex7")),
    ]
    ui.summary(rows, warnings, hint, examples, help_rows(ap))
    return 0


def run(argv=None) -> int:
    """Titik masuk CLI: menjalankan main() dan menangani Ctrl+C dengan rapi."""
    try:
        return main(argv)
    except KeyboardInterrupt:
        if sys.stderr.isatty():
            sys.stderr.write("\r\033[K\033[?25h")
        sys.stderr.write(t("cli.cancelled"))
        return 130
