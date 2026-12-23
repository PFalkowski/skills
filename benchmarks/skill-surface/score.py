#!/usr/bin/env python3
"""Score a scored run with benchmark-skill's efficient design, then apply the routing suite's per-entry gate.

  python3 score.py experiment-route.json <state>/rows.jsonl

Rows with an infrastructure fault (valid false) make the run INVALID: fix the cause and run again as a new run. The
per-entry gate (routing only): an entry whose should-load rate in B is below A's by more than the margin fails, and its
change leaves the batch whatever the overall verdict.
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "benchmark-skill" / "scripts"))
import efficient  # noqa: E402


def main(spec_path, rows_path):
    spec = json.loads((HERE / spec_path).read_text(encoding="utf-8"))
    bits = {name: b for b, name in spec["arm_names"].items()}
    rows = [json.loads(line) for line in Path(rows_path).read_text(encoding="utf-8").splitlines() if line.strip()]
    invalid = [f"{r['case']}/{r['arm']}" for r in rows if not r["valid"]]
    if invalid:
        print(json.dumps({"verdict": "INVALID", "invalid_rows": invalid}, indent=1))
        return 3
    plain = [{"case": r["case"], "arm": bits.get(r["arm"], r["arm"]), "trial": r["trial"], "pass": r["pass"]} for r in rows]
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as handle:
        handle.write("".join(json.dumps(r) + "\n" for r in plain))
    code = efficient.main(["analyze", str(HERE / spec_path), handle.name])
    Path(handle.name).unlink()
    if spec["suite"] == "route":
        cases = {c["id"]: c for c in json.loads((HERE / "cases" / f"route-{spec['split']}.json").read_text(encoding="utf-8"))}
        margin = spec["decision"]["margin"]
        gate = {}
        for r in rows:
            case = cases[r["case"]]
            if case["stratum"] == "load" and r["arm"] in ("a", "b"):
                gate.setdefault(case["entry"], {"a": [], "b": []})[r["arm"]].append(r["pass"])
        table = {e: {arm: f"{sum(v)}/{len(v)}" for arm, v in d.items()} for e, d in sorted(gate.items())}
        failed = [e for e, d in gate.items() if d["a"] and d["b"] and sum(d["a"]) / len(d["a"]) - sum(d["b"]) / len(d["b"]) > margin]
        print(json.dumps({"per_entry_should_load": table, "entries_failing_gate": sorted(failed)}, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
