class ParseError(ValueError):
    pass


def parse_line(line, delimiter=","):
    return line.split(delimiter)


def format_line(fields, delimiter=","):
    return delimiter.join(fields)
