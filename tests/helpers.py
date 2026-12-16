"""Bantuan bersama untuk test."""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

FIXTURE = Path(__file__).parent / "fixtures" / "sample_project"
GOLDEN_DIR = Path(__file__).parent / "golden"


def default_opts(**over):
    """Salinan opsi CLI default (cukup untuk analyzer dan render)."""
    base = dict(max_members=40, max_sig=220, max_extras=8, max_deps=60, private=False,
                max_bytes=1_500_000, api_tests=False, tests="brief", layout="table",
                tree_depth=6, exclude=[], title=None)
    base.update(over)
    return SimpleNamespace(**base)


def normalize(md: str) -> str:
    """Hilangkan cap waktu agar dokumen bisa dibandingkan."""
    return re.sub(r"\b(pada|on) \d{4}-\d{2}-\d{2} \d{2}:\d{2}", r"\1 <TS>", md)
