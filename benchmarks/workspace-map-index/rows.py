#!/usr/bin/env python3
"""Turn run.py results into efficient.py rows: arm A to "0", arm B to "1", arm C to "control". Usage: rows.py cases.jsonl results.jsonl"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade

cases = {c["id"]: c for c in grade.load(sys.argv[1])}
ARM = {"A": "0", "B": "1", "C": "control"}
for r in grade.load(sys.argv[2]):
    c = cases[r["id"]]
    if not c["pilot"]:
        print(json.dumps({"case": r["id"], "arm": ARM[r["arm"]], "pass": grade.passes(c, r["answer"])}))
