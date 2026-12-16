class ParseError(ValueError):
    pass


def _check_delimiter(delimiter):
    if len(delimiter) != 1 or delimiter == '"':
        raise ValueError("delimiter must be a single character other than a double quote")


def parse_line(line, delimiter=","):
    _check_delimiter(delimiter)
    fields = []
    i = 0
    n = len(line)
    while True:
        if i < n and line[i] == '"':
            i += 1
            value = []
            while True:
                if i >= n:
                    raise ParseError("unterminated quote")
                if line[i] == '"':
                    if i + 1 < n and line[i + 1] == '"':
                        value.append('"')
                        i += 2
                        continue
                    i += 1
                    break
                value.append(line[i])
                i += 1
            if i < n and line[i] != delimiter:
                raise ParseError("text after closing quote")
            fields.append("".join(value))
        else:
            end = line.find(delimiter, i)
            if end == -1:
                end = n
            text = line[i:end]
            if '"' in text:
                raise ParseError("quote inside unquoted field")
            fields.append(text)
            i = end
        if i >= n:
            return fields
        i += 1
        if i >= n:
            fields.append("")
            return fields


def format_line(fields, delimiter=","):
    _check_delimiter(delimiter)
    if not fields:
        raise ValueError("fields must not be empty")
    parts = []
    for field in fields:
        if delimiter in field or '"' in field or field.startswith(" ") or field.endswith(" "):
            field = '"' + field.replace('"', '""') + '"'
        parts.append(field)
    return delimiter.join(parts)
