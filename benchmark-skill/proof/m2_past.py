#!/usr/bin/env python3
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "benchmarks"
sys.path.insert(0, str(HERE))
import m2_proof

new, old = m2_proof.new, m2_proof.load_old()
read = lambda path: json.loads((BENCH / path).read_text(encoding="utf-8"))
lines = lambda path: [json.loads(line) for line in (BENCH / path).read_text(encoding="utf-8").splitlines() if line.strip()]


def verdict(module, spec, rows):
    sched = module.schedule(spec)
    report = module.evaluate(spec, sched, *module.to_obs(spec, sched, rows))
    claim, last = report["claims"].get("full"), report["looks"][-1]["full"]
    found = (claim["verdict"], claim["reason"]) if claim else ("the run would go on", report["stop"])
    return found, last["effect"], last["lo"], last["hi"], last.get("m2")


def rerun(name, spec, rows, published, claim):
    dec = spec.get("decision", {})
    suites = len(dec.get("earlier_suite_effects", [])) + 1 + (not dec.get("last_allowed_suite", True))
    declared = {**spec, "decision": {**dec, "suites": suites, "non_inferior": True}}
    before, after = verdict(old, declared, rows), verdict(new, declared, rows)
    return {"run": name, "claim": claim, "published": published, "margin": dec["margin"], "fixed_margin_rule": " ".join(before[0]).strip(),
            "derived_margin_rule": " ".join(after[0]).strip(), "m2": after[4], "effect": after[1], "interval": list(after[2:4]),
            "changes": before[0][0] != after[0][0]}


def main():
    out = []
    for m in ("sonnet", "opus"):
        out.append(rerun(f"disk-space script, {m}", read(f"disk-space-script/design-{m}.json"),
                         lines(f"disk-space-script/results/final-20261208/rows-{m}.jsonl"), "INCONCLUSIVE", "gain"))
        sys.path.insert(0, str(BENCH / "pilot-442-incremental-preflight"))
        loader = importlib.util.spec_from_file_location("preflight", BENCH / "pilot-442-incremental-preflight" / "efficient_run.py")
        preflight = importlib.util.module_from_spec(loader)
        loader.loader.exec_module(preflight)
        spec = preflight.experiment(m)
        rows = preflight.to_rows(lines(f"pilot-442-incremental-preflight/results/{m}-results.jsonl"), set(spec["gate_cases"]))
        out.append(rerun(f"incremental preflight (442), {m}", spec, rows, "INCONCLUSIVE", "same result, cheaper"))
        rung = "pilot-443-444-manager-save-tokens/rung2"
        out.append(rerun(f"manager save-tokens rung 2 (443-444), {m}", read(f"{rung}/experiment-{m}.json"),
                         lines(f"{rung}/results/final/final-{m}-rows.jsonl"), "INCONCLUSIVE", "gain"))
    out.append({"run": "sweep fallback (e2), sonnet, step 2: its rows are not in the repository and no interval of A over the control is recorded, "
                       "so M1 cannot be computed", "claim": "no harm beyond the margin", "published": "NO_MEANINGFUL_CHANGE", "margin": 0.1,
                "fixed_margin_rule": "NON_INFERIOR", "derived_margin_rule": "cannot be computed", "effect": 0.0214, "interval": [-0.0452, 0.0879],
                "changes": None})
    out.append({"run": "unslop on real prose; a critical case failed, which no margin rule reaches", "claim": "adapted skill against the upstream one",
                "published": "REGRESSION", "fixed_margin_rule": "REGRESSION", "derived_margin_rule": "REGRESSION", "changes": False})
    (HERE / "m2_past.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
