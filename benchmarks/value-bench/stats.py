"""value-bench statistics: the primary verdict by `benchmark-skill/METHOD.md` § Verdict precedence, its sizing table, and a
median-ratio interval with its own labels for the secondary axes."""
import importlib.util
import math
import statistics
from pathlib import Path

_SCORE = Path(__file__).resolve().parents[2] / "benchmark-skill" / "scripts" / "score.py"
_spec = importlib.util.spec_from_file_location("value_bench_score", _SCORE)
_score = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_score)
paired_interval = _score.paired_interval


def primary_verdict(a, b, control, *, margin, alpha, ceiling=0.90, quality_floor=0.50, min_clusters=1, invalid=False):
    """METHOD steps 1, 3, 4, 5, 7 to 10 for one suite that is the last allowed (no ladder, no critical cases).
    a, b and control are per-cluster pass flags in the same cluster order; b is the subject, a the baseline."""
    n = len(a)
    if not (n == len(b) == len(control)):
        raise ValueError("a, b and control must pair cluster by cluster")
    wins = sum(1 for x, y in zip(a, b) if y and not x)
    losses = sum(1 for x, y in zip(a, b) if x and not y)
    out = {"n": n, "wins": wins, "losses": losses, "a_rate": sum(a) / n if n else None, "b_rate": sum(b) / n if n else None,
           "control_rate": sum(control) / n if n else None, "interval": None, "control_effect": None, "ceiling": False}

    def verdict(word, reason):
        return dict(out, verdict=word, reason=reason)

    if invalid:
        return verdict("INVALID", "too many invalid cells")
    if ceiling <= 2 * margin:
        return verdict("INVALID", "ceiling rate at or below twice the margin")
    if n == 0 or n < min_clusters:
        return verdict("INCONCLUSIVE", f"{n} clusters, fewer than the planned minimum {min_clusters}")
    low, high = paired_interval(wins, losses, n, alpha)
    out["interval"] = [low, high]
    if high < -margin:
        return verdict("REGRESSION", "interval wholly below -m")
    if out["a_rate"] <= margin:
        return verdict("INCONCLUSIVE", "floor effect")
    out["ceiling"] = out["a_rate"] >= ceiling
    gained = sum(1 for c, x in zip(control, a) if x and not c) - sum(1 for c, x in zip(control, a) if c and not x)
    out["control_effect"] = gained / n
    if out["control_effect"] <= margin:
        return verdict("INCONCLUSIVE", "skill not visible: the baseline does not beat the control by more than m")
    if low > margin and out["b_rate"] >= quality_floor:
        return verdict("IMPROVEMENT", "interval wholly above +m")
    if low >= -margin and high <= margin and out["b_rate"] >= quality_floor:
        return verdict("NO_MEANINGFUL_CHANGE", "interval wholly inside [-m, +m]")
    return verdict("INCONCLUSIVE", "ceiling" if out["ceiling"] else "interval spans a margin")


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
