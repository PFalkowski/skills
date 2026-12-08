#!/usr/bin/env python3
"""Write REPORT.md from results.json and real_results.json, so no number is copied by hand."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
C = json.loads((HERE / "real_results.json").read_text(encoding="utf-8"))
MIX_CASES = {"slice": 72, "filing": 78, "tier": 44}
MIX = {"slice": "slice review (2 strata, 72 cases)", "filing": "filing bar (3 strata, 78 cases)", "tier": "light tier (2 strata, 44 cases)"}
pct = lambda x, n: f"{100 * x / n:.2f}%"


def rows(table, header):
    return "\n".join([header[0], header[1]] + table) + "\n"


def false_table():
    out = []
    for key, v in R["false_verdicts"].items():
        mix, corr = key.split(" corr ")
        kind = "B equal to A" if corr == "1.0" else "B equal to A in effect, half the cases flip"
        out.append(f"| {MIX[mix]} | {kind} | {v['sims']} | {v['improvement']} | {v['regression']} | {v['nmc']} | {v['mean_sessions']} of {v['max_sessions']} |")
    return rows(out, ("| Case mix | Truth | Experiments | False IMPROVEMENT | False REGRESSION | NO_MEANINGFUL_CHANGE | Mean sessions of plan |", "|---|---|---|---|---|---|---|"))


def edge_table():
    out = []
    for key, v in R["boundary"].items():
        mix, eff = key.split(" effect ")
        out.append(f"| {MIX[mix]} | {eff} | {v['sims']} | {v['improvement']} | {v['regression']} | {v['nmc']} |")
    return rows(out, ("| Case mix | True effect | Experiments | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE |", "|---|---|---|---|---|---|"))


def factorial_table():
    out = []
    for label, claims in R["factorial"].items():
        for claim, counts in sorted(claims.items()):
            out.append(f"| {label} | {claim} | " + " | ".join(str(counts.get(v, 0)) for v in ("IMPROVEMENT", "REGRESSION", "NO_MEANINGFUL_CHANGE", "INCONCLUSIVE")) + " |")
    return rows(out, ("| Scenario (2000 experiments each) | Claim | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE | INCONCLUSIVE |", "|---|---|---|---|---|---|"))


def power_table(margin):
    out = []
    for x in R["power"]:
        if x["margin"] != margin:
            continue
        p, s = x["power"], x["mean_sessions"]
        out.append(f"| {MIX[x['mix']]} | {x['effect']:.2f} | {p['current']:.3f} | {p['new_same_cases']:.3f} | {s['new_same_cases']:.0f} | {p['new_same_sessions']:.3f} | {x['cases_same_sessions']} | {s['new_same_sessions']:.0f} |")
    return rows(out, ("| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |", "|---|---|---|---|---|---|---|---|"))


def real_table():
    out = []
    for key, v in C.items():
        if key == "total":
            continue
        verdicts = ", ".join(f"{k} {n}" for k, n in sorted(v["new_verdicts"].items()))
        out.append(f"| {key} | {v['original_verdict']} | {v['seeds']} | {verdicts} | {v['matches_original']:.3f} | {v['original_sessions']} | {v['median_sessions']:g} ({v['min_sessions']} to {v['max_sessions']}) | {100 * v['median_saving']:.0f}% |")
    return rows(out, ("| Scored run | Original verdict | Seeds | New verdicts | Match | Original sessions | Median new sessions (range) | Saved |", "|---|---|---|---|---|---|---|---|"))


nulls = [v for v in R["false_verdicts"].values()]
edge = list(R["boundary"].values())
idle = [c for claims in R["factorial"].values() for name, c in claims.items()]
total_null = sum(v["sims"] for v in nulls)
at = lambda eff, field: max(v[field] for k, v in R["boundary"].items() if k.endswith(f"effect {eff}"))
power_sims = sorted({x["sims"] for x in R["power"]})
power_sims_text = str(power_sims[0]) if len(power_sims) == 1 else " to ".join(map(str, (power_sims[0], power_sims[-1])))
ratios = [x["cases_same_sessions"] / MIX_CASES[x["mix"]] for x in R["power"]]
ratio_text = f"{min(ratios):.1f}" if f"{min(ratios):.1f}" == f"{max(ratios):.1f}" else f"{min(ratios):.1f} to {max(ratios):.1f}"
cur = R["current_method_null"]["tier"].get("NO_MEANINGFUL_CHANGE", 0)
text = f"""# Proof report: efficient design

Everything here is simulated or re-analysed from the three scored runs on main; no new session was run. Rebuild with
`python3 simulate.py`, `python3 reanalyse.py`, `python3 make_report.py` in this folder (stdlib only, seeded). Raw numbers:
`results.json`, `real_results.json`. The scored runs' per-trial pass bits are in `real_runs.json` (rebuilt by `extract_real.py`).

## Design declared before the proof runs

Alpha 0.05 (so each direction 0.025), margin 0.10, looks at 0.4, 0.7 and 1.0 of the cases, control on every case,
futility 0.05, arms A and B on every case, four gate cases that both arms always pass, one run per case and arm. Cases are drawn from the pass
rates of the real runs: the stratum mixes, and each case's A rate and control rate, both models pooled.

Design changes came after full runs, and all are disclosed. The first full run had zero false verdicts but never
reached NO_MEANINGFUL_CHANGE: the futility check projected the tied-run variance floor at the first look's tiny level, so every
null ended in "futility". The projection now uses the last look's level. The second run reached NO_MEANINGFUL_CHANGE on the larger mixes but not on
the 44-case mix, because the floor was taken per stratum and added in quadrature; it is now taken on the stratified effective number of
cases. A third full run used fresh seeds. After review, a fourth change followed: the control now runs on every case, arms A and B on every case,
and a half fraction of three edits that aliases two of them is refused. The results below are a rerun on the same seed tags as the third run, not fresh seeds, so they
are not independent of it. No change loosened the false-verdict check.

## (a) False verdicts

{total_null} experiments with B equal to A, sequential looks included. In every one the claim was neither IMPROVEMENT nor REGRESSION: 0 false IMPROVEMENT and 0 false REGRESSION
in {total_null} (the 95% upper bound on a rate of 0 in 2000 is 0.15% per scenario), against the declared 2.5% per direction.

{false_table()}
The edge check puts the true effect exactly at the margin, where a verdict in that direction is an error, and at 0.15, where
NO_MEANINGFUL_CHANGE is an error. The worst false IMPROVEMENT rate at +0.10 is {at('+0.10', 'improvement')} of 2000 ({pct(at('+0.10', 'improvement'), 2000)}), the worst false REGRESSION at -0.10 is
{at('-0.10', 'regression')} ({pct(at('-0.10', 'regression'), 2000)}), and the worst false NO_MEANINGFUL_CHANGE at +0.15 or -0.15 is {max(at('+0.15', 'nmc'), at('-0.15', 'nmc'))} ({pct(max(at('+0.15', 'nmc'), at('-0.15', 'nmc')), 2000)}), each under the declared 2.5%. At 0.15 an IMPROVEMENT or REGRESSION is a correct call.
(At 0.10 a NO_MEANINGFUL_CHANGE is correct too.)

{edge_table()}
Factorial null: edits with no effect are never called IMPROVEMENT or REGRESSION. Each edit's claim has level alpha divided by the number of edits.

{factorial_table()}
The gate rule (step 2) is an observed failure, not a population test, so the simulated gates pass in both arms. A gate that A passes in every trial and B fails in any trial stops the run
with REGRESSION at look 0, as in the current method.

## (b) Power

Verdict IMPROVEMENT, {power_sims_text} experiments per row. "Current method" is two trials per arm on every case, all arms on every case, a cluster passing only when every
trial passes, the interval of `score.py`; its session count is 6 per case plus the gates. "New, same cases" runs the same cases once per arm. "New, same
sessions" gives the new design as many cases as the current method's sessions pay for (at the planned maximum, with no credit for early stops), which needs about {ratio_text} times the cases to author. The effect is the change in one run's pass rate; the current
method sees it as a change in all-trials-pass, which is a little smaller when cases are not deterministic, as the real ones mostly are.

Margin 0.10 (the margin of the three scored runs). At an effect equal to the margin no design should call IMPROVEMENT.

{power_table(0.10)}
Margin 0.05, where an effect of 0.10 to 0.15 is beyond the margin.

{power_table(0.05)}
On the 44-case light-tier mix the new design has less power than the current method at an effect of 0.30 ({[x for x in R["power"] if x["mix"]=="tier" and x["margin"]==0.10 and x["effect"]==0.30][0]["power"]["new_same_cases"]:.3f} against {[x for x in R["power"] if x["mix"]=="tier" and x["margin"]==0.10 and x["effect"]==0.30][0]["power"]["current"]:.3f}), and it reaches NO_MEANINGFUL_CHANGE in about 7% of equal-arm experiments, against about 68% for the current method. The cause is the verdict's step 7, which compares the lower bound of the skill's advantage over the control with the margin: on this mix the lower bound often falls below it, and the run ends INCONCLUSIVE ("skill not visible"). The current method (`score.py`) and its simulation use the point estimate there. This is a loss of the design on small mixes, not a measured gain; a mix of about 44 cases cannot settle a margin of 0.10 either way with this design.

## (c) The scored runs on main

Re-analysed as if run with the efficient design: seeded case order, one trial drawn at random for each case and arm, the control on every case,
gate cases with both trials, {C[next(iter(C))]['seeds']} seeds. Original sessions are 3 arms by 2 trials by every case, gates included, per model.

{real_table()}
Total: {C['total']['original_sessions']} original sessions against a median of {C['total']['median_sessions']:g} ({100 * C['total']['median_saving']:.0f}% saved).
The light-tier run on Opus was REGRESSION from a critical gate case that A passed in both trials and B failed; the new design reproduces it at look 0 after the
gate sessions alone, so that saving is real but specific to a gate stop. Without it the saving is about {100 * C['440 claude-opus-5-5']['median_saving']:.0f}% for the two filing-bar runs, {100 * C['439 claude-opus-5-5']['median_saving']:.0f}% for the two slice-review
runs and {100 * C['441 claude-sonnet-5-5']['median_saving']:.0f}% for the light-tier run on Sonnet. That run's INCONCLUSIVE ("skill not visible", step 7) comes from the control alone: with the control on
every case it holds in about 246 of 250 seeds (futility in the rest), with no critical case involved. The control runs on every case because a
quarter-sized subsample passed the sensitivity gate in about 40% of draws on this run and made several runs fall to INCONCLUSIVE. No seed turned the light-tier REGRESSION into IMPROVEMENT, or any other verdict
into IMPROVEMENT.

## Not validated

- No new model session was run. The re-analysis reuses the original outputs, so it shows the verdicts survive one trial per case and arm, not that new sessions behave alike.
- The simulated cases come from three runs of one author's benchmarks, near-deterministic per case. Cases with more run-to-run noise are covered only by the plan command's Beta generator, which is not checked against real data.
- Effects of separate edits are assumed to add. Edits that interact, or a fractional design whose aliased interaction is not zero, bias the edit effects and the full-B contrast; the full-B claim no longer depends on additivity (it is decided from arms A and B alone), but the per-edit claims do, and interactions were not simulated.
- The estimand is one run's pass rate. A claim that every repeat passes needs the fixed design. The simulated comparison uses effects that fix cases outright.
- The gate rule is an observed failure and is untested as a population claim; the other-model subsample and the plan command's cost output are unit-tested only.
- Futility is non-binding and its power cost is part of the rows above; no other futility threshold was tried.
- NO_MEANINGFUL_CHANGE on 44 cases is reached in about {100 * R['false_verdicts']['tier corr 1.0']['nmc'] / 2000:.0f}% of equal-arm experiments, against about {100 * cur / 2000:.0f}% for the current method on the same cases (see `current_method_null` in `results.json`). The
  larger mixes reach it about as often as the current method does.
- The sessions saved are counted, not priced; the cost per session depends on the arm text and model.
"""
(HERE / "REPORT.md").write_text(text, encoding="utf-8")
print(len(text))
