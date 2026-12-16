"""Peta pemanggilan fungsi: lokasi deklarasi dan kandidat lokasi pemanggilan."""
from __future__ import annotations

import ast
import bisect
import re
import warnings
from collections import defaultdict
from pathlib import Path

from .config import CODE_LANGS, NO_CALL_LANGS
from .i18n import t
from .models import FileInfo
from .parsing.masking import CFG, mask_source


CALL_LANGS = set(CODE_LANGS) - NO_CALL_LANGS
# Satu regex per file: identifier yang langsung diikuti "(" (cukup ~O(panjang file), bukan O(file x simbol)).
CALL_RX = re.compile(r"(?<![\w$])([\w$]+)\s*\(")
# Shell memanggil fungsi tanpa tanda kurung: kata di posisi perintah.
SH_CALL_RX = re.compile(
    r"(?:^|[;&|({]|\b(?:then|do|else|elif)\b|\$\()[ \t]*([A-Za-z_][\w:.\-]*)(?=[ \t;&|)\n]|$)", re.M)


# Pemanggilan hanya dicocokkan dengan deklarasi dalam keluarga bahasa yang sama (mis. Kotlin <-> Java),
# agar `get()` di Rust tidak dikaitkan dengan `get()` di JavaScript.
FAMILY = {"kotlin": "jvm", "java": "jvm", "scala": "jvm", "groovy": "jvm", "c": "c", "objc": "c",
          "csharp": "dotnet", "fsharp": "dotnet", "vb": "dotnet"}


def _family(lang: str) -> str:
    return FAMILY.get(lang, lang)


# --------------------------------------------------------------------------- #
# Pemindaian pemanggilan per file (bisa berjalan di proses worker)
# --------------------------------------------------------------------------- #
_NAMES: frozenset = frozenset()


def _init_scan(names) -> None:
    global _NAMES
    _NAMES = names


def _scan_python(raw: str):
    """AST: [(callee, line, caller, caller_line)] untuk callee yang namanya ada di `_NAMES`."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # SyntaxWarning dari escape tidak valid di file yang dianalisis
        try:
            tree = ast.parse(raw)
        except (SyntaxError, ValueError):
            return []
    hits, stack = [], []
    names = _NAMES

    class CallVisitor(ast.NodeVisitor):
        def visit_FunctionDef(self, node):
            stack.append((node.name, node.lineno))
            self.generic_visit(node)
            stack.pop()

        visit_AsyncFunctionDef = visit_FunctionDef

        def visit_Call(self, node):
            fn = node.func
            callee = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
            if callee and callee in names:
                hits.append((callee, node.lineno, stack[-1][0] if stack else "<module>", stack[-1][1] if stack else 1))
            self.generic_visit(node)

    CallVisitor().visit(tree)
    return hits


def _scan_lexical(raw: str, lang: str, decl_pairs):
    """Pemindaian lexical (komentar/string di-mask): [(callee, line, caller, caller_line)]."""
    masked, _, _ = mask_source(raw, lang)
    line_starts = [0] + [mt.end() for mt in re.finditer("\n", raw)]
    decl_lines = {ln for ln, _ in decl_pairs}
    decl_line_list = [ln for ln, _ in decl_pairs]
    rx = SH_CALL_RX if lang == "sh" else CALL_RX
    names, hits = _NAMES, []
    for mt in rx.finditer(masked):
        name = mt.group(1)
        if name not in names:
            continue
        line = bisect.bisect_right(line_starts, mt.start(1))
        if line in decl_lines:
            continue
        idx = bisect.bisect_left(decl_line_list, line) - 1  # caller = deklarasi terdekat sebelumnya (perkiraan)
        hits.append((name, line, decl_pairs[idx][1] if idx >= 0 else "<scope-file>", decl_pairs[idx][0] if idx >= 0 else 1))
    return hits


def _scan_task(args):
    root, rel, lang, decl_pairs = args
    try:
        raw = Path(root, rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return _scan_python(raw) if lang == "python" else _scan_lexical(raw, lang, decl_pairs)


def build_call_graph(root: Path, infos: list[FileInfo], jobs: int = 1):
    """
    Membuat indeks deklarasi dan relasi pemanggilan.
    Python memakai AST; bahasa lain memakai pemindaian lexical setelah komentar/string
    dimasking. Untuk bahasa non-Python, hasil adalah kandidat berbasis nama, bukan
    resolusi simbol/compiler. Pemindaian per file dapat diparalelkan (`jobs`, lihat `scanner.resolve_jobs`).
    """
    symbols = defaultdict(list)
    work = []
    for fi in infos:
        if fi.lang not in CALL_LANGS or fi.is_asset or (fi.lang != "python" and fi.lang not in CFG):
            continue
        funs = sorted(((d.line, d.name) for d in fi.decls if d.kind == "fun"))
        work.append((str(root), fi.path, fi.lang, funs))
        for d in fi.decls:
            if d.kind not in ("fun", "def"):
                continue
            symbols[d.name].append({
                "name": d.name, "file": fi.path, "line": d.line,
                "kind": d.kind, "signature": d.sig, "package": fi.package, "language": fi.lang,
            })

    names = frozenset(symbols)
    from .scanner import resolve_jobs
    workers = resolve_jobs(jobs, len(work))
    results = None
    if workers > 1:
        try:
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(max_workers=workers, initializer=_init_scan, initargs=(names,)) as ex:
                results = list(ex.map(_scan_task, work, chunksize=max(1, len(work) // (workers * 8))))
        except Exception:
            results = None
    if results is None:
        _init_scan(names)
        results = [_scan_task(w) for w in work]

    edges, seen = [], set()
    for (_, rel, lang, _), hits in zip(work, results):
        family = _family(lang)
        for callee, line, caller, caller_line in hits:
            candidates = [x for x in symbols[callee] if _family(x["language"]) == family]
            if not candidates:
                continue
            key = (rel, line, callee)
            if key in seen:
                continue
            seen.add(key)
            local = [x for x in candidates if x["file"] == rel]
            targets = local or candidates
            if lang == "python":
                resolution = "same-file" if local else "name-match"
            else:
                resolution = "same-file-name-match" if local else "name-match"
            edges.append({
                "caller": caller, "caller_file": rel, "caller_line": caller_line, "callee": callee,
                "call_file": rel, "call_line": line, "resolution": resolution, "targets": targets,
            })

    return {
        "schema_version": 1,
        "method": {
            "python": "AST",
            "kotlin_java_js_php_c": "lexical-name-match",
            "go_rust_csharp_swift_dart_ruby_sh": "lexical-name-match",
        },
        "declarations": [v for values in symbols.values() for v in values],
        "calls": sorted(edges, key=lambda x: (x["call_file"], x["call_line"], x["callee"])),
        "limitations": [t("cg.lim5"), t("cg.lim1"), t("cg.lim2"), t("cg.lim3"), t("cg.lim4")],
    }
