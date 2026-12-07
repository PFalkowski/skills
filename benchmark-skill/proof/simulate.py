#!/usr/bin/env python3
"""Proof (a) and (b): false verdicts and power of the efficient design against the current method.

Cases are drawn from the pass rates of the scored runs in real_runs.json (stratum mixes and case heterogeneity
as measured). Everything is seeded; `python3 simulate.py [--sims N] [--power-sims N]` rewrites results.json and tables.md.
"""
import argparse
import functools
import json
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import efficient  # noqa: E402
import score  # noqa: E402

REAL = json.loads((HERE / "real_runs.json").read_text(encoding="utf-8"))
MIXES = {"slice": "439", "filing": "440", "tier": "441"}
GATES = 4
LOOKS = [0.4, 0.7, 1.0]
CONTROL = 0.25


def pool(bench):
    """Per stratum, the (A rate, control rate) of each real test case, both models pooled."""
    out = {}
    for data in REAL[bench].values():
        for cid, stratum, _, split in data["cases"]:
            if split == "test":
                rate = lambda arm: sum(ch == "1" for ch in data["pass"][arm][cid]) / len(data["pass"][arm][cid])
                out.setdefault(stratum, []).append((rate("a"), rate("control")))
    return out


def draw_cases(name, rng, scale=1.0):
    pools = pool(MIXES[name])
    real = {s: len(v) // 2 for s, v in pools.items()}
    counts = {s: max(1, round(n * scale)) for s, n in real.items()}
    total = sum(counts.values())
    mix = {s: n / total for s, n in counts.items()}
    mu = {s: sum(a for a, _ in v) / len(v) for s, v in pools.items()}
    cases = [(f"{s}{i}", s, *rng.choice(pools[s])) for s in sorted(counts) for i in range(counts[s])]
    return cases, mix, mu, pools


def fix_rates(deltas, mix, mu):
    """Per edit, the share of cases it can change that it does change: gains come from failing cases, losses from passing."""
    room = sum(mix[s] * (1 - mu[s]) for s in mix)
    loss = sum(mix[s] * mu[s] for s in mix)
    return [d / room if d >= 0 else d / loss for d in deltas]


def truth_for(cases, mix, mu, pools, deltas, arms, rng, corr=1.0):
    """Return {case: {"p": {arm: prob}, "control": prob}}. An edit fixes a share of the failing cases outright.

    With corr below 1, a case's edited arms start from another case's rate: a null with many cases that flip.
    """
    fixes, truth = fix_rates(deltas, mix, mu), {}
    for cid, s, pa, pc in cases:
        start = pa if rng.random() < corr else rng.choice(pools[s])[0]
        p = efficient.arm_probs(arms, start, fixes, rng.random())
        p["0" * len(deltas)] = pa
        truth[cid] = {"p": p, "control": pc}
    return truth


def new_design(name, deltas, seed, edits=("edit",), generators=None, corr=1.0, scale=1.0, margin=0.10, per=2, alpha=0.05):
    rng = random.Random(seed)
    cases, mix, mu, pools = draw_cases(name, rng, scale)
    base = {"edits": list(edits), "generators": generators or {}}
    arms = sorted(set(efficient.make_arms(base)) | {"0" * len(edits), "1" * len(edits)})
    truth = truth_for(cases, mix, mu, pools, deltas, arms, rng, corr)
    gates = [f"g{i}" for i in range(GATES)]
    truth.update({g: {"p": {a: 1.0 for a in arms}, "control": 1.0} for g in gates})
    spec = {**base, "cases": [{"id": c[0], "stratum": c[1]} for c in cases], "gate_cases": gates, "mix": mix,
            "seed": rng.randrange(10**9), "looks": LOOKS, "control_fraction": CONTROL, "arms_per_case": per,
            "decision": {"margin": margin, "alpha": alpha}}
    return efficient.simulate(spec, truth, rng)


@functools.lru_cache(maxsize=None)
def interval(wins, losses, n, alpha):
    return score.paired_interval(wins, losses, n, alpha)


def current_method(name, delta, seed, corr=1.0, scale=1.0, margin=0.10, trials=2, alpha=0.05):
    """The current method on the same truth: all arms on every case, `trials` runs each, reliable success."""
    rng = random.Random(seed)
    cases, mix, mu, pools = draw_cases(name, rng, scale)
    truth = truth_for(cases, mix, mu, pools, [delta], ["0", "1"], rng, corr)
    run = lambda p: all(rng.random() < p for _ in range(trials))
    a = [run(truth[c[0]]["p"]["0"]) for c in cases]
    b = [run(truth[c[0]]["p"]["1"]) for c in cases]
    ctl = [run(truth[c[0]]["control"]) for c in cases]
    n = len(cases)
    wins, losses = sum(y and not x for x, y in zip(a, b)), sum(x and not y for x, y in zip(a, b))
    lo, hi = interval(wins, losses, n, alpha)
    a_rate = sum(a) / n
    if hi < -margin:
        v = "REGRESSION"
    elif a_rate <= margin or (sum(a) - sum(ctl)) / n <= margin:
        v = "INCONCLUSIVE"
    elif lo > margin:
        v = "IMPROVEMENT"
    elif lo >= -margin and hi <= margin:
        v = "NO_MEANINGFUL_CHANGE"
    else:
        v = "INCONCLUSIVE"
    return v, 6 * (n + GATES)


def tally(values):
    out = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return out


def false_rates(name, sims, corr, tag, deltas=(0.0,), **kw):
    out = {"improvement": 0, "regression": 0, "nmc": 0}
    sessions = []
    for i in range(sims):
        r = new_design(name, list(deltas), f"{tag}-{name}-{corr}-{i}", corr=corr, **kw)
        v = r["claims"]["full"]["verdict"]
        out["improvement"] += v == "IMPROVEMENT"
        out["regression"] += v == "REGRESSION"
        out["nmc"] += v == "NO_MEANINGFUL_CHANGE"
        sessions.append(r["sessions"])
    out.update(sims=sims, mean_sessions=round(sum(sessions) / sims, 1), max_sessions=r["max_sessions"])
    return out


def factorial(sims, tag="final2-factorial"):
    """Edits that do nothing are not called. Each row: scenario -> verdict counts per claim."""
    out = {}
    scenarios = {
        "two edits, both zero": (("e1", "e2"), {}, [0.0, 0.0]),
        "two edits, e1 +0.30, e2 zero": (("e1", "e2"), {}, [0.30, 0.0]),
        "three edits in a half fraction, e1 +0.30, others zero": (("e1", "e2", "e3"), {"e3": ["e1", "e2"]}, [0.30, 0.0, 0.0]),
        "three edits in a half fraction, all zero": (("e1", "e2", "e3"), {"e3": ["e1", "e2"]}, [0.0, 0.0, 0.0]),
    }
    for label, (edits, gens, deltas) in scenarios.items():
        counts = {}
        for i in range(sims):
            r = new_design("filing", deltas, f"{tag}-{label}-{i}", edits=edits, generators=gens)
            for claim, c in r["claims"].items():
                counts.setdefault(claim, {}).setdefault(c["verdict"], 0)
                counts[claim][c["verdict"]] += 1
        out[label] = counts
    return out


def power(sims, tag="final2-power"):
    rows = []
    for name in MIXES:
        for margin in (0.10, 0.05):
            for delta in (0.10, 0.15, 0.20, 0.25, 0.30):
                real_n = sum(len(v) // 2 for v in pool(MIXES[name]).values())
                cur_sessions = 6 * (real_n + GATES)
                per_case = 2 + CONTROL
                scale = (cur_sessions - 4 * GATES) / per_case / real_n
                cells = {"current": [], "new_same_cases": [], "new_same_sessions": []}
                used = {"new_same_cases": [], "new_same_sessions": []}
                for i in range(sims):
                    seed = f"{tag}-{name}-{margin}-{delta}-{i}"
                    cells["current"].append(current_method(name, delta, seed, margin=margin)[0])
                    r = new_design(name, [delta], seed, margin=margin)
                    cur_new_max = r["max_sessions"]
                    cells["new_same_cases"].append(r["claims"]["full"]["verdict"])
                    used["new_same_cases"].append(r["sessions"])
                    r = new_design(name, [delta], seed, margin=margin, scale=scale)
                    cells["new_same_sessions"].append(r["claims"]["full"]["verdict"])
                    used["new_same_sessions"].append(r["sessions"])
                rows.append({"mix": name, "margin": margin, "effect": delta, "sims": sims, "current_sessions": cur_sessions,
                             "new_same_cases_max_sessions": cur_new_max,
                             "power": {k: round(sum(v == "IMPROVEMENT" for v in vs) / sims, 3) for k, vs in cells.items()},
                             "mean_sessions": {k: round(sum(u) / sims, 1) for k, u in used.items()},
                             "cases_same_sessions": round(real_n * scale)})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=2000)
    ap.add_argument("--power-sims", type=int, default=500)
    ap.add_argument("--only", choices=["a", "b"])
    args = ap.parse_args(argv)
    out = {"looks": LOOKS, "control_fraction": CONTROL, "gate_cases": GATES}
    t0 = time.time()
    if args.only in (None, "a"):
        out["false_verdicts"] = {f"{name} corr {corr}": false_rates(name, args.sims, corr, "final2-null")
                                 for name in MIXES for corr in (1.0, 0.5)}
        out["boundary"] = {f"{name} effect {d:+.2f}": false_rates(name, args.sims, 1.0, "final2-edge", deltas=(d,))
                           for name in MIXES for d in (0.10, -0.10, 0.15, -0.15)}
        out["factorial"] = factorial(args.sims)
        out["current_method_null"] = {name: tally(current_method(name, 0.0, f"final2-null-current-{name}-{i}")[0]
                                                  for i in range(args.sims)) for name in MIXES}
    if args.only in (None, "b"):
        out["power"] = power(args.power_sims)
    out["seconds"] = round(time.time() - t0)
    (HERE / "results.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "power"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
