#!/usr/bin/env python3
import argparse
import functools
import hashlib
import json
import math
import multiprocessing
import random
import subprocess
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "m2-plan.json").read_text(encoding="utf-8"))
ALPHA, SHARE = PLAN["alpha"], PLAN["preserved_share"]
PASS = ("NON_INFERIOR", "IMPROVEMENT")
USAGE = """Proof of the derived non-inferiority margin (M1, M2); the plan and its pass criteria are m2-plan.json.

  python3 m2_proof.py        rewrites m2_results.json (--scale 0.05 --prefix dev for a smoke run)

Every efficient.py verdict comes from efficient.py of the new rule's commit in the plan, read from git. score.py verdicts
come from that commit's paired_interval, and a sample of them is checked against its score.analyze on full run files.
The old rule is efficient.py of the old rule's commit. A later efficient.py or score.py does not change the proof."""


def load(commit, name, digest):
    source = subprocess.run(["git", "-C", str(HERE), "show", f"{commit}:benchmark-skill/scripts/{name}.py"], check=True, capture_output=True).stdout
    module = types.ModuleType(f"{name}_{commit[:7]}")
    module.sha256 = hashlib.sha256(source).hexdigest()
    assert module.sha256 == digest
    exec(compile(source, f"{name}.py", "exec"), module.__dict__)
    return module


def load_old():
    return load(PLAN["old_rule"]["commit"], "efficient", PLAN["old_rule"]["sha256"])


RULE = PLAN["new_rule"]
new, score = load(RULE["commit"], "efficient", RULE["efficient_sha256"]), load(RULE["commit"], "score", RULE["score_sha256"])


REAL_CALL, REAL_STRATA = new.call, new.worse_strata


def gates_off(lo, hi, m, a, b, s, dec, last, blocked, m2=None):
    return REAL_CALL(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked, m2)


def outcomes(rng, rates, loads):
    z = rng.gauss(0.0, 1.0)
    return {arm: loads[arm] * z + math.sqrt(1 - loads[arm] ** 2) * rng.gauss(0.0, 1.0) < new.NORMAL.inv_cdf(p) for arm, p in rates.items()}


def design(row):
    spec = {"edits": ["e"], "cases": [{"id": f"{s}{i}", "stratum": s} for s, v in row["strata"].items() for i in range(v["cases"])],
            "seed": 1, "looks": row["looks"], "control_fraction": 1.0, "decision": {"non_inferior": True, "alpha": ALPHA}}
    return spec, new.schedule(spec)


def efficient_trial(row, spec, sched, rng):
    obs = {}
    for r in sched["cases"]:
        o = outcomes(rng, row["strata"][r["stratum"]]["rates"], PLAN["loads"][row["loads"]])
        obs[r["case"]] = {"runs": [((0,), float(o["a"])), ((1,), float(o["b"]))], "control": [float(o["c"])]}
    claim = new.evaluate(spec, sched, obs, {})["claims"]["full"]
    return claim["verdict"] if claim["verdict"] != "INCONCLUSIVE" or not claim["reason"].startswith("B is worse") else "STRATUM_BLOCK"


@functools.lru_cache(maxsize=None)
def interval(wins, losses, n):
    return score.paired_interval(wins, losses, n, ALPHA)


def score_verdict(w, l, u, v, n):
    lo, hi = interval(w, l, n)
    m1 = interval(u, v, n)[0]
    if hi < 0:
        return "REGRESSION"
    if m1 <= 0:
        return "INCONCLUSIVE"
    if lo > 0:
        return "IMPROVEMENT"
    return "NON_INFERIOR" if lo > -(1 - SHARE) * m1 else "INCONCLUSIVE"


def score_counts(row, rng):
    (stratum,) = row["strata"].values()
    w = l = u = v = 0
    for _ in range(stratum["cases"]):
        o = outcomes(rng, stratum["rates"], PLAN["loads"][row["loads"]])
        w, l, u, v = w + (o["b"] and not o["a"]), l + (o["a"] and not o["b"]), u + (o["a"] and not o["c"]), v + (o["c"] and not o["a"])
    return w, l, u, v, stratum["cases"]


def task(args):
    row, chunk, reps, prefix = args
    rng = random.Random(f"{prefix}-{row['id']}-{chunk}")
    new.call = gates_off
    new.worse_strata = REAL_STRATA if row["stratum_rule"] else (lambda *a: [])
    tally = {}
    if row["scorer"] == "score":
        trial = lambda: score_verdict(*score_counts(row, rng))
    else:
        spec, sched = design(row)
        trial = lambda: efficient_trial(row, spec, sched, rng)
    for _ in range(reps):
        verdict = trial()
        tally[verdict] = tally.get(verdict, 0) + 1
    return row["id"], tally


def null_rates(a, c, delta):
    return {"c": c, "a": a, "b": a + delta if delta is not None else a - (1 - SHARE) * (a - c)}


def rows(scale):
    out = []
    for part, spec in (("false_pass", PLAN["false_pass"]), ("false_block", PLAN["false_block"])):
        deltas = spec.get("deltas", [None])
        for scorer, looks in spec["scorers"]:
            for a, c in spec["baselines"]:
                for n in spec["cases"]:
                    for loads in spec["loads"]:
                        for delta in deltas:
                            rates = null_rates(a, c, delta)
                            if not 0 < rates["b"] < 1:
                                continue
                            out.append({"part": part, "scorer": scorer, "looks": looks, "loads": loads, "delta": delta, "stratum_rule": part == "false_block",
                                        "strata": {"s": {"cases": n, "rates": rates}}, "reps": max(1, round(spec["reps"] * scale))})
        for name, strata in spec.get("designs", {}).items():
            for looks in ([1.0], [0.4, 0.7, 1.0]):
                for loads in spec["loads"]:
                    for delta in deltas:
                        out.append({"part": part, "scorer": "efficient", "looks": looks, "loads": loads, "delta": delta, "design": name,
                                    "stratum_rule": part == "false_block",
                                    "strata": {s: {"cases": v["cases"], "rates": null_rates(v["a"], v["c"], delta)} for s, v in strata.items()},
                                    "reps": max(1, round(spec["reps"] * scale))})
    for i, row in enumerate(out):
        row["id"] = f"{row['part']}-{i}"
    return out


def run_file(a, b, control):
    options = {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 128}
    config = {"version": 1, "repeats": 1, "model": "mock:latest", "options": options, "cases": [],
              "decision": {"margin": 0.01, "alpha": ALPHA, "min_clusters": 1, "quality_floor": 0.0, "sampling": "representative",
                           "holdout_frozen": True, "grader_validated": True, "non_inferior": True, "preserved_share": SHARE}}
    records = [{"type": "manifest", "config": config}]
    for i, passes in enumerate(zip(a, b)):
        case = {"id": f"c{i}", "cluster": f"c{i}", "split": "test", "critical": False, "input": f"input {i}", "grader": {"type": "exact", "expected": "good"}}
        config["cases"].append(case)
        for arm, passed in zip("ab", passes):
            request = {"model": "mock:latest", "system": f"prompt {arm}", "prompt": case["input"], "stream": False, "options": options, "keep_alive": 0}
            digest = score._request_hash(request)
            output = "good" if passed else "bad"
            records += [{"type": "request", "case_id": case["id"], "arm": arm, "trial": 0, "request_hash": digest, "request": request},
                        {"type": "result", "case_id": case["id"], "arm": arm, "trial": 0, "cluster": case["id"], "split": "test", "passed": passed,
                         "valid": True, "request_hash": digest, "output": output,
                         "response": {"response": output, "done": True, "done_reason": "stop", "eval_count": 8, "prompt_eval_count": 12}}]
    records[0].update(identity={"engine": "ollama", "version": "0", "model": "mock:latest", "digest": "d",
                                **{k: "0" * 64 for k in ("template_hash", "system_hash", "parameters_hash", "model_info_hash", "modelfile_hash")}},
                      runner_hash="0" * 64, scorer_hash="0" * 64, hardware={},
                      source_snapshots={arm: [{"text": f"prompt {arm}", "sha256": hashlib.sha256(f"prompt {arm}".encode()).hexdigest()}] for arm in "ab"},
                      grader_hashes={case["id"]: score._request_hash(case["grader"]) for case in config["cases"]})
    records.append({"type": "complete", "results": 2 * len(a)})
    return records, {"control_passed_case_ids": [f"c{i}" for i, passed in enumerate(control) if passed]}


def check_score_replica(count):
    rng = random.Random("score replica")
    for _ in range(count):
        n = rng.randrange(20, 160)
        rates = {"c": rng.uniform(0.05, 0.5), "a": rng.uniform(0.3, 0.9), "b": rng.uniform(0.3, 0.9)}
        loads = PLAN["loads"][rng.choice(sorted(PLAN["loads"]))]
        cases = [outcomes(rng, rates, loads) for _ in range(n)]
        if sum(o["a"] for o in cases) <= 0.01 * n:
            continue
        report = score.analyze(*run_file([o["a"] for o in cases], [o["b"] for o in cases], [o["c"] for o in cases]))
        counts = (sum(o["b"] and not o["a"] for o in cases), sum(o["a"] and not o["b"] for o in cases),
                  sum(o["a"] and not o["c"] for o in cases), sum(o["c"] and not o["a"] for o in cases), n)
        assert (report["verdict"] in PASS) == (score_verdict(*counts) in PASS), (counts, report["verdict"], report.get("reason"))
        assert (report["verdict"] == "REGRESSION") == (score_verdict(*counts) == "REGRESSION"), (counts, report["verdict"])
    return count


def plan_task(args):
    rule, a, gap, effect, prefix = args
    module = new if rule == "new" else load_old()
    spec = PLAN["cases_needed"]
    decision = {"non_inferior": True, "alpha": ALPHA} if rule == "new" else {"non_inferior": True, "alpha": ALPHA, "margin": spec["old_margin"]}
    out = module.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": a, "control": round(a - gap, 9), "icc": spec["icc"]}},
                       "effects": {"e": {"s": effect}}, "case_counts": spec["case_counts"], "sims": spec["sims"],
                       "seed": f"{prefix}-{rule}-{a}-{gap}-{effect}", "decision": decision})
    best = out["smallest_cases_reaching_target"]
    sessions = next((r["mean_sessions"] for r in out["rows"] if r["cases"] == best), None)
    return {"rule": rule, "a": a, "gap": gap, "effect": effect, "cases": best, "mean_sessions": sessions, "no_size": out["no_size"]}


def summarize(all_rows, tallies):
    out = {}
    for row in all_rows:
        tally = tallies[row["id"]]
        reps = sum(tally.values())
        row.update(tally=tally, reps=reps, pass_rate=round(sum(tally.get(v, 0) for v in PASS) / reps, 5),
                   regression_rate=round(tally.get("REGRESSION", 0) / reps, 5), stratum_block_rate=round(tally.get("STRATUM_BLOCK", 0) / reps, 5),
                   block_rate=round((tally.get("REGRESSION", 0) + tally.get("STRATUM_BLOCK", 0)) / reps, 5))
    for part, key in (("false_pass", "pass_rate"), ("false_block", "regression_rate"), ("false_block", "block_rate")):
        for label, pick in (("efficient, one look", lambda r: r["scorer"] == "efficient" and len(r["looks"]) == 1),
                            ("efficient, three looks", lambda r: r["scorer"] == "efficient" and len(r["looks"]) == 3),
                            ("score.py", lambda r: r["scorer"] == "score")):
            chosen = [r for r in all_rows if r["part"] == part and pick(r) and (part == "false_pass" or r["delta"] == 0)]
            if chosen:
                worst = max(chosen, key=lambda r: r[key])
                out[f"{part if key != 'block_rate' else 'all_blocks'}: {label}"] = {"rows": len(chosen), "max": worst[key], "at": worst["id"], "mean": round(sum(r[key] for r in chosen) / len(chosen), 5)}
    return out


def not_above(rows_, count_key, level):
    limit = 0.05 / len(rows_)
    return all(score._binomial_survival(r["reps"], sum(r["tally"].get(v, 0) for v in count_key), level) > limit for r in rows_)


def main():
    ap = argparse.ArgumentParser(description=USAGE, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--prefix", default=PLAN["seed_prefix"])
    ap.add_argument("--out", default=str(HERE / "m2_results.json"))
    args = ap.parse_args()
    start = time.time()
    res = {"prefix": args.prefix, "scale": args.scale,
           "efficient_sha256": new.sha256, "score_sha256": score.sha256,
           "score_replica_checked": check_score_replica(max(20, round(PLAN["score_replica_checks"] * args.scale)))}
    all_rows = rows(args.scale)
    chunk = PLAN["chunk"]
    tasks = [(row, i, min(chunk, row["reps"] - i * chunk), args.prefix) for row in all_rows for i in range(math.ceil(row["reps"] / chunk))]
    tallies = {row["id"]: {} for row in all_rows}
    spec = PLAN["cases_needed"]
    plan_tasks = [(rule, a, gap, effect, args.prefix) for rule in ("new", "old") for a in spec["a"] for gap in spec["gaps"] for effect in spec["effects"]
                  if a - gap > 0]
    if args.scale < 1:
        plan_tasks = plan_tasks[:: max(1, round(1 / args.scale))]
    with multiprocessing.Pool() as pool:
        planned = pool.map_async(plan_task, plan_tasks, chunksize=1)
        for row_id, tally in pool.imap_unordered(task, sorted(tasks, key=lambda t: -sum(v["cases"] for v in t[0]["strata"].values())), chunksize=1):
            for verdict, k in tally.items():
                tallies[row_id][verdict] = tallies[row_id].get(verdict, 0) + k
        res["cases_needed"] = planned.get()
    res["summary"] = summarize(all_rows, tallies)
    res["rows"] = all_rows
    crit = PLAN["pass_criteria"]
    block_rows = [r for r in all_rows if r["part"] == "false_block"]
    res["criteria"] = {
        "C1": {"passed": all(r["pass_rate"] <= crit["C1_limit"] for r in all_rows if r["part"] == "false_pass")},
        "C2": {"passed": not_above(block_rows, ("REGRESSION",), crit["C2_level"])},
        "C3": {"passed": not_above([r for r in block_rows if r["scorer"] == "efficient"], ("REGRESSION", "STRATUM_BLOCK"), crit["C3_level"])},
        "shipped_rule": {"passed": res["efficient_sha256"] == PLAN["new_rule"]["efficient_sha256"] and res["score_sha256"] == PLAN["new_rule"]["score_sha256"]}}
    res["passed"] = all(c["passed"] for c in res["criteria"].values())
    res["seconds"] = round(time.time() - start)
    Path(args.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("summary", "criteria", "passed", "seconds")}, indent=1))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
