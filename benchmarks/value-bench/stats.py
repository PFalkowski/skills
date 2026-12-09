"""value-bench statistics: METHOD's paired interval and verdict steps for the primary endpoint, and a median-ratio
interval with its own labels for the secondary axes."""
import importlib.util
import math
import statistics
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "benchmark_skill_score", Path(__file__).resolve().parents[2] / "benchmark-skill" / "scripts" / "score.py")
_method = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_method)
paired_interval = _method.paired_interval


def primary_verdict(wins, losses, n, a_rate, b_rate, control_ok, *, alpha=0.025, margin=0.10, floor=0.50, ceiling=0.90):
    """METHOD § Verdict precedence, steps 4 to 10, on the last allowed suite with no critical cases.
    A suite where some arm does not beat the control by more than the margin does not need memory: INVALID."""
    low, high = paired_interval(wins, losses, n, alpha)
    at_ceiling = "ceiling" if a_rate >= ceiling else None
    if high < -margin:
        verdict, reason = "REGRESSION", None
    elif a_rate <= margin:
        verdict, reason = "INCONCLUSIVE", "floor effect"
    elif not control_ok:
        verdict, reason = "INVALID", "suite does not need memory"
    elif b_rate < floor:
        verdict, reason = "INCONCLUSIVE", at_ceiling
    elif low > margin:
        verdict, reason = "IMPROVEMENT", None
    elif low >= -margin and high <= margin:
        verdict, reason = "NO_MEANINGFUL_CHANGE", None
    else:
        verdict, reason = "INCONCLUSIVE", at_ceiling
    return verdict, reason, (low, high)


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
