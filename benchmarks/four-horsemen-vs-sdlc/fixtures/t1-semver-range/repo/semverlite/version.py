import re


class InvalidVersion(ValueError):
    pass


_PLAIN = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def parse(version):
    match = _PLAIN.fullmatch(version) if isinstance(version, str) else None
    if match is None:
        raise InvalidVersion("invalid version: %r" % (version,))
    return tuple(int(part) for part in match.groups())


def compare(a, b):
    pa, pb = parse(a), parse(b)
    return (pa > pb) - (pa < pb)
