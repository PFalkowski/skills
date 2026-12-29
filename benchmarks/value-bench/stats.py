"""value-bench statistics: the primary verdict from `benchmark-skill/scripts/efficient.py analyze`, the METHOD analysis that sizes the
run, the fixed-design sizing table, and a median-ratio interval with its own labels for the secondary axes."""
import importlib.util
import math
import statistics
from pathlib import Path

_SCORE = Path(__file__).resolve().parents[2] / "benchmark-skill" / "scripts" / "score.py"
_spec = importlib.util.spec_from_file_location("value_bench_score", _SCORE)
_score = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_score)
paired_interval = _score.paired_interval
_EFFICIENT = _SCORE.with_name("efficient.py")
_efficient_spec = importlib.util.spec_from_file_location("value_bench_efficient", _EFFICIENT)
efficient = importlib.util.module_from_spec(_efficient_spec)
_efficient_spec.loader.exec_module(efficient)


def primary_verdict(strata, a, b, control, *, invalid=False, **decision):
    """METHOD's analysis, by `efficient.py analyze`, the tool that sized the run: the subject against one baseline over the
    clusters, one pass flag per cluster and arm, the scales as strata. `strata`, `a` (the baseline), `b` (the subject) and `control`
    (None when the run has none) map a cluster to its scale and its flags. The decision names `margin`, `alpha`, `suites`,
    `min_clusters`, `ceiling_rate` and `production`, as efficient.py reads them."""
    n = len(strata)
    wins = sum(1 for k in strata if b[k] and not a[k])
    losses = sum(1 for k in strata if a[k] and not b[k])
    out = {"n": n, "wins": wins, "losses": losses, "a_rate": sum(a.values()) / n if n else None, "b_rate": sum(b.values()) / n if n else None,
           "control_rate": sum(control.values()) / n if n and control else None, "interval": None, "effect": None, "strata": None}

    def verdict(word, reason):
        return dict(out, verdict=word, reason=reason)

    if invalid:
        return verdict("INVALID", "too many invalid cells")
    if n == 0 or n < decision.get("min_clusters", 1):
        return verdict("INCONCLUSIVE", f"{n} clusters, fewer than the planned minimum {decision.get('min_clusters', 1)}")
    rows = [{"case": k, "arm": arm, "pass": bool(flags[k])} for k in strata for arm, flags in (("0", a), ("1", b), ("control", control)) if flags]
    spec = {"seed": 0, "edits": ["subject"], "cases": [{"id": k, "stratum": str(scale)} for k, scale in strata.items()], "looks": [1.0],
            "control_fraction": 1.0, "decision": decision}
    sched = efficient.schedule(spec)
    analysis = efficient.evaluate(spec, sched, *efficient.to_obs(spec, sched, rows))
    claim = analysis["claims"]["full"]
    out.update(interval=claim.get("interval"), effect=claim.get("effect"), strata=analysis.get("strata"))
    return verdict(claim["verdict"], claim["reason"])


def sizing_row(n, margin, alpha):
    """What n clusters can show: the all-tied half-width, the fewest wins against no loss for IMPROVEMENT, and the most
    discordant clusters each way that still fit NO_MEANINGFUL_CHANGE (None when even 0 does not)."""
    improve = next((w for w in range(n + 1) if paired_interval(w, 0, n, alpha)[0] > margin), None)
    fits = [d for d in range(n // 2 + 1) if -margin <= paired_interval(d, d, n, alpha)[0] and paired_interval(d, d, n, alpha)[1] <= margin]
    return {"n": n, "tied_half_width": 1 - (alpha / 4) ** (1 / n), "improvement_wins": improve, "nmc_max_each_way": max(fits) if fits else None}


def median_ratio_interval(ratios, alpha):
    """The median and its exact distribution-free interval from binomial order statistics; (median, None, None)
    when there are too few values for an interval at this alpha."""
    values, n = sorted(ratios), len(ratios)
    cut, tail = 0, 0.0
    while cut < n:
        tail += math.comb(n, cut) / 2 ** n
        if tail > alpha / 2:
            break
        cut += 1
    median = statistics.median(values)
    return (median, None, None) if cut == 0 else (median, values[cut - 1], values[n - cut])


def ratio_label(low, high, band=(0.90, 1.10)):
    if low is None or high is None:
        return "UNCLEAR"
    if high < band[0]:
        return "LOWER"
    if low > band[1]:
        return "HIGHER"
    if low >= band[0] and high <= band[1]:
        return "EQUIVALENT"
    return "UNCLEAR"


def ratio_summary(pairs, alpha=0.025):
    """pairs of (subject value, baseline value); a pair whose baseline is zero is counted and left out."""
    ratios = [s / b for s, b in pairs if b]
    if not ratios:
        return {"n": 0, "dropped": len(pairs), "median": None, "low": None, "high": None, "label": "UNCLEAR"}
    median, low, high = median_ratio_interval(ratios, alpha)
    return {"n": len(ratios), "dropped": len(pairs) - len(ratios), "median": median, "low": low, "high": high,
            "label": ratio_label(low, high)}
