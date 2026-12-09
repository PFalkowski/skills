#!/usr/bin/env python3
"""Grade the saved rows of a run again with the current keys and say which verdicts change (a check of the keys on real runs, and of a key edit).

  python3 regrade.py <state>/results.jsonl ...
"""
import json
import sys
from pathlib import Path

import grade

HERE = Path(__file__).resolve().parent


def main(paths):
    changed = total = 0
    for path in paths:
        for line in Path(path).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            case = json.loads((HERE / "cases" / row["split"] / f"{row['case']}.json").read_text(encoding="utf-8"))
            run = {"calls": row["calls"], "writes": row["writes"], "files": row["files"], "final": row["final"]}
            passed, failed = grade.grade(case, run)
            total += 1
            if passed != row["passed"]:
                changed += 1
                print(f"{row['case']} {row['arm']} t{row['trial']}: recorded {row['passed']}, now {passed} {failed}")
    print(f"{total} rows regraded, {changed} changed")


if __name__ == "__main__":
    main(sys.argv[1:])
