import unittest

from projdoc.utils import clean_url, clip, code, esc, fmt_dur, fmt_num, fmt_size, squash


class TextUtils(unittest.TestCase):
    def test_squash(self):
        self.assertEqual(squash("a \n  b\t c"), "a b c")

    def test_clip(self):
        self.assertEqual(clip("abcdef", 4), "abc…")
        self.assertEqual(clip("abc", 4), "abc")

    def test_clean_url_masks_secrets(self):
        self.assertEqual(clean_url("https://u:pw@h.test/p?apikey=SECRET&x=1"),
                         "https://***@h.test/p?apikey=***&x=1")

    def test_markdown_helpers(self):
        self.assertEqual(esc("a|b\nc"), "a\\|b c")
        self.assertEqual(code("a`b"), "`a'b`")


class FormatUtils(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(fmt_num(1234567), "1.234.567")
        self.assertEqual(fmt_dur(5), "5.0s")
        self.assertEqual(fmt_dur(125), "2m 05s")
        self.assertEqual(fmt_size(1536), "1.5 KB")
        self.assertEqual(fmt_size(10), "10 B")


if __name__ == "__main__":
    unittest.main()
