#!/usr/bin/env python3
"""Closes the calibration and declares the scored runs: `declare.py --pool first --level L2 --model claude-haiku-5-5
--version-b COMMIT --a-passed 12 --none-passed 0 --of 30 --b-start-text PHRASE`. The pool is one no version B was declared on yet. It
pins version B by commit and content hash, takes the whole test split of the level for the suite and a seeded draw of 101 cases for the
production model, and sets the budget. It runs no session. Freeze and commit after it."""
import argparse
import json
import math
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adapter  # noqa: E402

WORKERS = {"suite": 12, "production": 8}


def git(*args):
    return subprocess.run(["git", "-C", str(adapter.REPO), *args], capture_output=True, text=True, check=True).stdout.strip()


def rate_problems(plan, passed, none, of, departure):
    band, margin, ceiling = plan["calibration"]["band"], plan["stage2"]["margin"], plan["stage2"]["ceiling"]
    rate, problems = passed / of, []
    if not margin < rate < ceiling:
        problems.append(f"version A passes {rate:.2f}, at the floor or the ceiling: take another level")
    if rate - none / of <= margin:
        problems.append("version A does not beat no memory by more than the margin")
    if not band[0] <= rate <= band[1] and not departure:
        problems.append(f"version A passes {rate:.2f}, outside {band}: name the reason with --departure")
    return problems


def spent_pools(plan):
    return {*plan["spent_pools"], *([] if plan["calibration"]["open"] else [plan["pool"]])}


def pool_problems(plan, pool):
    return [f"the {pool} pool has a declared version B already: a revised version needs a fresh pool"] if pool in spent_pools(plan) else []


def draw_production(cases, seed, per_scale):
    rng = random.Random(f"{seed}-production")
    chosen = [c["id"] for scale, count in per_scale.items() for c in rng.sample([c for c in cases if c["scale"] == int(scale)], count)]
    return sorted(chosen)


def run_entry(plan, model, name, arms, workloads, direct):
    production, caps = name == "production", plan["calibration"]["models"][model]
    width = max(sum(a in c["arms"] for a in arms) for c in workloads)
    in_flight = max(1, WORKERS[name] // width) * width * 5 * (caps["cap_usd"] + caps["headroom_usd"])
    return {"name": name, "production": production, "suites": 1, "min_clusters": 1 if production else plan["stage2"]["min_clusters"], "arms": arms,
            "session_cap_usd": caps["cap_usd"], "session_headroom_usd": caps["headroom_usd"], "workers": WORKERS[name],
            "max_in_flight_usd": math.ceil(in_flight), "cases": sorted(c["id"] for c in [*workloads, *direct])}


def projected(plan, model, entry, cases):
    rates, share = plan["stage2"]["projection"]["per_workload_usd"][model], plan["stage2"]["projection"]["direct_share"]
    arm_cost = lambda arm: rates["palace" if arm in adapter.PALACE_ARMS else arm]  # noqa: E731
    return sum(arm_cost(a) * (share if c["kind"] == "direct" else 1) for c in cases if c["id"] in entry["cases"] for a in entry["arms"] if a in c["arms"])


def declare(plan, level, model, version_b, cases, result, pool):
    """Of the plan as it stands: an earlier declaration's budget stays in the total, because the ledger still holds what it spent."""
    stage, split = plan["stage2"], cases[f"test-{level}"]
    workloads, direct = [c for c in split if c["kind"] == "workload"], [c for c in split if c["kind"] == "direct"]
    runs = {model: run_entry(plan, model, "suite", list(adapter.STAGE2_ARMS), workloads, direct)}
    if model != stage["production_model"]:
        drawn = set(draw_production(workloads, stage["draw"]["seed"], stage["draw"]["production_per_scale"]))
        runs[stage["production_model"]] = run_entry(plan, stage["production_model"], "production", ["palace-a", "palace-b", *adapter.DIRECT_ARMS],
                                                    [c for c in workloads if c["id"] in drawn], direct)
    cost = {m: round(projected(plan, m, entry, split), 2) for m, entry in runs.items()}
    allowed = math.ceil(sum(cost.values()) * stage["projection"]["safety"])
    plan.update(pool=pool, spent_pools=sorted({*spent_pools(plan), pool}))
    plan["versions"]["b"], plan["calibration"] = version_b, {**plan["calibration"], "open": False, "result": result}
    stage.update(model=model, runs=runs, declared={**stage["declared"], "split": f"test-{level}", "level": level})
    stage["projection"]["runs_usd"] = cost
    stage["budget"].update(total_usd=stage["budget"]["total_usd"] + allowed, stage2_usd=stage["budget"]["stage2_usd"] + allowed)
    return plan


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--pool", required=True, choices=sorted(adapter.POOLS), help="the pool whose test split the runs score")
    parser.add_argument("--level", required=True, choices=("L1", "L2", "L3"))
    parser.add_argument("--model", required=True, choices=sorted(adapter.PLAN["calibration"]["models"]))
    parser.add_argument("--version-b", required=True, help="the commit of the branch that holds version B; fetch it first")
    parser.add_argument("--a-passed", required=True, type=int, help="calibration workloads version A passed at this level on this model")
    parser.add_argument("--none-passed", required=True, type=int)
    parser.add_argument("--of", required=True, type=int, help="calibration workloads run")
    parser.add_argument("--b-start-text", required=True, help="a phrase that only the index of version B holds, which its hook must show when a new "
                        "session starts, or an empty string when the hook must show nothing then; the smoke holds it to that")
    parser.add_argument("--departure", help="why a rate outside the band is taken")
    args = parser.parse_args(argv)
    plan, problems = json.loads((HERE / "plan.json").read_text(encoding="utf-8")), adapter.check()
    problems += rate_problems(plan, args.a_passed, args.none_passed, args.of, args.departure)
    commit = git("rev-parse", "--verify", f"{args.version_b}^{{commit}}")
    sha, pinned = adapter.export(commit)[1], plan["versions"]["a"]["sha256"]
    if sha == pinned:
        problems.append("version B has the same content as version A")
    if adapter.export(git("rev-parse", "origin/main"))[1] != pinned:
        problems.append("the skill on origin/main is no longer version A: pin A again and calibrate again")
    problems += pool_problems(plan, args.pool)
    if problems:
        print("\n".join(f"REFUSED {p}" for p in problems))
        return 1
    result = {"level": args.level, "model": args.model, "a_passed": args.a_passed, "none_passed": args.none_passed, "of": args.of, "departure": args.departure}
    plan = declare(plan, args.level, args.model, {"commit": commit, "sha256": sha, "start_text": args.b_start_text}, adapter.load_cases(args.pool), result, args.pool)
    (HERE / "plan.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"pool": args.pool, "declared": {m: {"name": r["name"], "cases": len(r["cases"]), "arms": r["arms"]} for m, r in plan["stage2"]["runs"].items()},
                      "projected_usd": plan["stage2"]["projection"]["runs_usd"], "budget_usd": plan["stage2"]["budget"]["total_usd"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
