#!/usr/bin/env python3
"""Re-grade a run's records with the current keys and print pass counts per case and arm (pilot reading aid).

  python3 table.py --state <dir> [--splits dev]
"""
import argparse
import json
from pathlib import Path

import grade

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--splits", nargs="+", default=["dev"])
    options = parser.parse_args()
    cases = {}
    for split in options.splits:
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            cases[case["id"]] = case
    cells = {}
    for line in (options.state.expanduser() / "results.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["case"] not in cases:
            continue
        run = {"calls": r["calls"], "writes": r["writes"], "files": r["files"], "final": r["final"]}
        ok = r["valid"] and grade.grade(cases[r["case"]], run)[0]
        cells.setdefault((r["case"], r["arm"]), []).append((ok, r["valid"]))
    arms = sorted({a for _, a in cells})
    print(f"{'case':24}" + "".join(f"{a:>10}" for a in arms))
    totals = {a: [0, 0] for a in arms}
    for cid in sorted(cases):
        row = f"{cid:24}"
        for a in arms:
            v = cells.get((cid, a), [])
            row += f"{sum(o for o, _ in v)}/{len(v)}{'!' if any(not x for _, x in v) else ''}".rjust(10)
            if v:
                totals[a][0] += all(o for o, _ in v)
                totals[a][1] += 1
        print(row)
    print("clusters passing all trials: " + ", ".join(f"{a} {t[0]}/{t[1]}" for a, t in totals.items()))


if __name__ == "__main__":
    main()
