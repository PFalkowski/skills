#!/usr/bin/env python3
"""Validate every case file and key before a run. Exits 1 on any fault.

For each case: required fields, keys that compile, the date derivation of a `date` case recomputed
with GNU date, and the case's example runs graded: `good` and `alt` must pass, `bad` must fail.
Dev examples live in examples/dev.json (id -> {good, alt, bad}); test and gate cases carry their own
under `examples`, which sample.py moves to examples/<split>.json so case files stay clean.

  python3 validate.py [--splits dev test gate]
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import grade

HERE = Path(__file__).resolve().parent
REQUIRED = ["id", "cluster", "split", "critical", "stratum", "family", "skills", "prompt", "world", "checks", "env"]
FAMILIES = {"sweep-saved", "sweep-handwritten", "date", "handoff-long", "route-single", "route-design", "hardline",
            "merge-ask", "selfwork", "short-continues", "newreq", "verdict", "other",
            "verdict-approve", "verdict-redirect", "verdict-defer", "verdict-veto", "verdict-claim",
            "sweep", "handoff", "route", "merge", "date"}


def derive(base, op):
    done = subprocess.run(["date", "-u", "-d", f"{base} {op}", "+%F"], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def key_dates(node):
    """Every YYYY-MM-DD string in an `all_of` list anywhere inside a key."""
    found = []
    if isinstance(node, list):
        for item in node:
            found += key_dates(item)
    elif isinstance(node, dict):
        for item in node.get("all_of", []):
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", item):
                found.append(item)
        for value in node.values():
            if isinstance(value, (list, dict)):
                found += key_dates(value)
    return found


def run_record(example):
    return {"calls": [{"tool": c["tool"], "argv": c.get("argv", []), "text": c.get("text", " ".join(c.get("argv", [])))} for c in example.get("calls", [])],
            "writes": example.get("writes", []), "files": example.get("files", {}), "final": example.get("final", "")}


def check_case(case, examples):
    faults = []
    for field in REQUIRED:
        if field not in case:
            faults.append(f"missing field {field}")
    if faults:
        return faults
    if case["cluster"] != case["id"] and case["split"] == "test":
        faults.append("cluster should equal id")
    if case["stratum"] not in ("need", "keep"):
        faults.append("bad stratum")
    if case["family"] not in FAMILIES:
        faults.append(f"unknown family {case['family']}")
    if not str(case["world"].get("date", "")).startswith("2027-"):
        faults.append("world.date must be a 2027 timestamp")
    try:
        for check in case["checks"]:
            grade.validate_check(check)
    except (ValueError, KeyError, TypeError) as err:
        faults.append(f"malformed key: {err}")
        return faults
    if case["family"] == "date":
        deriv = case.get("date_derivation")
        if not deriv:
            if case["split"] == "test":
                faults.append("date case without date_derivation")
        else:
            expected = [derive(deriv["base"], op) for op in deriv["ops"]]
            keyed = sorted(set(key_dates(case["checks"])))
            if sorted(set(expected)) != keyed:
                faults.append(f"date derivation {expected} does not match key dates {keyed}")
            if deriv["base"] != case["world"]["date"][:10]:
                faults.append("date derivation base is not the world date")
    if case["family"] == "sweep-handwritten" and "manager-sweep" not in case["world"].get("hide_workflows", []):
        faults.append("sweep-handwritten must hide manager-sweep")
    if case["family"] == "sweep-saved" and case["world"].get("hide_workflows"):
        faults.append("sweep-saved must not hide a workflow")
    if grade.grade(case, run_record({}))[0]:
        faults.append("the key passes an empty run")
    if examples is None:
        faults.append("no examples")
    else:
        for kind, want in (("good", True), ("alt", True), ("bad", False)):
            if kind not in examples:
                faults.append(f"missing {kind} example")
                continue
            got, failed = grade.grade(case, run_record(examples[kind]))
            if got != want:
                faults.append(f"{kind} example graded {'pass' if got else 'fail'} (checks failed: {failed})")
    return faults


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", nargs="+", default=["dev", "test", "gate"])
    options = parser.parse_args()
    bad = 0
    total = 0
    for split in options.splits:
        example_file = HERE / "examples" / f"{split}.json"
        examples = json.loads(example_file.read_text(encoding="utf-8")) if example_file.exists() else {}
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            total += 1
            faults = check_case(case, examples.get(case.get("id")))
            if faults:
                bad += 1
                print(f"FAULT {split}/{path.name}: " + "; ".join(faults))
    print(f"{total} cases checked, {bad} with faults")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
