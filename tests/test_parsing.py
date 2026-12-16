import unittest

from projdoc.parsing.masking import Src
from projdoc.parsing.scanning import match_close, split_top


class Masking(unittest.TestCase):
    def setUp(self):
        self.src = Src('val x = "// bukan komentar" // komentar asli\nfun f() {}\n', "kotlin")

    def test_length_preserved(self):
        self.assertEqual(len(self.src.masked), len(self.src.text))

    def test_comments_and_strings_masked(self):
        self.assertNotIn("komentar", self.src.masked)
        self.assertIn("fun f()", self.src.masked)

    def test_in_code(self):
        self.assertTrue(self.src.in_code(0))
        self.assertFalse(self.src.in_code(10))  # di dalam string

    def test_line_of(self):
        self.assertEqual(self.src.line_of(0), 1)
        self.assertEqual(self.src.line_of(45), 2)


class MaskingMoreLanguages(unittest.TestCase):
    def test_go_raw_string_and_comment(self):
        s = Src('x := `a // b \\` // c\nfunc f() {}\n', "go")
        self.assertNotIn("// b", s.masked)
        self.assertIn("func f()", s.masked)
        self.assertEqual(len(s.masked), len(s.text))

    def test_rust_lifetime_and_char(self):
        s = Src("fn f<'a>(x: &'a str) { let c = '\"'; }\nfn g() {}\n", "rust")
        self.assertIn("fn g()", s.masked)
        self.assertIn("fn f<'a>", s.masked)

    def test_shell_hash_is_comment_only_at_word_start(self):
        s = Src("echo ${#arr[@]} # komentar\nf() { :; }\n", "sh")
        self.assertIn("${#arr[@]}", s.masked)
        self.assertNotIn("komentar", s.masked)

    def test_ruby_interpolation(self):
        s = Src('puts "a #{x} b" # c\ndef f; end\n', "ruby")
        self.assertNotIn(" c", s.masked.split("\n")[0].split("puts")[1].replace("puts", ""))
        self.assertIn("def f", s.masked)


class Scanning(unittest.TestCase):
    def test_match_close(self):
        self.assertEqual(match_close("f(a(b)c)d", 1, "(", ")"), 7)

    def test_split_top_ignores_nested_commas(self):
        t = "(a: Int, b: Map<String, Int>, c: (Int) -> Unit)"
        parts = split_top(t, 1, len(t) - 1)
        self.assertEqual(len(parts), 3)
        self.assertEqual(t[parts[1][0]:parts[1][1]].strip(), "b: Map<String, Int>")


if __name__ == "__main__":
    unittest.main()
