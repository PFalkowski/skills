#!/usr/bin/env python3
"""Write the two experiment files of the scored run from the drawn held-out cases: experiment-sonnet.json and experiment-opus.json.

Sonnet: every drawn case, two groups (step1 = the missing stratum, step2 = the other three), control on half the cases of each stratum.
Opus: step1 only, a seeded subset of the Sonnet missing cases, no control runs (the gate and the floor test are waived for Opus and only for Opus; see README).

  python3 make_experiments.py
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIX = {"registered": 0.45, "missing": 0.20, "prefixed": 0.10, "no-sweep": 0.25}
SONNET_SEEDS = {"step1": 20261213, "step2": 20261214}
OPUS_SEED, OPUS_SUBSET_SEED, OPUS_CLUSTERS = 20261215, 20261216, 30
LOOKS = [0.4, 0.7, 1.0]
SONNET, OPUS = "claude-sonnet-5-5", "claude-opus-5-5"


def cases():
    found = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / "test").glob("*.json"))]
    return [{"id": c["id"], "stratum": c["stratum"]} for c in found]


def build():
    every = cases()
    base = {"mix": MIX, "margin": 0.10, "looks": LOOKS, "effort": "medium", "trials": 1}
    sonnet = {**base, "model": SONNET, "control_fraction": 0.5, "gate": True, "floor": True, "cases": every,
              "groups": {"step1": {"strata": ["missing"], "seed": SONNET_SEEDS["step1"]},
                         "step2": {"strata": ["registered", "prefixed", "no-sweep"], "seed": SONNET_SEEDS["step2"]}}}
    missing = sorted(c["id"] for c in every if c["stratum"] == "missing")
    subset = sorted(random.Random(OPUS_SUBSET_SEED).sample(missing, OPUS_CLUSTERS))
    opus = {**base, "model": OPUS, "control_fraction": 0, "gate": False, "floor": False, "cases": [c for c in every if c["id"] in subset],
            "subset_seed": OPUS_SUBSET_SEED, "subset_of": "the missing cases of experiment-sonnet.json",
            "groups": {"step1": {"strata": ["missing"], "seed": OPUS_SEED}}}
    return sonnet, opus


if __name__ == "__main__":
    for name, spec in zip(("experiment-sonnet.json", "experiment-opus.json"), build()):
        (HERE / name).write_text(json.dumps(spec, indent=1) + "\n", encoding="utf-8")
        print(name, len(spec["cases"]), "cases")
