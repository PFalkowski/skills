#!/usr/bin/env python3
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCH = HERE.parents[1] / "benchmarks"
sys.path.insert(0, str(HERE))
import m2_addendum
import m2_proof

before, after = m2_proof.new, m2_addendum.new
read = lambda path: json.loads((BENCH / path).read_text(encoding="utf-8"))
lines = lambda path: [json.loads(line) for line in (BENCH / path).read_text(encoding="utf-8").splitlines() if line.strip()]
REPORTED = [("go-go-go background wait, opus", "go-go-go-bg-wait/results/scored2/report.json", ["verdicts", "claude-opus-5-5"]),
            ("slice review (439), opus", "pilot-439-slice-review/results/report.json", ["claude-opus-5-5", "comparisons", 0]),
            ("slice review (439), sonnet", "pilot-439-slice-review/results/report.json", ["claude-sonnet-5-5", "comparisons", 0]),
            ("filing bar (440), sonnet", "pilot-440-filing-bar/results/score-claude-sonnet-5-5.json", []),
            ("filing bar (440), opus", "pilot-440-filing-bar/results/score-claude-opus-5-5.json", []),
            ("light tier (441), opus", "pilot-441-light-tier/results/scored1/report.json", ["verdicts", "claude-opus-5-5"]),
            ("light tier (441), sonnet", "pilot-441-light-tier/results/scored1/report.json", ["verdicts", "claude-sonnet-5-5"])]


def verdicts(module, spec, rows):
    sched = module.schedule(spec)
    report = module.evaluate(spec, sched, *module.to_obs(spec, sched, rows))
    names = ["full"] + (spec["edits"] if len(spec["edits"]) > 1 else [])
    found = {n: report["claims"].get(n) for n in names}
    last = report["looks"][-1]["full"]
    return {n: " ".join((c["verdict"], c["reason"])).strip() if c else f"the run would go on: {report['stop']}" for n, c in found.items()}, [last["lo"], last["hi"]]


def rerun(name, spec, rows, published):
    dec = spec.get("decision", {})
    suites = len(dec.get("earlier_suite_effects", [])) + 1 + (not dec.get("last_allowed_suite", True))
    spec = {**spec, "decision": {**dec, "suites": suites}}
    (old, _), (new, interval) = verdicts(before, spec, rows), verdicts(after, spec, rows)
    return {"run": name, "published": published, "margin": dec["margin"], "block_for_non_inferior_only": old, "block_for_every_claim": new,
            "interval_at_last_look": interval, "changes": old != new}


def reported(name, path, keys):
    entry = read(path)
    for key in keys:
        entry = entry[key]
    return {"run": name, "published": entry["verdict"], "interval": entry["interval"], "changes": entry["interval"][1] < 0}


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
        rung = "pilot-443-444-manager-save-tokens/rung2"
        out.append(rerun(f"manager save-tokens rung 2 (443-444), {m}", read(f"{rung}/experiment-{m}.json"),
                         lines(f"{rung}/results/final/final-{m}-rows.jsonl"), "INCONCLUSIVE"))
    for run in read("skill-surface/scored-results.json")["runs"]:
        spec = read(f"skill-surface/{run['experiment']}")
        bits = {name: b for b, name in spec["arm_names"].items()}
        rows = [{"case": r["case"], "arm": bits.get(r["arm"], r["arm"]), "trial": r.get("trial", 0), "pass": r["pass"]} for r in run["rows"]]
        out.append(rerun(f"skill surface, {run['model']}; published under efficient.py of 0df02f8", spec, rows, run["report"]["claims"]["full"]["verdict"]))
    out += [reported(*entry) for entry in REPORTED]
    m2_past = {r["run"]: r for r in json.loads((HERE / "m2_past.json").read_text(encoding="utf-8"))}
    out += [{"run": r["run"], "published": r["published"], "interval": r.get("interval"), "changes": bool(r.get("interval")) and r["interval"][1] < 0}
            for r in m2_past.values() if r["run"].startswith(("sweep fallback", "unslop"))]
    (HERE / "m2_addendum_past.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
