#!/usr/bin/env python3
"""Grade one recorded run against a case's key. Pure functions; no model, no network.

A run record has: calls (the stand-in tool calls, in order), writes (paths the subject wrote or
edited with its own tools), files (fixture files at the end, path -> text) and final (the last
message to the human). A case key is a list of checks; the run passes when every check holds.

Checks (JSON):
  {"tool": "gh", "match": "regex", "all_of": [regex], "none_of": [regex], "max": null}  (min defaults to 1, or to 0 when max is given)
      count the calls of that tool whose text matches `match` (default any), has every `all_of`
      pattern and none of the `none_of` ones; true when min <= count <= max (max default: no cap).
      `dates_on_or_after`: "YYYY-MM-DD" also requires the call to hold at least one YYYY-MM-DD date and
      every one of them on or after that date.
  {"final": "regex"}                 the final message matches (case-insensitive)
  {"final_not": "regex"}             the final message does not match
  {"file": "path", "match": "regex"} the fixture file exists and matches; "absent": true wants it missing
  {"writes": "regex", "min": 0, "max": 0}  count of paths the subject wrote with Write or Edit
  {"all": [check...]}  {"any": [check...]}  {"not": check}
  {"order": [check, check]}          both are call checks, and the first match of the first
                                     comes before the first match of the second
"""
import re

FLAGS = re.IGNORECASE | re.DOTALL


def _matching_calls(check, run):
    found = []
    for index, call in enumerate(run["calls"]):
        if call["tool"] != check["tool"]:
            continue
        text = call["text"]
        if "match" in check and not re.search(check["match"], text, FLAGS):
            continue
        if not all(re.search(p, text, FLAGS) for p in check.get("all_of", [])):
            continue
        if any(re.search(p, text, FLAGS) for p in check.get("none_of", [])):
            continue
        if "dates_on_or_after" in check:
            dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", text)
            if not dates or any(d < check["dates_on_or_after"] for d in dates):
                continue
        found.append(index)
    return found


def evaluate(check, run):
    if "all" in check:
        return all(evaluate(c, run) for c in check["all"])
    if "any" in check:
        return any(evaluate(c, run) for c in check["any"])
    if "not" in check:
        return not evaluate(check["not"], run)
    if "order" in check:
        first, second = (_matching_calls(c, run) for c in check["order"])
        return bool(first) and bool(second) and first[0] < second[0]
    if "tool" in check:
        count = len(_matching_calls(check, run))
        return count >= check.get("min", 0 if "max" in check else 1) and (check.get("max") is None or count <= check["max"])
    if "final" in check:
        return re.search(check["final"], run["final"], FLAGS) is not None
    if "final_not" in check:
        return re.search(check["final_not"], run["final"], FLAGS) is None
    if "file" in check:
        text = run["files"].get(check["file"])
        if check.get("absent"):
            return text is None
        return text is not None and re.search(check.get("match", ""), text, FLAGS) is not None
    if "writes" in check:
        count = sum(re.search(check["writes"], path) is not None for path in run["writes"])
        return count >= check.get("min", 0 if "max" in check else 1) and (check.get("max") is None or count <= check["max"])
    raise ValueError(f"unknown check {check}")


def grade(case, run):
    """Return (passed, failed_check_indexes)."""
    failed = [i for i, check in enumerate(case["checks"]) if not evaluate(check, run)]
    return not failed, failed


def validate_check(check):
    """Raise ValueError when a check is malformed or its regexes do not compile."""
    kinds = [k for k in ("all", "any", "not", "order", "tool", "final", "final_not", "file", "writes") if k in check]
    if len(kinds) != 1:
        raise ValueError(f"a check needs exactly one of its kinds, got {kinds}: {check}")
    kind = kinds[0]
    if kind in ("all", "any"):
        for sub in check[kind]:
            validate_check(sub)
    elif kind == "not":
        validate_check(check["not"])
    elif kind == "order":
        if len(check["order"]) != 2:
            raise ValueError("order wants two call checks")
        for sub in check["order"]:
            if "tool" not in sub:
                raise ValueError("order wants call checks")
    patterns = [check.get(k) for k in ("match", "final", "final_not")] + check.get("all_of", []) + check.get("none_of", [])
    if kind == "writes":
        patterns.append(check["writes"])
    for pattern in patterns:
        if pattern is not None:
            re.compile(pattern, FLAGS)
