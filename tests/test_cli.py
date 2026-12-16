import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from projdoc import __version__
from projdoc.analyzers.registry import SOURCE_ANALYZERS, TEXT_ANALYZERS
from projdoc.config import LANG_BY_EXT, LANG_BY_NAME
from projdoc.notes import file_desc, load_notes
from projdoc.models import FileInfo
from projdoc.scanner import walk_project

from .helpers import FIXTURE, GOLDEN_DIR, normalize

ROOT = Path(__file__).resolve().parent.parent


def run_cli(*args):
    return subprocess.run([sys.executable, "-m", "projdoc", *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True)


class Cli(unittest.TestCase):
    def test_generates_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            out, js = Path(d, "S.md"), Path(d, "S.json")
            r = run_cli(FIXTURE, "--plain", "-q", "-o", out, "--json", js)
            self.assertEqual(r.returncode, 0, r.stderr)
            md = out.read_text(encoding="utf-8")
            for sec in ("## 1. Ringkasan", "## 7. Peta Pemanggilan Fungsi"):  # PROJDOC_LANG=id dari tests/__init__
                self.assertIn(sec, md)
            data = json.loads(js.read_text(encoding="utf-8"))
            self.assertEqual(data["project"], "sample_project")
            self.assertEqual(len(data["files"]), len(walk_project(FIXTURE, [], set())))

    def test_no_call_graph(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "S.md")
            run_cli(FIXTURE, "--plain", "-q", "--no-call-graph", "-o", out)
            self.assertNotIn("Peta Pemanggilan Fungsi", out.read_text(encoding="utf-8"))

    def test_call_graph_modes(self):
        with tempfile.TemporaryDirectory() as d:
            res = {}
            for mode in ("compact", "full", "off"):
                out = Path(d, f"{mode}.md")
                self.assertEqual(run_cli(FIXTURE, "--plain", "-q", "--call-graph", mode, "-o", out).returncode, 0)
                res[mode] = out.read_text(encoding="utf-8")
        self.assertIn("| Fungsi | Dideklarasikan di | Dipanggil dari |", res["compact"])
        self.assertIn("Pemanggil terdekat", res["full"])
        self.assertNotIn("Pemanggil terdekat", res["compact"])
        self.assertNotIn("Peta Pemanggilan Fungsi", res["off"])
        self.assertLess(len(res["compact"]), len(res["full"]))

    def test_todo_lists_undocumented(self):
        r = run_cli(FIXTURE, "--plain", "--todo")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(sorted(r.stdout.split()), ["api/index.php", "firmware/main.ino"])

    def test_zip_input(self):
        with tempfile.TemporaryDirectory() as d:
            z = Path(d, "proj.zip")
            with zipfile.ZipFile(z, "w") as zf:
                for p in FIXTURE.rglob("*"):
                    if p.is_file():
                        zf.write(p, Path("sample_project") / p.relative_to(FIXTURE))
            out = Path(d, "S.md")
            r = run_cli(z, "--plain", "-q", "-o", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("# proj", out.read_text(encoding="utf-8").splitlines()[0])

    def test_zip_slip_entries_are_skipped(self):
        from projdoc.project import resolve_root
        with tempfile.TemporaryDirectory() as d:
            z = Path(d, "evil.zip")
            with zipfile.ZipFile(z, "w") as zf:
                zf.writestr("ok/a.py", "x = 1\n")
                zf.writestr("../escaped.txt", "bad")
            root, name, from_zip = resolve_root(z)
            self.assertTrue(from_zip)
            self.assertTrue((root / "a.py").exists() or (root / "ok" / "a.py").exists())
            self.assertFalse(Path(root).parent.joinpath("escaped.txt").exists())

    def test_parallel_equals_serial(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d, "a.md"), Path(d, "b.md")
            run_cli(FIXTURE, "--plain", "-q", "-j", "1", "-o", a)
            run_cli(FIXTURE, "--plain", "-q", "-j", "2", "-o", b)
            self.assertEqual(normalize(a.read_text(encoding="utf-8")), normalize(b.read_text(encoding="utf-8")))

    def test_version_is_exposed(self):
        self.assertRegex(__version__, r"^\d+\.\d+")


class Golden(unittest.TestCase):
    """Karakterisasi: output harus sama dengan snapshot (Indonesia dan Inggris)."""

    def check(self, lang, name):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "S.md")
            self.assertEqual(run_cli(FIXTURE, "--plain", "-q", "--lang", lang, "-o", out).returncode, 0)
            got = normalize(out.read_text(encoding="utf-8"))
        golden = GOLDEN_DIR / name
        if os.environ.get("UPDATE_GOLDEN"):
            golden.write_text(got, encoding="utf-8")
        self.assertEqual(got, golden.read_text(encoding="utf-8"))

    def test_sample_project(self):
        self.check("id", "sample_project.STRUCTURE.md")

    def test_sample_project_english(self):
        self.check("en", "sample_project.STRUCTURE.en.md")


class Languages(unittest.TestCase):
    def test_english_output_has_no_indonesian_template_text(self):
        from projdoc.messages import CATALOG
        with tempfile.TemporaryDirectory() as d:
            out = Path(d, "S.md")
            self.assertEqual(run_cli(FIXTURE, "--plain", "-q", "--lang", "en", "-o", out).returncode, 0)
            md = out.read_text(encoding="utf-8")
        self.assertIn("## 1. Summary", md)
        self.assertIn("## 7. Function Call Map", md)
        for key, (idn, eng) in CATALOG.items():
            if key.startswith(("doc.", "cg.")) and idn != eng and "{" not in idn and len(idn) > 12:
                self.assertNotIn(idn, md, key)

    def test_cli_messages_follow_lang(self):
        en = run_cli(FIXTURE, "--plain", "--lang", "en", "--todo")
        idn = run_cli(FIXTURE, "--plain", "--lang", "id", "--todo")
        self.assertIn("files without a description", en.stderr)
        self.assertIn("belum punya deskripsi", idn.stderr)
        self.assertIn("output language", run_cli("--lang", "en", "-h").stdout)
        self.assertIn("bahasa keluaran", run_cli("--lang=id", "-h").stdout)

    def test_resolve_lang(self):
        from projdoc.i18n import resolve_lang
        old = {k: os.environ.get(k) for k in ("PROJDOC_LANG", "LC_ALL", "LC_MESSAGES", "LANG")}
        try:
            for k in old:
                os.environ.pop(k, None)
            self.assertEqual(resolve_lang("auto"), "en")
            os.environ["LANG"] = "id_ID.UTF-8"
            self.assertEqual(resolve_lang(None), "id")
            os.environ["PROJDOC_LANG"] = "en"
            self.assertEqual(resolve_lang("auto"), "en")
            self.assertEqual(resolve_lang("id"), "id")
        finally:
            for k, v in old.items():
                os.environ.pop(k, None)
                if v is not None:
                    os.environ[k] = v

    def test_catalog_placeholders_match_between_languages(self):
        import re
        from projdoc.messages import CATALOG
        ph = lambda s: set(re.findall(r"\{(\w+)\}", s))
        base = lambda names: {n for n in names if not n.endswith(("_s", "_ies"))}
        for key, (idn, eng) in CATALOG.items():
            self.assertEqual(base(ph(idn)), base(ph(eng)), key)


class Registry(unittest.TestCase):
    def test_every_registered_lang_has_an_extension(self):
        langs = set(LANG_BY_EXT.values()) | set(LANG_BY_NAME.values())
        for lang in list(SOURCE_ANALYZERS) + list(TEXT_ANALYZERS):
            self.assertIn(lang, langs, lang)


class Notes(unittest.TestCase):
    def test_manual_note_overrides_auto(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "n.json")
            p.write_text(json.dumps({"a.py": "manual"}), encoding="utf-8")
            fi = FileInfo("a.py", ".py", "python", desc_auto="otomatis")
            self.assertEqual(file_desc(fi, load_notes(p)), "manual")
            self.assertEqual(file_desc(fi, {}), "otomatis")
            self.assertEqual(load_notes(Path(d, "tidak-ada.json")), {})


if __name__ == "__main__":
    unittest.main()
