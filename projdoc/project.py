"""Membuka project: folder atau .zip (diekstrak ke direktori sementara yang dibersihkan otomatis)."""
from __future__ import annotations

import atexit
import shutil
import sys
import tempfile
import zipfile

from .i18n import t
from pathlib import Path


def _safe_extract(z: zipfile.ZipFile, dest: Path, on_progress=None) -> None:
    """Ekstrak zip; entri yang keluar dari `dest` (zip-slip) dan metadata macOS dilewati."""
    base = dest.resolve()
    members = [m for m in z.infolist() if not m.filename.startswith("__MACOSX/")]
    for i, m in enumerate(members, 1):
        target = (base / m.filename).resolve()
        if target != base and base not in target.parents:
            continue
        z.extract(m, dest)
        if on_progress:
            on_progress(i, len(members), m.filename)


def resolve_root(path: Path, on_progress=None):
    if path.is_file() and path.suffix.lower() == ".zip":
        tmp = tempfile.mkdtemp(prefix="projdoc_")
        atexit.register(shutil.rmtree, tmp, ignore_errors=True)  # jangan menumpuk di folder temp
        with zipfile.ZipFile(path) as z:
            _safe_extract(z, Path(tmp), on_progress)
        entries = [e for e in Path(tmp).iterdir() if e.name != "__MACOSX"]
        root = entries[0] if len(entries) == 1 and entries[0].is_dir() else Path(tmp)
        return root, path.stem, True
    if path.is_dir():
        return path.resolve(), path.resolve().name, False
    sys.exit(t("cli.not_found", path=path))
