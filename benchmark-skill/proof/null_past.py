#!/usr/bin/env python3
"""For information only: what the scored runs stored under benchmarks/ say under the rule "IMPROVEMENT when the interval lies above 0".

No published verdict changes: each run keeps the rule it was frozen under. Writes null_past.json.
Runs of the efficient design are analysed again from their stored rows; runs of the fixed design need only their counts, because the two
rules differ only in the last steps of the verdict order (a regression and a closed gate stay as they were).
"""
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "benchmarks"
sys.path.insert(0, str(HERE.parent / "scripts"))
import efficient  # noqa: E402
import score  # noqa: E402

sys.path.insert(0, str(HERE))
import null_proof  # noqa: E402

efficient.call, efficient.worse_strata, null_proof.old.call = null_proof.REAL_CALL["new"], null_proof.REAL_STRATA, null_proof.REAL_CALL["old"]
read = lambda path: json.loads((BENCH / path).read_text(encoding="utf-8"))
lines = lambda path: [json.loads(line) for line in (BENCH / path).read_text(encoding="utf-8").splitlines() if line.strip()]
OPUS, SONNET = "claude-opus-5-5", "claude-sonnet-5-5"


def fixed(name, wins, losses, n, published, blocked=False):
    lo, hi = score.paired_interval(wins, losses, n, 0.05)
    verdict = "IMPROVEMENT" if lo > 0 and not blocked and published != "REGRESSION" else published
    return {"run": name, "published": published, "effect": round((wins - losses) / n, 3), "interval": [round(lo, 3), round(hi, 3)],
            "new_rule": verdict, "changes": verdict != published}


def rerun(name, spec, rows, published):
    dec, out = spec.get("decision", {}), {}
    suites = len(dec.get("earlier_suite_effects", [])) + 1 + (not dec.get("last_allowed_suite", True))
    spec = {**spec, "decision": {**dec, "suites": suites}}
    for rule, module in (("new", efficient), ("old", null_proof.old)):
        sched = module.schedule(spec)
        report = module.evaluate(spec, sched, *module.to_obs(spec, sched, rows))
        claim = report["claims"].get("full")
        out[rule] = (claim["verdict"], claim["reason"]) if claim else ("the run would go on", report["stop"])
        if rule == "new":
            last = report["looks"][-1]["full"]
    return {"run": name, "published": published, "effect": last["effect"], "interval": [last["lo"], last["hi"]], "main_rule_before": " ".join(out["old"]).strip(),
            "new_rule": out["new"][0], "reason": out["new"][1], "suites": suites, "changes": out["new"][0] != out["old"][0]}


def main():
    out = []
    for m in (OPUS, SONNET):
        c = read("pilot-439-slice-review/results/report.json")[m]["comparisons"][0]
        out.append(fixed(f"slice review (439), {m}", c["wins"], c["losses"], c["n"], c["verdict"]))
        c = read(f"pilot-440-filing-bar/results/score-{m}.json")
        out.append(fixed(f"filing bar (440), {m}", c["wins"], c["losses"], c["n"], c["verdict"]))
        c = read("pilot-441-light-tier/results/scored1/report.json")["verdicts"][m]
        out.append(fixed(f"light tier (441), {m}", c["wins"], c["losses"], c["clusters"], c["verdict"], blocked=c["reason"] == "skill not visible"))
    c = read("go-go-go-bg-wait/results/scored2/report.json")["verdicts"][OPUS]
    out.append(fixed(f"go-go-go background wait, {OPUS}", c["wins"], c["losses"], c["clusters"], c["verdict"]))
    for pair, wins, losses, blocked in (("main to pr418", 9, 0, False), ("main to pr417", 8, 0, False), ("main to pr416", 8, 0, True),
                                        ("main to pr419", 9, 1, False), ("pr416 to pr419", 1, 1, False)):
        out.append(fixed(f"manager modes, {pair}", wins, losses, 20, "INCONCLUSIVE", blocked))
    out.append(fixed("unslop on real prose", 6, 1, 30, "REGRESSION"))
    for name, effect, lo, hi, verdict in (("sonnet, missing workflow", 0.5161, 0.2760, 0.7563, "IMPROVEMENT"), ("sonnet, the other strata", 0.0214, -0.0452, 0.0879, "NO_MEANINGFUL_CHANGE"),
                                          ("opus, missing workflow", 0.4000, 0.1709, 0.6291, "IMPROVEMENT")):
        out.append({"run": f"sweep fallback (e2), {name}; interval as published, its rows are not in the repository", "published": verdict, "effect": effect,
                    "interval": [lo, hi], "new_rule": "IMPROVEMENT" if lo > 0 else verdict, "changes": lo > 0 and verdict != "IMPROVEMENT"})
    folder = "pilot-443-444-manager-save-tokens/rung2/"
    for m in ("sonnet", "opus"):
        out.append(rerun(f"manager and save-tokens, rung 2, {m}", read(folder + f"experiment-{m}.json"), lines(folder + f"results/final/final-{m}-rows.jsonl"), "INCONCLUSIVE"))
        out.append(rerun(f"disk-space script, {m}", read(f"disk-space-script/design-{m}.json"), lines(f"disk-space-script/results/final-20261208/rows-{m}.jsonl"), "INCONCLUSIVE"))
        sys.path.insert(0, str(BENCH / "pilot-442-incremental-preflight"))
        loader = importlib.util.spec_from_file_location("preflight", BENCH / "pilot-442-incremental-preflight" / "efficient_run.py")
        preflight = importlib.util.module_from_spec(loader)
        loader.loader.exec_module(preflight)
        spec = preflight.experiment(m)
        rows = preflight.to_rows(lines(f"pilot-442-incremental-preflight/results/{m}-results.jsonl"), set(spec["gate_cases"]))
        out.append(rerun(f"incremental preflight (442), {m}", spec, rows, "INCONCLUSIVE"))
    (HERE / "null_past.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for r in out:
        print(("CHANGES " if r["changes"] else "same    ") + json.dumps(r))


if __name__ == "__main__":
    main()
