#!/usr/bin/env python3
"""Write the frozen experiment files of the routing suite from cases/route-test.json.

  python3 make_experiments.py
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DECISION = {"margin": 0.10, "alpha": 0.05, "min_clusters": 160, "quality_floor": 0.0, "ceiling_rate": 0.90, "futility": 0.05,
            "last_allowed_suite": True, "earlier_suite_effects": [], "sampling": "representative", "holdout_frozen": True,
            "grader_validated": True}


def main():
    cases = json.loads((HERE / "cases" / "route-test.json").read_text(encoding="utf-8"))
    base = {"suite": "route", "split": "test", "arm_names": {"0": "a", "1": "b"}, "edits": ["b"],
            "cases": [{"id": c["id"], "stratum": c["stratum"]} for c in cases], "gate_cases": [],
            "mix": {"load": 0.5, "avoid": 0.5}, "seed": 20261212, "control_fraction": 1.0, "decision": DECISION}
    sonnet = {**base, "model": "claude-sonnet-5-5", "looks": [0.4, 0.7, 1.0]}
    opus = {**base, "model": "claude-opus-5-5", "looks": [1.0]}
    for name, spec in (("experiment-route.json", sonnet), ("experiment-route-opus.json", opus)):
        (HERE / name).write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
        print(name, len(spec["cases"]))


if __name__ == "__main__":
    main()
