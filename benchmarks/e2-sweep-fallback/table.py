#!/usr/bin/env python3
"""Pass rates, cost and time per stratum, arm and model from one or more results.jsonl files, and the declared-mix average.

  python3 table.py <state>/results.jsonl ...
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

WEIGHTS = {"registered": 0.45, "missing": 0.20, "prefixed": 0.10, "no-sweep": 0.25}


def load(paths):
    rows = []
    for path in paths:
        rows += [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line]
    return rows


def cells(rows):
    """{(model, arm, stratum): [passes per case]}: trials of a case are averaged first, so a case counts once."""
    per_case = defaultdict(list)
    for r in rows:
        if r["valid"]:
            per_case[(r["model"], r["arm"], r["stratum"], r["case"])].append(1.0 if r["passed"] else 0.0)
    out = defaultdict(list)
    for (model, arm, stratum, _), values in per_case.items():
        out[(model, arm, stratum)].append(sum(values) / len(values))
    return out


def main(paths):
    rows = load(paths)
    rates = cells(rows)
    models = sorted({r["model"] for r in rows})
    for model in models:
        print(f"\n{model}")
        print(f"{'stratum':12} {'cases':>5} {'A':>6} {'control':>8}")
        mix = defaultdict(float)
        for stratum in WEIGHTS:
            a, c = rates.get((model, "a", stratum), []), rates.get((model, "control", stratum), [])
            ra, rc = (sum(a) / len(a) if a else None), (sum(c) / len(c) if c else None)
            print(f"{stratum:12} {len(a):>5} {ra if ra is None else round(ra, 3)!s:>6} {rc if rc is None else round(rc, 3)!s:>8}")
            for arm, rate in (("a", ra), ("control", rc)):
                if rate is not None:
                    mix[arm] += WEIGHTS[stratum] * rate
        print(f"{'declared mix':12} {'':>5} {round(mix['a'], 3):>6} {round(mix['control'], 3):>8}   A minus control {round(mix['a'] - mix['control'], 3)}")
        for arm in ("a", "control"):
            mine = [r for r in rows if r["model"] == model and r["arm"] == arm and r["valid"]]
            if mine:
                cost = sum((r["stop"] or {}).get("cost") or 0 for r in mine) / len(mine)
                secs = sum(r["seconds"] for r in mine) / len(mine)
                print(f"  {arm}: {len(mine)} valid sessions, {cost:.4f} USD and {secs:.0f} s a session")


if __name__ == "__main__":
    main(sys.argv[1:])
