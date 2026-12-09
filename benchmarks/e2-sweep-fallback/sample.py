#!/usr/bin/env python3
"""Turn the authors' raw replies into held-out case files, retiring malformed ones by rule.

Reads <authored>/*.raw.json (saved by author.py). For each spec: the id is assigned here (t-<stratum code>-NN, counting up in batch order),
the case is derived by build.make_case, and validate.check_case must report no fault; a spec that fails is retired and listed with its faults
in pool-test.json; so is a spec that matches --forbid, and a spec whose repository name an earlier valid spec already used (cases are independent). Then each stratum's quota is drawn from its valid pool with random.Random(seed), and only the drawn cases are written.
A draw never overwrites an earlier case.

  python3 sample.py --authored <dir> --seed 20261209 --sizes '{"registered": 60, "missing": 60, "prefixed": 20, "no-sweep": 30}'
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

import build
import validate

HERE = Path(__file__).resolve().parent
CODE = {"registered": "reg", "missing": "mis", "prefixed": "pre", "no-sweep": "ns"}


def parse(raw_path):
    outer = json.loads(raw_path.read_text(encoding="utf-8"))
    if outer.get("is_error") or outer.get("subtype") != "success" or outer.get("stop_reason") not in ("end_turn", None):
        return None, f"the author's reply did not end normally: {outer.get('subtype')} {outer.get('stop_reason')}"
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", outer["result"].strip())
    try:
        specs = json.loads(text)
    except json.JSONDecodeError as err:
        return None, f"not JSON: {err}"
    return (specs, None) if isinstance(specs, list) else (None, "not a JSON array")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--authored", required=True, type=Path)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--sizes", required=True, help='JSON {"stratum": quota}')
    parser.add_argument("--cases-dir", type=Path, default=HERE / "cases" / "test", help="where the drawn case files go")
    parser.add_argument("--pool-file", type=Path, default=HERE / "pool-test.json", help="where the pool, the retirements and the seed are recorded")
    parser.add_argument("--forbid", help="a regex of words no public case may contain (kept out of the repository, given at run time; only its sha256 is recorded in the pool file); a matching spec is retired")
    options = parser.parse_args()
    sizes = json.loads(options.sizes)
    pool, retired, unreadable, counter, repos = {}, {}, {}, {}, {}
    for raw in sorted(options.authored.glob("*.raw.json")):
        specs, problem = parse(raw)
        if problem:
            unreadable[raw.name] = problem
            continue
        for spec in specs:
            stratum = spec.get("stratum") if isinstance(spec, dict) else None
            if stratum not in CODE:
                retired[f"{raw.name}#?"] = ["unknown stratum"]
                continue
            counter[stratum] = counter.get(stratum, 0) + 1
            spec["id"] = f"t-{CODE[stratum]}-{counter[stratum]:02d}"
            try:
                case = build.make_case(spec, "test")
                faults = validate.check_case(case)
            except (KeyError, TypeError, ValueError, AttributeError) as err:
                faults = [f"could not be built: {err!r}"]
            repo = spec.get("repo")
            if not faults and options.forbid and re.search(options.forbid, json.dumps(spec), re.IGNORECASE):
                faults = ["the spec contains a word the public repository must not carry"]
            if not faults and repo in repos:
                faults = [f"repository {repo} is already used by {repos[repo]}: two cases share no repository"]
            if faults:
                retired[spec["id"]] = faults
            else:
                repos[repo] = spec["id"]
                pool.setdefault(stratum, []).append(case)
    out = options.cases_dir
    out.mkdir(parents=True, exist_ok=True)
    rng, drawn, undrawn = random.Random(options.seed), [], []
    for stratum in sorted(sizes):
        candidates = sorted(pool.get(stratum, []), key=lambda c: c["id"])
        quota = min(sizes[stratum], len(candidates))
        if quota < sizes[stratum]:
            print(f"stratum {stratum}: only {len(candidates)} valid cases for a quota of {sizes[stratum]}", file=sys.stderr)
        chosen = rng.sample(candidates, quota)
        drawn += [c["id"] for c in chosen]
        undrawn += [c["id"] for c in candidates if c not in chosen]
        for case in chosen:
            path = out / f"{case['id']}.json"
            if path.exists():
                sys.exit(f"{case['id']} already exists: a draw never overwrites an earlier one")
            path.write_text(json.dumps(case, indent=1) + "\n", encoding="utf-8")
    record = {"seed": options.seed, "sizes": sizes, "drawn": sorted(drawn), "not_drawn": sorted(undrawn),
              "retired_by_validation": retired, "unreadable_replies": unreadable}
    if options.forbid:
        record["forbid_sha256"] = hashlib.sha256(options.forbid.encode("utf-8")).hexdigest()
    options.pool_file.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print(f"{len(drawn)} drawn, {len(undrawn)} valid but not drawn, {len(retired)} retired by validation, {len(unreadable)} unreadable replies")


if __name__ == "__main__":
    main()
