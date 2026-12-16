"""projdoc - pembuat STRUCTURE.md otomatis untuk project apa pun.

Pemakaian programatik minimal::

    from projdoc.cli.main import run
    run(["path/ke/project", "--plain"])
"""
from __future__ import annotations

from .version import VERSION

__version__ = VERSION
__all__ = ["__version__", "VERSION"]
