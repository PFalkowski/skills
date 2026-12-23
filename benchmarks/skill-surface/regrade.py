#!/usr/bin/env python3
"""Regrade a run's saved records with the current cases and grader, for development runs only.

  python3 regrade.py --suite route --split dev --state <dir>      # writes <dir>/rows-regraded.jsonl and prints a table
"""
import argparse
import json
from pathlib import Path

import grade
import run


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--suite", required=True)
    p.add_argument("--split", required=True, choices=["dev", "dev2", "dev3"])
    p.add_argument("--state", required=True, type=Path)
    options = p.parse_args()
    cases = {c["id"]: c for c in run.load_cases(options.suite, options.split)}
    out = []
    for line in (options.state / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        record = json.loads((options.state / "transcripts" / f"{row['case']}__{row['arm']}__{row['trial']}" / "record.json").read_text(encoding="utf-8"))
        verdict = grade.grade(options.suite, cases[row["case"]], record)
        out.append({**row, "pass": verdict["pass"], "why": verdict["why"], "picked": verdict.get("picked")})
    (options.state / "rows-regraded.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out), encoding="utf-8")
    for r in sorted(out, key=lambda r: (r["case"], r["arm"])):
        print(f"{r['case']:<20} {r['arm']:<8} {'PASS' if r['pass'] else 'fail'} {'' if r['valid'] else 'INVALID '}{r['why'][:100]}")


if __name__ == "__main__":
    main()
