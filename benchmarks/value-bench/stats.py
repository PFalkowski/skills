"""value-bench statistics: a median-ratio interval with its own labels for the secondary axes."""
import math
import statistics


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
