#!/usr/bin/env python3
"""Build the efficient-design experiment files for original to a, one per model, from the frozen draw.

`design.py write` writes design-sonnet.json and design-opus.json; `design.py check` fails when they differ from the frozen draw.
Arm "0" is `original`, arm "1" is `a`. Strata are merged so each holds enough cases for the control subsample.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 1202
MERGED = {("S1", "linux"): "hazards", ("S2", "macos"): "hazards", ("S4", "linux"): "caution", ("S3", "windows"): "windows",
          ("S4", "windows"): "windows", ("S5", "linux"): "plain", ("S5", "windows"): "plain"}
MODELS = {"sonnet": {"looks": [0.4, 0.7, 1.0], "subsample": None},
          "opus": {"looks": [1.0], "subsample": {"fraction": 0.5, "seed": SEED}}}


def draw():
    test = json.loads((HERE / "cases" / "test.json").read_text(encoding="utf-8"))["ids"]
    cases = []
    for case_id in test:
        case = json.loads((HERE / "cases" / "pool" / f"{case_id}.json").read_text(encoding="utf-8"))
        cases.append({"id": case_id, "stratum": MERGED[(case["stratum"], case["os"])]})
    gates = sorted(p.stem for p in (HERE / "cases" / "gate").glob("*.json"))
    return cases, gates


def designs():
    cases, gates = draw()
    config = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    out = {}
    for model, plan in MODELS.items():
        spec = {"model": model, "comparison": ["original", "a"], "seed": SEED, "edits": ["e1"], "cases": cases, "gate_cases": gates,
                "gate_trials": 2, "arms_per_case": 2, "control_fraction": 0.3, "looks": plan["looks"],
                "decision": {**config["decision"], "min_clusters": len(cases), "last_allowed_suite": False}}
        if plan["subsample"]:
            spec["subsample"] = plan["subsample"]
        out[model] = spec
    return out


def render(spec):
    return json.dumps(spec, indent=1, sort_keys=True) + "\n"


def main(argv):
    mode = argv[0] if argv else "check"
    stale = []
    for model, spec in designs().items():
        path = HERE / f"design-{model}.json"
        if mode == "write":
            path.write_text(render(spec), encoding="utf-8")
        elif not path.exists() or path.read_text(encoding="utf-8") != render(spec):
            stale.append(path.name)
    print("\n".join(f"{n} differs from the frozen draw" for n in stale) or f"design files {'written' if mode == 'write' else 'match the frozen draw'}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
