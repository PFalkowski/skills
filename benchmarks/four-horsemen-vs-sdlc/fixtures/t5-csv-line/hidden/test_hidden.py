import unittest

from csvlite import ParseError, format_line, parse_line


class ParseTests(unittest.TestCase):
    def test_parse_error_is_value_error(self):
        self.assertTrue(issubclass(ParseError, ValueError))

    def test_escaped_quote_inside_quotes(self):
        self.assertEqual(parse_line('"say ""hi""",x'), ['say "hi"', "x"])
        self.assertEqual(parse_line('""""'), ['"'])

    def test_delimiter_inside_quotes_other_delimiter(self):
        self.assertEqual(parse_line('a;"b;c";d', ";"), ["a", "b;c", "d"])
        self.assertEqual(parse_line('"a,b";c', ";"), ["a,b", "c"])

    def test_empty_fields_kept(self):
        self.assertEqual(parse_line("a,,b"), ["a", "", "b"])
        self.assertEqual(parse_line(",a"), ["", "a"])

    def test_trailing_delimiter_gives_trailing_empty(self):
        self.assertEqual(parse_line("a,"), ["a", ""])
        self.assertEqual(parse_line("a,b,"), ["a", "b", ""])

    def test_line_of_only_a_delimiter(self):
        self.assertEqual(parse_line(","), ["", ""])
        self.assertEqual(parse_line(",,"), ["", "", ""])

    def test_quoted_empty_field(self):
        self.assertEqual(parse_line('""'), [""])
        self.assertEqual(parse_line('a,"",b'), ["a", "", "b"])
        self.assertEqual(parse_line('"",""'), ["", ""])

    def test_whitespace_preserved(self):
        self.assertEqual(parse_line(" a , b "), [" a ", " b "])
        self.assertEqual(parse_line("  "), ["  "])
        self.assertEqual(parse_line('"  a  ",b'), ["  a  ", "b"])

    def test_whitespace_delimiter(self):
        self.assertEqual(parse_line("a\tb\t", "\t"), ["a", "b", ""])
        self.assertEqual(parse_line('a "b c" d', " "), ["a", "b c", "d"])

    def test_quote_in_middle_of_unquoted_field(self):
        for line in ['ab"c', 'a,b"c,d', 'abc"', 'a"b"', 'x,y"']:
            with self.assertRaises(ParseError, msg=line):
                parse_line(line)

    def test_space_before_opening_quote_is_mid_field_quote(self):
        with self.assertRaises(ParseError):
            parse_line(' "a"')
        with self.assertRaises(ParseError):
            parse_line('x, "a"')

    def test_text_after_closing_quote(self):
        for line in ['"a"b', '"a" ,b', '"a",b "c"', '"a"x,b', '"a" ']:
            with self.assertRaises(ParseError, msg=line):
                parse_line(line)

    def test_unterminated_quote(self):
        for line in ['"abc', 'a,"b', '"', '"a""', '"a,b']:
            with self.assertRaises(ParseError, msg=line):
                parse_line(line)

    def test_invalid_delimiter_raises_value_error(self):
        for delimiter in ["", ",,", '"', "ab"]:
            with self.assertRaises(ValueError, msg=repr(delimiter)):
                parse_line("a,b", delimiter)

    def test_delimiter_checked_even_for_empty_line(self):
        with self.assertRaises(ValueError):
            parse_line("", '"')
        with self.assertRaises(ValueError):
            parse_line("", "ab")

    def test_invalid_delimiter_error_is_not_parse_error(self):
        with self.assertRaises(ValueError) as ctx:
            parse_line("a", "ab")
        self.assertNotIsInstance(ctx.exception, ParseError)


class FormatTests(unittest.TestCase):
    def test_quotes_only_when_needed(self):
        self.assertEqual(format_line(["a", "b c", "d"]), "a,b c,d")
        self.assertEqual(format_line(["", "x"]), ",x")
        self.assertEqual(format_line(["a;b"]), "a;b")

    def test_quotes_for_delimiter_and_quote(self):
        self.assertEqual(format_line(["a,b"]), '"a,b"')
        self.assertEqual(format_line(['say "hi"']), '"say ""hi"""')
        self.assertEqual(format_line(['"']), '""""')

    def test_quotes_for_leading_and_trailing_spaces(self):
        self.assertEqual(format_line([" a"]), '" a"')
        self.assertEqual(format_line(["a "]), '"a "')
        self.assertEqual(format_line([" "]), '" "')
        self.assertEqual(format_line(["a\t"]), "a\t")

    def test_other_delimiter(self):
        self.assertEqual(format_line(["a,b", "c;d"], ";"), 'a,b;"c;d"')
        self.assertEqual(format_line(["a b", "c"], " "), '"a b" c')

    def test_empty_field_list_raises(self):
        with self.assertRaises(ValueError):
            format_line([])

    def test_invalid_delimiter_raises(self):
        for delimiter in ["", '"', ",,"]:
            with self.assertRaises(ValueError, msg=repr(delimiter)):
                format_line(["a"], delimiter)


ROUND_TRIP = [
    [""], ["", ""], ["a"], ["a", "b"], ["a,b", "c"], ['"'], ['""'], ['a"b'], ['"a"', "b"],
    [" "], ["  ", " a", "b "], ["a,", ",a", ","], ['",'], ["\t", "x\ty"], ["", "a", ""],
    ["a;b", "c|d"], ["' \"'", ",\"\" ,"], ["é,ü", "日本"], ["a" * 50, ","],
]


class RoundTripTests(unittest.TestCase):
    def test_round_trip_default_delimiter(self):
        for fields in ROUND_TRIP:
            self.assertEqual(parse_line(format_line(fields)), fields, msg=fields)

    def test_round_trip_other_delimiters(self):
        for delimiter in [";", "|", "\t", " ", "x"]:
            for fields in ROUND_TRIP:
                line = format_line(fields, delimiter)
                self.assertEqual(parse_line(line, delimiter), fields, msg=(delimiter, fields))


if __name__ == "__main__":
    unittest.main()
