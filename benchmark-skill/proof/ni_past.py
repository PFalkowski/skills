#!/usr/bin/env python3
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "benchmarks"
sys.path.insert(0, str(HERE))
import ni_proof

read = lambda path: json.loads((BENCH / path).read_text(encoding="utf-8"))
lines = lambda path: [json.loads(line) for line in (BENCH / path).read_text(encoding="utf-8").splitlines() if line.strip()]


def verdict(module, spec, rows):
    sched = module.schedule(spec)
    report = module.evaluate(spec, sched, *module.to_obs(spec, sched, rows))
    claim, last = report["claims"].get("full"), report["looks"][-1]["full"]
    return (claim["verdict"], claim["reason"]) if claim else ("the run would go on", report["stop"]), last["effect"], last["lo"], last["hi"]


def rerun(name, spec, rows, published):
    dec = spec.get("decision", {})
    suites = len(dec.get("earlier_suite_effects", [])) + 1 + (not dec.get("last_allowed_suite", True))
    before = {**spec, "decision": {**dec, "suites": suites}}
    after = {**spec, "decision": {**dec, "suites": suites, "non_inferior": True}}
    old, new = verdict(ni_proof.old, before, rows), verdict(ni_proof.new, after, rows)
    return {"run": name, "published": published, "margin": dec["margin"], "old_rule": " ".join(old[0]).strip(),
            "non_inferior_rule": " ".join(new[0]).strip(), "effect": new[1], "interval": list(new[2:]), "changes": old[0][0] != new[0][0]}


def main():
    out = []
    for m in ("sonnet", "opus"):
        out.append(rerun(f"disk-space script, {m}", read(f"disk-space-script/design-{m}.json"),
                         lines(f"disk-space-script/results/final-20261208/rows-{m}.jsonl"), "INCONCLUSIVE"))
        sys.path.insert(0, str(BENCH / "pilot-442-incremental-preflight"))
        loader = importlib.util.spec_from_file_location("preflight", BENCH / "pilot-442-incremental-preflight" / "efficient_run.py")
        preflight = importlib.util.module_from_spec(loader)
        loader.loader.exec_module(preflight)
        spec = preflight.experiment(m)
        rows = preflight.to_rows(lines(f"pilot-442-incremental-preflight/results/{m}-results.jsonl"), set(spec["gate_cases"]))
        out.append(rerun(f"incremental preflight (442), {m}", spec, rows, "INCONCLUSIVE"))
    lo, hi = -0.0452, 0.0879
    out.append({"run": "sweep fallback (e2), sonnet, step 2; interval as published, its rows are not in the repository, so neither the exact test "
                       "nor the stratum rule could be applied", "published": "NO_MEANINGFUL_CHANGE", "margin": 0.1, "old_rule": "NO_MEANINGFUL_CHANGE",
                "non_inferior_rule": "NON_INFERIOR" if lo > -0.1 else "INCONCLUSIVE", "effect": 0.0214, "interval": [lo, hi], "changes": lo > -0.1})
    out.append({"run": "unslop on real prose; a critical case failed, which no margin rule reaches", "published": "REGRESSION", "old_rule": "REGRESSION",
                "non_inferior_rule": "REGRESSION", "changes": False})
    (HERE / "ni_past.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
