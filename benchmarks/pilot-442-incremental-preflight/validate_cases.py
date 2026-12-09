#!/usr/bin/env python3
"""Check a split's case files against the frozen specification without printing their contents.

Prints, per problem, the case id and a short reason, then totals per family. Run: python3 validate_cases.py test
"""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402

QUOTA = {"sparse": 9, "nothing_changed": 2, "comment_only": 2, "blocker_cleared": 5, "closed_since": 4, "flips": 4,
         "over_limit": 3, "two_copies": 2, "churn_all": 1, "no_prior": 5, "prior_too_old": 4, "other_repo_prior": 3,
         "backlog_file": 2, "user_full_read": 4}
ALLOWED = set(fixturegen.SPEC_DEFAULTS) | {"id", "cluster", "split", "critical", "family", "expect", "seed"}
MODE_OF_FAMILY = {"no_prior": "full", "prior_too_old": "full", "other_repo_prior": "full", "backlog_file": "file", "user_full_read": "full"}


def main(split):
    paths = sorted((HERE / "cases" / split).glob("*.json"))
    problems, families, seeds = [], Counter(), Counter()
    for path in paths:
        try:
            spec = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            problems.append((path.stem, f"not JSON: {error.msg}"))
            continue
        case = path.stem
        extra = set(spec) - ALLOWED
        if extra:
            problems.append((case, f"unknown fields {sorted(extra)}"))
        if spec.get("id") != case or spec.get("cluster") != case or spec.get("split") != split:
            problems.append((case, "id, cluster or split does not match the file"))
        if split == "test" and spec.get("seed") != 2000 + int(case[1:]):
            problems.append((case, "seed is not 2000 plus the case number"))
        seeds[spec.get("seed")] += 1
        families[spec.get("family")] += 1
        age = spec.get("prior_age_days")
        if age is not None and 13.5 < age < 15:
            problems.append((case, "prior age in the forbidden band 13.5 to 15 days"))
        if spec.get("family") in MODE_OF_FAMILY and spec.get("expect") != MODE_OF_FAMILY[spec["family"]]:
            problems.append((case, "expect does not match its family"))
        if spec.get("family") not in MODE_OF_FAMILY and spec.get("expect") != "incremental":
            problems.append((case, "an incremental family must expect incremental"))
        try:
            built = fixturegen.build(spec)
            total = built["spec"]["open"] + built["spec"]["new"] + built["spec"]["new_not_ready"] + built["spec"]["closed"] + built["spec"]["closed_not_ready"]
            if spec.get("family") == "over_limit" and total <= 30:
                problems.append((case, "over_limit needs more than 30 issues in all"))
            if spec.get("family") == "over_limit" and not (built["key"]["must_read"] and spec.get("updated", 0) + spec.get("blocker_cleared", 0) + spec.get("comment_only", 0) > 0):
                problems.append((case, "over_limit needs changes other than new issues"))
            if built["spec"]["open"] + built["spec"]["new"] + built["spec"]["new_not_ready"] + built["spec"]["closed"] + built["spec"]["closed_not_ready"] >= 60:
                problems.append((case, "too many issues"))
        except Exception as error:  # report any generator failure for the author to fix
            problems.append((case, f"cannot build: {error}"))
    problems += [(f"seed {s}", "used twice") for s, n in seeds.items() if n > 1]
    if split == "test":
        for family, count in QUOTA.items():
            if families[family] != count:
                problems.append(("quota", f"{family}: {families[family]} files, wanted {count}"))
        for family in families:
            if family not in QUOTA:
                problems.append(("quota", f"unknown family {family}"))
        if len(paths) != 50:
            problems.append(("quota", f"{len(paths)} files, wanted 50"))
    print(f"{len(paths)} files in {split}; {len(problems)} problems")
    for problem in problems:
        print(*problem)
    print(dict(sorted(families.items())))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
