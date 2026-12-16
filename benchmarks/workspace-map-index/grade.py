#!/usr/bin/env python3
"""Grade routing answers. Usage: python3 -I grade.py cases.jsonl results.jsonl [--pilot] [--all]
       python3 -I grade.py cases.jsonl --selftest

results.jsonl rows: {id, arm, answer, tokens, turns}. A case passes when some `expect` token is in the
answer and no `forbid` token is. Tokens match case-insensitively on whole tokens (no letter, digit,
underscore or hyphen touching either end); NONE matches only as the upper-case word. Several rows for one
(id, arm) are trials; trial k of arm A pairs with trial k of arm B. By default only scored cases
(pilot:false) are graded; --pilot grades only the pilot cases, --all both."""
import json
import re
import sys
from collections import defaultdict
from itertools import groupby


def has(token, answer):
    flags = 0 if token == "NONE" else re.I
    return re.search(rf"(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])", answer, flags) is not None


def passes(case, answer):
    return any(has(t, answer) for t in case["expect"]) and not any(has(t, answer) for t in case["forbid"])


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def selftest(cases):
    for c in cases:
        assert passes(c, c["expect"][0]), c["id"]
        assert passes(c, f"`{c['expect'][0]}`"), c["id"]
        assert not passes(c, ""), c["id"]
        for t in c["forbid"]:
            assert not passes(c, f"{c['expect'][0]} {t}"), (c["id"], t)
    print(f"selftest ok: {len(cases)} cases")


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    paths = [a for a in argv if not a.startswith("--")]
    cases = load(paths[0])
    if "--selftest" in flags:
        selftest(cases)
        return 0
    chosen = {c["id"]: c for c in cases if "--all" in flags or c["pilot"] == ("--pilot" in flags)}
    trials = defaultdict(lambda: defaultdict(list))
    for r in load(paths[1]):
        if r["id"] in chosen:
            trials[r["arm"]][r["id"]].append(r)
    arms = sorted(trials)
    result = {a: {(i, k): (passes(chosen[i], r["answer"]), r.get("tokens"), r.get("turns"))
                  for i, rs in trials[a].items() for k, r in enumerate(rs)} for a in arms}
    for a in arms:
        v = list(result[a].values())
        tok = [t for _, t, _ in v if t is not None]
        turns = [t for _, _, t in v if t is not None]
        line = f"arm {a}: pass {sum(p for p, _, _ in v)}/{len(v)} trials"
        if tok:
            line += f"  mean tokens {sum(tok) / len(tok):.0f}"
        if turns:
            line += f"  mean turns {sum(turns) / len(turns):.2f}"
        print(line)
        by_cat = defaultdict(lambda: [0, 0])
        for (i, _), (p, _, _) in result[a].items():
            by_cat[chosen[i]["category"]][0] += p
            by_cat[chosen[i]["category"]][1] += 1
        print("  " + "  ".join(f"{c} {p}/{n}" for c, (p, n) in sorted(by_cat.items())))
    if len(arms) >= 2:
        a, b = arms[:2]
        keys = sorted(set(result[a]) & set(result[b]))
        a_only = [k for k in keys if result[a][k][0] and not result[b][k][0]]
        b_only = [k for k in keys if result[b][k][0] and not result[a][k][0]]
        print(f"paired over {len(keys)}: both pass {sum(result[a][k][0] and result[b][k][0] for k in keys)}, "
              f"both fail {sum(not result[a][k][0] and not result[b][k][0] for k in keys)}, "
              f"only {a} {len(a_only)}, only {b} {len(b_only)}")
        print(f"only {a} passes: {[k[0] for k in a_only]}")
        print(f"only {b} passes: {[k[0] for k in b_only]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
