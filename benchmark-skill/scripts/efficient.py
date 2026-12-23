#!/usr/bin/env python3
"""Efficient design: one run per case and arm, a regression on the edits, a sampled control, sequential looks.

  efficient.py schedule SPEC.json            the seeded case order, arms and control cases to run
  efficient.py analyze SPEC.json ROWS.jsonl  the verdict at the first look that stops, or "continue"
  efficient.py plan PLAN.json                sessions and cost by simulation from pilot rates
"""

import argparse
import itertools
import json
import math
import random
import sys
from statistics import NormalDist

NORMAL = NormalDist()
DEFAULTS = {"margin": 0.10, "alpha": 0.05, "min_clusters": 1, "quality_floor": 0.0, "futility": 0.05,
            "last_allowed_suite": True, "earlier_suite_effects": [], "sampling": "representative",
            "holdout_frozen": True, "grader_validated": True, "a_is_control": False, "suites": 1, "production": False,
            "non_inferior": False, "preserved_share": 0.5}
BAND = (0.20, 0.60)
SMALL = "small gain: the interval lies within the margin"


def tq(p, df):
    """Student t quantile by the Abramowitz-Stegun series; exact enough for df of 5 or more."""
    z = NORMAL.inv_cdf(p)
    if df >= 1e6:
        return z
    g = ((z**3 + z) / 4, (5 * z**5 + 16 * z**3 + 3 * z) / 96, (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / 384,
         (79 * z**9 + 776 * z**7 + 1482 * z**5 - 1920 * z**3 - 945 * z) / 92160)
    return z + sum(c / df ** (i + 1) for i, c in enumerate(g))


def spend(alpha_dir, fractions):
    """Lan-DeMets O'Brien-Fleming spending: the one-sided level to use at each look, by increments."""
    zc = NORMAL.inv_cdf(1 - alpha_dir / 2)
    cum = [2 * (1 - NORMAL.cdf(zc / math.sqrt(t))) for t in fractions]
    return [c - (cum[i - 1] if i else 0.0) for i, c in enumerate(cum)]


def make_arms(spec):
    edits, gens = spec["edits"], spec.get("generators", {})
    free = [e for e in edits if e not in gens]
    arms = []
    for combo in itertools.product((0, 1), repeat=len(free)):
        v = dict(zip(free, combo))
        for e, parts in gens.items():
            v[e] = sum(v[p] for p in parts) % 2
        arms.append("".join(str(v[e]) for e in edits))
    return arms


def aliases(spec):
    """Which interactions each main effect is confounded with, from the generators."""
    group = {frozenset()}
    for e, parts in spec.get("generators", {}).items():
        group |= {g ^ frozenset([e, *parts]) for g in group}
    return {e: sorted("*".join(sorted(g ^ {e})) for g in group if g and g ^ {e}) for e in spec["edits"]}


def schedule(spec):
    """Seeded run order: stratified shuffle, balanced arm subsets, a stratified control subsample."""
    rng = random.Random(spec["seed"])
    arms = make_arms(spec)
    base, full = "0" * len(spec["edits"]), "1" * len(spec["edits"])
    if full not in arms:
        raise ValueError("the full-B arm %s is not in the design: the full claim needs it, so choose generators that include it" % full)
    by_stratum = {}
    for c in spec["cases"]:
        by_stratum.setdefault(c["stratum"], []).append(c["id"])
    keyed, control = [], set()
    sub = spec.get("subsample")
    for s in sorted(by_stratum):
        if sub:
            pick = random.Random(f"{sub['seed']}-{s}").sample(sorted(by_stratum[s]), max(1, round(sub["fraction"] * len(by_stratum[s]))))
            by_stratum[s] = [c for c in by_stratum[s] if c in pick]
        ids = rng.sample(by_stratum[s], len(by_stratum[s]))
        keyed += [((i + rng.random()) / len(ids), c, s) for i, c in enumerate(ids)]
        frac = 0 if decision(spec)["a_is_control"] else spec.get("control_fraction", 1.0)
        control |= set(rng.sample(ids, min(len(ids), max(2, round(frac * len(ids))))) if frac else [])
    extra = max(0, min(spec.get("arms_per_case", len(spec["edits"]) + 1), len(arms)) - 2)
    others = [a for a in arms if a not in (base, full)]
    combos, pool, rows = list(itertools.combinations(others, extra)), [], []
    for _, cid, s in sorted(keyed):
        if not pool:
            pool = rng.sample(combos, len(combos))
        run = [base, full, *pool.pop()]
        rows.append({"case": cid, "stratum": s, "arms": sorted(run), "control": cid in control})
    n = len(rows)
    fractions = [1.0] if decision(spec)["production"] else spec.get("looks", [0.4, 0.7, 1.0])
    looks = [max(1, round(f * n)) for f in fractions]
    gates = [{"case": g, "arms": [base, full], "trials": spec.get("gate_trials", 2)} for g in spec.get("gate_cases", [])]
    return {"gates": gates, "cases": rows, "looks": looks, "fractions": fractions}


def sessions(sched, n_cases=None):
    rows = sched["cases"][:n_cases]
    return (sum(len(r["arms"]) + r["control"] for r in rows) + sum(len(g["arms"]) * g["trials"] for g in sched["gates"]))


def _inv(m):
    n = len(m)
    a = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(m)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(a[r][c]))
        if abs(a[piv][c]) < 1e-9:
            return None
        a[c], a[piv] = a[piv], a[c]
        a[c] = [v / a[c][c] for v in a[c]]
        for r in range(n):
            if r != c and a[r][c]:
                a[r] = [v - a[r][c] * w for v, w in zip(a[r], a[c])]
    return [row[n:] for row in a]


def _mul(a, b):
    return [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]


def fit(clusters, p):
    """OLS of pass on (1, edit bits) with errors clustered by case. Return (beta, covariance, cases) or None."""
    xtx, xty, n = [[0.0] * p for _ in range(p)], [0.0] * p, 0
    for rows in clusters:
        for x, y in rows:
            n += 1
            for i in range(p):
                xty[i] += x[i] * y
                for j in range(p):
                    xtx[i][j] += x[i] * x[j]
    g, inv = len(clusters), _inv(xtx)
    if inv is None or g <= p:
        return None
    beta = [sum(inv[i][j] * xty[j] for j in range(p)) for i in range(p)]
    meat = [[0.0] * p for _ in range(p)]
    for rows in clusters:
        u = [sum(x[i] * (y - sum(b * v for b, v in zip(beta, x))) for x, y in rows) for i in range(p)]
        for i in range(p):
            for j in range(p):
                meat[i][j] += u[i] * u[j]
    scale = g / (g - 1) * (n - 1) / (n - p)
    return beta, [[scale * v for v in row] for row in _mul(_mul(inv, meat), inv)], g


def tied_variance(level, g):
    """Smallest variance of the effect: with no difference in g cases, the chance of one is below 1 - level**(1/g)."""
    return ((1 - level ** (1 / g)) / NORMAL.inv_cdf(1 - level)) ** 2


def effective_cases(parts):
    """Cases a stratified estimate is worth, for weights w and stratum sizes g: 1 / sum(w^2 / g)."""
    return 1 / sum(w2 / g for w2, _, g in parts)


def combine(use, c, mix, level):
    pc, total = len(c), sum(use[s][2] for s in use)
    est = sum(mix[s] * sum(ci * b for ci, b in zip(c, use[s][0])) for s in use)
    parts = [(mix[s] ** 2, sum(c[i] * use[s][1][i][j] * c[j] for i in range(pc) for j in range(pc))
              + 4 / use[s][2] ** 2 * (mix[s] > use[s][2] / total + 1e-9), use[s][2]) for s in use]
    raw = sum(w2 * v for w2, v, _ in parts)
    floor = tied_variance(level, effective_cases(parts))
    df = raw ** 2 / sum((w2 * v) ** 2 / (g - 1) for w2, v, g in parts) if raw > floor else effective_cases(parts) - 1
    return est, math.sqrt(max(raw, floor)), df, parts


def estimate(obs, order, strata, mix, k, contrasts, levels):
    """Mix-weighted risk differences. obs[case] = {"runs": [(bits, y)], "control": [y]}.

    The full-B claim is decided from the all-off and all-on runs alone, so no interaction among the edits
    can move it; the per-edit claims come from the factorial fit over every run.

    The variance is at least what the exact all-tied bound allows (see tied_variance), so a run of ties
    cannot give a zero-width interval. A stratum that weighs more than its share of the cases counts as if four
    more of its cases had differed, because a small one often shows no loss where there is one.
    """
    p, fits, ends, ctl_fits = k + 1, {}, {}, {}
    for s in sorted(set(strata.values())):
        cases = [c for c in order if strata[c] == s and obs[c]["runs"]]
        got = fit([[((1.0,) + tuple(float(b) for b in bits), y) for bits, y in obs[c]["runs"]] for c in cases], p)
        if got is not None:
            fits[s] = got
        ends[s] = fit([[((1.0, float(all(bits))), y) for bits, y in obs[c]["runs"] if all(bits) or not any(bits)]
                       for c in cases], 2)
        if ends[s] is None:
            return None
        ctl_fits[s] = fit([[((1.0, 0.0), y) for y in obs[c]["control"]] + [((1.0, 1.0), y) for bits, y in obs[c]["runs"] if not any(bits)]
                           for c in cases if obs[c]["control"]], 2)
    out = {"a_rate": sum(mix[s] * ends[s][0][0] for s in ends),
           "b_rate": sum(mix[s] * sum(ends[s][0]) for s in ends), "claims": {}}
    for name, c in contrasts.items():
        if name == "full":
            use, c = ends, [0.0, 1.0]
        elif len(fits) == len(ends):
            use = fits
        else:
            continue
        out["claims"][name] = combine(use, c, mix, levels[name])
    out["control"] = None
    if all(v is not None for v in ctl_fits.values()):
        out["control"] = {name: combine(ctl_fits, [0.0, 1.0], mix, levels[name]) for name in contrasts}
    ctl = {s: [] for s in strata.values()}
    for c in order:
        base = [y for bits, y in obs[c]["runs"] if not any(bits)]
        if obs[c]["control"] and base:
            ctl[strata[c]].append(sum(base) / len(base) - sum(obs[c]["control"]) / len(obs[c]["control"]))
    out["sensitivity"] = None
    if all(len(d) > 1 for d in ctl.values()):
        out["sensitivity"] = sum(mix[s] * sum(d) / len(d) for s, d in ctl.items())
    out["strata"] = {s: (fitted[0][1], fitted[1][1][1], fitted[2]) for s, fitted in ends.items()}
    return out


def counts(obs, order):
    flips = [sum(y if all(bits) else -y for bits, y in obs[c]["runs"] if all(bits) or not any(bits)) for c in order]
    return flips.count(1), flips.count(-1), len(flips)


def paired_p_of(wins, losses):
    n = wins + losses
    return sum(math.comb(n, j) for j in range(wins, n + 1)) / 2**n


def paired_p(obs, order, sign=1):
    """One-sided exact paired test: the chance of at least this many wins (losses for sign -1) among the cases only one arm passed, if B does nothing."""
    wins, losses, _ = counts(obs, order)
    return paired_p_of(*((wins, losses) if sign == 1 else (losses, wins)))


def control_flips(obs, order):
    flips = [sum(y for bits, y in obs[c]["runs"] if not any(bits)) - obs[c]["control"][0] for c in order if obs[c]["control"]]
    return flips.count(1), flips.count(-1)


def derived_margin(est, obs, order, c, level, share):
    if est["control"] is None:
        return None, None
    e, se, df, _ = est["control"][c]
    m1 = e - tq(1 - level, df) * se
    if m1 > 0 and paired_p_of(*control_flips(obs, order)) > level:
        m1 = 0.0
    return m1, (1 - share) * m1


def per_stratum(obs, order, strata, est, level):
    """Each stratum's effect of B and its interval at a one-sided level; an end counts as past 0 only when the exact paired test agrees."""
    out = {}
    for s, (e, v, g) in est["strata"].items():
        half = tq(1 - level, g - 1) * math.sqrt(max(v, tied_variance(level, g)))
        ends, cases = [e - half, e + half], [c for c in order if strata[c] == s]
        for i, sign in enumerate((1, -1)):
            if ends[i] * sign > 0 and paired_p(obs, cases, sign) > level:
                ends[i] = 0.0
        out[s] = {"cases": g, "effect": round(e, 4), "interval": [round(x, 4) for x in ends]}
    return out


def conditional_power(est, parts, n_now, n_final, level_final, margin, non_inferior=False):
    """Chance of a decisive verdict at the last look if the current estimate is the true effect.

    parts: (squared weight, variance, cases) per stratum. Variances shrink with the cases; the tied floor is taken at the last look's level.
    """
    grow = n_final / n_now
    se_f = math.sqrt(max(sum(w2 * v for w2, v, _ in parts) / grow, tied_variance(level_final, effective_cases(parts) * grow)))
    s = max(1e-9, se_f * math.sqrt(1 - 1 / grow))
    z = NORMAL.inv_cdf(1 - level_final)
    cdf = lambda x: NORMAL.cdf((x - est) / s)
    lo, hi = -margin + z * se_f, min(z * se_f, margin - z * se_f)
    if non_inferior:
        return 1 - cdf(lo) + cdf(-z * se_f)
    power = 1 - cdf(z * se_f) + cdf(-margin - z * se_f)
    return power + (cdf(hi) - cdf(lo) if lo < hi else 0.0)


def worse_strata(rows, m, last):
    """The strata that stop an IMPROVEMENT or NON_INFERIOR: the interval is below 0 or, while more cases are still to come, the observed effect is below -margin."""
    return sorted(s for s, r in rows.items() if r["interval"][1] < 0 or (r["effect"] < -m and not last))


def call(lo, hi, m, a_rate, b_rate, sens, dec, last, blocked, m2=None):
    if dec["production"] and hi < 0:
        return "REGRESSION", "interval below 0 on the production model"
    if dec["non_inferior"] and hi < 0:
        return "REGRESSION", "interval below 0"
    if hi < -m:
        return "REGRESSION", "interval below -margin"
    ceiling = a_rate >= dec["ceiling_rate"]
    if a_rate <= m or (ceiling and not dec["last_allowed_suite"]):
        return "INCONCLUSIVE", "floor effect" if a_rate <= m else "ceiling: run the next rung"
    if any(e < -m for e in dec["earlier_suite_effects"]):
        return "INCONCLUSIVE", "earlier loss"
    if dec["non_inferior"]:
        if m2 is None or m2 <= 0:
            return "INCONCLUSIVE", "skill not visible" if m2 is not None else "control not run"
    elif not dec["a_is_control"] and (sens is None or sens <= m):
        return "INCONCLUSIVE", "skill not visible" if sens is not None else "control not run"
    if b_rate < dec["quality_floor"] or blocked:
        return "INCONCLUSIVE", "quality floor or critical case not met"
    if lo > 0:
        return "IMPROVEMENT", SMALL if hi <= m else ""
    if dec["non_inferior"] and lo > -m2:
        return "NON_INFERIOR", ""
    if not dec["non_inferior"] and lo >= -m and hi <= m:
        return "NO_MEANINGFUL_CHANGE", ""
    return "INCONCLUSIVE", "ceiling" if ceiling else "interval straddles the margin"


DECISIVE = ("REGRESSION", "IMPROVEMENT", "NON_INFERIOR", "NO_MEANINGFUL_CHANGE")


def decision(spec):
    dec = {**DEFAULTS, **spec.get("decision", {})}
    dec.setdefault("ceiling_rate", min(0.90, round(1 - dec["margin"], 12)))
    if dec["production"]:
        dec.update(a_is_control=True, suites=1, earlier_suite_effects=[], last_allowed_suite=True, non_inferior=False)
    return dec


def evaluate(spec, sched, obs, gate_obs):
    """Run the declared looks in order on complete cases. Return the report; stop at the first stop."""
    dec, k = decision(spec), len(spec["edits"])
    m, strata = dec["margin"], {c["id"]: c["stratum"] for c in spec["cases"]}
    contrasts = {"full": [0.0] + [1.0] * k}
    if k > 1:
        contrasts.update({e: [0.0] + [float(i == j) for j in range(k)] for i, e in enumerate(spec["edits"])})
    needed = len(dec["earlier_suite_effects"]) + 1 + (not dec["last_allowed_suite"])
    alpha = {c: dec["alpha"] / 2 / max(1, dec["suites"]) / (1 if c == "full" else k) for c in contrasts}
    level = {c: spend(a, sched["fractions"]) for c, a in alpha.items()}
    regressed = [g for g, r in gate_obs.items() if all(r["0"]) and not all(r["1"])]
    blocked = any(not all(r["1"]) for r in gate_obs.values())
    report = {"claims": {}, "looks": [], "cases_used": 0, "stop": None}
    problems = [reason for bad, reason in (
        (dec["ceiling_rate"] <= 2 * m, "ceiling rate must exceed twice the margin"),
        (dec["suites"] < needed, f"this ladder has at least {needed} suites: declare them all in decision.suites, which splits alpha over them"),
        (not 0 <= dec["preserved_share"] < 1, "preserved_share must be at least 0 and below 1")) if bad]
    if problems:
        report.update(claims={c: {"verdict": "INVALID", "reason": problems[0], "look": 0} for c in contrasts}, stop="invalid")
        return report
    if regressed and dec["grader_validated"]:
        report.update(claims={c: {"verdict": "REGRESSION", "reason": f"critical case {regressed[0]} passed by A fails in B",
                                  "look": 0} for c in contrasts}, stop="critical case")
        return report
    if any(g["case"] not in gate_obs for g in sched["gates"]):
        report["stop"] = "waiting for gate cases"
        return report
    eligible = (dec["holdout_frozen"] and dec["grader_validated"] and dec["sampling"] == "representative"
                and len(strata) >= dec["min_clusters"])
    n_final = sched["looks"][-1]
    for i, n_now in enumerate(sched["looks"]):
        order = [r["case"] for r in sched["cases"][:n_now]]
        if any(c not in obs for c in order):
            report["stop"] = "waiting for look %d" % (i + 1)
            break
        seen = [strata[c] for c in order]
        weight = spec.get("mix") or {s: seen.count(s) for s in set(strata.values())}
        mix = {s: w / sum(weight.values()) for s, w in weight.items()}
        est = estimate(obs, order, strata, mix, k, contrasts, {c: level[c][i] for c in contrasts})
        last = i == len(sched["looks"]) - 1
        entry = {"look": i + 1, "cases": n_now}
        report["looks"].append(entry)
        report["cases_used"] = n_now
        if est is None:
            entry["note"] = "not estimable yet"
            if last:
                for c in contrasts:
                    report["claims"].setdefault(c, {"verdict": "INCONCLUSIVE", "reason": "design not estimable", "look": i + 1})
            continue
        entry.update(a_rate=round(est["a_rate"], 3), b_rate=round(est["b_rate"], 3), sensitivity=est["sensitivity"])
        report["strata"] = per_stratum(obs, order, strata, est, dec["alpha"] / len(mix))
        worse = worse_strata(report["strata"], m, last)
        for c, (e, se, df, parts) in est["claims"].items():
            if c in report["claims"]:
                continue
            t = tq(1 - level[c][i], df)
            lo, hi = e - t * se, e + t * se
            if c == "full" and lo > 0 and paired_p(obs, order) > level[c][i]:
                lo = 0.0
            if c == "full" and (dec["production"] or dec["non_inferior"]) and hi < 0 and paired_p(obs, order, -1) > level[c][i]:
                hi = 0.0
            m1, m2 = derived_margin(est, obs, order, c, level[c][i], dec["preserved_share"]) if dec["non_inferior"] else (None, None)
            margin = {"m1": round(m1, 4), "m2": round(m2, 4)} if m1 is not None else {}
            verdict, reason = call(lo, hi, m, est["a_rate"], est["b_rate"], est["sensitivity"], dec, last, blocked, m2)
            if c == "full" and verdict in ("IMPROVEMENT", "NON_INFERIOR") and worse:
                verdict, reason = "INCONCLUSIVE", "B is worse in stratum " + ", ".join(worse)
            if not eligible:
                verdict, reason = "INCONCLUSIVE", "attestations not met"
            entry[c] = {"effect": round(e, 4), "lo": round(lo, 4), "hi": round(hi, 4), "verdict": verdict, **margin}
            futility_margin = (None if m2 is None else max(m2, 0.0)) if dec["non_inferior"] else m
            if (verdict in DECISIVE and eligible) or last:
                report["claims"][c] = {"verdict": verdict, "reason": reason, "look": i + 1, "effect": round(e, 4),
                                       "interval": [round(lo, 4), round(hi, 4)], **margin}
            elif futility_margin is not None and conditional_power(e, parts, n_now, n_final, level[c][-1], futility_margin,
                                                                   dec["non_inferior"]) < dec["futility"]:
                report["claims"][c] = {"verdict": "INCONCLUSIVE", "reason": "futility", "look": i + 1, "effect": round(e, 4),
                                       "interval": [round(lo, 4), round(hi, 4)], **margin}
        if last:
            for c in contrasts:
                report["claims"].setdefault(c, {"verdict": "INCONCLUSIVE", "reason": "design not estimable", "look": i + 1})
        if len(report["claims"]) == len(contrasts):
            report["stop"] = "all claims decided"
            break
    return report


def to_obs(spec, sched, rows):
    """Group result rows by case; a case is present only when every scheduled run (and the control) is in."""
    runs, ctl, gate = {}, {}, {}
    gates = {g["case"]: g for g in sched["gates"]}
    seen = set()
    for r in rows:
        key = (r["case"], r["arm"], r.get("trial", 0))
        if key in seen:
            raise ValueError(f"duplicate result {key}")
        seen.add(key)
        if not isinstance(r["pass"], bool):
            raise ValueError(f"pass must be boolean: {key}")
        if r["case"] in gates:
            gate.setdefault(r["case"], {"0": [], "1": []})["1" if set(r["arm"]) == {"1"} else "0"].append(r["pass"])
        elif r["arm"] == "control":
            ctl.setdefault(r["case"], []).append(r["pass"])
        else:
            runs.setdefault(r["case"], []).append((tuple(int(b) for b in r["arm"]), float(r["pass"])))
    known = {c["id"] for c in spec["cases"]} | set(gates)
    extra = sorted({r["case"] for r in rows} - known)
    if extra:
        raise ValueError(f"results for unknown cases: {extra}")
    obs = {}
    for row in sched["cases"]:
        got = runs.get(row["case"], [])
        if sorted("".join(map(str, b)) for b, _ in got) == row["arms"] and (not row["control"] or row["case"] in ctl):
            obs[row["case"]] = {"runs": got, "control": [float(y) for y in ctl.get(row["case"], [])]}
    gate_obs = {g: v for g, v in gate.items() if len(v["0"]) == len(v["1"]) == gates[g]["trials"]}
    return obs, gate_obs


def arm_probs(arms, pa, fixes, u):
    """Pass probability per arm. Each edit owns a slice of (0, 1): a positive one fixes the cases whose u falls
    in its slice (pass probability 1), a negative one breaks them (0). Slices do not overlap, so effects add."""
    lo, hi, owned = 0.0, 1.0, []
    for q in fixes:
        owned.append((lo, lo + q, 1.0) if q >= 0 else (hi + q, hi, 0.0))
        lo, hi = (lo + q, hi) if q >= 0 else (lo, hi + q)
    out = {}
    for arm in arms:
        p = pa
        for (a, b, value), bit in zip(owned, arm):
            if bit == "1" and a <= u < b:
                p = value
        out[arm] = p
    return out


def simulate(spec, truth, rng):
    """One experiment on known pass probabilities: truth[case] = {"p": {arm: prob}, "control": prob}."""
    sched = schedule(spec)
    obs = {}
    for row in sched["cases"]:
        t = truth[row["case"]]
        obs[row["case"]] = {"runs": [(tuple(int(b) for b in a), float(rng.random() < t["p"][a])) for a in row["arms"]],
                            "control": [float(rng.random() < t["control"])] if row["control"] else []}
    gate = {}
    for g in sched["gates"]:
        t = truth[g["case"]]
        gate[g["case"]] = {"0": [rng.random() < t["p"][g["arms"][0]] for _ in range(g["trials"])],
                           "1": [rng.random() < t["p"][g["arms"][1]] for _ in range(g["trials"])]}
    report = evaluate(spec, sched, obs, gate)
    report["sessions"] = sessions(sched, report["cases_used"]) if report["stop"] != "critical case" else \
        sum(len(g["arms"]) * g["trials"] for g in sched["gates"])
    report["max_sessions"] = sessions(sched)
    return report


def beta_truth(spec, plan, rng):
    """Case pass probabilities from pilot stratum rates: Beta draws with the declared intraclass correlation.

    plan["effects"][edit][stratum] is the risk difference the edit makes within that stratum.
    """
    arms = sorted(set(make_arms(spec)) | {"0" * len(spec["edits"]), "1" * len(spec["edits"])})
    truth = {g: {"p": {a: 1.0 for a in arms}, "control": 1.0} for g in spec.get("gate_cases", [])}
    for c in spec["cases"]:
        st = plan["strata"][c["stratum"]]
        k = (1 - st["icc"]) / st["icc"]
        draw = lambda mean: rng.betavariate(mean * k, (1 - mean) * k) if 0 < mean < 1 else mean
        fixes = []
        for e in spec["edits"]:
            d = plan.get("effects", {}).get(e, {}).get(c["stratum"], 0.0)
            room = (1 - st["a"]) if d >= 0 else st["a"]
            if abs(d) > room + 1e-9:
                raise ValueError(f"effect {d} of {e} in {c['stratum']} exceeds the room {room:.2f}")
            fixes.append(d / room if room else 0.0)
        truth[c["id"]] = {"p": arm_probs(arms, draw(st["a"]), fixes, rng.random()), "control": draw(st.get("control", 0.0))}
    return truth


def plan(p):
    """Size the run by simulation: for each candidate number of cases, how often each claim reaches the verdict
    its declared effect calls for, and the sessions and cost that takes."""
    rng = random.Random(p.get("seed", 1))
    dec = decision({"decision": p.get("decision", {})})
    shares = {s: v["cases"] for s, v in p["strata"].items()}
    total, mix = sum(shares.values()), p.get("mix") or shares
    edits = p["edits"]
    effect = {e: sum(mix[s] * p.get("effects", {}).get(e, {}).get(s, 0.0) for s in shares) / sum(mix.values()) for e in edits}
    expected = {"full": sum(effect.values())}
    if len(edits) > 1:
        expected.update(effect)
    want = {c: "NON_INFERIOR" if dec["non_inferior"] else "REGRESSION" if x < -(1e-9 if dec["production"] else dec["margin"])
            else "IMPROVEMENT" if x > 1e-9 else "NO_MEANINGFUL_CHANGE" for c, x in expected.items()}
    gap = sum(mix[s] * (v["a"] - v.get("control", 0.0)) for s, v in p["strata"].items()) / sum(mix.values())
    reach = None
    if dec["non_inferior"] and not dec["a_is_control"] and (gap <= 0 or expected["full"] <= -(1 - dec["preserved_share"]) * gap):
        reach = (f"no size reaches NON_INFERIOR: A beats the control by {gap:+.3f} in the pilot rates, so the margin cannot pass "
                 f"{max(0.0, (1 - dec['preserved_share']) * gap):.3f}, and B's expected effect is {expected['full']:+.3f}")
    passes = {c: (w, "IMPROVEMENT") if w == "NON_INFERIOR" else (w,) for c, w in want.items()}
    low, high = BAND if want["full"] == "IMPROVEMENT" else (1 - BAND[1], 1 - BAND[0])
    tried = p.get("calibration", [])
    if not dec["a_is_control"] and any("control" not in r for r in tried):
        raise ValueError("calibration without its control: run the no-skill control too, or set decision.a_is_control for a new skill")
    calibrated = next((r for r in tried if low <= r["a"] / r["n"] <= high
                       and (dec["a_is_control"] or (r["a"] - r["control"]) / r["n"] > dec["margin"])), None)
    rows = []
    for n in [] if reach else p["case_counts"]:
        counts = {s: max(1, round(n * shares[s] / total)) for s in shares}
        base = {"edits": edits, "generators": p.get("generators", {}), "gate_cases": [f"g{i}" for i in range(p.get("gate_cases", 0))],
                "cases": [{"id": f"{s}{i}", "stratum": s} for s in sorted(counts) for i in range(counts[s])],
                "looks": p.get("looks", [0.4, 0.7, 1.0]), "control_fraction": p.get("control_fraction", 1.0),
                "arms_per_case": p.get("arms_per_case", len(edits) + 1), "gate_trials": p.get("gate_trials", 2),
                "decision": p.get("decision", {}), "mix": p.get("mix")}
        hit, used, missed = dict.fromkeys(expected, 0), [], []
        for _ in range(p.get("sims", 200)):
            spec = {**base, "seed": rng.randrange(10**9)}
            r = simulate(spec, beta_truth(spec, p, rng), rng)
            for c in expected:
                got = r["claims"].get(c, {})
                hit[c] += got.get("verdict") in passes[c]
                missed += [got.get("reason") or got.get("verdict")] * (got.get("verdict") not in passes[c])
            used.append(r["sessions"])
        sims = p.get("sims", 200)
        mean = sum(used) / sims
        rows.append({"cases": sum(counts.values()), "chance_of_expected_verdict": {c: round(h / sims, 3) for c, h in hit.items()},
                     "mean_sessions": round(mean), "max_sessions": r["max_sessions"],
                     "cost_usd": {m: {"expected": round(mean * u, 2), "max": round(r["max_sessions"] * u, 2)}
                                  for m, u in p.get("models", {}).items()}})
    target = p.get("target", 0.8)
    ok = [r["cases"] for r in rows if all(v >= target for v in r["chance_of_expected_verdict"].values())]
    no_size = reach
    if rows and not ok:
        reason = max(sorted(set(missed)), key=missed.count)
        no_size = f"no size here reaches the target; at {rows[-1]['cases']} cases {missed.count(reason)} of {len(missed)} misses are: {reason}"
    return {"expected_effect": {c: round(x, 3) for c, x in expected.items()}, "expected_verdict": want, "rows": rows,
            "smallest_cases_reaching_target": min(ok) if ok else None, "no_size": no_size, "target": target,
            "sized_for": "efficient.py analyze only; score.py has a wider interval and needs more cases", "band": [low, high],
            "calibrated": calibrated, "aliases": aliases(p)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("schedule", "analyze", "plan"):
        p = sub.add_parser(name)
        p.add_argument("spec")
        if name == "analyze":
            p.add_argument("rows")
    args = ap.parse_args(argv)
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    if args.cmd == "plan":
        try:
            print(json.dumps(plan(spec), indent=1))
        except ValueError as exc:
            print(json.dumps({"verdict": "INVALID", "errors": [str(exc)]}))
            return 3
        return 0
    sched = schedule(spec)
    if args.cmd == "schedule":
        print(json.dumps({**sched, "sessions": sessions(sched), "aliases": aliases(spec)}, indent=1))
        return 0
    with open(args.rows, encoding="utf-8") as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    try:
        obs, gate = to_obs(spec, sched, rows)
    except (ValueError, KeyError) as exc:
        print(json.dumps({"verdict": "INVALID", "errors": [str(exc)]}))
        return 3
    report = evaluate(spec, sched, obs, gate)
    report["aliases"] = aliases(spec)
    if decision(spec)["production"] and report["claims"].get("full", {}).get("verdict") != "IMPROVEMENT":
        report["production"] = "the gain is not shown on the production model"
    print(json.dumps(report, indent=1))
    verdicts = {c["verdict"] for c in report["claims"].values()}
    if "INVALID" in verdicts:
        return 3
    if "REGRESSION" in verdicts:
        return 1
    return 0 if verdicts and verdicts <= {"IMPROVEMENT", "NON_INFERIOR", "NO_MEANINGFUL_CHANGE"} else 2


if __name__ == "__main__":
    sys.exit(main())
