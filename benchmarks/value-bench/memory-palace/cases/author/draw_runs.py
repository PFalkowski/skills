"""Draws the case lists of the two declared scored runs from the sealed test-L3 split: suite 1 and the production run, with no
case in both. At scale 10 each list holds every target record once before it repeats one, so its clusters are the 10 records."""
import json
import random
import sys
from pathlib import Path

SUITE_PER_SCALE = 40
PRODUCTION_PER_SCALE = {10: 10, 100: 31, 1000: 30, 10000: 30}


def one_per_target(rng, cases):
    groups = {}
    for case in cases:
        groups.setdefault(case["t"]["i"], []).append(case)
    return [rng.choice(groups[target]) for target in sorted(groups)]


def draw(cases, seed):
    rng = random.Random(f"{seed}-declared-runs")
    suite, production = [], []
    for scale in sorted(PRODUCTION_PER_SCALE):
        left = sorted((c for c in cases if c["scale"] == scale), key=lambda c: c["id"])
        taken = one_per_target(rng, left) if scale == 10 else rng.sample(left, PRODUCTION_PER_SCALE[scale])
        production += taken
        left = [c for c in left if c not in taken]
        head = one_per_target(rng, left) if scale == 10 else []
        left = [c for c in left if c not in head]
        suite += head + rng.sample(left, SUITE_PER_SCALE - len(head))
    return {"suite": sorted(c["id"] for c in suite), "production": sorted(c["id"] for c in production)}


if __name__ == "__main__":
    split = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["test-L3"]
    print(json.dumps(draw(split, int(sys.argv[2]))))
