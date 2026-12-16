"""Definisi argumen CLI (argparse) dan helper terkait."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..i18n import t
from ..version import VERSION


def help_rows(ap):
    """Daftar (opsi, keterangan) diambil langsung dari argparse supaya tidak pernah ketinggalan."""
    rows = []
    for a in ap._actions:
        if not a.option_strings or "-h" in a.option_strings:
            continue
        flag = ", ".join(a.option_strings)
        if a.nargs != 0:
            if a.choices:
                flag += " {" + ",".join(a.choices) + "}"
            else:
                flag += " " + (a.metavar or a.dest.upper())
        desc = a.help or ""
        if a.default not in (None, False, []) and a.nargs != 0 and "default" not in desc:
            desc += t("h.default", v=a.default)
        rows.append((flag, desc))
    return rows


def invocation_name() -> str:
    """Perintah yang dipakai pengguna untuk contoh di ringkasan: python -m projdoc / python doc.py / projdoc."""
    name = Path(sys.argv[0]).name or "projdoc"
    if name == "__main__.py":
        return "python -m projdoc"
    if name.endswith(".py"):
        return f"python {name}"
    return name


def peek_lang(argv) -> str:
    """Ambil nilai --lang dari argv sebelum parser dibangun (teks bantuan perlu bahasanya)."""
    args = list(sys.argv[1:] if argv is None else argv)
    for i, a in enumerate(args):
        if a == "--lang" and i + 1 < len(args):
            return args[i + 1]
        if a.startswith("--lang="):
            return a.split("=", 1)[1]
    return "auto"


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="projdoc", description=t("h.desc"))
    ap.add_argument("path", nargs="?", default=".", help=t("h.path"))
    ap.add_argument("-o", "--out", metavar="FILE", help=t("h.out"))
    ap.add_argument("--title", metavar="TEXT", help=t("h.title"))
    ap.add_argument("--notes", metavar="FILE", help=t("h.notes"))
    ap.add_argument("--init-notes", action="store_true",
                    help=t("h.init_notes"))
    ap.add_argument("--todo", action="store_true", help=t("h.todo"))
    ap.add_argument("--json", metavar="FILE", help=t("h.json"))
    ap.add_argument("--call-graph", choices=("compact", "full", "off"), default="compact", help=t("h.call_graph"))
    ap.add_argument("--no-call-graph", action="store_true", help=t("h.no_cg"))
    ap.add_argument("--layout", choices=("table", "list"), default="table",
                    help=t("h.layout"))
    ap.add_argument("--tests", choices=("brief", "full", "hide"), default="brief",
                    help=t("h.tests"))
    ap.add_argument("--private", action="store_true", help=t("h.private"))
    ap.add_argument("--max-members", type=int, default=40, metavar="N", help=t("h.max_members"))
    ap.add_argument("--max-sig", type=int, default=220, metavar="N", help=t("h.max_sig"))
    ap.add_argument("--max-extras", type=int, default=8, metavar="N",
                    help=t("h.max_extras"))
    ap.add_argument("--max-deps", type=int, default=60, metavar="N",
                    help=t("h.max_deps"))
    ap.add_argument("--tree-depth", type=int, default=6, metavar="N",
                    help=t("h.tree_depth"))
    ap.add_argument("--max-bytes", type=int, default=1_500_000, metavar="BYTE", help=t("h.max_bytes"))
    ap.add_argument("--api-tests", action="store_true", help=t("h.api_tests"))
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help=t("h.exclude"))
    ap.add_argument("-j", "--jobs", type=int, default=0, metavar="N",
                    help=t("h.jobs"))
    ap.add_argument("-V", "--version", action="version", version=f"projdoc {VERSION}")
    ap.add_argument("--lang", choices=("auto", "id", "en"), default="auto", help=t("h.lang"))
    ap.add_argument("-q", "--quiet", action="store_true",
                    help=t("h.quiet"))
    ap.add_argument("--plain", action="store_true",
                    help=t("h.plain"))
    return ap
