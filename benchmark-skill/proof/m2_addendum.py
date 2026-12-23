#!/usr/bin/env python3
import argparse
import functools
import hashlib
import json
import math
import multiprocessing
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import m2_proof

PLAN = json.loads((HERE / "m2-addendum-plan.json").read_text(encoding="utf-8"))
RULE = PLAN["rule"]
new = m2_proof.load(RULE["commit"], "efficient", RULE["efficient_sha256"])
score = m2_proof.load(RULE["commit"], "score", RULE["score_sha256"])
ALPHA = PLAN["alpha"]
PASS = ("NON_INFERIOR", "IMPROVEMENT")
USAGE = """Addendum to the proof of the derived margin, after review: the allowed shares and the block below 0 for every claim.
The plan and its pass criteria are m2-addendum-plan.json.

  python3 m2_addendum.py     rewrites m2_addendum_results.json (--scale 0.05 --prefix dev for a smoke run)

efficient.py and score.py are read from git at the commit the plan names, so a later change to them does not change the proof;
the run also records whether the files in scripts/ match them."""

REAL_CALL, REAL_STRATA = new.call, new.worse_strata


def gates_off(lo, hi, m, a, b, s, dec, last, blocked, m2=None):
    return REAL_CALL(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked, m2)


def design(row):
    claim = PLAN["claims"][row["claim"]]
    edits = claim.get("edits", 1)
    spec = {"edits": [f"e{i}" for i in range(edits)], "seed": 1, "looks": row["looks"], "control_fraction": 1.0,
            "cases": [{"id": f"{s}{i}", "stratum": s} for s, v in row["strata"].items() for i in range(v["cases"])],
            "decision": {"alpha": ALPHA, **claim["decision"], **({"preserved_share": row["share"]} if "share" in row else {})}}
    return spec, new.schedule(spec)


def efficient_trial(row, spec, sched, rng):
    obs = {}
    for r in sched["cases"]:
        stratum = row["strata"][r["stratum"]]
        rates = {"c": stratum["rates"]["c"], **{arm: stratum["rates"]["b" if "1" in arm else "a"] for arm in r["arms"]}}
        loads = PLAN["loads"][row["loads"]]
        o = m2_proof.outcomes(rng, rates, {k: loads["c" if k == "c" else "b" if "1" in k else "a"] for k in rates})
        obs[r["case"]] = {"runs": [(tuple(int(b) for b in arm), float(o[arm])) for arm in r["arms"]], "control": [float(o["c"])] * r["control"]}
    claims = new.evaluate(spec, sched, obs, {})["claims"]
    out = {}
    for name, claim in claims.items():
        blocked_by_stratum = claim["verdict"] == "INCONCLUSIVE" and claim["reason"].startswith("B is worse")
        out[name] = "STRATUM_BLOCK" if blocked_by_stratum else claim["verdict"]
    return out


@functools.lru_cache(maxsize=None)
def interval(wins, losses, n):
    return score.paired_interval(wins, losses, n, ALPHA)


def score_verdict(w, l, u, v, n, non_inferior, share):
    lo, hi = interval(w, l, n)
    if hi < 0:
        return "REGRESSION"
    if not non_inferior:
        return "IMPROVEMENT" if lo > 0 else "INCONCLUSIVE"
    m1 = interval(u, v, n)[0]
    if m1 <= 0:
        return "INCONCLUSIVE"
    return "IMPROVEMENT" if lo > 0 else "NON_INFERIOR" if lo > -(1 - share) * m1 else "INCONCLUSIVE"


def score_counts(row, rng):
    (stratum,) = row["strata"].values()
    w = l = u = v = 0
    for _ in range(stratum["cases"]):
        o = m2_proof.outcomes(rng, stratum["rates"], PLAN["loads"][row["loads"]])
        w, l, u, v = w + (o["b"] and not o["a"]), l + (o["a"] and not o["b"]), u + (o["a"] and not o["c"]), v + (o["c"] and not o["a"])
    return w, l, u, v, stratum["cases"]


def task(args):
    row, chunk, reps, prefix = args
    rng = random.Random(f"{prefix}-{row['id']}-{chunk}")
    new.call = gates_off if row["part"] == "false_pass" else REAL_CALL
    new.worse_strata = REAL_STRATA if row["part"] == "false_block" else (lambda *a: [])
    claim = PLAN["claims"][row["claim"]]
    if claim["scorer"] == "score":
        non_inferior = claim["decision"].get("non_inferior", False)
        share = row.get("share", claim["decision"].get("preserved_share", 0.5))
        trial = lambda: {"full": score_verdict(*score_counts(row, rng), non_inferior, share)}
    else:
        spec, sched = design(row)
        trial = lambda: efficient_trial(row, spec, sched, rng)
    tally = {}
    for _ in range(reps):
        verdicts = trial()
        if len(verdicts) > 1:
            verdicts["any"] = "REGRESSION" if "REGRESSION" in verdicts.values() else "other"
        for name, verdict in verdicts.items():
            tally.setdefault(name, {})
            tally[name][verdict] = tally[name].get(verdict, 0) + 1
    return row["id"], tally


def rates_of(a, c, share):
    return {"c": c, "a": a, "b": a if share is None else a - (1 - share) * (a - c)}


def rows(scale):
    out = []
    fp, fb = PLAN["false_pass"], PLAN["false_block"]
    for share in fp["shares"]:
        for claim, looks in fp["claims"]:
            for a, c in fp["baselines"]:
                for n in fp["cases"]:
                    for loads in fp["loads"]:
                        out.append({"part": "false_pass", "claim": claim, "share": share, "looks": looks, "loads": loads,
                                    "strata": {"s": {"cases": n, "rates": rates_of(a, c, share)}}, "reps": max(1, round(fp["reps"] * scale))})
            for looks in ([1.0], [0.4, 0.7, 1.0]):
                for loads in fp["loads"]:
                    out.append({"part": "false_pass", "claim": "same behaviour", "share": share, "looks": looks, "loads": loads, "design": "three strata",
                                "strata": {s: {"cases": v["cases"], "rates": rates_of(v["a"], v["c"], share)} for s, v in fp["three_strata"].items()},
                                "reps": max(1, round(fp["reps"] * scale))})
    for claim, looks in fb["claims"]:
        for a, c in fb["baselines"]:
            for n in fb["cases"]:
                for loads in fb["loads"]:
                    out.append({"part": "false_block", "claim": claim, "looks": looks, "loads": loads,
                                "strata": {"s": {"cases": n, "rates": rates_of(a, c, None)}}, "reps": max(1, round(fb["reps"] * scale))})
    for i, row in enumerate(out):
        row["id"] = f"{row['part']}-{i}"
    return out


def refusals():
    out = {}
    for share in PLAN["refusal"]["refused"] + PLAN["refusal"]["allowed"]:
        spec = {"edits": ["e"], "cases": [{"id": f"c{i}", "stratum": "s"} for i in range(40)], "seed": 1, "looks": [1.0],
                "decision": {"non_inferior": True, "preserved_share": share}}
        efficient_invalid = new.evaluate(spec, new.schedule(spec), {}, {})["claims"].get("full", {}).get("verdict") == "INVALID"
        try:
            new.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.6, "control": 0.1, "icc": 0.3}}, "case_counts": [], "decision": spec["decision"]})
            plan_invalid = False
        except ValueError:
            plan_invalid = True
        records, _ = m2_proof.run_file([True] * 20, [True] * 20, [False] * 20)
        records[0]["config"]["decision"]["preserved_share"] = share
        score_invalid = score.analyze(records)["verdict"] == "INVALID"
        out[str(share)] = {"efficient analyze": efficient_invalid, "efficient plan": plan_invalid, "score.py": score_invalid}
    return out


def check_score_replica(count):
    rng = random.Random("addendum score replica")
    for _ in range(count):
        n = rng.randrange(20, 160)
        rates = {"c": rng.uniform(0.05, 0.5), "a": rng.uniform(0.3, 0.9), "b": rng.uniform(0.3, 0.9)}
        cases = [m2_proof.outcomes(rng, rates, PLAN["loads"][rng.choice(sorted(PLAN["loads"]))]) for _ in range(n)]
        if sum(o["a"] for o in cases) <= 0.01 * n:
            continue
        non_inferior, share = rng.random() < 0.5, rng.choice(PLAN["false_pass"]["shares"])
        records, context = m2_proof.run_file([o["a"] for o in cases], [o["b"] for o in cases], [o["c"] for o in cases])
        records[0]["config"]["decision"].update(non_inferior=non_inferior, preserved_share=share)
        report = score.analyze(records, context)
        counts = (sum(o["b"] and not o["a"] for o in cases), sum(o["a"] and not o["b"] for o in cases),
                  sum(o["a"] and not o["c"] for o in cases), sum(o["c"] and not o["a"] for o in cases), n)
        replica = score_verdict(*counts, non_inferior, share)
        assert (report["verdict"] == "REGRESSION") == (replica == "REGRESSION"), (counts, report["verdict"], replica)
        if non_inferior:
            assert (report["verdict"] in PASS) == (replica in PASS), (counts, report["verdict"], report.get("reason"), replica)
    return count


def level_of(row, claim):
    edits = PLAN["claims"][row["claim"]].get("edits", 1)
    return PLAN["pass_criteria"]["C3_level"] if claim == "any" else PLAN["pass_criteria"]["C2_level"] / (1 if claim == "full" else edits)


def binomial_ok(tests):
    limit = 0.05 / len(tests)
    return all(score._binomial_survival(reps, count, level) > limit for reps, count, level in tests)


def summarize(all_rows):
    out = {}
    for row in all_rows:
        tally = row["tally"]
        row["reps"] = sum(next(iter(tally.values())).values())
        row["rates"] = {name: {"pass": round(sum(got.get(v, 0) for v in PASS) / row["reps"], 5),
                               "regression": round(got.get("REGRESSION", 0) / row["reps"], 5)} for name, got in tally.items()}
    for share in PLAN["false_pass"]["shares"]:
        for claim, looks in PLAN["false_pass"]["claims"]:
            chosen = [r for r in all_rows if r["part"] == "false_pass" and r["share"] == share and r["claim"] == claim and len(r["looks"]) == len(looks)]
            worst = max(chosen, key=lambda r: r["rates"]["full"]["pass"])
            out[f"false pass, share {share}: {claim}, {len(looks)} look{'s' * (len(looks) > 1)}"] = {
                "rows": len(chosen), "max": worst["rates"]["full"]["pass"], "at": worst["id"]}
    for claim, looks in PLAN["false_block"]["claims"]:
        chosen = [r for r in all_rows if r["part"] == "false_block" and r["claim"] == claim and r["looks"] == looks]
        for name in chosen[0]["rates"]:
            worst = max(chosen, key=lambda r: r["rates"][name]["regression"])
            out[f"false block: {claim}, {len(looks)} look{'s' * (len(looks) > 1)}, {name}"] = {
                "rows": len(chosen), "max": worst["rates"][name]["regression"], "at": worst["id"],
                "mean": round(sum(r["rates"][name]["regression"] for r in chosen) / len(chosen), 5)}
    return out


def criteria(all_rows, res):
    crit = PLAN["pass_criteria"]
    blocks = [r for r in all_rows if r["part"] == "false_block"]
    c2 = [(r["reps"], r["tally"][name].get("REGRESSION", 0), level_of(r, name)) for r in blocks for name in r["tally"] if name != "any"]
    c3 = [(r["reps"], r["tally"]["any"].get("REGRESSION", 0), level_of(r, "any")) for r in blocks if "any" in r["tally"]]
    by_share = {str(s): all(r["rates"]["full"]["pass"] <= crit["C1_limit"] for r in all_rows if r["part"] == "false_pass" and r["share"] == s)
                for s in PLAN["false_pass"]["shares"]}
    refused, allowed = PLAN["refusal"]["refused"], PLAN["refusal"]["allowed"]
    return {
        "R": {"passed": all(all(res["refusals"][str(s)].values()) for s in refused) and not any(any(res["refusals"][str(s)].values()) for s in allowed)},
        "C1": {"passed": all(by_share.values()), "by_share": by_share},
        "C2": {"passed": binomial_ok(c2), "tests": len(c2)},
        "C3": {"passed": binomial_ok(c3), "tests": len(c3)},
        "shipped_rule": {"passed": res["live_efficient_sha256"] == RULE["efficient_sha256"] and res["live_score_sha256"] == RULE["score_sha256"]}}


def main():
    ap = argparse.ArgumentParser(description=USAGE, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--prefix", default=PLAN["seed_prefix"])
    ap.add_argument("--out", default=str(HERE / "m2_addendum_results.json"))
    args = ap.parse_args()
    start = time.time()
    scripts = HERE.parent / "scripts"
    res = {"prefix": args.prefix, "scale": args.scale, "rule_commit": RULE["commit"],
           "live_efficient_sha256": hashlib.sha256((scripts / "efficient.py").read_bytes()).hexdigest(),
           "live_score_sha256": hashlib.sha256((scripts / "score.py").read_bytes()).hexdigest(),
           "refusals": refusals(), "score_replica_checked": check_score_replica(max(20, round(PLAN["score_replica_checks"] * args.scale)))}
    all_rows = rows(args.scale)
    chunk = PLAN["chunk"]
    tasks = [(row, i, min(chunk, row["reps"] - i * chunk), args.prefix) for row in all_rows for i in range(math.ceil(row["reps"] / chunk))]
    tallies = {row["id"]: {} for row in all_rows}
    with multiprocessing.Pool() as pool:
        for row_id, tally in pool.imap_unordered(task, sorted(tasks, key=lambda t: -sum(v["cases"] for v in t[0]["strata"].values())), chunksize=1):
            for name, got in tally.items():
                for verdict, k in got.items():
                    tallies[row_id].setdefault(name, {})
                    tallies[row_id][name][verdict] = tallies[row_id][name].get(verdict, 0) + k
    for row in all_rows:
        row["tally"] = tallies[row["id"]]
    res["summary"] = summarize(all_rows)
    res["criteria"] = criteria(all_rows, res)
    res["passed"] = all(c["passed"] for c in res["criteria"].values())
    res["rows"] = all_rows
    res["seconds"] = round(time.time() - start)
    Path(args.out).write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: res[k] for k in ("refusals", "summary", "criteria", "passed", "seconds")}, indent=1))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
