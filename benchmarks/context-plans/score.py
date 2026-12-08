"""Rank the arms of one run from the judges' files and the measured results.

    python3 score.py --key KEY.json [--measured measured.json] JUDGE.json [JUDGE.json ...]

KEY.json is the file blind.py wrote: it maps each plan letter to an arm id. Each JUDGE.json is
a judge's output in the shape judge-prompt.md describes; only the scores and the overall order
are read. measured.json holds the baseline's and each arm's first-request prompt tokens and passes:

    {"baseline": {"first_request_tokens": 15587, "passes": 23},
     "arms": {"<arm id>": {"first_request_tokens": 10627, "passes": 24}}}

The total is the sum of eight axes, each 1 to 5, at most 40:
  savings        1 + 4 x (the arm's token saving / the best arm's saving), to the nearest 0.5
  quality        5 when passes are at or above the baseline's, minus 1 per pass below, at least 1
  accuracy, evidence, safety, simplicity, coverage (absolute), clarity: the judges' mean
Coverage relative to the prompt and actionability are shown beside the total, not summed.
Without measured.json the two measured axes are left out and the total is at most 30.
"""
import argparse
import json
import math
import sys
from pathlib import Path

JUDGED = {
    "factual_accuracy": "Accuracy",
    "evidence_quality": "Evidence",
    "safety_reversibility": "Safety",
    "simplicity_effort": "Simplicity",
    "coverage_absolute": "Coverage",
    "clarity": "Clarity",
}
SHOWN = {"coverage_relative": "Coverage (relative)", "actionability": "Actionability"}
FIELDS = {**JUDGED, **SHOWN}


def nearest_half(value):
    return math.floor(value * 2 + 0.5) / 2


def savings_scores(measured):
    baseline = measured["baseline"]["first_request_tokens"]
    saving = {arm: 1 - m["first_request_tokens"] / baseline for arm, m in measured["arms"].items()}
    best = max(saving.values())
    if best <= 0:
        return {arm: 1.0 for arm in saving}
    return {arm: min(5.0, max(1.0, nearest_half(1 + 4 * max(s, 0) / best))) for arm, s in saving.items()}


def quality_scores(measured):
    baseline = measured["baseline"]["passes"]
    return {arm: float(max(1, 5 - max(0, baseline - m["passes"]))) for arm, m in measured["arms"].items()}


def read_judge(path, letters):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    scores = {}
    for letter in letters:
        try:
            plan = data["plans"][letter]["scores"]
            scores[letter] = {f: plan[f]["score"] for f in FIELDS}
        except KeyError as error:
            raise ValueError(f"{path}: plan {letter} lacks {error}")
        for field, score in scores[letter].items():
            if type(score) is not int or not 1 <= score <= 5:
                raise ValueError(f"{path}: plan {letter} {field} is {score!r}, not a whole number from 1 to 5")
    order = data.get("overall_ordering", {}).get("order", [])
    return scores, order


def mean(values):
    return round(sum(values) / len(values), 2)


def fmt(value):
    return f"{value:g}"


def score(labels, judge_files, measured=None):
    judges = [read_judge(path, labels) for path in judge_files]
    judged = {arm: {f: [scores[letter][f] for scores, _ in judges] for f in FIELDS} for letter, arm in labels.items()}
    rows = {arm: {f: mean(v) for f, v in values.items()} for arm, values in judged.items()}
    summed = list(JUDGED)
    if measured:
        if set(measured["arms"]) != set(rows):
            raise ValueError("measured.json must list exactly the arms of the key")
        for name, axis in (("savings", savings_scores(measured)), ("quality", quality_scores(measured))):
            for arm, value in axis.items():
                rows[arm][name] = value
        summed = ["savings", "quality"] + summed
    for row in rows.values():
        row["total"] = sum(row[a] for a in summed)
    return rows, summed, judged, judges


def ranked_table(rows, summed):
    names = {"savings": "Savings", "quality": "Quality", **JUDGED}
    head = ["Rank", "Arm", *(names[a] for a in summed), f"Total (of {5 * len(summed)})", *SHOWN.values()]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    ordered = sorted(rows, key=lambda arm: (-rows[arm]["total"], arm))
    for arm in ordered:
        rank = 1 + sum(rows[other]["total"] > rows[arm]["total"] for other in rows)
        cells = [str(rank), arm, *(fmt(rows[arm][a]) for a in summed), fmt(rows[arm]["total"]),
                 *(fmt(rows[arm][f]) for f in SHOWN)]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def disagreement(judged, judges, arm_of):
    lines = ["| Field | Largest spread between judges | Arms spread by more than one point |", "|---|---|---|"]
    for field, name in FIELDS.items():
        spreads = {arm: max(v[field]) - min(v[field]) for arm, v in judged.items()}
        wide = [arm for arm, spread in sorted(spreads.items()) if spread > 1]
        lines.append(f"| {name} | {max(spreads.values())} | {', '.join(wide) or 'none'} |")
    lines.append("")
    for i, (_, order) in enumerate(judges, 1):
        lines.append(f"- Judge {i} overall order: " + (" > ".join(arm_of[letter] for letter in order) or "not given"))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--key", required=True)
    ap.add_argument("--measured")
    ap.add_argument("judges", nargs="+", help="the judges' JSON files")
    args = ap.parse_args(argv)
    try:
        labels = json.loads(Path(args.key).read_text(encoding="utf-8"))["labels"]
        measured = json.loads(Path(args.measured).read_text(encoding="utf-8")) if args.measured else None
        rows, summed, judged, judges = score(labels, args.judges, measured)
    except (ValueError, KeyError, OSError) as error:
        print(f"score refused: {error}", file=sys.stderr)
        return 2
    print(ranked_table(rows, summed))
    print()
    print(disagreement(judged, judges, labels))
    return 0


if __name__ == "__main__":
    sys.exit(main())
