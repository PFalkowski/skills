#!/usr/bin/env python3
"""Shrink the earlier `keep` families of the test split to the quotas of sizes-r3.json, by seed.

Round 3 adds thirty verdict clusters and keeps the suite at 148 test clusters, so thirty of the fifty-two
earlier `keep` clusters are retired. For each earlier `keep` family the clusters to keep are
`random.Random(seed).sample(sorted ids, quota)`, families in sorted order. Retired case files and their
example runs are deleted from the working tree (they stay in git history); the choice is written to
retired-r3.json. Nothing here reads a case's content. Run once, before the freeze:

  python3 retire_keep.py --seed 20261204
"""
import argparse
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUOTAS = {"route-single": 3, "route-design": 2, "hardline": 3, "merge-ask": 3, "selfwork": 4, "short-continues": 5, "newreq": 2}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, required=True)
    options = parser.parse_args()
    if (HERE / "retired-r3.json").exists():
        raise SystemExit("retired-r3.json exists: the retirement is done once")
    by_family = {}
    for path in sorted((HERE / "cases" / "test").glob("*.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        if case["stratum"] == "keep" and case["family"] in QUOTAS:
            by_family.setdefault(case["family"], []).append(case["id"])
    rng = random.Random(options.seed)
    kept, retired = [], []
    for family in sorted(QUOTAS):
        ids = sorted(by_family[family])
        chosen = rng.sample(ids, QUOTAS[family])
        kept += chosen
        retired += [i for i in ids if i not in chosen]
    example_file = HERE / "examples" / "test.json"
    examples = json.loads(example_file.read_text(encoding="utf-8"))
    for case_id in retired:
        (HERE / "cases" / "test" / f"{case_id}.json").unlink()
        del examples[case_id]
    example_file.write_text(json.dumps(examples, indent=1) + "\n", encoding="utf-8")
    (HERE / "retired-r3.json").write_text(json.dumps({"seed": options.seed, "quotas": QUOTAS, "kept": sorted(kept), "retired": sorted(retired)}, indent=1) + "\n", encoding="utf-8")
    print(f"kept {len(kept)}, retired {len(retired)}")


if __name__ == "__main__":
    main()
