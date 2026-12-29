import re


class InvalidVersion(ValueError):
    pass


_ID = r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
_VERSION = re.compile(
    r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(%s(?:\.%s)*))?" % (_ID, _ID)
)


def parse(version):
    match = _VERSION.fullmatch(version) if isinstance(version, str) else None
    if match is None:
        raise InvalidVersion("invalid version: %r" % (version,))
    major, minor, patch, pre = match.groups()
    ids = tuple(int(i) if i.isdigit() else i for i in pre.split(".")) if pre else ()
    return int(major), int(minor), int(patch), ids


def _cmp(x, y):
    return (x > y) - (x < y)


def compare_parsed(a, b):
    result = _cmp(a[:3], b[:3])
    if result:
        return result
    pa, pb = a[3], b[3]
    if not pa or not pb:
        return _cmp(bool(pb), bool(pa))
    for x, y in zip(pa, pb):
        if x == y:
            continue
        x_num, y_num = isinstance(x, int), isinstance(y, int)
        if x_num != y_num:
            return -1 if x_num else 1
        return _cmp(x, y)
    return _cmp(len(pa), len(pb))


def compare(a, b):
    return compare_parsed(parse(a), parse(b))
