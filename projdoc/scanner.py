"""Pemindaian project: filter test, walk_project, dan analyze_file (dispatch ke analyzers)."""
from __future__ import annotations

import fnmatch
import os
import re
from pathlib import Path

from .analyzers.registry import run_analyzer
from .config import (ASSET_EXT, GENERATED_NAMES, IGNORE_DIRS, IGNORE_FILES, IGNORE_SUFFIX, LANG_BY_EXT,
                     LANG_BY_NAME, TEST_DIR_RE, TEST_FILE_RE)
from .i18n import set_lang, t
from .models import FileInfo
from .utils import clip


def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    if any(TEST_DIR_RE.match(p) for p in parts[:-1]):
        return True
    return bool(TEST_FILE_RE.search(parts[-1]))


def walk_project(root: Path, excludes, extra_ignore):
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in IGNORE_DIRS and d not in extra_ignore
                        and not any(fnmatch.fnmatch(d, e) for e in excludes))
        for fn in sorted(fns):
            if fn in IGNORE_FILES or fn in GENERATED_NAMES or fn.endswith(IGNORE_SUFFIX):
                continue
            rel = Path(dp, fn).relative_to(root).as_posix()
            if any(fnmatch.fnmatch(rel, e) or fnmatch.fnmatch(fn, e) for e in excludes):
                continue
            out.append(rel)
    return sorted(out)


OBJC_HINT = re.compile(r"@(?:interface|implementation|protocol|import)\b|^\s*#\s*import\b", re.M)


def _refine_lang(lang: str, ext: str, text: str) -> str:
    """Ekstensi ambigu: `.m` (Objective-C atau MATLAB) dan `.h` (C atau Objective-C)."""
    if ext in (".m", ".h") and lang in ("matlab", "c") and OBJC_HINT.search(text[:50000]):
        return "objc"
    return lang


def analyze_file(root: Path, rel: str, opts) -> FileInfo:
    set_lang(getattr(opts, "lang", "auto"))  # proses worker memulai dengan bahasa default
    p = root / rel
    ext = p.suffix.lower()
    name = p.name
    lang = LANG_BY_NAME.get(name) or LANG_BY_EXT.get(ext, "")
    if name.endswith(".gradle.kts") or name.endswith(".gradle"):
        lang = "gradle"
    elif name.startswith("Dockerfile."):
        lang = "docker"
    fi = FileInfo(rel, ext, lang)
    try:
        fi.size = p.stat().st_size
    except OSError:
        return fi
    fi.is_test = is_test_path(rel)
    if ext in ASSET_EXT:
        fi.is_asset = True
        return fi
    if fi.size > opts.max_bytes:
        fi.extras.append(t("an.big", kb=fi.size // 1024))
        return fi
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return fi
    if "\x00" in text[:2000]:
        fi.is_asset = True
        return fi
    lang = fi.lang = _refine_lang(lang, ext, text)
    fi.lines = text.count("\n") + 1
    try:
        run_analyzer(lang, name, text, fi, opts)
    except Exception as ex:  # parser tidak boleh menghentikan seluruh proses
        fi.error = f"{type(ex).__name__}: {clip(str(ex), 60)}"
        fi.extras.append(t("an.fail", err=fi.error))
    return fi


# --------------------------------------------------------------------------- #
# Analisis banyak file (opsional paralel)
# --------------------------------------------------------------------------- #
PARALLEL_MIN_FILES = 300


def _analyze_task(args):
    root, rel, opts = args
    return analyze_file(Path(root), rel, opts)


def resolve_jobs(jobs, n_files: int) -> int:
    """jobs: 0 = otomatis (paralel hanya untuk project besar), 1 = serial, N = N proses."""
    if jobs == 1:
        return 1
    cpus = os.cpu_count() or 1
    if jobs and jobs > 1:
        return min(jobs, max(n_files, 1))
    return min(cpus, 8) if (n_files >= PARALLEL_MIN_FILES and cpus > 1) else 1


def analyze_all(root: Path, paths, opts, on_progress=None, jobs: int = 0):
    """Analisis semua `paths` dan kembalikan list FileInfo dengan urutan yang sama.

    `on_progress(i, rel)` dipanggil per file. Bila pool proses gagal (mis. lingkungan tanpa
    fork/semaphore), otomatis jatuh ke mode serial sehingga hasil tetap sama.
    """
    n = len(paths)
    workers = resolve_jobs(jobs, n)
    if workers > 1:
        try:
            from concurrent.futures import ProcessPoolExecutor
            out = []
            with ProcessPoolExecutor(max_workers=workers) as ex:
                tasks = ((str(root), rel, opts) for rel in paths)
                for i, fi in enumerate(ex.map(_analyze_task, tasks, chunksize=max(1, n // (workers * 8)))):
                    out.append(fi)
                    if on_progress:
                        on_progress(i, paths[i])
            return out
        except Exception:
            pass  # lanjut ke mode serial
    out = []
    for i, rel in enumerate(paths):
        if on_progress:
            on_progress(i, rel)
        out.append(analyze_file(root, rel, opts))
    return out
