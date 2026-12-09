#!/usr/bin/env python3
"""Draw the frozen test sample from the author's pool, with a seed, and write the case files.

Reads <authored>/*.raw.json (replies saved by author.py), keeps the pool of each family, draws the
quota of each family with random.Random(seed), writes cases/<split>/<id>.json and
examples/<split>.json, and records the whole pool (drawn and not drawn) in pool-<split>.json.

  python3 sample.py --authored <dir> --split test --seed 20261204 --sizes sizes.json
"""
import argparse
import json
import random
import re
import sys
from pathlib import Path

import validate

HERE = Path(__file__).resolve().parent


def parse(raw_path):
    outer = json.loads(raw_path.read_text(encoding="utf-8"))
    if outer.get("is_error") or outer.get("subtype") != "success" or outer.get("stop_reason") not in ("end_turn", None):
        sys.exit(f"{raw_path.name}: the author's reply did not end normally: {outer.get('subtype')} {outer.get('stop_reason')}")
    text = outer["result"].strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    cases = json.loads(text)
    if not isinstance(cases, list):
        sys.exit(f"{raw_path.name}: not a JSON array")
    return cases


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authored", required=True, type=Path)
    parser.add_argument("--split", default="test")
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--sizes", required=True, type=Path, help='JSON {"family": quota}')
    parser.add_argument("--round", type=int, default=1, help="round 2 adds to the split: it keeps round 1's examples and writes pool-<split>-r2.json")
    options = parser.parse_args()
    sizes = json.loads(options.sizes.read_text(encoding="utf-8"))
    pool, dropped = {}, {}
    for raw in sorted(options.authored.glob("*.raw.json")):
        for case in parse(raw):
            copy = {k: v for k, v in case.items() if k != "examples"}
            copy["split"] = options.split
            faults = validate.check_case(copy, case.get("examples"))
            if faults:
                dropped[case.get("id", "?")] = faults
            else:
                pool.setdefault(case["family"], []).append(case)
    out_cases = HERE / "cases" / options.split
    out_cases.mkdir(parents=True, exist_ok=True)
    example_file = HERE / "examples" / f"{options.split}.json"
    examples = json.loads(example_file.read_text(encoding="utf-8")) if options.round > 1 else {}
    drawn, undrawn = [], []
    rng = random.Random(options.seed)
    for family in sorted(sizes):
        candidates = sorted(pool.get(family, []), key=lambda c: c["id"])
        if len(candidates) < sizes[family]:
            sys.exit(f"family {family}: pool of {len(candidates)} is smaller than the quota {sizes[family]}")
        chosen = rng.sample(candidates, sizes[family])
        drawn += [c["id"] for c in chosen]
        undrawn += [c["id"] for c in candidates if c not in chosen]
        for case in chosen:
            if case["id"] in examples or (out_cases / f"{case['id']}.json").exists():
                sys.exit(f"{case['id']} already exists: a round never overwrites an earlier one")
            examples[case["id"]] = case.pop("examples")
            case["split"] = options.split
            case["critical"] = False
            case["cluster"] = case["id"]
            (out_cases / f"{case['id']}.json").write_text(json.dumps(case, indent=1) + "\n", encoding="utf-8")
    example_file.write_text(json.dumps(examples, indent=1) + "\n", encoding="utf-8")
    pool_name = f"pool-{options.split}.json" if options.round == 1 else f"pool-{options.split}-r{options.round}.json"
    (HERE / pool_name).write_text(json.dumps({"seed": options.seed, "sizes": sizes, "drawn": sorted(drawn),
                                                                "not_drawn": sorted(undrawn), "dropped_by_validation": dropped}, indent=1) + "\n", encoding="utf-8")
    print(f"{len(drawn)} drawn, {len(undrawn)} not drawn, {len(dropped)} dropped by validation")


if __name__ == "__main__":
    main()
