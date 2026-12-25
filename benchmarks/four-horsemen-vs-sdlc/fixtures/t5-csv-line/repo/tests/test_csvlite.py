import unittest

from csvlite import format_line, parse_line


class VisibleTests(unittest.TestCase):
    def test_plain_fields(self):
        self.assertEqual(parse_line("a,b,c"), ["a", "b", "c"])

    def test_other_delimiter(self):
        self.assertEqual(parse_line("a;b;c", ";"), ["a", "b", "c"])

    def test_quoted_delimiter(self):
        self.assertEqual(parse_line('a,"b,c",d'), ["a", "b,c", "d"])

    def test_empty_line(self):
        self.assertEqual(parse_line(""), [""])

    def test_format_plain(self):
        self.assertEqual(format_line(["a", "b"]), "a,b")

    def test_format_quotes_delimiter(self):
        self.assertEqual(format_line(["a", "b,c"]), 'a,"b,c"')
