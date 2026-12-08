#!/usr/bin/env python3
"""Power check for the frozen suite size, run before any scored run.

Simulates the paired design: change clusters (kinds N1, N2: arm A fails them, arm B passes each with
probability b), and old-text clusters (the other kinds: both arms pass each with probability q, independently,
which is the worst case for losses). Counts how often the interval rule gives IMPROVEMENT and the
sensitivity gate (A beats the control by more than the margin) holds. The development pilot's rates seed
the scenarios: the control passed 4 of 8 old-text development clusters, arm A 7 of 8.
"""
import importlib.util
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s", HERE.parent.parent / "benchmark-skill" / "scripts" / "score.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)


def simulate(n_change, n_old, b, q, ctrl_old, trials=1000, seed=7, margin=0.10, alpha=0.05):
    rng = random.Random(seed)
    improve = guard = 0
    n = n_change + n_old
    for _ in range(trials):
        wins = losses = 0
        a_pass = b_pass = sens_w = sens_l = 0
        for _ in range(n_change):
            bb = rng.random() < b
            wins += bb
            b_pass += bb
        for _ in range(n_old):
            aa = rng.random() < q
            bb = rng.random() < q
            cc = rng.random() < ctrl_old
            wins += bb and not aa
            losses += aa and not bb
            a_pass += aa
            b_pass += bb
            sens_w += aa and not cc
            sens_l += cc and not aa
        lo, hi = s.paired_interval(wins, losses, n, alpha)
        sens = (sens_w - sens_l) / n
        guard += sens > margin
        improve += lo > margin and sens > margin and b_pass / n >= 0.6 and a_pass / n < 1 - margin
    return round(guard / trials, 3), round(improve / trials, 3)


if __name__ == "__main__":
    print("n_change n_old   b     q   control_old  P(sensitivity gate)  P(IMPROVEMENT)")
    for n_change, n_old in ((48, 54),):
        for b in (0.5, 0.7, 0.9):
            for q in (0.8, 0.9, 0.95):
                print(n_change, n_old, b, q, 0.5, *simulate(n_change, n_old, b, q, 0.5), flush=True)
