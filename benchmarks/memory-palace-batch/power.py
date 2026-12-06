"""Sizing: simulate the frozen suite's strata and count how often the verdict is IMPROVEMENT and the sensitivity guard holds.

Rates come from the development pilot (control and arm A only). B's rates are assumptions, stated in the output.
Usage: python3 power.py --change N --visible N --other N --control c,v,o --a c,v,o --b c,v,o
"""
import argparse
import importlib.util
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s", HERE.parent / "manager-modes" / "score.py")
method = importlib.util.module_from_spec(spec)
spec.loader.exec_module(method)


def simulate(counts, ctrl, a, b, trials=4000, seed=1, correlation=0.85, margin=0.10, alpha=0.05, floor=0.7, ceiling=0.9):
    rng = random.Random(seed)
    n = sum(counts.values())
    improve = guard = 0
    for _ in range(trials):
        wins = losses = cw = cl = a_pass = b_pass = 0
        for stratum, count in counts.items():
            for _ in range(count):
                ca = rng.random() < ctrl[stratum]
                aa = rng.random() < a[stratum]
                bb = aa if (a[stratum] == b[stratum] and rng.random() < correlation) else rng.random() < b[stratum]
                wins += bb and not aa
                losses += aa and not bb
                cw += aa and not ca
                cl += ca and not aa
                a_pass += aa
                b_pass += bb
        effect_guard = (cw - cl) / n
        guard += effect_guard > margin
        low, _ = method.paired_interval(wins, losses, n, alpha)
        improve += effect_guard > margin and low > margin and b_pass / n >= floor and a_pass / n < ceiling
    return {"n": n, "guard_ok": guard / trials, "improvement": improve / trials}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--change", type=int, required=True)
    parser.add_argument("--visible", type=int, required=True)
    parser.add_argument("--other", type=int, required=True)
    for name in ("control", "a", "b"):
        parser.add_argument(f"--{name}", required=True, help="pass rates on change,visible,other")
    parser.add_argument("--trials", type=int, default=3000)
    parser.add_argument("--margin", type=float, default=0.10)
    options = parser.parse_args()
    rates = lambda text: dict(zip(("change", "visible", "other"), map(float, text.split(","))))  # noqa: E731
    counts = {"change": options.change, "visible": options.visible, "other": options.other}
    print(simulate(counts, rates(options.control), rates(options.a), rates(options.b), trials=options.trials, margin=options.margin))


if __name__ == "__main__":
    main()
