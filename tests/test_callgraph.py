import tempfile
import unittest
from pathlib import Path

from projdoc.callgraph import build_call_graph
from projdoc.scanner import analyze_file, walk_project

from .helpers import default_opts


def graph_for(files):
    with tempfile.TemporaryDirectory() as d:
        for rel, code in files.items():
            p = Path(d, rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(code, encoding="utf-8")
        root = Path(d)
        infos = [analyze_file(root, r, default_opts()) for r in walk_project(root, [], set())]
        return build_call_graph(root, infos)


class CallGraph(unittest.TestCase):
    def test_calls_do_not_cross_unrelated_languages(self):
        g = graph_for({"a.js": "function get(k) { return k }\nget(1)\n",
                       "b.rs": "fn get(k: u32) -> u32 {\n    k\n}\nfn run() {\n    get(1);\n}\n"})
        by_file = {c["call_file"]: c for c in g["calls"]}
        self.assertEqual([t["file"] for t in by_file["a.js"]["targets"]], ["a.js"])
        self.assertEqual([t["file"] for t in by_file["b.rs"]["targets"]], ["b.rs"])

    def test_kotlin_and_java_share_a_family(self):
        g = graph_for({"A.java": "class A {\n    static void helper() {\n    }\n}\n",
                       "B.kt": "fun main() {\n    helper()\n}\n"})
        self.assertEqual([c["callee"] for c in g["calls"]], ["helper"])
        self.assertEqual(g["calls"][0]["targets"][0]["file"], "A.java")

    def test_shell_calls_in_command_position(self):
        g = graph_for({"x.sh": "greet() {\n  echo hi\n}\ngreet\n"})
        self.assertEqual([(c["callee"], c["call_line"]) for c in g["calls"]], [("greet", 4)])

    def test_declarations_carry_language(self):
        g = graph_for({"a.py": "def f():\n    pass\nf()\n"})
        self.assertEqual(g["declarations"][0]["language"], "python")


if __name__ == "__main__":
    unittest.main()
