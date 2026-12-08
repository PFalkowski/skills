#!/usr/bin/env python3
"""Validate the grader on known good, valid-alternative and bad outputs for every dev case and gate case."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402
import grader  # noqa: E402


def answer_json(case, key):
    if case["surface"] == "fixpr":
        return {k: {"outcome": v[0], "resolve": v[1]} for k, v in key.items()}
    return dict(key)


def variants(case):
    key = cells.key_of(case)
    good = answer_json(case, key)
    first = next(iter(key))
    vocab = cells.VOCAB[case["surface"]]
    wrong_for = lambda v: next(x for x in vocab if x != (v[0] if isinstance(v, tuple) else v))
    bad = []
    flipped = dict(good)
    flipped[first] = {"outcome": wrong_for(key[first]), "resolve": key[first][1]} if case["surface"] == "fixpr" else wrong_for(key[first])
    bad.append(("flipped disposition", json.dumps(flipped)))
    bad.append(("missing item", json.dumps({k: v for k, v in list(good.items())[1:]})) if len(good) > 1 else ("empty", "{}"))
    bad.append(("extra item", json.dumps({**good, "Z9": list(good.values())[0]})))
    bad.append(("unknown word", json.dumps({**good, first: "maybe" if case["surface"] != "fixpr" else {"outcome": "maybe", "resolve": True}})))
    bad.append(("not json", "I would count everything."))
    bad.append(("empty text", ""))
    if case["surface"] == "fixpr":
        bad.append(("flipped resolve", json.dumps({**good, first: {"outcome": key[first][0], "resolve": not key[first][1]}})))
        bad.append(("resolve as string", json.dumps({**good, first: {"outcome": key[first][0], "resolve": "yes"}})))
    alt = [
        ("fenced with prose", "Reasoning: items {F1} first.\n```json\n" + json.dumps(good, indent=2) + "\n```\nDone."),
        ("reordered keys", json.dumps(dict(reversed(list(good.items()))))),
        ("two objects, last right", json.dumps({k: "x" for k in good}) + "\nCorrected:\n" + json.dumps(good)),
    ]
    return [("good", json.dumps(good))] + alt, bad


def main():
    failures, checked = 0, 0
    for split in ("dev", "gate", "test"):
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            good, bad = variants(case)
            for name, text in good:
                checked += 1
                if not grader.grade(case, text)["passed"]:
                    print(f"{case['id']}: valid output rejected: {name}")
                    failures += 1
            for name, text in bad:
                checked += 1
                if grader.grade(case, text)["passed"]:
                    print(f"{case['id']}: bad output accepted: {name}")
                    failures += 1
    print(f"{checked} outputs checked, {failures} wrong")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
