# csvlite

Parse and format one line of delimited text, using a subset of RFC 4180.

```python
from csvlite import parse_line, format_line, ParseError
```

A line is one logical line: it never contains a newline, and the functions need not handle one.

## parse_line(line, delimiter=",") -> list[str]

1. The delimiter must be a single character other than the double quote. Otherwise `parse_line` raises `ValueError`. This is checked for every call, including for an empty line.
2. The line is split into fields at each delimiter that is not inside a quoted field.
3. A field may be quoted: it then starts with a double quote and ends with the next double quote that is not part of a doubled pair. The quotes are not part of the value.
4. Inside a quoted field the delimiter is an ordinary character, and two double quotes in a row (`""`) stand for one literal double quote.
5. An empty line gives `[""]`: one empty field.
6. Empty fields are kept. `"a,,b"` gives `["a", "", "b"]`, and a trailing delimiter gives a trailing empty field: `"a,"` gives `["a", ""]`. A line that is only a delimiter gives two empty fields.
7. A quoted empty field (`""` with nothing between the quotes) gives `""`.
8. Whitespace around fields is preserved: it is never stripped. `" a , b "` gives `[" a ", " b "]`.
9. A double quote that appears anywhere in an unquoted field raises `ParseError`. A field is unquoted when its first character is not a double quote, so a space before a double quote makes that quote a mid-field quote: `' "a"'` raises `ParseError`.
10. In a quoted field, any text between the closing quote and the next delimiter (or the end of the line) raises `ParseError`. That includes spaces: `'"a" ,b'` raises `ParseError`.
11. A quoted field that is never closed raises `ParseError`.
12. `ParseError` is a subclass of `ValueError`.

## format_line(fields, delimiter=",") -> str

13. The delimiter must be valid as in rule 1, and `fields` must not be empty. Otherwise `format_line` raises `ValueError`.
14. Fields are joined with the delimiter.
15. A field is written in quotes only when it contains the delimiter, a double quote, or starts or ends with a space. Any other field, including an empty one, is written as is.
16. Inside a quoted field every double quote is doubled.
17. For any non-empty list of strings without newlines and any valid delimiter, `parse_line(format_line(fields, d), d) == fields`.
