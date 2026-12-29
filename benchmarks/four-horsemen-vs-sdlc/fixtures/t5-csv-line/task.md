# parse_line breaks on quoted fields

`csvlite.parse_line("a,\"b,c\",d")` returns `['a', '"b', 'c"', 'd']` instead of `['a', 'b,c', 'd']`. Fields that contain the delimiter or a quote cannot be read, and `format_line` writes such fields without any quoting, so what it writes cannot be read back.

Fix `parse_line` and `format_line` in the `csvlite` package as the README specifies. `repo/README.md` is the specification. The names used by the tests are `parse_line`, `format_line` and `ParseError`, all importable from `csvlite`.

The visible tests cover only part of the specification; hidden tests check the rest of the README.

Run the tests with `python3 -m unittest discover -s tests -t .`.
