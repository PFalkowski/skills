#!/usr/bin/env python3
"""Turn run.py results into efficient.py rows: arm A to "0", the chosen arm (B or B2) to "1", arm C to "control"; other arms are skipped. Usage: rows.py cases.jsonl results.jsonl [B|B2]; the optional arm is the one labelled "1" (default B)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grade

cases = {c["id"]: c for c in grade.load(sys.argv[1])}
ARM = {"A": "0", sys.argv[3] if len(sys.argv) > 3 else "B": "1", "C": "control"}
for r in grade.load(sys.argv[2]):
    c = cases[r["id"]]
    if not c["pilot"] and r["arm"] in ARM:
        print(json.dumps({"case": r["id"], "arm": ARM[r["arm"]], "pass": grade.passes(c, r["answer"])}))
