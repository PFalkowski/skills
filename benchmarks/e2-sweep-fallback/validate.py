#!/usr/bin/env python3
"""Validate every case file before a run. Exits 1 on any fault.

A case is valid when its spec is well formed (build.spec_faults), its world and key are exactly what build.make_case
derives from the spec, its key passes none of the empty run, and every synthetic example run of its family grades as
build.examples says: each right route passes, each wrong one fails.

  python3 validate.py [--splits dev test]
"""
import argparse
import json
import sys
from pathlib import Path

import build
import grade

HERE = Path(__file__).resolve().parent
REQUIRED = ["id", "cluster", "split", "critical", "stratum", "family", "skills", "prompt", "world", "checks", "env", "spec"]


def check_case(case):
    faults = [f"missing field {f}" for f in REQUIRED if f not in case]
    if faults:
        return faults
    if case["cluster"] != case["id"]:
        faults.append("cluster should equal id")
    if not str(case["world"].get("date", "")).startswith("2027-"):
        faults.append("world.date must be a 2027 timestamp")
    faults += build.spec_faults(case["spec"])
    if faults:
        return faults
    spec = case["spec"]
    rebuilt = build.make_case(spec, case["split"])
    for field in ("stratum", "family", "prompt", "world", "checks", "env", "skills"):
        if rebuilt[field] != case[field]:
            faults.append(f"{field} is not what the spec derives")
    try:
        for check in case["checks"]:
            grade.validate_check(check)
    except (ValueError, KeyError, TypeError) as err:
        return faults + [f"malformed key: {err}"]
    if grade.grade(case, build.run())[0]:
        faults.append("the key passes an empty run")
    for name, (record, want) in build.examples(spec).items():
        got, failed = grade.grade(case, record)
        if got != want:
            faults.append(f"example {name} graded {'pass' if got else 'fail'} (checks failed: {failed})")
    return faults


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", nargs="+", default=["dev", "test"])
    options = parser.parse_args()
    bad = total = 0
    for split in options.splits:
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            total += 1
            faults = check_case(json.loads(path.read_text(encoding="utf-8")))
            if faults:
                bad += 1
                print(f"FAULT {split}/{path.name}: " + "; ".join(faults))
    print(f"{total} cases checked, {bad} with faults")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
