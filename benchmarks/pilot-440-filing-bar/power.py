"""Power check for the frozen suite: simulate clusters per stratum (C change, V visible, O other) and count how often the
sensitivity guard (A minus control above the margin) holds and the verdict is IMPROVEMENT. Rates are the dev rates."""
import importlib.util, random
from pathlib import Path
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("s", HERE.parent / "manager-modes" / "score.py"); s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)
def run(shares, ctrl, a, b, n, trials=4000, seed=1, bcorr=0.85):
    rng = random.Random(seed); out = {"guard_ok":0,"improve":0}; effs=[]
    strata = [k for k in shares]
    counts = {k: round(shares[k]*n) for k in strata}; N = sum(counts.values())
    for _ in range(trials):
        W=L=cw=cl=0; ar=0; br=0
        for k, c in counts.items():
            for _ in range(c):
                ca = rng.random() < ctrl[k]
                aa = rng.random() < a[k]
                bb = aa if (rng.random() < bcorr and a[k]==b[k]) else rng.random() < b[k]
                W += bb and not aa; L += aa and not bb
                cw += aa and not ca; cl += ca and not aa
                ar += aa; br += bb
        eff = (cw-cl)/N
        out["guard_ok"] += eff > 0.10
        lo, hi = s.paired_interval(W, L, N, 0.05)
        out["improve"] += (eff>0.10 and lo>0.10 and br/N>=0.7 and ar/N<0.9)
    return N, {k: v/trials for k,v in out.items()}
sh = {"C": 30 / 78, "V": 32 / 78, "O": 16 / 78}
sh = {"C":30/78,"V":32/78,"O":16/78}
for label, ctrl, a, b in [
 ("dev rates, B 0.85 on change", {"C":0.125,"V":0.04,"O":0.97},{"C":0.0,"V":1.0,"O":1.0},{"C":0.85,"V":1.0,"O":1.0}),
 ("B 0.70 on change", {"C":0.125,"V":0.04,"O":0.97},{"C":0.0,"V":1.0,"O":1.0},{"C":0.70,"V":1.0,"O":1.0}),
 ("B 0.55 on change", {"C":0.125,"V":0.04,"O":0.97},{"C":0.0,"V":1.0,"O":1.0},{"C":0.55,"V":1.0,"O":1.0}),
 ("dev rates shrunk (A 0.9 on same, ctrl V 0.2, B 0.85)", {"C":0.15,"V":0.2,"O":0.9},{"C":0.02,"V":0.9,"O":0.9},{"C":0.85,"V":0.9,"O":0.9}),
]:
    print(label, run(sh, ctrl, a, b, 78, trials=3000, bcorr=0.9))
