#!/usr/bin/env python3
"""Regrade every calibration (pilot) run with the current grader and write pilot-results.json.

Pilots run only the control and arm A on development cases; arm B never ran on them. Cases whose fixture was found faulty
on reading the transcripts are listed in FAULTS and left out of the calibration rates; they stay in the rows.

  python3 pilot.py --state <dir>      # <dir> holds the pilot run folders named in RUNS and the measure and author logs
"""
import argparse
import json
from pathlib import Path

import grade
import run

HERE = Path(__file__).resolve().parent
RUNS = [  # (folder, suite, split, model, attempt)
    ("pilot-sonnet-route", "route", "dev", "sonnet", 1), ("pilot-opus-route", "route", "dev", "opus", 1),
    ("pilot2-sonnet-route", "route", "dev2", "sonnet", 2), ("pilot2-opus-route", "route", "dev2", "opus", 2),
    ("pilot-sonnet-fold1", "fold1", "dev", "sonnet", 1), ("pilot2-sonnet-fold1", "fold1", "dev2", "sonnet", 2),
    ("pilot2-opus-fold1", "fold1", "dev2", "opus", 2),
    ("pilot-sonnet-fold2", "fold2", "dev", "sonnet", 1), ("pilot2-sonnet-fold2", "fold2", "dev2", "sonnet", 2),
    ("pilot3-sonnet-fold2", "fold2", "dev3", "sonnet", 3), ("pilot3-opus-fold2", "fold2", "dev3", "opus", 3),
]
OTHER_SPEND = ["smoke-1", "smoke-2"]
FIRST_MEASURE_USD = 0.5941  # the first prefix measurement, before the per-entry rows were added; the second run rewrote its file
FAULTS = {
    "f2e-docker": "the fixture had no runnable server, so asking what to containerize was right; repaired as f2f-docker",
    "f2e-history": "the fixture had a single commit, so there was no history to squash; repaired as f2f-history",
    "f2e-you-decide-db": "the prompt did not say where the notes live and the session read it as its own notes; repaired as f2f-persist",
    "f2f-config": "the prompt names a debug flag the fixture's server does not have, so asking was right",
}


def regrade(state, folder, suite, split):
    cases = {c["id"]: c for c in run.load_cases(suite, split)}
    rows = []
    for line in (state / folder / "rows.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        rec = json.loads((state / folder / "transcripts" / f"{row['case']}__{row['arm']}__{row['trial']}" / "record.json").read_text(encoding="utf-8"))
        verdict = grade.grade(suite, cases[row["case"]], rec)
        rows.append({"case": row["case"], "stratum": cases[row["case"]].get("stratum"), "entry": cases[row["case"]].get("entry"),
                     "arm": row["arm"], "pass": verdict["pass"], "picked": verdict.get("picked"), "valid": row["valid"],
                     "cost": row["cost"], "why": verdict["why"][:160]})
    return rows


def rate(rows, arm, keep=lambda r: True):
    chosen = [r for r in rows if r["arm"] == arm and r["case"] not in FAULTS and keep(r)]
    return f"{sum(r['pass'] for r in chosen)}/{len(chosen)}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", required=True, type=Path)
    options = p.parse_args()
    out, spend = {"runs": [], "faulty_fixtures": FAULTS}, 0.0
    for folder, suite, split, model, attempt in RUNS:
        rows = regrade(options.state, folder, suite, split)
        cost = sum(r["cost"] or 0 for r in rows)
        spend += cost
        summary = {"a": rate(rows, "a"), "control": rate(rows, "control")}
        if suite == "route":
            for entry in sorted({r["entry"] for r in rows if r["stratum"] == "load"}):
                summary[f"load {entry}"] = {arm: rate(rows, arm, lambda r, e=entry: r["stratum"] == "load" and r["entry"] == e) for arm in ("a", "control")}
            summary["neighbour and none"] = {arm: rate(rows, arm, lambda r: r["stratum"] != "load") for arm in ("a", "control")}
        out["runs"].append({"suite": suite, "split": split, "model": model, "attempt": attempt, "sessions": len(rows),
                            "invalid": sum(not r["valid"] for r in rows), "cost_usd": round(cost, 4), "rates": summary, "rows": rows})
    for folder in OTHER_SPEND:
        spend += sum(json.loads(l)["cost"] or 0 for l in (options.state / folder / "rows.jsonl").read_text(encoding="utf-8").splitlines())
    measure = json.loads((options.state / "measure-opus" / "prefix-tokens.json").read_text(encoding="utf-8"))
    measure["spent_usd"] = round(measure["spent_usd"] + FIRST_MEASURE_USD, 4)
    spend += measure["spent_usd"]
    out["prefix_tokens_opus"] = {k: v for k, v in measure.items() if k != "spent_usd"}
    author = options.state / "authoring-route.log"
    author_cost = float(author.read_text(encoding="utf-8").rsplit("spent ", 1)[1].split()[0]) if author.exists() else 0.0
    out["spend_usd"] = {"pilot_sessions_and_smoke": round(spend - measure["spent_usd"], 2), "prefix_measurement": measure["spent_usd"],
                        "held_out_authoring": round(author_cost, 2), "total": round(spend + author_cost, 2)}
    (HERE / "pilot-results.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for r in out["runs"]:
        print(r["suite"], r["split"], r["model"], "attempt", r["attempt"], r["sessions"], "sessions", r["invalid"], "invalid", r["cost_usd"], json.dumps(r["rates"]))
    print(json.dumps(out["spend_usd"]))


if __name__ == "__main__":
    main()
