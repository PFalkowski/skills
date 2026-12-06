"""Print the control and arm A results per development case for a pilot run (ids and counts only, never arm B)."""
import glob, json, os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
state = Path(os.environ.get("MPB_STATE", "~/.agent-state/skills/benchmark-skill/memory-palace-batch")).expanduser()
run = sys.argv[1]
cases = {c["id"]: c for c in (json.load(open(f)) for f in sorted(glob.glob(str(HERE / "cases" / "dev" / "*.json"))))}
totals = {}
for cid, case in cases.items():
    row = {}
    for arm in ("control", "a"):
        marks = ""
        for t in (0, 1):
            p = state / "runs" / run / arm / f"{cid}.{t}.json"
            if not p.exists():
                marks += "?"
                continue
            d = json.load(open(p))
            marks += "I" if d["invalid"] else ("P" if d["grade"]["passed"] else "F")
        row[arm] = marks
        totals.setdefault((case["stratum"], arm), []).append(marks == "PP")
    print(cid, case["stratum"], case["claim"], "ctrl", row["control"], "A", row["a"])
for (stratum, arm), v in sorted(totals.items()):
    print(stratum, arm, f"{sum(v)}/{len(v)}")
