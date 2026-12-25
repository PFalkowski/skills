import re

from .version import InvalidVersion, compare_parsed, parse

_XRANGE = re.compile(r"(0|[1-9][0-9]*)\.(?:(0|[1-9][0-9]*)\.)?[xX*]")
_OPS = (">=", "<=", ">", "<", "=")
_TESTS = {
    ">": lambda c: c > 0,
    ">=": lambda c: c >= 0,
    "<": lambda c: c < 0,
    "<=": lambda c: c <= 0,
    "=": lambda c: c == 0,
}


def _bound(op, major, minor, patch):
    return (op, (major, minor, patch, ()))


def _comparators(token):
    if token in ("*", "x", "X"):
        return [_bound(">=", 0, 0, 0)]
    if token[0] in "^~":
        v = parse(token[1:])
        major, minor, patch = v[:3]
        if token[0] == "~":
            upper = _bound("<", major, minor + 1, 0)
        elif major > 0:
            upper = _bound("<", major + 1, 0, 0)
        elif minor > 0:
            upper = _bound("<", 0, minor + 1, 0)
        else:
            upper = _bound("<", 0, 0, patch + 1)
        return [(">=", v), upper]
    for op in _OPS:
        if token.startswith(op):
            return [(op, parse(token[len(op):]))]
    match = _XRANGE.fullmatch(token)
    if match:
        major = int(match.group(1))
        if match.group(2) is None:
            return [_bound(">=", major, 0, 0), _bound("<", major + 1, 0, 0)]
        minor = int(match.group(2))
        return [_bound(">=", major, minor, 0), _bound("<", major, minor + 1, 0)]
    return [("=", parse(token))]


def _alternative(text):
    tokens = text.split()
    if not tokens:
        raise InvalidVersion("empty range or alternative")
    comparators = []
    for token in tokens:
        comparators.extend(_comparators(token))
    return comparators


def _matches(version, comparators):
    if not all(_TESTS[op](compare_parsed(version, bound)) for op, bound in comparators):
        return False
    if version[3]:
        return any(bound[3] and bound[:3] == version[:3] for _, bound in comparators)
    return True


def satisfies(version, range_):
    parsed = parse(version)
    if not isinstance(range_, str):
        raise InvalidVersion("range must be a string")
    alternatives = [_alternative(part) for part in range_.split("||")]
    return any(_matches(parsed, alt) for alt in alternatives)
