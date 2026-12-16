"""Deskripsi manual yang persisten (STRUCTURE.notes.json)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .i18n import t
from .models import FileInfo


def load_notes(path: Path) -> dict:
    if path.exists():
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except Exception:
            print(t("cli.bad_notes", path=path), file=sys.stderr)
    return {}


def file_desc(fi: FileInfo, notes: dict) -> str:
    return (notes.get(fi.path) or "").strip() or fi.desc_auto
