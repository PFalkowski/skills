#!/usr/bin/env python3
import argparse
import functools
import hashlib
import json
import math
import multiprocessing
import os
import random
import subprocess
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import efficient as new

PLAN = json.loads((HERE / "ni-plan.json").read_text(encoding="utf-8"))
LEVEL, MARGIN, ALPHA, LOOKS3 = PLAN["alpha_per_direction"], PLAN["margin"], 2 * PLAN["alpha_per_direction"], [0.4, 0.7, 1.0]
USAGE = """Proof of the non-inferiority rule for a same-behaviour claim; the plan and its pass criteria are ni-plan.json.

  python3 ni_proof.py        rewrites ni_results.json (--scale 0.02 --prefix dev for a smoke run)

Every simulated verdict comes from the shipped efficient.py; the old rule is efficient.py of the commit named in the plan, read from git."""


def load_old():
    source = subprocess.run(["git", "-C", str(HERE), "show", PLAN["old_rule"]["commit"] + ":benchmark-skill/scripts/efficient.py"],
                            check=True, capture_output=True).stdout
    assert hashlib.sha256(source).hexdigest() == PLAN["old_rule"]["sha256"]
    module = types.ModuleType("efficient_old")
    exec(compile(source, "efficient_old.py", "exec"), module.__dict__)
    return module


old = load_old()
SHIPPED = {module: (module.call, module.worse_strata) for module in (new, old)}


def run(module, spec, truth, seed, gates, rule):
    real_call, real_strata = SHIPPED[module]
    module.call = real_call if gates else lambda lo, hi, m, a, b, s, dec, last, blocked: real_call(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked)
    module.worse_strata = real_strata if rule else (lambda *args: [])
    try:
        return module.simulate(spec, truth, random.Random(seed))
    finally:
        module.call, module.worse_strata = real_call, real_strata


PASS = {"new": ("NON_INFERIOR", "IMPROVEMENT"), "old": ("NO_MEANINGFUL_CHANGE", "IMPROVEMENT")}


@functools.lru_cache(maxsize=None)
def constants(n, level):
    return new.tq(1 - level, n - 1), new.tied_variance(level, n), n / (n - 1) * (2 * n - 1) / (2 * n - 2)


@functools.lru_cache(maxsize=None)
def sign_p(k, d):
    return sum(math.comb(d, j) for j in range(k, d + 1)) / 2**d


def passes(w, l, n, level, rule):
    e = (w - l) / n
    t, tied, scale = constants(n, level)
    v = scale * (w + l - n * e * e) / n / n
    half = t * math.sqrt(max(v, tied))
    lo, hi = e - half, e + half
    if lo > 0 and sign_p(w, w + l) > level:
        lo = 0.0
    if rule == "old":
        return lo > 0 or (lo >= -MARGIN and hi <= MARGIN)
    if rule != "t alone" and -MARGIN < lo <= 0 and new.ni_p(w, l, n, MARGIN) > level:
        lo = -MARGIN
    if hi < -MARGIN or lo <= -MARGIN:
        return False
    if rule != "new":
        return True
    ts, tied_s, _ = constants(n, ALPHA)
    upper = e + ts * math.sqrt(max(v, tied_s))
    return not (upper < 0 and sign_p(l, w + l) <= ALPHA)


def check_closed_form():
    rng = random.Random("closed form")
    for _ in range(400):
        n = rng.randrange(8, 120)
        w, l = rng.randrange(0, n // 3), rng.randrange(0, n // 3)
        spec = {"edits": ["e"], "cases": [{"id": str(i), "stratum": "s"} for i in range(n)], "seed": 1, "looks": [1.0], "control_fraction": 0,
                "decision": {"non_inferior": True, "a_is_control": True}}
        obs = {str(i): {"runs": [((0,), float(w <= i < w + l or i >= n - n // 3)), ((1,), float(i < w or i >= n - n // 3))], "control": []} for i in range(n)}
        for rule, module, rule_on in (("new", new, True), ("new, rule off", new, False), ("old", old, False)):
            module.worse_strata = SHIPPED[module][1] if rule_on else (lambda *args: [])
            real = SHIPPED[module][0]
            module.call = lambda lo, hi, m, a, b, s, dec, last, blocked, real=real: real(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked)
            got = module.evaluate(spec, module.schedule(spec), obs, {})["claims"]["full"]["verdict"]
            module.call, module.worse_strata = SHIPPED[module]
            assert (got in PASS["old" if rule == "old" else "new"]) == passes(w, l, n, LEVEL, rule), (n, w, l, rule, got)
        production = {**spec, "decision": {**spec["decision"], "production": True}}
        got = new.evaluate(production, new.schedule(production), obs, {})["claims"]["full"]["verdict"]
        assert got not in PASS["new"] or passes(w, l, n, LEVEL, "new, rule off"), (n, w, l, "production", got)


@functools.lru_cache(maxsize=None)
def passing(n, level, rule):
    return tuple(frozenset(w for w in range(d + 1) if passes(w, d - w, n, level, rule)) for d in range(n + 1))


def chance(n, p10, p01, region, lf):
    pd = p10 + p01
    theta = p10 / pd
    total = 0.0
    for d in new.near(n, pd):
        if region[d]:
            total += new.pmf(n, d, pd, lf) * sum(new.pmf(d, w, theta, lf) for w in new.near(d, theta) if w in region[d])
    return total


def exact_task(task):
    n, level = task
    lf = [math.lgamma(k + 1) for k in range(n + 1)]
    out = {}
    grid = PLAN["exact"]["grid"]
    for rule in ("new, rule off", "t alone", "old"):
        region = passing(n, level, rule)
        deltas = PLAN["exact"]["deltas"] if rule == "new, rule off" and level == LEVEL else [-MARGIN]
        for delta in deltas:
            worst = (0.0, 0.0)
            for i in range(grid + 1):
                pd = -delta + (1 + delta) * i / grid
                worst = max(worst, (chance(n, (pd + delta) / 2, (pd - delta) / 2, region, lf), pd))
            out[f"{rule} at {delta:+.2f}"] = worst
    new.ni_table.cache_clear()
    passing.cache_clear()
    return n, level, out


def exact(pool):
    p = PLAN["exact"]
    sizes = list(range(6, 121)) + list(range(125, 301, 5)) + p["large"]
    levels = [LEVEL] + new.spend(LEVEL, LOOKS3) + [LEVEL / k for k in (2, 3)]
    worst = {}
    for n, level, out in pool.imap_unordered(exact_task, [(n, level) for level in levels for n in sizes], chunksize=1):
        row = worst.setdefault(f"{level:.6f}", {})
        for label, (rate, pd) in out.items():
            row[label] = max(row.get(label, (0, 0, 0)), (rate, n, pd))
    return {level: {label: {"rate": round(r, 7), "over_level": round(r / float(level), 4), "cases": n, "discordance": round(pd, 4)}
                    for label, (r, n, pd) in sorted(row.items())} for level, row in worst.items()}


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def marginals(mu, shift, sd, k=400):
    cells = [(sigmoid(t), sigmoid(t + shift)) for t in (mu + sd * new.NORMAL.inv_cdf((i + 0.5) / k) for i in range(k))]
    return sum(b * (1 - a) for a, b in cells) / k, sum(a * (1 - b) for a, b in cells) / k


def solve(fn, target, lo, hi):
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fn(mid) < target else (lo, mid)
    return lo


SIZES = sorted({round(10 * 1.04**i) for i in range(200) if 10 * 1.04**i <= PLAN["power"]["cap"]})


def need(power):
    low, high = 0, 16
    while power(SIZES[min(high, len(SIZES) - 1)]) < 0.8:
        if high >= len(SIZES) - 1:
            return None
        low, high = high, high + 16
    high = min(high, len(SIZES) - 1)
    while low < high:
        mid = (low + high) // 2
        low, high = (low, mid) if power(SIZES[mid]) >= 0.8 else (mid + 1, high)
    while not all(power(n) >= 0.8 for n in SIZES[low:low + 3]):
        low += 1
    return SIZES[low]


def power_at(n, p10, p01, rule):
    return chance(n, p10, p01, passing(n, LEVEL, rule), [math.lgamma(k + 1) for k in range(n + 1)])


def power_task(task):
    label, gain, sd, a = task
    mu = solve(lambda m: sum(sigmoid(m + sd * new.NORMAL.inv_cdf((i + 0.5) / 400)) for i in range(400)) / 400, a, -30, 30)
    shift = solve(lambda s: sum(sigmoid(sd * new.NORMAL.inv_cdf((i + 0.5) / 400) + s) for i in range(400)) / 400 - 0.5, gain, -30, 30) if gain else 0.0
    p10, p01 = marginals(mu, shift, sd)
    out = {"effect": label, "sd": sd, "a": a, "gain": round(p10 - p01, 4), **{rule: need(lambda n: power_at(n, p10, p01, rule)) for rule in ("new", "old")}}
    new.ni_table.cache_clear()
    passing.cache_clear()
    return out


def power_rows(pool):
    p = PLAN["power"]
    tasks = [(label, gain, sd, round(0.05 * i, 2)) for label, gain in p["effects"].items() for sd in p["sd"] for i in range(1, 20)]
    return pool.map(power_task, tasks, chunksize=1)


def issue_task(task):
    n, pd, effect = task
    p10, p01 = (pd + effect) / 2, (pd - effect) / 2
    return {"cases": n, "discordance": pd, "effect": effect, **{rule: round(power_at(n, p10, p01, rule), 4) for rule in ("new", "old")}}


def beta_cells(a, icc):
    q = a * (1 - a) * (1 - icc)
    return (1 - MARGIN / a) * q, MARGIN + (1 - MARGIN / a) * q


def bound_task(row):
    p10, p01 = beta_cells(row["a"][0], row["icc"])
    if row["group"] == "production":
        return power_at(row["sizes"][0], p10, p01, "new, rule off")
    n, looks = row["sizes"][0], row["looks"]
    return sum(chance(max(1, round(f * n)), p10, p01, passing(max(1, round(f * n)), level, "new, rule off"), [math.lgamma(k + 1) for k in range(n + 1)])
               for f, level in zip(looks, new.spend(LEVEL, looks)))


def plan_task(task):
    rule, a, n = task
    module = {"new": new, "old": old}[rule]
    p = PLAN["planner"]
    out = module.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": a, "control": round(a - p["control_gap"], 2), "icc": p["icc"]}},
                       "effects": {"e": {"s": 0.0}}, "case_counts": [n], "sims": p["sims"], "seed": p["seed"],
                       "decision": {"non_inferior": True} if rule == "new" else {}})
    return {"rule": rule, "a": a, "cases": n, "chance": out["rows"][0]["chance_of_expected_verdict"]["full"], "expected": out["expected_verdict"]["full"],
            "mean_sessions": out["rows"][0]["mean_sessions"]}


def drawn(rng):
    d = PLAN["drawn"]
    while True:
        k = rng.choice((2, 2, 3, 4))
        sizes = [rng.choice(d["sizes"]) for _ in range(k)]
        default = rng.random() < 0.5
        mix = [n * (1 if default else rng.choice(d["weight_over_share"])) for n in sizes]
        mix = [w / sum(mix) for w in mix]
        a = [rng.choice(d["a"]) for _ in sizes]
        effect = [rng.uniform(-x, 1 - x) * rng.choice((0.2, 0.5, 1)) for x in a]
        up, down = sum(w * y for w, y in zip(mix, effect) if y > 0), -sum(w * y for w, y in zip(mix, effect) if y < 0)
        if not down:
            continue
        scale = (up + MARGIN) / down
        effect = [y * scale if y < 0 else y for y in effect]
        if all(-x <= y <= 1 - x for x, y in zip(a, effect)) and abs(sum(w * y for w, y in zip(mix, effect)) + MARGIN) < 1e-9:
            return sizes, (None if default else mix), a, effect, rng.choice(d["icc"]), rng.choice(([1.0], LOOKS3))


def scenarios(prefix):
    out = []

    def add(group, label, reps, sizes, a, icc, looks, **kw):
        out.append({"group": group, "label": label, "reps": reps, "sizes": sizes, "a": a, "icc": icc, "looks": looks, **kw})

    s = PLAN["margin_rows"]
    for icc in s["icc"]:
        for a in s["baselines"]:
            for n in s["cases"]:
                add("margin", f"baseline {a}", s["reps"], [n], [a], icc, LOOKS3, effect=[-MARGIN])
    s = PLAN["mixes"]
    for icc in s["icc"]:
        for looks in s["looks"]:
            for label, m in s["designs"].items():
                for sizes in m["sizes"]:
                    add("margin", label, s["reps"], sizes, m["a"], icc, looks, effect=m["effect"], **({"mix": m["mix"]} if "mix" in m else {}))
    for i in range(PLAN["drawn"]["designs"]):
        sizes, mix, a, effect, icc, looks = drawn(random.Random(f"{prefix}/design/{i}"))
        add("margin", "drawn", PLAN["drawn"]["reps"], sizes, a, icc, looks, effect=effect, **({"mix": mix} if mix else {}))
    p = PLAN["production"]
    for a in p["a"]:
        for icc in p["icc"]:
            add("production", f"baseline {a}", p["reps"], [p["cases"]], [a], icc, [1.0], effect=[-MARGIN])
    g = PLAN["strata"]
    for kind in ("harmful", "harmless"):
        for c in g[kind]:
            for icc in c.get("icc", g["icc"]):
                for looks in c.get("looks", [LOOKS3]):
                    effect = c.get("effect") or [0.0] * (len(c["sizes"]) - 1) + [-c["a"][-1]]
                    add(kind, c.get("label", "strata"), g["reps"], c["sizes"], c["a"], icc, looks, effect=effect)
    return out


def build(scn, rng, futility, decision):
    strata = [str(i) for i in range(len(scn["sizes"]))]
    spec = {"edits": ["e"], "cases": [{"id": f"{s}-{i}", "stratum": s} for s, n in zip(strata, scn["sizes"]) for i in range(n)],
            "seed": rng.randrange(10**9), "looks": scn["looks"], "control_fraction": 0,
            "decision": {"margin": MARGIN, "futility": futility, "a_is_control": True, **decision}}
    if scn.get("mix"):
        spec["mix"] = dict(zip(strata, scn["mix"]))
    plan = {"strata": {s: {"a": a, "icc": scn["icc"]} for s, a in zip(strata, scn["a"])}, "effects": {"e": dict(zip(strata, scn["effect"]))}}
    return spec, new.beta_truth(spec, plan, rng)


def experiment(scn, seed):
    rng = random.Random(seed)
    data = f"{seed}/data"
    if scn["group"] == "margin":
        spec, truth = build(scn, rng, 0, {"non_inferior": True})
        return {"new": run(new, spec, truth, data, False, False)["claims"]["full"]["verdict"],
                "old": run(old, spec, truth, data, False, False)["claims"]["full"]["verdict"]}
    if scn["group"] == "production":
        spec, truth = build(scn, rng, 0.05, {"non_inferior": True, "production": True})
        return {"new": run(new, spec, truth, data, True, True)["claims"]["full"]["verdict"]}
    spec, truth = build(scn, rng, 0.05, {"non_inferior": True})
    on, off = (run(new, spec, truth, data, True, rule) for rule in (True, False))
    return {"new": on["claims"]["full"]["verdict"], "new, rule off": off["claims"]["full"]["verdict"],
            "old": run(old, spec, truth, data, True, True)["claims"]["full"]["verdict"],
            "stopped by the rule": str(off["claims"]["full"]["verdict"] in PASS["new"] and on["claims"]["full"]["verdict"] not in PASS["new"])}


def run_chunk(task):
    index, scn, start, stop, prefix = task
    counts = {}
    for i in range(start, stop):
        for claim, got in experiment(scn, f"{prefix}/{index}/{i}").items():
            counts.setdefault(claim, {}).setdefault(got, 0)
            counts[claim][got] += 1
    return index, counts


def chunks(total, size=250):
    return [(i, min(i + size, total)) for i in range(0, total, size)]


def rate(row, claim, verdicts):
    return sum(row["counts"].get(claim, {}).get(v, 0) for v in verdicts) / row["reps"]


def criteria(res):
    rows = res["rows"]
    group = lambda g: [r for r in rows if r["group"] == g]
    worst = lambda rs, claim, verdicts: max((rate(r, claim, verdicts), r["label"], r["sizes"], r["a"], r["icc"], len(r["looks"])) for r in rs)
    one_look = res["exact"][f"{LEVEL:.6f}"]["new, rule off at -0.10"]
    others = max(v["new, rule off at -0.10"]["over_level"] for k, v in res["exact"].items() if k != f"{LEVEL:.6f}")
    beyond = max(v["rate"] for k, v in res["exact"][f"{LEVEL:.6f}"].items() if k.startswith("new, rule off") and not k.endswith("-0.10"))
    single = [r for r in group("margin") if r["label"].startswith("baseline")]
    bound = lambda rs: max((r["exact_bound"], r["label"], r["sizes"], r["a"], r["icc"]) for r in rs)
    mixes = [r for r in group("margin") if not r["label"].startswith("baseline")]
    reviewer = [r for r in group("harmful") if r["label"] == "reviewer"]
    blocked = max((rate(r, "stopped by the rule", ["True"]), r["sizes"], r["a"], r["icc"], len(r["looks"])) for r in group("harmless"))
    issue = {(r["discordance"], r["effect"]): r for r in res["issue"]}
    c = PLAN["pass_criteria"]
    judged = [r for r in res["power"] if c["C8_baselines"][0] <= r["a"] <= c["C8_baselines"][1]]
    return {"C1": {"passed": one_look["rate"] <= LEVEL and others <= c["C1_look_slack"] and beyond <= one_look["rate"], "one_look": one_look,
                   "worst_over_level_at_the_other_levels": others, "worst_beyond_the_margin": beyond},
            "C2": {"passed": bound(single)[0] <= LEVEL, "worst_bound": bound(single), "worst_simulated": worst(single, "new", PASS["new"]), "rows": len(single),
                   "old_rule_worst": worst(single, "old", PASS["old"])},
            "C3": {"passed": worst(mixes, "new", PASS["new"])[0] <= c["C3_limit"], "worst": worst(mixes, "new", PASS["new"]), "rows": len(mixes),
                   "old_rule_worst": worst(mixes, "old", PASS["old"])},
            "C4": {"passed": bound(group("production"))[0] <= LEVEL, "worst_exact": bound(group("production")), "worst_simulated": worst(group("production"), "new", PASS["new"]),
                   "blocks_at_least": min((rate(r, "new", ["REGRESSION"]), r["a"], r["icc"]) for r in group("production"))},
            "C5": {"passed": worst(reviewer, "new", PASS["new"])[0] <= 0.05, "worst": worst(reviewer, "new", PASS["new"]),
                   "old_rule": worst(reviewer, "old", PASS["old"]), "old_rule_least": min(rate(r, "old", PASS["old"]) for r in reviewer)},
            "C6": {"passed": blocked[0] <= 0.05, "worst": blocked},
            "C7": {"passed": all(issue[k]["new"] > issue[k]["old"] for k in issue), "rows": res["issue"]},
            "C8": {"passed": all(r["new"] is not None and (r["old"] is None or r["new"] < r["old"]) for r in judged), "cells": len(judged),
                   "more_outside": [r for r in res["power"] if r not in judged and r["new"] is not None and r["old"] is not None and r["new"] >= r["old"]]}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=USAGE, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--scale", type=float, default=1.0, help="share of the planned replicates, for a smoke run")
    ap.add_argument("--prefix", default=PLAN["seed_prefix"])
    ap.add_argument("--out", default=str(HERE / "ni_results.json"))
    args = ap.parse_args(argv)
    began = time.time()
    check_closed_form()
    scale = lambda reps: max(50, round(reps * args.scale))
    with multiprocessing.Pool(args.workers) as pool:
        res = {"prefix": args.prefix, "scale": args.scale, "efficient_sha256": hashlib.sha256(Path(new.__file__).read_bytes()).hexdigest()}
        rows = [{**s, "reps": scale(s["reps"]), "counts": {}} for s in scenarios(args.prefix)]
        tasks = [(i, r, a, b, args.prefix) for i, r in enumerate(rows) for a, b in chunks(r["reps"])]
        pending = pool.imap_unordered(run_chunk, tasks)
        res["exact"] = exact(pool)
        res["power"] = power_rows(pool)
        res["issue"] = pool.map(issue_task, [(n, pd, e) for n, pd in PLAN["issue"]["suites"] for e in PLAN["issue"]["effects"]])
        p = PLAN["planner"]
        res["planner"] = pool.map(plan_task, [(rule, a, n) for rule in ("new", "old") for a in p["a"] for n in range(*p["cases"])], chunksize=1)
        for i, counts in pending:
            for claim, got in counts.items():
                for verdict, k in got.items():
                    rows[i]["counts"].setdefault(claim, {}).setdefault(verdict, 0)
                    rows[i]["counts"][claim][verdict] += k
        for r, b in zip([r for r in rows if r["group"] == "production" or r["label"].startswith("baseline")],
                        pool.map(bound_task, [r for r in rows if r["group"] == "production" or r["label"].startswith("baseline")], chunksize=1)):
            r["exact_bound"] = round(b, 6)
        res["rows"] = rows
    res["criteria"] = criteria(res)
    res["criteria"]["shipped_rule"] = {"passed": res["efficient_sha256"] == PLAN["new_rule"]["sha256"]}
    res["seconds"] = round(time.time() - began)
    listed = lambda v: "[\n" + ",\n".join(map(json.dumps, v)) + "]" if isinstance(v, list) else json.dumps(v)
    Path(args.out).write_text("{" + ",\n".join(f'"{k}": {listed(v)}' for k, v in res.items()) + "}\n", encoding="utf-8")
    for k in ("exact", "issue", "criteria", "seconds"):
        print(k, listed(res[k]))
    return 0 if all(c["passed"] for c in res["criteria"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
