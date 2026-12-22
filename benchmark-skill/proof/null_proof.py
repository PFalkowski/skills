#!/usr/bin/env python3
"""Proof of the rule "IMPROVEMENT when the interval lies above 0". The plan and its pass criteria are null-plan.json.

  python3 null_proof.py                 rewrites null_results.json (some minutes on 32 cores; --scale 0.02 --prefix dev for a smoke run)

Every simulated verdict comes from the shipped efficient.py; the old rule is efficient.py of the commit named in the plan, read from git.
"""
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
import efficient as new  # noqa: E402
import score  # noqa: E402

score._cp_interval = functools.lru_cache(maxsize=None)(score._cp_interval)

PLAN = json.loads((HERE / "null-plan.json").read_text(encoding="utf-8"))
LEVEL, MARGIN, LOOKS3 = PLAN["alpha_per_direction"], PLAN["margin"], [0.4, 0.7, 1.0]


def load_old():
    source = subprocess.run(["git", "-C", str(HERE), "show", PLAN["old_rule"]["commit"] + ":benchmark-skill/scripts/efficient.py"],
                            check=True, capture_output=True).stdout
    assert hashlib.sha256(source).hexdigest() == PLAN["old_rule"]["sha256"]
    module = types.ModuleType("efficient_old")
    exec(compile(source, "efficient_old.py", "exec"), module.__dict__)
    return module


old = load_old()
REAL_CALL, REAL_STRATA = {"new": new.call, "old": old.call}, new.worse_strata


def without_gates(real):
    return lambda lo, hi, m, a, b, s, dec, last, blocked: real(lo, hi, m, 0.5, 0.5, 1.0, dec, last, blocked)


new.call, old.call, new.worse_strata = without_gates(new.call), without_gates(old.call), lambda *args: []


def with_gates(*args):
    """One experiment under the shipped rules, every gate on."""
    bypass = new.call, new.worse_strata
    new.call, new.worse_strata = REAL_CALL["new"], REAL_STRATA
    try:
        return new.simulate(*args)
    finally:
        new.call, new.worse_strata = bypass


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def beta(rng, mean, icc):
    k = (1 - icc) / icc
    return rng.betavariate(mean * k, (1 - mean) * k)


# --- exact: one stratum, one look ------------------------------------------------------------------------------------------------

@functools.lru_cache(maxsize=None)
def constants(n, level):
    return new.tq(1 - level, n - 1), new.tied_variance(level, n), n / (n - 1) * (2 * n - 1) / (2 * n - 2)


def ends(w, l, n, level, rule):
    """(lo, hi) of w wins and l losses in n cases, in closed form; check_closed_form compares it with efficient.evaluate."""
    if rule == "score":
        return score.paired_interval(w, l, n, 2 * level)
    e = (w - l) / n
    t, tied, scale = constants(n, level)
    half = t * math.sqrt(max(scale * (w + l - n * e * e) / n / n, tied))
    lo = e - half
    if rule == "new" and lo > 0 and sign_p(w, w + l) > level:
        lo = 0.0
    return lo, e + half


@functools.lru_cache(maxsize=None)
def sign_p(w, d):
    return sum(math.comb(d, k) for k in range(w, d + 1)) / 2**d


def check_closed_form():
    rng = random.Random("closed form")
    for _ in range(300):
        n = rng.randrange(8, 90)
        w = rng.randrange(0, n // 2)
        l = rng.randrange(0, n // 3)
        spec = {"edits": ["e"], "cases": [{"id": str(i), "stratum": "s"} for i in range(n)], "seed": 1, "looks": [1.0], "control_fraction": 0}
        obs = {str(i): {"runs": [((0,), float(w <= i < w + l)), ((1,), float(i < w))], "control": []} for i in range(n)}
        for rule, module in (("new", new), ("old", old)):
            got = module.evaluate(spec, module.schedule(spec), obs, {})["claims"]["full"]["interval"]
            assert all(abs(x - y) < 1e-4 for x, y in zip(got, ends(w, l, n, LEVEL, rule))), (n, w, l, rule, got)


def fewest_wins(n, d, level, rule, bar):
    """The fewest wins among d cases that only one arm passed whose lower end is above the bar (d + 1 when none is)."""
    low, high = (d + 1) // 2, d + 1
    while low < high:
        mid = (low + high) // 2
        if ends(mid, d - mid, n, level, rule)[0] > bar:
            high = mid
        else:
            low = mid + 1
    return low


def log_pmf(n, k, p):
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1) + k * math.log(p) + (n - k) * math.log1p(-p)


def tail(n, k, p):
    top = min(n, max(k, int(n * p)) + int(8 * math.sqrt(n * p * (1 - p))) + 8)
    return sum(math.exp(log_pmf(n, i, p)) for i in range(k, top + 1))


def spread(n, p):
    """The counts that hold all but a negligible part of a binomial."""
    mid, width = n * p, 8 * math.sqrt(n * p * (1 - p)) + 8
    return range(max(0, int(mid - width)), min(n, int(mid + width)) + 1)


def chance(n, p10, p01, level, rule, bar):
    """The exact chance that the lower end is above the bar when B alone passes a case with chance p10 and A alone with p01."""
    pd = p10 + p01
    return sum(math.exp(log_pmf(n, d, pd)) * tail(d, fewest_wins(n, d, level, rule, bar), p10 / pd) for d in spread(n, pd))


def exact_task(task):
    n, level = task
    out = {}
    for label, rule in (("t interval alone", "old"), ("with the exact test", "new")):
        size = [tail(d, fewest_wins(n, d, level, rule, 0.0), 0.5) for d in range(n + 1)]
        out[label] = max((sum(math.exp(log_pmf(n, d, i / 100)) * size[d] for d in range(n + 1)), n, i / 100) for i in range(1, 100))
        out[label + ", at most half the cases differ"] = max((sum(math.exp(log_pmf(n, d, i / 100)) * size[d] for d in range(n + 1)), n, i / 100)
                                                             for i in range(1, 51))
    return level, out


def exact(pool):
    sizes = list(range(6, 61)) + [80, 120, 200, 400]
    levels = [LEVEL] + new.spend(LEVEL, LOOKS3)
    worst = {}
    for level, out in pool.map(exact_task, [(n, level) for level in levels for n in sizes], chunksize=1):
        for label, got in out.items():
            row = worst.setdefault(f"{level:.6f}", {})
            row[label] = max(row.get(label, (0, 0, 0)), got)
    return {level: {label: {"rate": round(r, 6), "cases": n, "discordance": pd} for label, (r, n, pd) in row.items()} for level, row in worst.items()}


# --- power and the band, exact -----------------------------------------------------------------------------------------------------

def marginals(mu, shift, sd, k=400):
    cells = [(sigmoid(t), sigmoid(t + shift)) for t in (mu + sd * new.NORMAL.inv_cdf((i + 0.5) / k) for i in range(k))]
    return (sum(a for a, _ in cells) / k, sum(b for _, b in cells) / k, sum(b * (1 - a) for a, b in cells) / k,
            sum(a * (1 - b) for a, b in cells) / k)


def solve(fn, target, lo, hi):
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if fn(mid) < target else (lo, mid)
    return lo


SIZES = sorted({round(10 * 1.04**i) for i in range(200) if 10 * 1.04**i <= PLAN["power"]["cap"]})


def need(power):
    """The smallest size on a 4% grid from which the chance stays at 80% or more for three sizes running; None past the cap."""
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


def same_verdict(n, pd):
    """The exact chance of NO_MEANINGFUL_CHANGE or IMPROVEMENT when B does nothing."""
    total = 0.0
    for d in spread(n, pd):
        good = 0.0
        for w in spread(d, 0.5) if d else [0]:
            lo, hi = ends(w, d - w, n, LEVEL, "new")
            if lo > 0 or (lo >= -MARGIN and hi <= MARGIN):
                good += math.exp(log_pmf(d, w, 0.5)) if d else 1.0
        total += math.exp(log_pmf(n, d, pd)) * good
    return total


def power_task(task):
    effect, gain, sd, a = task
    mu = solve(lambda m: marginals(m, 0, sd)[0], a, -30, 30)
    if effect == "none":
        _, _, p10, p01 = marginals(mu, 0, sd)
        return {"effect": effect, "sd": sd, "a": a, "gain": 0.0, "new": need(lambda n: same_verdict(n, p10 + p01)), "old": None}
    shift = solve(lambda s: marginals(0, s, sd)[1] - 0.5, gain, 0, 30)
    _, b, p10, p01 = marginals(mu, shift, sd)
    cells = {rule: need(lambda n: chance(n, p10, p01, LEVEL, rule, bar)) for rule, bar in (("new", 0.0), ("old", MARGIN))}
    return {"effect": effect, "sd": sd, "a": a, "gain": round(b - a, 3), "mu": mu, "shift": shift, **cells}


def power_rows(pool):
    p = PLAN["power"]
    tasks = [(e, g, sd, round(0.05 * i, 2)) for e, g in [*p["gain_at_half"].items(), ("none", 0.0)] for sd in p["sd"] for i in range(1, 20)]
    return pool.map(power_task, tasks, chunksize=1)


def suites_task(task):
    row, rule, suites = task
    _, _, p10, p01 = marginals(row["mu"], row["shift"], row["sd"])
    return {"effect": row["effect"], "a": row["a"], "rule": rule, "suites": suites, "cases": need(lambda n: chance(n, p10, p01, LEVEL / suites, rule, 0.0))}


def production_task(task):
    """The fewest cases at which a blocking rule stops a loss of 20 points 80% of the time, and how often it stops a B that does nothing."""
    name, a, icc = task
    level, bar = {"REGRESSION": (LEVEL, MARGIN), "interval below 0": (LEVEL, 0.0), "interval below 0, one-sided 5%": (2 * LEVEL, 0.0),
                  "observed loss above 10 points": (None, MARGIN)}[name]
    loss, q = PLAN["production"]["loss"], a * (1 - a) * (1 - icc)
    broken = loss / a

    def stops(n, p_loss, p_win):
        if level:
            return chance(n, p_loss, p_win, level, "new", bar)
        pd = p_loss + p_win
        return sum(math.exp(log_pmf(n, d, pd)) * tail(d, math.floor((d + n * bar + 1e-9) / 2) + 1, p_loss / pd) for d in spread(n, pd))

    n = need(lambda n: stops(n, (1 - broken) * q + loss, (1 - broken) * q))
    return {"rule": name, "a": a, "icc": icc, "cases": n, "blocks_nothing": round(stops(n, q, q), 4)}


def blocks_there(task):
    """The chance that a run on the production model blocks: an interval below 0 with the exact test, one look, no simulation error."""
    loss, a, icc = task
    q = a * (1 - a) * (1 - icc) * (1 - loss / a)
    return {"loss": loss, "a": a, "icc": icc, "blocks": round(chance(PLAN["production_run"]["cases"], q + loss, q, LEVEL, "new", 0.0), 4)}


def band(rows):
    cells = {}
    for r in rows:
        if r["effect"] != "none":
            cells.setdefault((r["effect"], r["sd"]), {})[r["a"]] = r["new"]
    good = [a for a in sorted({r["a"] for r in rows}) if all(c[a] and c[a] <= 1.5 * min(x for x in c.values() if x) for c in cells.values())]
    return [min(good), max(good), len(good) == round((max(good) - min(good)) / 0.05) + 1]


# --- simulated rows ----------------------------------------------------------------------------------------------------------------

def scenarios(prefix):
    out = []

    def add(group, label, reps, sizes, a, icc, looks, **kw):
        out.append({"group": group, "label": label, "reps": reps, "sizes": sizes, "a": a, "icc": icc, "looks": looks, **kw})

    s = PLAN["nothing"]
    for icc in s["icc"]:
        for looks in s["looks"]:
            for a in s["baselines"]:
                for n in s["cases"]:
                    add("nothing", f"baseline {a}", s["reps"], [n], [a], icc, looks)
            for group in ("nothing", "average_zero"):
                for label, m in PLAN[group]["mixes"].items():
                    for sizes in m["sizes"]:
                        add(group, label, PLAN[group]["reps"], sizes, m["a"], icc, looks, **{k: m[k] for k in ("mix", "flip", "effect") if k in m})
            e = PLAN["edits"]
            for k in (2, 3):
                for a in e["a"]:
                    for n in e["cases"]:
                        add("edits", f"{k} edits", e["reps"], [n], [a], icc, looks, edits=k)
    r = PLAN["regression"]
    for icc in r["icc"]:
        for looks in r["looks"]:
            for a in r["baselines"]:
                for n in r["cases"]:
                    add("regression", f"baseline {a}", r["reps"], [n], [a], icc, looks, effect=[-MARGIN])
    d = PLAN["drawn"]
    for i in range(d["designs"]):
        for group, average in (("average_zero", 0.0), ("regression", -MARGIN)):
            sizes, mix, a, effect, icc = drawn(random.Random(f"{prefix}/design/{group}/{i}"), average, i % 2 == 0)
            add(group, "drawn", d["reps"], sizes, a, icc, s["looks"][i // 2 % 2], effect=effect, **({} if i % 2 == 0 else {"mix": mix}))
    add("edits", "3 edits", e["reps"], [40, 12], [0.5, 0.5], 0.3, [1.0], edits=3, mix=[0.5, 0.5])
    ladder = PLAN["ladder"]
    add("ladder", "no split", ladder["reps"], [80], [0.5], 0.3, [1.0], suites=3, split=1)
    for suites in ladder["suites"]:
        for icc in ladder["icc"]:
            for looks in ladder["looks"]:
                for a in ladder["baselines"]:
                    for n in ladder["cases"]:
                        add("ladder", f"{suites} suites", ladder["reps"], [n], [a], icc, looks, suites=suites, split=suites)
    g = PLAN["strata"]
    for kind in ("harmful", "harmless"):
        for c in g[kind]:
            for icc in g["icc"]:
                effect = [c["gain"]] + [0.0] * (len(c["sizes"]) - 2) + [-c.get("loss", 0.0)]
                add(kind, "strata", g["reps"], c["sizes"], c["a"], icc, LOOKS3, effect=effect)
    f = PLAN["production"]
    for a in f["a"]:
        for icc in f["icc"]:
            for shift in (-f["loss"], 0.0, f["loss"]):
                add("production", f"{shift:+}", f["reps"], [f["cases"]], [a], icc, LOOKS3, effect=[min(shift, round(1 - a, 2))])
    f = PLAN["production_run"]
    for a in f["a"]:
        for icc in f["icc"]:
            for loss in f["losses"]:
                add("production_run", f"-{loss}", f["reps"], [f["cases"]], [a], icc, [1.0], effect=[-loss])
    return out


def drawn(rng, average, default_weights):
    """A random design whose weighted average effect is the one asked for."""
    d = PLAN["drawn"]
    while True:
        k = rng.choice((2, 2, 3, 4))
        sizes = [rng.choice(d["sizes"]) for _ in range(k)]
        mix = [n * (1 if default_weights else rng.choice(d["weight_over_share"])) for n in sizes]
        mix = [w / sum(mix) for w in mix]
        a = [rng.choice(d["a"]) for _ in sizes]
        effect = [rng.uniform(-x, 1 - x) * rng.choice((0.2, 0.5, 1)) for x in a]
        up, down = sum(w * y for w, y in zip(mix, effect) if y > 0), -sum(w * y for w, y in zip(mix, effect) if y < 0)
        if not up or not down:
            continue
        scale = (up - average) / down if up - down < average else (down + average) / up
        effect = [y * scale if (y < 0) == (up - down < average) else y for y in effect]
        if scale >= 0 and all(-x <= y <= 1 - x for x, y in zip(a, effect)) and abs(sum(w * y for w, y in zip(mix, effect)) - average) < 1e-9:
            return sizes, mix, a, effect, rng.choice(d["icc"])


def build(scn, rng, futility):
    edits = [f"e{i}" for i in range(scn.get("edits", 1))]
    strata = [str(i) for i in range(len(scn["sizes"]))]
    spec = {"edits": edits, "cases": [{"id": f"{s}-{i}", "stratum": s} for s, n in zip(strata, scn["sizes"]) for i in range(n)],
            "seed": rng.randrange(10**9), "looks": scn["looks"], "decision": {"margin": MARGIN, "futility": futility}, "control_fraction": 0}
    if "mix" in scn:
        spec["mix"] = dict(zip(strata, scn["mix"]))
    effect = dict(zip(strata, scn.get("effect", [0.0] * len(strata))))
    truth = new.beta_truth(spec, {"strata": {s: {"a": a, "icc": scn["icc"]} for s, a in zip(strata, scn["a"])}, "effects": {edits[0]: effect}}, rng)
    for c in spec["cases"]:
        if rng.random() < scn.get("flip", 0):
            truth[c["id"]]["p"]["1"] = beta(rng, scn["a"][int(c["stratum"])], scn["icc"])
    return spec, truth


def experiment(scn, seed):
    """The verdicts of one experiment: {claim: verdict}, for the old rule too in the regression rows."""
    rng = random.Random(seed)
    if scn["group"] == "ladder":
        for suite in range(scn["suites"]):
            spec, truth = build(scn, rng, 0)
            spec["decision"]["suites"] = scn["split"]
            verdict = new.simulate(spec, truth, rng)["claims"]["full"]["verdict"]
            if verdict != "INCONCLUSIVE":
                break
        return {"new full": verdict, "suites": str(suite + 1)}
    if scn["group"] in ("harmless", "harmful", "production"):
        spec, truth = build(scn, rng, 0.05)
        spec["decision"]["a_is_control"] = True
        data = rng.randrange(10**9)
        on = with_gates(spec, truth, random.Random(data))
        out = {"new full": on["claims"]["full"]["verdict"], "sessions": on["sessions"]}
        if scn["group"] != "production":
            out["rule off"] = new.simulate(spec, truth, random.Random(data))["claims"]["full"]["verdict"]
            out["stopped by the rule"] = str(out["rule off"] == "IMPROVEMENT" != out["new full"])
        return out
    if scn["group"] == "production_run":
        spec, truth = build(scn, rng, 0.05)
        spec["decision"]["production"] = True
        return {"new full": with_gates(spec, truth, rng)["claims"]["full"]["verdict"]}
    paired = scn["group"] == "regression"
    spec, truth = build(scn, rng, 0.05 if paired else 0)
    data = rng.randrange(10**9)
    out = {f"new {c}": v["verdict"] for c, v in new.simulate(spec, truth, random.Random(data))["claims"].items()}
    if paired:
        out["old full"] = old.simulate(spec, truth, random.Random(data))["claims"]["full"]["verdict"]
    return out


def run_chunk(task):
    index, scn, start, stop, prefix = task
    counts = {}
    for i in range(start, stop):
        for claim, got in experiment(scn, f"{prefix}/{index}/{i}").items():
            key, by = ("total", got) if claim == "sessions" else (got, 1)
            counts.setdefault(claim, {}).setdefault(key, 0)
            counts[claim][key] += by
    return index, counts


def merge(into, counts):
    for claim, got in counts.items():
        for verdict, k in got.items():
            into.setdefault(claim, {}).setdefault(verdict, 0)
            into[claim][verdict] += k


def check_power(task):
    """The medium effect at its exact size, through efficient.py with three looks: (verdict, sessions) per experiment."""
    row, rule, suites, n, start, stop, prefix = task
    module, hits, used = {"new": new, "old": old}[rule], 0, 0
    for i in range(start, stop):
        rng = random.Random(f"{prefix}/power/{row['a']}/{rule}/{suites}/{n}/{i}")
        spec = {"edits": ["e"], "cases": [{"id": str(j), "stratum": "s"} for j in range(n)], "seed": rng.randrange(10**9), "looks": LOOKS3,
                "decision": {"suites": suites}}
        truth = {}
        for j in range(n):
            t = row["mu"] + row["sd"] * rng.gauss(0, 1)
            truth[str(j)] = {"p": {"0": sigmoid(t), "1": sigmoid(t + row["shift"])}, "control": 0.0}
        r = module.simulate(spec, truth, rng)
        hits += r["claims"]["full"]["verdict"] == "IMPROVEMENT"
        used += r["sessions"]
    return row["a"], rule, suites, n, hits, used, stop - start


# --- calibration -------------------------------------------------------------------------------------------------------------------

def calibrate(rates, band, rng):
    """Follow the calibration rule on one world's true baselines. Return (visited rows, chosen row)."""
    c = PLAN["calibration"]
    order, visited = list(c["levels"]), []
    for m in range(len(c["models"])):
        i, seen = 1, set()
        while 0 <= i < len(order) and i not in seen:
            seen.add(i)
            cases = [beta(rng, rates[m, order[i]], c["icc"]) for _ in range(c["cases_per_level"])]
            runs = [rng.random() < p for p in cases]
            row = {"model": m, "level": order[i], "n": len(cases), "a": sum(runs), "cases": cases, "runs": runs}
            visited.append(row)
            if band[0] <= row["a"] / row["n"] <= band[1]:
                break
            i += 1 if row["a"] / row["n"] > band[1] else -1
        else:
            continue
        break
    chosen = new.plan({"edits": ["e"], "strata": {"s": {"cases": 1, "a": 0.5, "icc": 0.3}}, "effects": {"e": {"s": 0.2}}, "case_counts": [],
                       "calibration": visited, "decision": {"a_is_control": True}})["calibrated"]
    return visited, chosen


def verdict_of(a_runs, b_runs):
    n = len(a_runs)
    spec = {"edits": ["e"], "cases": [{"id": str(i), "stratum": "s"} for i in range(n)], "seed": 1, "looks": [1.0], "control_fraction": 0}
    obs = {str(i): {"runs": [((0,), float(a)), ((1,), float(b))], "control": []} for i, (a, b) in enumerate(zip(a_runs, b_runs))}
    return new.evaluate(spec, new.schedule(spec), obs, {})["claims"]["full"]["verdict"]


def pipeline(task):
    start, stop, prefix, band, sizes = task
    c, out = PLAN["calibration"], {}

    def count(key, by=1):
        out[key] = out.get(key, 0) + by

    for w in range(start, stop):
        rng = random.Random(f"{prefix}/calibration/{w}")
        centre = rng.gauss(*c["centre"])
        rates = {(m, name): min(0.995, max(0.005, sigmoid(centre + x + y))) for m, x in enumerate(c["models"]) for name, y in c["levels"].items()}
        visited, row = calibrate(rates, band, rng)
        count("worlds")
        count("calibration sessions", sum(r["n"] for r in visited))
        if row is None:
            count("no level in the band")
            row = min(visited, key=lambda r: max(band[0] - r["a"] / r["n"], r["a"] / r["n"] - band[1]))
        else:
            count(f"chosen on model {row['model']}")
        true, measured = rates[row["model"], row["level"]], row["a"] / row["n"]
        near = lambda x: f"{min(0.95, max(0.05, round(x * 20) / 20)):.2f}"
        n = max(sizes[near(x)] for x in (max(0.15, measured - 0.18), measured, measured + 0.18))
        scn = {"group": "nothing", "sizes": [n], "a": [true], "icc": c["icc"], "looks": LOOKS3}
        spec, truth = build(scn, rng, 0)
        scored = new.simulate(spec, truth, rng)
        count("fresh cases, A rerun", scored["claims"]["full"]["verdict"] == "IMPROVEMENT")
        count("scored cases", n)
        if band[0] <= measured <= 8.5 / 30:
            count("measured 6 to 8 of 30")
            count("measured 6 to 8 of 30, scored run at the floor", scored["looks"][-1]["a_rate"] <= MARGIN)
        if band[0] <= measured <= band[1]:
            count("true baseline in the band", band[0] <= true <= band[1])
            count("true baseline in 0.10 to 0.75", 0.10 <= true <= 0.75)
            count("cases at the true baseline over the fewest", sizes[near(true)] / min(sizes.values()))
        count("trap: whole level, calibration A reused", verdict_of(row["runs"], [rng.random() < p for p in row["cases"]]) == "IMPROVEMENT")
        failed = [p for p, r in zip(row["cases"], row["runs"]) if not r]
        if len(failed) >= 8:
            count("worlds with 8 failed cases")
            count("trap: only the cases A failed, that score reused", verdict_of([False] * len(failed), [rng.random() < p for p in failed]) == "IMPROVEMENT")
            count("only the cases A failed, A rerun", verdict_of([rng.random() < p for p in failed], [rng.random() < p for p in failed]) == "IMPROVEMENT")
    return out


# --- the run -------------------------------------------------------------------------------------------------------------------------

def chunks(total, size=250):
    return [(i, min(i + size, total)) for i in range(0, total, size)]


def criteria(res):
    rate = lambda r, claim, verdict: r["counts"].get(claim, {}).get(verdict, 0) / r["reps"]
    rows = res["rows"]
    group = lambda g: [r for r in rows if r["group"] == g]
    worst = lambda rs, claim, verdict: max((rate(r, claim, verdict), r["label"], r["sizes"], r["icc"], len(r["looks"])) for r in rs)
    exact_ok = all(row["with the exact test"]["rate"] <= float(level) + 1e-6 for level, row in res["exact"].items())
    c1 = worst(group("nothing"), "new full", "IMPROVEMENT")
    zero = worst(group("average_zero"), "new full", "IMPROVEMENT")
    edits = max((rate(r, f"new e{i}", "IMPROVEMENT") - LEVEL / r["edits"], r["label"], r["sizes"], r["a"], r["icc"], len(r["looks"]), i)
                for r in group("edits") for i in range(r["edits"]))
    reg = group("regression")
    c3 = worst(group("nothing"), "new full", "REGRESSION")
    total = {rule: sum(r["counts"][f"{rule} full"].get("REGRESSION", 0) for r in reg) / sum(r["reps"] for r in reg) for rule in ("new", "old")}
    cells = [r for r in res["power"] if r["effect"] != "none"]
    not_fewer = [(r["effect"], r["sd"], r["a"]) for r in cells if r["new"] is None or (r["old"] is not None and r["new"] >= r["old"])]
    cal = res["calibration"]["fresh cases, A rerun"] / res["calibration"]["worlds"]
    ladder = {split: worst([r for r in group("ladder") if (r["label"] != "no split") == split], "new full", "IMPROVEMENT") for split in (True, False)}
    blocked = max((r["counts"]["stopped by the rule"].get("True", 0) / r["counts"]["rule off"]["IMPROVEMENT"], r["sizes"], r["a"], r["icc"]) for r in group("harmless"))
    review = [r for r in group("harmful") if r["effect"] == [0.23, -0.9]]
    caught = min((rate(r, "new full", "REGRESSION"), r["a"], r["icc"]) for r in group("production") if r["label"] == "-0.2")
    there = {(r["loss"], r["a"], r["icc"]): r["blocks"] for r in res["production_run"]}
    least = min((v, a, icc) for (loss, a, icc), v in there.items() if loss == 0.2)
    harmless = max((v, a, icc) for (loss, a, icc), v in there.items() if loss == 0)
    gap = max((abs(rate(r, "new full", "REGRESSION") - there[-r["effect"][0], r["a"][0], r["icc"]]), r["label"], r["a"], r["icc"]) for r in group("production_run"))
    return {"C1": {"passed": exact_ok and c1[0] <= LEVEL, "exact": exact_ok, "worst_simulated": c1, "rows": len(group("nothing"))},
            "C2": {"passed": zero[0] <= 0.030 and edits[0] <= 0.005, "worst_average_zero": zero, "worst_edit_excess": edits},
            "C3": {"passed": c3[0] <= LEVEL and total["new"] - total["old"] <= 0.001, "worst": c3, "regression_rows_total": total,
                   "worst_regression_row": {rule: worst(reg, f"{rule} full", "REGRESSION") for rule in ("new", "old")}},
            "C4": {"passed": not not_fewer, "cells": len(cells), "failures": not_fewer},
            "C5": {"passed": cal <= LEVEL, "rate": cal},
            "C6": {"passed": ladder[True][0] <= LEVEL, "worst": ladder[True], "without_the_split": ladder[False][0]},
            "C7": {"passed": blocked[0] <= 0.05 and worst(review, "new full", "IMPROVEMENT")[0] <= 0.05, "worst_harmless_block": blocked,
                   "review_case": worst(review, "new full", "IMPROVEMENT"), "review_case_rule_off": worst(review, "rule off", "IMPROVEMENT")},
            "C8": {"passed": caught[0] >= 0.8, "fewest_caught": caught},
            "C9": {"passed": least[0] >= 0.8 and harmless[0] <= LEVEL and gap[0] <= 0.02, "fewest_caught": least, "most_harmless_blocked": harmless,
                   "largest_gap_to_the_scorer": gap}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--scale", type=float, default=1.0, help="share of the planned replicates, for a smoke run")
    ap.add_argument("--prefix", default=PLAN["seed_prefix"])
    ap.add_argument("--out", default=str(HERE / "null_results.json"))
    args = ap.parse_args(argv)
    began = time.time()
    check_closed_form()
    scale = lambda reps: max(50, round(reps * args.scale))
    with multiprocessing.Pool(args.workers) as pool:
        res = {"prefix": args.prefix, "scale": args.scale, "exact": exact(pool), "power": power_rows(pool)}
        res["band"] = band(res["power"])
        rows = [{**s, "reps": scale(s["reps"]), "counts": {}} for s in scenarios(args.prefix)]
        tasks = [(i, r, a, b, args.prefix) for i, r in enumerate(rows) for a, b in chunks(r["reps"])]
        for i, counts in pool.imap_unordered(run_chunk, tasks):
            merge(rows[i]["counts"], counts)
        res["rows"] = rows
        picked = [r for r in res["power"] if r["effect"] != "none" and r["sd"] == 1 and r["a"] in (0.20, 0.40, 0.60, 0.80)]
        res["power_suites"] = pool.map(suites_task, [(r, "new", k) for r in picked for k in PLAN["power"]["suites"]] + [(r, "score", 1) for r in picked], chunksize=1)
        res["production_sizes"] = pool.map(production_task, [(rule, a, icc) for rule in ("REGRESSION", "interval below 0", "interval below 0, one-sided 5%", "observed loss above 10 points")
                                                             for a in PLAN["production"]["a"] for icc in PLAN["production"]["icc"]], chunksize=1)
        there = PLAN["production_run"]
        res["production_run"] = pool.map(blocks_there, [(loss, a, icc) for loss in there["losses"] for a in there["enumerated_a"] for icc in there["icc"]], chunksize=1)
        one_look = {(r["a"], r["suites"]): r["cases"] for r in res["power_suites"] if r["effect"] == "medium" and r["rule"] == "new"}
        medium = [r for r in picked if r["effect"] == "medium"]
        runs = [(r, "new", k, round(one_look[r["a"], k] * f)) for r in medium for k in (1, 3) for f in (1, 1.1, 1.2, 1.3)] + [(r, "old", 1, r["old"]) for r in medium if r["a"] == 0.40]
        checks = {}
        for a, rule, suites, n, hits, used, reps in pool.imap_unordered(check_power, [(*r, a, b, args.prefix) for r in runs for a, b in chunks(scale(PLAN["power"]["check_reps"]), 50)]):
            got = checks.setdefault((a, rule, suites, n), {"a": a, "rule": rule, "suites": suites, "cases": n, "hits": 0, "sessions": 0, "reps": 0})
            got["hits"], got["sessions"], got["reps"] = got["hits"] + hits, got["sessions"] + used, got["reps"] + reps
        res["power_check"] = [{**v, "power": round(v["hits"] / v["reps"], 3), "mean_sessions": round(v["sessions"] / v["reps"], 1),
                               "max_sessions": 3 * v["cases"]} for _, v in sorted(checks.items())]
        sizes = {f"{r['a']:.2f}": r["new"] for r in res["power"] if r["effect"] == "medium" and r["sd"] == 1}
        totals = {}
        for got in pool.imap_unordered(pipeline, [(a, b, args.prefix, list(new.BAND), sizes) for a, b in chunks(scale(PLAN["calibration"]["reps"]))]):
            for k, v in got.items():
                totals[k] = totals.get(k, 0) + v
        res["calibration"] = totals
    res["criteria"] = criteria(res)
    for r in res["power"]:
        r.pop("mu", None), r.pop("shift", None)
    res["seconds"] = round(time.time() - began)
    listed = lambda v: "[\n" + ",\n".join(map(json.dumps, v)) + "]" if isinstance(v, list) else json.dumps(v)
    Path(args.out).write_text("{" + ",\n".join(f'"{k}": {listed(v)}' for k, v in res.items()) + "}\n", encoding="utf-8")
    for k in ("band", "power_suites", "power_check", "production_sizes", "production_run", "calibration", "criteria", "seconds"):
        print(k, listed(res[k]))
    return 0 if all(c["passed"] for c in res["criteria"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
