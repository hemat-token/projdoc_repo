"""Uji analyzer berbasis aturan (generic.py) untuk bahasa tambahan, memakai sampel kode kecil."""
import tempfile
import unittest
from pathlib import Path

from projdoc.analyzers.generic import SPECS
from projdoc.analyzers.registry import SOURCE_ANALYZERS
from projdoc.scanner import analyze_file

from .generic_samples import EXPECT, SAMPLES
from .helpers import default_opts


class GenericLanguages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        for rel, code in SAMPLES.items():
            p = Path(cls.tmp.name, rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code, encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def info(self, rel, **opts):
        return analyze_file(Path(self.tmp.name), rel, default_opts(**opts))

    def test_every_sample_matches_expectation(self):
        for rel, exp in EXPECT.items():
            with self.subTest(rel):
                fi = self.info(rel, private=True)
                self.assertEqual(fi.lang, exp["lang"])
                names = [d.name for d in fi.decls]
                for n in exp["names"]:
                    self.assertIn(n, names)
                if "package" in exp:
                    self.assertEqual(fi.package, exp["package"])
                if "routes" in exp:
                    self.assertEqual({(r.method, r.path) for r in fi.routes}, set(exp["routes"]))
                self.assertTrue(fi.desc_auto, "deskripsi dari komentar header")

    def test_all_specs_are_registered(self):
        for lang in SPECS:
            self.assertIn(lang, SOURCE_ANALYZERS)

    def test_private_members_hidden_by_default(self):
        fi = self.info("erl/srv.erl")
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "helper"))
        self.assertFalse(next(d.hidden for d in fi.decls if d.name == "start"))
        fi = self.info("sol/Token.sol")
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "_burn"))
        fi = self.info("zig/main.zig")
        self.assertTrue(next(d.hidden for d in fi.decls if d.name == "helper"))

    def test_entry_points(self):
        self.assertEqual(len(self.info("hs/Main.hs").entry), 1)
        self.assertEqual(len(self.info("clj/core.clj").entry), 1)
        self.assertEqual(len(self.info("fs/Program.fs").entry), 1)
        self.assertEqual(len(self.info("zig/main.zig").entry), 1)

    def test_nested_css_rule_belongs_to_media(self):
        fi = self.info("web/style.css")
        card = next(d for d in fi.decls if d.name == ".card")
        self.assertEqual(card.level, 1)

    def test_terraform_module_source(self):
        self.assertTrue(any("terraform-aws-modules/vpc/aws" in e for e in self.info("infra/main.tf").extras))

    def test_objc_detected_for_m_and_h(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "A.m").write_text("#import <Foundation/Foundation.h>\n@implementation A\n@end\n", encoding="utf-8")
            Path(d, "B.m").write_text("% MATLAB\nfunction y = f(x)\n y = x;\nend\n", encoding="utf-8")
            Path(d, "C.h").write_text("@interface C : NSObject\n@end\n", encoding="utf-8")
            Path(d, "D.h").write_text("int f(int x);\n", encoding="utf-8")
            langs = {n: analyze_file(Path(d), n, default_opts()).lang for n in ("A.m", "B.m", "C.h", "D.h")}
        self.assertEqual(langs, {"A.m": "objc", "B.m": "matlab", "C.h": "objc", "D.h": "c"})


if __name__ == "__main__":
    unittest.main()
