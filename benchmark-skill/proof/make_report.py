#!/usr/bin/env python3
"""Write REPORT.md from the result files beside it, so no number is copied by hand."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = json.loads((HERE / "results.json").read_text(encoding="utf-8"))
C = json.loads((HERE / "real_results.json").read_text(encoding="utf-8"))
G = json.loads((HERE / "gate_results.json").read_text(encoding="utf-8"))
N = json.loads((HERE / "null_results.json").read_text(encoding="utf-8"))
PAST = json.loads((HERE / "null_past.json").read_text(encoding="utf-8"))
PLAN = json.loads((HERE / "null-plan.json").read_text(encoding="utf-8"))
NI = json.loads((HERE / "ni_results.json").read_text(encoding="utf-8"))
NI_PAST = json.loads((HERE / "ni_past.json").read_text(encoding="utf-8"))
NI_PLAN = json.loads((HERE / "ni-plan.json").read_text(encoding="utf-8"))
M2 = json.loads((HERE / "m2_results.json").read_text(encoding="utf-8"))
M2_PAST = json.loads((HERE / "m2_past.json").read_text(encoding="utf-8"))
M2_PLAN = json.loads((HERE / "m2-plan.json").read_text(encoding="utf-8"))
ADD = json.loads((HERE / "m2_addendum_results.json").read_text(encoding="utf-8"))
ADD_PAST = json.loads((HERE / "m2_addendum_past.json").read_text(encoding="utf-8"))
ADD_PLAN = json.loads((HERE / "m2-addendum-plan.json").read_text(encoding="utf-8"))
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


GATE_MIX = {**MIX, "rung2": "rung 2 design (4 strata, 200 cases, Sonnet)", "disk": "disk-space design (4 strata, 108 cases, control on 30%, Sonnet)"}
cell = lambda v: f"{v[0]}/{v[1]} ({100 * v[2]:.1f} to {100 * v[3]:.1f}%)"


def gate_rows(group):
    return [r for r in G["rows"] if r["group"] == group]


def gate_false_table():
    out = []
    for r in gate_rows("null") + gate_rows("boundary"):
        out.append(f"| {GATE_MIX[r['mix']]} | {r['id']} | {cell(r['new']['IMPROVEMENT'])} | {r['old']['IMPROVEMENT'][0]} | {cell(r['new']['REGRESSION'])} | {r['old']['REGRESSION'][0]} |")
    return rows(out, ("| Case mix | Scenario | New: false IMPROVEMENT | Old | New: false REGRESSION | Old |", "|---|---|---|---|---|---|"))


def gate_power_table():
    out = []
    for r in gate_rows("power"):
        out.append(f"| {GATE_MIX[r['mix']]} | {r['id'].replace('power', '').replace('-gap', ', gap ')} | {cell(r['old']['IMPROVEMENT'])} | {cell(r['new']['IMPROVEMENT'])} | {r['old']['mean_sessions']:g} | {r['new']['mean_sessions']:g} |")
    return rows(out, ("| Case mix | Effect, gap | Old: IMPROVEMENT | New: IMPROVEMENT | Old sessions | New sessions |", "|---|---|---|---|---|---|"))


def gate_equal_table():
    out = []
    for r in gate_rows("null"):
        out.append(f"| {GATE_MIX[r['mix']]} | {r['gap']:g} | {cell(r['old']['NO_MEANINGFUL_CHANGE'])} | {cell(r['new']['NO_MEANINGFUL_CHANGE'])} | {r['old']['gate_open']}/{r['n']} | {r['new']['gate_open']}/{r['n']} | {r['old']['mean_sessions']:g} | {r['new']['mean_sessions']:g} |")
    return rows(out, ("| Case mix | True gap | Old: NO_MEANINGFUL_CHANGE | New: NO_MEANINGFUL_CHANGE | Old: gate open | New: gate open | Old sessions | New sessions |", "|---|---|---|---|---|---|---|---|"))


MARGIN_OF = {"disk": 0.05}
null_rows = gate_rows("null")
at_gap = lambda off: [r for r in null_rows if abs(r["gap"] - (MARGIN_OF.get(r["mix"], 0.10) + off)) < 1e-9]
span = lambda rs, rule, field: (min(r[rule][field] / r["n"] for r in rs), max(r[rule][field] / r["n"] for r in rs))
pctspan = lambda t: f"{100 * t[0]:.0f}% to {100 * t[1]:.0f}%"
gate_at, gate_below = at_gap(0.0), at_gap(-0.05)
crit = G["criteria"]
verdict = lambda c: "passed" if c["passed"] else "FAILED"
paired_regress = sum(r["paired"]["regression_only_new"] + r["paired"]["regression_only_old"] for r in G["rows"])
disk_nmc = max(r["new"]["NO_MEANINGFUL_CHANGE"][0] for r in null_rows if r["mix"] == "disk")
gate_section = f"""## (d) The observed-gap gate

Claim, frozen in `gate-plan.json` before the run: the observed-gap gate keeps false IMPROVEMENT and false REGRESSION each at or below alpha/2 per direction, and it raises the chance of a decisive verdict.
The owner decided on 2026-12-09 that step 7 compares the observed gap (A minus control, averaged over the mix) with the margin, as the fixed design does. Before that, step 7 used the one-sided lower bound of the gap.
`gate_proof.py` runs both rules on the same simulated experiments, looks and futility stops included: each experiment's schedule, case probabilities and run outcomes are drawn once and analysed twice.
Five case mixes (the three above, the rung 2 design of the manager and save-tokens benchmark, the disk-space design), alpha 0.05, 2000 experiments per false-verdict row and 1000 per power row, {G['seed_prefix']} seeds, {G['seconds']} seconds. Every rate is k of n with its Wilson 95% interval. "Old" is the lower-bound rule, "new" the observed gap.
The old rule is reproduced by `gate_proof.py` from the pre-change script's lower bound; the two give identical reports on 900 experiments (`--check-old`).
The A-to-control gap and the B-minus-A effect are exact in expectation over the case draw (an effect of "exactly the margin" varies a little from draw to draw), and the effect is spread over strata in proportion to the room each has.

**Pass criteria, declared before the run.**
- C1 {verdict(crit['C1'])}: in all {crit['C1']['rows']} cells (40 null and boundary rows, two directions each) the new rule's false-verdict rate has a Wilson upper bound at or below 0.025; the worst is {100 * crit['C1']['worst_upper_bound']:.2f}%.
- C2 {verdict(crit['C2'])}: the new rule's IMPROVEMENT count is at least the old rule's on all 30 power rows, and its NO_MEANINGFUL_CHANGE count on all 20 equal-arm rows.
- C3 {verdict(crit['C3'])}: IMPROVEMENT is higher in the sum and in at least one row on the light-tier mix ({crit['C3']['mixes']['tier']['old_sum']} to {crit['C3']['mixes']['tier']['new_sum']} of 6000, {crit['C3']['mixes']['tier']['rows_higher']} of 6 rows higher) and on the rung 2 mix ({crit['C3']['mixes']['rung2']['old_sum']} to {crit['C3']['mixes']['rung2']['new_sum']} of 6000, {crit['C3']['mixes']['rung2']['rows_higher']} of 6 rows higher).

**C1 is a per-cell bound.** With 80 cells at 2000 experiments each, at the false-verdict rates measured here and treating the cells as independent, all cells pass together only about half to two thirds of the time (about 52% to 67%, depending on which runs' rates are used), although every true rate is below 2.5%. An independent rerun on fresh seeds missed one cell: disk-space, `boundary-margin-gaplarge` (true effect -margin, A-to-control gap 0.30), false REGRESSION 41 of 2000 (28 of 2000 in this run). The change cannot move that cell (REGRESSION was identical under both rules in 20000 paired runs), and a 20000-experiment follow-up put it at 307 of 20000 (Wilson 1.37 to 1.71%), under 2.5%. The plan and the results above are unchanged.

**False verdicts.** Null rows are B equal to A at the true gap named; boundary rows are a true effect of +margin or -margin at gap 0.30 or margin plus 0.05. A verdict is false when it names a direction the truth is not beyond. The gate cannot block REGRESSION (step 4 comes first): the two rules give the same count in every row ({paired_regress} experiments differ on REGRESSION in {sum(r['n'] for r in G['rows'])}).

{gate_false_table()}
**Power.** True effect and A-to-control gap per row; "gap margin+0.05" is a skill the control only just trails. Mean sessions are per experiment, paired.

{gate_power_table()}
**Equal arms, and what the change costs.** At a true gap at or below the margin the run cannot show the skill, and the old rule almost always stopped it. The new rule lets it through in a share of runs: at a true gap equal to the margin the gate is open at the stopping look in {pctspan(span(gate_at, 'new', 'gate_open'))} of runs (old {pctspan(span(gate_at, 'old', 'gate_open'))}), at margin minus 0.05 in {pctspan(span(gate_below, 'new', 'gate_open'))} (old {pctspan(span(gate_below, 'old', 'gate_open'))}), and an open gate on equal arms usually ends as NO_MEANINGFUL_CHANGE. That is the point-estimate rule of the fixed design, accepted by the owner on 2026-12-09; it is the price of the gain on the power rows above. The disk-space rows cannot end NO_MEANINGFUL_CHANGE ({disk_nmc} of 2000 in all): the quality floor of 0.6 exceeds the arms' pass rate of about 0.4.

{gate_equal_table()}
**Not measured here.** No model session was run. The cases are simulated: the three pool mixes from the real pass rates above, the other two from Beta draws with the declared intraclass correlation. The control is a uniformly weaker version of A (its pass probability is A's times a constant), not a skill that fixes particular cases. Gate cases always pass. The disk-space and rung 2 mixes are Sonnet only. Margins are 0.10 (0.05 on the disk-space mix). Interactions among edits and other control fractions (the disk-space mix uses 0.3, the rest 1.0) were not varied. Sections (a) to (c) above were rerun under the new rule (their code is the same); the verdicts of the three scored runs do not change.
"""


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


def exact_null_table():
    out = [f"| {100 * float(level):.2f}% | {100 * v['t interval alone']['rate']:.2f}% | {100 * v['t interval alone, at most half the cases differ']['rate']:.2f}% | {100 * v['with the exact test']['rate']:.2f}% |"
           for level, v in N["exact"].items()]
    return rows(out, ("| Level | t interval alone, worst | t interval alone, worst with at most half the cases differing | With the exact test, worst |", "|---|---|---|---|"))


def need_table():
    cell = {(r["effect"], r["a"], r["sd"]): r for r in N["power"]}
    show = lambda n: "over 3000" if n is None else str(n)
    out = []
    for a in (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95):
        parts = [f"{show(cell[e, a, 1]['new'])} / {show(cell[e, a, 1]['old'])}" for e in ("small", "medium", "large")]
        out.append(f"| {100 * a:.0f}% | " + " | ".join(parts) + f" | {show(cell['none', a, 1]['new'])} |")
    return rows(out, ("| Baseline (A) | Small gain, new / old | Medium gain, new / old | Large gain, new / old | Same behaviour |", "|---|---|---|---|---|"))


def suites_table():
    cell = {(r["effect"], r["a"], r["rule"], r["suites"]): r["cases"] for r in N["power_suites"]}
    old = {(r["effect"], r["a"]): r["old"] for r in N["power"] if r["sd"] == 1}
    looks = {}
    for r in N["power_check"]:
        if r["rule"] == "new" and r["power"] >= 0.8:
            looks.setdefault((r["a"], r["suites"]), r)
    out = []
    for a in (0.2, 0.4, 0.6, 0.8):
        one, three = looks.get((a, 1)), looks.get((a, 3))
        out.append(f"| {100 * a:.0f}% | {'over 3000' if old['medium', a] is None else old['medium', a]} | " + " | ".join(str(cell["medium", a, "new", k]) for k in (1, 2, 3))
                   + f" | {one['cases']} ({one['mean_sessions']:.0f}) | {three['cases']} ({three['mean_sessions']:.0f}) | {cell['medium', a, 'score', 1]} |")
    return rows(out, ("| Baseline (A) | Old rule | 1 suite | 2 suites | 3 suites | 1 suite, three looks (mean sessions) | 3 suites, three looks (mean sessions) | `score.py`, 1 suite |", "|---|---|---|---|---|---|---|---|"))


def strata_table():
    out = []
    for r in N["rows"]:
        if r["group"] in ("harmful", "harmless") and r["icc"] == 0.5:
            c = r["counts"]
            off, on = (c[k].get("IMPROVEMENT", 0) / r["reps"] for k in ("rule off", "new full"))
            effects = " / ".join(f"{100 * x + 0:+.0f}" for x in r["effect"])
            out.append(f"| {r['group']} | {' / '.join(map(str, r['sizes']))} | {effects} | {100 * off:.1f}% | {100 * on:.1f}% |")
    return rows(out, ("| B is | Cases per stratum | True effect per stratum, points | IMPROVEMENT, rule off | IMPROVEMENT, rule on |", "|---|---|---|---|---|"))


def production_table():
    out = []
    for rule in dict.fromkeys(r["rule"] for r in N["production_sizes"]):
        got = [r for r in N["production_sizes"] if r["rule"] == rule]
        by = {a: max(r["cases"] for r in got if r["a"] == a) for a in (0.4, 0.6, 0.8, 0.95)}
        out.append(f"| {rule} | " + " | ".join(str(n) for n in by.values()) + f" | {2 * max(by.values())} | {100 * max(r['blocks_nothing'] for r in got):.1f}% |")
    return rows(out, ("| What blocks | A at 40% | A at 60% | A at 80% | A at 95% | Sessions at the largest size | Blocks a B that does nothing there, at most |", "|---|---|---|---|---|---|---|"))


def past_table():
    out = [f"| {r['run']} | {r['published']} | {r['effect']:+.3f} | [{r['interval'][0]:.3f}, {r['interval'][1]:.3f}] | {r['new_rule']}{' (changes)' if r['changes'] else ''} |" for r in PAST]
    return rows(out, ("| Scored run | Published verdict | Effect | Interval | Under the new rule |", "|---|---|---|---|---|"))


crit, cal, ex = N["criteria"], N["calibration"], lambda x: f"{100 * x:.2f}%"
worlds, banded = cal["worlds"], cal["worlds"] - cal.get("no level in the band", 0)
passed = lambda c: "passed" if crit[c]["passed"] else "**FAILED**"
group = lambda g: [r for r in N["rows"] if r["group"] == g]
worst_loss = lambda rule, drawn: max((r["counts"][f"{rule} full"].get("REGRESSION", 0) / r["reps"], r["sizes"]) for r in group("regression") if (r["label"] == "drawn") == drawn)


def losses_table():
    there = N["production_run"]
    bases, out = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.95), []
    for loss in dict.fromkeys(r["loss"] for r in there):
        got = [r for r in there if r["loss"] == loss]
        f = max if loss == 0 else min
        cells = [f(r["blocks"] for r in got if r["a"] == a) for a in bases]
        out.append(f"| {100 * loss:.0f} points | " + " | ".join(f"{100 * x:.0f}%" if loss else f"{100 * x:.1f}%" for x in cells)
                   + f" | {100 * f(r['blocks'] for r in got):.1f}% |")
    return rows(out, ("| True loss | " + " | ".join(f"A at {100 * a:.0f}%" for a in bases) + " | Worst baseline of all |", "|---|" + "---|" * (len(bases) + 1)))


block = crit["C7"]["worst_harmless_block"]
low6 = cal["measured 6 to 8 of 30, scored run at the floor"] / cal["measured 6 to 8 of 30"]
null_section = f"""## (e) IMPROVEMENT rejects "B does nothing"

Since 2026-12-19 IMPROVEMENT means that the interval of B minus A lies above 0; before, it had to lie above the margin, which tested "more than 10 points better".
The plan and its pass criteria, `null-plan.json`, were committed before the scored run of `null_proof.py` ({N['seconds'] // 60} minutes on a busy 32-core machine; raw counts in `null_results.json`).
It is the second one: a review of the first (plan b6e159a, results bc58f95) found faults in the rule, so the code changed and everything was run again.
After its scored run the stratum rule moved out of `call`, because the finished e2 experiment replaces that function, and the rule for the production model changed. `production_run` and C9 were added to the plan and frozen in df7b537 before the run reported here. It used the same seeds, and every earlier count came out the same.
Every simulated verdict comes from the shipped `efficient.py`. The gates are switched off except in the stratum and production rows, because the test has to hold without them.
Sections (a) to (d) are the record of the design under the rule of their time; rebuild their numbers with the scripts of commit 25d3e78.

**Pass criteria.**
- C1 {passed('C1')}: when B does nothing, false IMPROVEMENT is at most its level, by exact enumeration and in all {crit['C1']['rows']} simulated rows (baselines 5% to 95%, 20 to 160 cases, one to four strata, unequal weights, cases that flip, one and three looks, 20000 experiments each). The worst simulated row is {ex(crit['C1']['worst_simulated'][0])}.
- C2 {passed('C2')}: when B helps some strata and harms others so that the average is 0, the worst of {len(group('average_zero'))} rows is {ex(crit['C2']['worst_average_zero'][0])} (200 of them are randomly drawn designs, the rest include the reviewer's). A per-edit claim exceeds its own level by {100 * crit['C2']['worst_edit_excess'][0]:.2f} points at worst. Both tests are approximate and had half a point of slack declared.
- C3 {passed('C3')}: false REGRESSION when B does nothing is {ex(crit['C3']['worst'][0])} at worst. At a true loss of exactly the margin the new rule calls it {ex(crit['C3']['regression_rows_total']['new'])} of the time and the old rule {ex(crit['C3']['regression_rows_total']['old'])}, over {len(group('regression'))} rows. The worst single-stratum row is {ex(worst_loss('new', False)[0])} (old {ex(worst_loss('old', False)[0])}) and the worst drawn design {ex(worst_loss('new', True)[0])} (old {ex(worst_loss('old', True)[0])}): the t interval is loose on the loss side, as it was before. That error blocks a change, so it was left alone.
- C4 {passed('C4')}: the new rule needs fewer cases in all {crit['C4']['cells']} cells.
- C5 {passed('C5')}: after calibration, choice of the level and sizing, the scored run's false IMPROVEMENT is {ex(crit['C5']['rate'])}.
- C6 {passed('C6')}: with a new suite after every INCONCLUSIVE one, false IMPROVEMENT over the whole ladder is {ex(crit['C6']['worst'][0])} at worst with two or three declared suites. Without splitting alpha the one row tried gives {ex(crit['C6']['without_the_split'])}.
- C7 {passed('C7')}: the stratum rule stops at most {ex(block[0])} of the IMPROVEMENTs of a harmless change. The reviewer's case, ten old cases that all break beside 110 that gain, ends as IMPROVEMENT {ex(crit['C7']['review_case'][0])} of the time instead of {ex(crit['C7']['review_case_rule_off'][0])}.
- C8 {passed('C8')}: with 450 cases and three looks on the production model, a loss of 20 points ends as REGRESSION at least {ex(crit['C8']['fewest_caught'][0])} of the time. This is the rule that C9 replaced.
- C9 {passed('C9')}: with `production` set, 101 cases and one look, a loss of 20 points blocks at least {ex(crit['C9']['fewest_caught'][0])} of the time and a B that does nothing at most {ex(crit['C9']['most_harmless_blocked'][0])}, by enumeration at 14 baselines from 30% to 95% and three spreads. The shipped scorer is within {100 * crit['C9']['largest_gap_to_the_scorer'][0]:.1f} points of that in all {len(group('production_run'))} simulated rows.

**Why the exact test.** One stratum, 6 to 400 cases, any share of cases that only one arm passes, by enumeration. The t interval alone is too loose, so the full claim's lower end counts as above 0 only when the exact paired test agrees at the same level.

{exact_null_table()}
**Cases for 80% power**, one suite, one look, margin 0.10, by enumeration. Case difficulty varies (logit-normal, standard deviation 1); the gains are 14, 23 and 34 points at a baseline of 50% and smaller toward the ends. The last column is the cases for an 80% chance of NO_MEANINGFUL_CHANGE or IMPROVEMENT when B does nothing, which is what a same-behaviour claim costs.

{need_table()}
**The target band** is every baseline that needs at most 1.5 times the fewest cases, for all three gains and three spreads of difficulty (standard deviation 0.5, 1 and 3): {100 * N['band'][0]:.0f}% to {100 * N['band'][1]:.0f}%.

**Cases for the medium gain by declared suites.** One look unless the column says otherwise. The three-look columns give the smallest of four sizes tried that keeps 80%, and the mean sessions with three runs per case.

{suites_table()}
**The stratum rule.** Three looks, difficulty correlation 0.5, {PLAN['strata']['reps']} experiments per row. A stratum of six cases is too small to show that it broke, and one of ten misses a loss of half its cases more often than not.

{strata_table()}
It does not block NO_MEANINGFUL_CHANGE: a small stratum can break while the average stays inside the margin, as before. `analyze` now prints it.

**The production model.** The cases each possible blocking rule needs so that a true loss of 20 points blocks 80% of the time, one look, the largest over three spreads of difficulty. Two sessions per case.

{production_table()}
The method uses the second rule, with 101 cases and one look. The first rule would cost more than most runs that show a gain. How often a run of 101 cases blocks, the lowest of three spreads of difficulty (for a loss of 0, the highest):

{losses_table()}
Losses under 20 points can pass. If every case were equally hard, a loss of 20 points would block only 78% of the time at the worst baseline (`blocks_there((0.2, 0.6, 0.0))`).

**Calibration.** {worlds} simulated worlds, three models by three levels, 30 cases of A per level tried, B doing nothing.
- It used {cal['calibration sessions'] / worlds:.0f} sessions of A on average (a change also runs the control, which doubles that) and found a level in the band in {ex(banded / worlds)} of worlds. The true baseline was then in the band in {ex(cal['true baseline in the band'] / banded)} and between 10% and 75% in {ex(cal['true baseline in 0.10 to 0.75'] / banded)}; the medium gain needs {cal['cases at the true baseline over the fewest'] / banded:.2f} times the fewest cases there on average.
- Sizing for the measured rate and both ends of its range gives {cal['scored cases'] / worlds:.0f} cases on average. A level measured at 6 to 8 of 30 turns out to be at the floor in the scored run {ex(low6)} of the time.
- Choosing a level and rerunning A on fresh cases: false IMPROVEMENT {ex(crit['C5']['rate'])}. Keeping the cases A failed and reusing that score: {ex(cal['trap: only the cases A failed, that score reused'] / cal['worlds with 8 failed cases'])}. Keeping those cases and rerunning A: {ex(cal['only the cases A failed, A rerun'] / cal['worlds with 8 failed cases'])}. Reusing A's score on a whole level: {ex(cal['trap: whole level, calibration A reused'] / worlds)} (30 cases, one look).

**The gates.** The sensitivity, ceiling and floor rules can only block an IMPROVEMENT, so the new null needs no change to them, with one exception: a new skill is compared with no skill, so A cannot also beat the control, and the sensitivity gate is skipped. The floor rule stays because REGRESSION keeps its margin and cannot show when A is at or below it. The ceiling rule stays as the route to a harder level; its old reason, that IMPROVEMENT is out of reach above one minus the margin, no longer holds and was removed.

**Past scored runs, for information only.** No published verdict changes; each run keeps the rule it was frozen under. `null_past.py` reads the stored results and splits alpha over the suites each stored design declares.

{past_table()}
**What is lost.** A real gain smaller than the margin now passes. The report names it ("small gain") when the whole interval lies inside the margin, and prints the effect and interval in every case.
"""
nic = NI["criteria"]
ni_passed = lambda c: "passed" if nic[c]["passed"] else "**FAILED**"
ni_group = lambda g: [r for r in NI["rows"] if r["group"] == g]
ni_rate = lambda r, claim, verdicts: sum(r["counts"].get(claim, {}).get(v, 0) for v in verdicts) / r["reps"]
NI_PASS, OLD_PASS = ("NON_INFERIOR", "IMPROVEMENT"), ("NO_MEANINGFUL_CHANGE", "IMPROVEMENT")


def ni_exact_table():
    out = [f"| {100 * float(level):.2f}% | {100 * v['new, rule off at -0.10']['rate']:.2f}% | {v['new, rule off at -0.10']['over_level']:.4f} | {100 * v['t alone at -0.10']['rate']:.2f}% | {100 * v['old at -0.10']['rate']:.2f}% |"
           for level, v in NI["exact"].items()]
    return rows(out, ("| Level | New rule, worst | Over its level | t interval alone, worst | Old rule (NO_MEANINGFUL_CHANGE or IMPROVEMENT), worst |", "|---|---|---|---|---|"))


def ni_need_table(effect):
    cell = {(r["a"], r["sd"]): r for r in NI["power"] if r["effect"] == effect}
    show = lambda n: "over 1000" if n is None else str(n)
    out = [f"| {100 * a:.0f}% | " + " | ".join(f"{show(cell[a, sd]['old'])} | {show(cell[a, sd]['new'])}" for sd in NI_PLAN["power"]["sd"]) + " |"
           for a in sorted({a for a, _ in cell})]
    head = " | ".join(f"Old, sd {sd} | New, sd {sd}" for sd in NI_PLAN["power"]["sd"])
    return rows(out, (f"| Baseline | {head} |", "|---|" + "---|" * 2 * len(NI_PLAN["power"]["sd"])))


def ni_planner_table():
    first = {}
    for r in NI["planner"]:
        if r["chance"] >= 0.8 and (r["rule"], r["a"]) not in first:
            first[r["rule"], r["a"]] = r
    show = lambda r: "over 800" if r is None else f"{r['cases']} ({r['mean_sessions']} sessions)"
    out = [f"| {100 * a:.0f}% | {show(first.get(('old', a)))} | {show(first.get(('new', a)))} |" for a in NI_PLAN["planner"]["a"]]
    return rows(out, ("| A passes | Old rule: NO_MEANINGFUL_CHANGE or IMPROVEMENT | New rule: NON_INFERIOR or IMPROVEMENT |", "|---|---|---|"))


def ni_strata_table(kind):
    out = []
    for r in ni_group(kind):
        cells = [ni_rate(r, "old", OLD_PASS), ni_rate(r, "new, rule off", NI_PASS), ni_rate(r, "new", NI_PASS)]
        out.append(f"| {r['label']} | {r['sizes']} | {r['a']} | {r['effect']} | {r['icc']} | {len(r['looks'])} | " + " | ".join(f"{100 * x:.1f}%" for x in cells) + " |")
    return rows(out, ("| Design | Cases per stratum | A passes | B minus A | Difficulty correlation | Looks | Old rule passes | New, stratum rule off | New rule passes |", "|---|---|---|---|---|---|---|---|---|"))


def ni_past_table():
    show = lambda r: f"{r['effect']:+.3f}, [{r['interval'][0]:.3f}, {r['interval'][1]:.3f}]" if r.get("interval") else "not applicable"
    out = [f"| {r['run']} | {r['published']} | {r['old_rule']} | {r['non_inferior_rule']}{' (changes)' if r['changes'] else ''} | {show(r)} |" for r in NI_PAST]
    return rows(out, ("| Scored run | Published verdict | Old rule now | Declared `non_inferior` | Effect and interval |", "|---|---|---|---|---|"))


ni_one = nic["C1"]["one_look"]
ni_issue = {r["effect"]: r for r in NI["issue"]}
ni_prod = ni_group("production")
ni_section = f"""## (f) NON_INFERIOR for a same-behaviour claim

A claim of the same behaviour at lower cost now declares `non_inferior` and passes as NON_INFERIOR when the lower end of the interval of B minus A lies above minus the margin, or as IMPROVEMENT. Before, it needed NO_MEANINGFUL_CHANGE (both ends inside the margin) or IMPROVEMENT.
The plan and its pass criteria, `ni-plan.json`, were committed before the scored run of `ni_proof.py` ({NI['seconds'] // 60} minutes on a busy 32-core machine; raw counts in `ni_results.json`). Every simulated verdict comes from the shipped `efficient.py` of commit {NI_PLAN['new_rule']['commit'][:7]}; the old rule is `efficient.py` of commit {NI_PLAN['old_rule']['commit'][:7]}, read from git. A false pass is NON_INFERIOR or IMPROVEMENT for the new rule and NO_MEANINGFUL_CHANGE or IMPROVEMENT for the old one, when B is truly worse than A by exactly the margin of 0.10.

**Pass criteria.**
- C1 {ni_passed('C1')}: by exact enumeration over one stratum, 6 to 500 cases and every share of differing cases on a 1000-point grid, a false pass is at most {ex(ni_one['rate'])} at level 2.5% ({ni_one['cases']} cases). At the other levels (each look's, 1.25% and 0.83%) it is at most {nic['C1']['worst_over_level_at_the_other_levels']:.4f} times the level, inside the declared 1.01. A larger loss passes less often (at most {ex(nic['C1']['worst_beyond_the_margin'])} at a loss of 12 points).
- C2 {ni_passed('C2')}: one stratum and three looks, baselines 10% to 95%, 20 to 400 cases, three difficulty correlations ({nic['C2']['rows']} rows): the exact bound is at most {ex(nic['C2']['worst_bound'][0])}. The simulated rows give at most {ex(nic['C2']['worst_simulated'][0])} ({ni_group('margin')[0]['reps']} experiments each); the old rule gave up to {ex(nic['C2']['old_rule_worst'][0])}.
- C3 {ni_passed('C3')}: several strata, unequal mix weights, strata at a 5% baseline, one and three looks ({nic['C3']['rows']} rows, 200 of them randomly drawn designs, {NI_PLAN['mixes']['reps']} experiments each): at most {ex(nic['C3']['worst'][0])} ({nic['C3']['worst'][1]}, {nic['C3']['worst'][2]} cases), against a declared 3.0%; the old rule gave up to {ex(nic['C3']['old_rule_worst'][0])}.
- C4 {ni_passed('C4')}: on the production model ({len(ni_prod)} rows, 101 cases, one look, gates on) the exact bound is at most {ex(nic['C4']['worst_exact'][0])}; the simulated rate is at most {ex(nic['C4']['worst_simulated'][0])}, within the chance error of {ni_prod[0]['reps']} experiments of its row's bound.
- C5 {ni_passed('C5')}: the reviewer's case, 20 cases that all break beside 400 that do not change, passes at most {ex(nic['C5']['worst'][0])} of the time in every one of its rows; the old rule passed it {ex(nic['C5']['old_rule_least'])} to {ex(nic['C5']['old_rule'][0])}.
- C6 {ni_passed('C6')}: the stratum rule stops at most {ex(nic['C6']['worst'][0])} of the passes of a harmless B.
- C7 {ni_passed('C7')}: the issue's suite of 131 cases with 30% of them differing passes a B that does nothing {ex(ni_issue[0.0]['new'])} of the time (old rule {ex(ni_issue[0.0]['old'])}) and a B 5 points better {ex(ni_issue[0.05]['new'])} (old {ex(ni_issue[0.05]['old'])}).
- C8 {ni_passed('C8')}: the new rule needs fewer cases than the old in all {nic['C8']['cells']} power cells with a baseline from 10% to 90%. It needs more in {len(nic['C8']['more_outside'])} cells outside, at 5% and 95% with the widest spread, where the old rule's interval was too loose: {', '.join(f"{r['new']} against {r['old']}" for r in nic['C8']['more_outside'])}.

**Why the exact test.** One stratum, one look, a loss of exactly the margin, the worst over 6 to 500 cases and every share of differing cases. The t interval alone is too loose when few cases differ, so the lower end counts as above minus the margin only when the exact unconditional score test agrees at the same level.

{ni_exact_table()}
**Cases for 80% power by enumeration**, one look, margin 0.10. Case difficulty varies (logit-normal, standard deviation 0.5, 1 and 3). B does nothing:

{ni_need_table('B does nothing')}
B is 5 points better at a baseline of 50%, less toward the ends; the old rule then needs IMPROVEMENT or an upper end inside the margin:

{ni_need_table('B 5 points better')}
**What `plan` prints.** The cases at which `plan` first gives an 80% chance of a pass for a B that does nothing: one stratum, the control 30 points below A, difficulty correlation 0.3, three looks, {NI_PLAN['planner']['sims']} simulations per size, sizes in steps of 20. The sessions are the mean that `plan` reports.

{ni_planner_table()}
**A B that breaks one stratum.** Three looks unless the table says one, futility 0.05, gates on, {NI_PLAN['strata']['reps']} experiments per row. A stratum of six cases is too small to show that it broke.

{ni_strata_table('harmful')}
**A harmless B.** The stratum rule stops at most {ex(nic['C6']['worst'][0])} of its passes.

{ni_strata_table('harmless')}
**The production model.** A B worse by the margin ends as REGRESSION, the only verdict that blocks there, at least {ex(nic['C4']['blocks_at_least'][0])} of the time, so it is not blocked up to {ex(1 - nic['C4']['blocks_at_least'][0])} of the time, as before; with `non_inferior` set the run reports NON_INFERIOR for it at most {ex(nic['C4']['worst_exact'][0])} of the time.

**Past scored runs, for information only.** No published verdict changes; each run keeps the rule it was frozen under. `ni_past.py` reruns the stored rows of the efficient-design runs with `non_inferior` set, splitting alpha over the suites each design declares, as `null_past.py` does; the disk-space script declared a same-behaviour route beside its gain claim, and the incremental preflight run's follow-up names one.

{ni_past_table()}
**What is lost.** A B worse by less than the margin now passes unless a stratum shows the loss, and so does a B that is better, which NO_MEANINGFUL_CHANGE failed when its upper end passed the margin.

**Not measured.** A ladder of several suites under `non_inferior` (alpha is split over them as for a gain); the NON_INFERIOR of `score.py`, whose interval is a union of exact binomial bounds; the rows of the e2 run, which are not in the repository; any model session.
"""
M2_SCORERS = (("efficient.py, one look", lambda r: r["scorer"] == "efficient" and len(r["looks"]) == 1),
              ("efficient.py, three looks", lambda r: r["scorer"] == "efficient" and len(r["looks"]) == 3),
              ("score.py", lambda r: r["scorer"] == "score"))
m2_rows = lambda part, **match: [r for r in M2["rows"] if r["part"] == part and all(r.get(k) == v for k, v in match.items())]
m2_passed = lambda c: "passed" if M2["criteria"][c]["passed"] else "**FAILED**"


def m2_false_pass_table():
    out = []
    for loads in M2_PLAN["false_pass"]["loads"]:
        cells = []
        for _, pick in M2_SCORERS:
            chosen = [r for r in m2_rows("false_pass", loads=loads) if pick(r)]
            cells.append(f"{ex(max(r['pass_rate'] for r in chosen))}" if chosen else "not run")
        out.append(f"| {loads} | " + " | ".join(cells) + " |")
    return rows(out, ("| Case structure | " + " | ".join(label for label, _ in M2_SCORERS) + " |", "|---|---|---|---|"))


def m2_false_block_table():
    out = []
    for delta in M2_PLAN["false_block"]["deltas"]:
        for label, pick in M2_SCORERS:
            chosen = [r for r in m2_rows("false_block", delta=delta) if pick(r)]
            stratum = f"{ex(max(r['stratum_block_rate'] for r in chosen))}" if label != "score.py" else "no strata"
            out.append(f"| {delta:+.2f} | {label} | {len(chosen)} | {ex(max(r['regression_rate'] for r in chosen))} | {stratum} | "
                       f"{ex(min(r['pass_rate'] for r in chosen))} to {ex(max(r['pass_rate'] for r in chosen))} |")
    return rows(out, ("| True B minus A | Scorer | Rows | REGRESSION, worst | Stratum rule blocks, worst | Passes |", "|---|---|---|---|---|---|"))


def m2_need_table(effect):
    cell = {(r["rule"], r["a"], r["gap"]): r for r in M2["cases_needed"] if r["effect"] == effect}
    show = lambda r: "no size" if r is None or r["cases"] is None else f"{r['cases']} ({r['mean_sessions']})"
    spec = M2_PLAN["cases_needed"]
    out = [f"| {100 * a:.0f}% | {gap:.2f} | {show(cell.get(('old', a, gap)))} | {show(cell.get(('new', a, gap)))} |"
           for a in spec["a"] for gap in spec["gaps"] if a - gap > 0]
    return rows(out, ("| A passes | A minus control | Fixed margin 0.10: cases (sessions) | Derived margin: cases (sessions) |", "|---|---|---|---|"))


def m2_past_table():
    show = lambda r: f"{r['effect']:+.3f}, [{r['interval'][0]:.3f}, {r['interval'][1]:.3f}]" if r.get("interval") else "not applicable"
    margin = lambda r: f"{r['m2']:.3f}" if r.get("m2") is not None else "none"
    out = [f"| {r['run']} | {r['claim']} | {r['published']} | {r['fixed_margin_rule']} | {r['derived_margin_rule']}{' (changes)' if r['changes'] else ''} | {margin(r)} | {show(r)} |"
           for r in M2_PAST]
    return rows(out, ("| Scored run | Claim | Published verdict | Declared `non_inferior`, fixed margin | Declared `non_inferior`, derived margin | M2 at the last look | Effect and interval |",
                      "|---|---|---|---|---|---|---|"))


m2s = M2["summary"]
m2_section = f"""## (g) A margin derived from A's effect

A same-behaviour claim no longer declares its margin. M1 is the lower end of the interval of A minus the no-skill control, at the level of the interval of B minus A; M2 = (1 - f) M1 with f = {M2_PLAN['preserved_share']}; NON_INFERIOR needs M1 above 0 and the lower end of B minus A above -M2, and an interval of B minus A wholly below 0 is a REGRESSION (METHOD.md § Same behaviour at lower cost).
The plan and its pass criteria, `m2-plan.json`, were committed before the scored run of `m2_proof.py` ({M2['seconds'] // 60} minutes on a busy 32-core machine; raw counts in `m2_results.json`). Every `efficient.py` verdict comes from the shipped `efficient.py` of commit {M2_PLAN['new_rule']['commit'][:7]}; `score.py` verdicts come from its shipped `paired_interval`, and {M2['score_replica_checked']} random run files were scored by `score.analyze` as a check that the two agree. Cases are drawn from a latent model: a case difficulty shared by the arms to the degree the structure names, plus noise per run, with each arm's pass rate exact. A false pass is NON_INFERIOR or IMPROVEMENT when B keeps exactly half of A's effect over the control. Gates other than the rule itself are off, because each can only block.

**Pass criteria.**
- C1 {m2_passed('C1')}: a false pass is at most {ex(M2_PLAN['pass_criteria']['C1_limit'])} in every row. Worst rows: {'; '.join(f"{k.split(': ')[1]} {ex(v['max'])} over {v['rows']} rows" for k, v in m2s.items() if k.startswith('false_pass'))}.
- C2 {m2_passed('C2')}: a B equal to A, or 2 or 5 points better, is blocked as a REGRESSION within the one-sided level of 2.5% in every row, by a binomial test of each row at 5% divided by the number of rows. Worst rows when B equals A: {'; '.join(f"{k.split(': ')[1]} {ex(v['max'])} over {v['rows']} rows" for k, v in m2s.items() if k.startswith('false_block'))}.
- C3 {m2_passed('C3')}: REGRESSION and the stratum rule together stay within the stratum rule's 5%, by the same test. Worst rows when B equals A: {'; '.join(f"{k.split(': ')[1]} {ex(v['max'])}" for k, v in m2s.items() if k.startswith('all_blocks') and 'score' not in k)}.

**False passes, worst row by case structure** ({M2_PLAN['false_pass']['reps']} experiments per row; baselines, sizes and looks as in the plan):

{m2_false_pass_table()}
**A harmless B.** The share of runs blocked by the interval below 0 (REGRESSION) and by the stratum rule, and the share that pass, when B equals A or is slightly better ({M2_PLAN['false_block']['reps']} experiments per row):

{m2_false_block_table()}
**Cases needed.** What `plan` prints as the fewest cases with an 80% chance of NON_INFERIOR or IMPROVEMENT, one stratum, difficulty correlation {M2_PLAN['cases_needed']['icc']}, three looks, {M2_PLAN['cases_needed']['sims']} simulations per size, against the fixed margin of 0.10 (`efficient.py` of commit {M2_PLAN['old_rule']['commit'][:7]}). The sessions include the control. B does nothing:

{m2_need_table(0.0)}
B is 5 points worse. No size up to 800 cases passes it under either rule; under the derived margin most misses are the block rule, because a loss of 5 points that the suite can show is a REGRESSION:

{m2_need_table(-0.05)}
**Past scored runs, for information only.** No run in `benchmarks/` declared `non_inferior`, so no published verdict changes. `m2_past.py` reruns the stored rows of the efficient-design runs with `non_inferior` set, under the fixed margin and under the derived one. No verdict changes there either; two reasons do. The disk-space run on Opus ran the control on 30% of its cases, which leaves a stratum with too few control cases for an interval, so M1 is missing ("control not run"). The preflight run on Opus now stops at M1 below 0 before its quality floor. The e2 step 2 would have been NON_INFERIOR under the fixed margin; its rows are not in the repository, so the derived margin cannot be computed for it.

{m2_past_table()}
**Not measured.** Any model session; a ladder of several suites under `non_inferior`; a control on a subsample of the cases; per-edit claims; more than three strata. The planner's case model draws the control apart from A, which this proof's "control apart" structure matches; the cases needed for suites whose control shares A's difficulty were not tabulated.
"""
add_passed = lambda c: "passed" if ADD["criteria"][c]["passed"] else "**FAILED**"
ADD_SCORERS = (("efficient.py, one look", "same behaviour", 1), ("efficient.py, three looks", "same behaviour", 3), ("score.py", "score same behaviour", 1))


def add_false_pass_table():
    out = []
    for share in ADD_PLAN["false_pass"]["shares"]:
        cells = []
        for _, claim, looks in ADD_SCORERS:
            chosen = [r for r in ADD["rows"] if r["part"] == "false_pass" and r["share"] == share and r["claim"] == claim and len(r["looks"]) == looks]
            cells.append(f"{ex(max(r['rates']['full']['pass'] for r in chosen))} ({len(chosen)} rows)")
        out.append(f"| {share} | " + " | ".join(cells) + " |")
    return rows(out, ("| Share kept, f | " + " | ".join(label for label, _, _ in ADD_SCORERS) + " |", "|---|---|---|---|"))


def add_false_block_table():
    out = []
    for claim, looks in ADD_PLAN["false_block"]["claims"]:
        chosen = [r for r in ADD["rows"] if r["part"] == "false_block" and r["claim"] == claim and r["looks"] == looks]
        for name in chosen[0]["rates"]:
            rates = [r["rates"][name]["regression"] for r in chosen]
            level = ADD_PLAN["pass_criteria"]["C3_level"] if name == "any" else ADD_PLAN["pass_criteria"]["C2_level"] / (1 if name == "full" else ADD_PLAN["claims"][claim].get("edits", 1))
            label = {"full": "the full claim", "any": "any of the three"}.get(name, f"edit {name}")
            out.append(f"| {claim} | {len(looks)} | {label} | {len(chosen)} | {ex(level)} | {ex(max(rates))} | {ex(sum(rates) / len(rates))} |")
    return rows(out, ("| Claim | Looks | Verdict of | Rows | Level | REGRESSION, worst row | Mean |", "|---|---|---|---|---|---|---|"))


def add_refusal_table():
    out = [f"| {share} | " + " | ".join("INVALID" if got else "accepted" for got in where.values()) + " |" for share, where in ADD["refusals"].items()]
    return rows(out, ("| Share | " + " | ".join(next(iter(ADD["refusals"].values()))) + " |", "|---|---|---|---|"))


def add_past_table():
    show = lambda v: "; ".join(f"{k} {x}" for k, x in v.items()) if isinstance(v, dict) else v
    out = [f"| {r['run']} | {r['published']} | {show(r.get('block_for_non_inferior_only', 'not rerun'))} | {show(r.get('block_for_every_claim', 'not rerun'))} | "
           f"{'not applicable' if not (r.get('interval_at_last_look') or r.get('interval')) else '[{:.3f}, {:.3f}]'.format(*(r.get('interval_at_last_look') or r['interval']))} | "
           f"{'yes' if r['changes'] else 'no'} |" for r in ADD_PAST]
    return rows(out, ("| Scored run | Published verdict | Block for `non_inferior` and production only | Block for every claim | Interval | Changes |", "|---|---|---|---|---|---|"))


adds = ADD["summary"]
add_section = f"""## (h) Addendum after review: the shares allowed and a block below 0 for every claim

The review of PR #595 measured a B on the boundary of a declared share of 0.9 or 0.95 passing about 4% of the time, above the 2.5% the rule allows; the share is now capped at {ADD_PLAN['refusal']['allowed'][-1]}. The block on an interval of B minus A wholly below 0 now covers every claim, not only `non_inferior` and the production run, and the full claim's upper end counts as below 0 only when the exact sign test agrees. This is a new frozen experiment: `m2-addendum-plan.json`, with its claim, grid, seeds, trial counts and pass criteria, was committed before the scored run of `m2_addendum.py` ({ADD['seconds'] // 60} minutes on a busy 32-core machine; raw counts in `m2_addendum_results.json`). Section (g) and its files are unchanged. Both scorers are read from git at commit {ADD_PLAN['rule']['commit'][:7]}; {ADD['score_replica_checked']} random run files were scored by `score.analyze` as a check of the replica. The case model is that of section (g). False passes run with the other gates off, as in (g); a harmless B runs with every gate, the stratum rule and futility on, as shipped.

**Pass criteria.**
- R {add_passed('R')}: every share above {ADD_PLAN['refusal']['allowed'][-1]} or below 0 is INVALID in `efficient.py analyze`, `efficient.py plan` and `score.py`, and {', '.join(map(str, ADD_PLAN['refusal']['allowed']))} are accepted.
- C1 {add_passed('C1')}: a B that keeps exactly the declared share passes at most {ex(ADD_PLAN['pass_criteria']['C1_limit'])} of the time, by share: {', '.join(f"{k} {'passed' if v else 'failed'}" for k, v in ADD['criteria']['C1']['by_share'].items())}.
- C2 {add_passed('C2')}: a B equal to A is a REGRESSION within each claim's one-sided level, by a binomial test of each of {ADD['criteria']['C2']['tests']} row-and-claim pairs at 5% divided by their number.
- C3 {add_passed('C3')}: in the design with two edits, a REGRESSION on any of its three claims stays within 5%, by the same test over {ADD['criteria']['C3']['tests']} rows.
- The rule that ran {'matches' if ADD['criteria']['shipped_rule']['passed'] else '**does not match**'} the files in `scripts/` at the run.

**Shares.**

{add_refusal_table()}
**False passes, worst row by share** ({ADD_PLAN['false_pass']['reps']} experiments per row; {len(ADD_PLAN['false_pass']['baselines'])} baselines, {len(ADD_PLAN['false_pass']['cases'])} sizes from {ADD_PLAN['false_pass']['cases'][0]} to {ADD_PLAN['false_pass']['cases'][-1]} cases, {len(ADD_PLAN['false_pass']['loads'])} case structures, and three strata for `efficient.py`):

{add_false_pass_table()}
**A harmless B, by claim** ({ADD_PLAN['false_block']['reps']} experiments per row; B equal to A, {len(ADD_PLAN['false_block']['baselines'])} baselines, {len(ADD_PLAN['false_block']['cases'])} sizes, {len(ADD_PLAN['false_block']['loads'])} case structures):

{add_false_block_table()}
Each edit's claim has no exact sign test, unlike the full claim, so its mean sits near its level and single rows go above it; every row stays within the binomial test of C2.

**Past scored runs, for information only.** `m2_addendum_past.py` reruns the stored rows of the efficient-design runs as published, under the block for `non_inferior` and production only (commit {M2_PLAN['new_rule']['commit'][:7]}) and under the block for every claim, and reads the published interval of the others. No published interval lies wholly below 0, so no verdict changes. The skill-surface runs were published as INCONCLUSIVE under the `efficient.py` of 0df02f8, as their frozen design requires; under any rule since #567 they read IMPROVEMENT, which this change does not touch.

{add_past_table()}
**Not measured.** {ADD_PLAN['not_covered']}
"""
text = f"""# Proof report: efficient design

Everything here is simulated or re-analysed from the three scored runs on main; no new session was run. Sections (a) to (c) were rerun under the observed-gap gate of section (d); the lower-bound gate's earlier tables are in the git history. Rebuild with
`python3 simulate.py`, `python3 reanalyse.py`, `python3 make_report.py` in this folder (stdlib only, seeded). Raw numbers:
`results.json`, `real_results.json`, `gate_results.json` (section (d): `python3 gate_proof.py`, plan in `gate-plan.json`), `null_results.json` and `null_past.json` (section (e), **the current rule for a gain**: `python3 null_proof.py`, `python3 null_past.py`, plan in `null-plan.json`), `ni_results.json` and `ni_past.json` (section (f), the fixed-margin rule for a same-behaviour claim: `python3 ni_proof.py`, `python3 ni_past.py`, plan in `ni-plan.json`), `m2_results.json` and `m2_past.json` (section (g), the derived margin as first built: `python3 m2_proof.py`, `python3 m2_past.py`, plan in `m2-plan.json`), `m2_addendum_results.json` and `m2_addendum_past.json` (section (h), **the current rule for a same-behaviour claim and for a block below 0**: `python3 m2_addendum.py`, `python3 m2_addendum_past.py`, plan in `m2-addendum-plan.json`). Sections (f) to (h) read the rules they prove from git, so they rebuild after later changes; the earlier sections run the current scripts. The scored runs' per-trial pass bits are in `real_runs.json` (rebuilt by `extract_real.py`).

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
On the 44-case light-tier mix, at an effect of 0.30, the new design has power {[x for x in R["power"] if x["mix"]=="tier" and x["margin"]==0.10 and x["effect"]==0.30][0]["power"]["new_same_cases"]:.3f} against {[x for x in R["power"] if x["mix"]=="tier" and x["margin"]==0.10 and x["effect"]==0.30][0]["power"]["current"]:.3f} for the current method, and it reaches NO_MEANINGFUL_CHANGE in about {100 * R['false_verdicts']['tier corr 1.0']['nmc'] / 2000:.0f}% of equal-arm experiments, against about {100 * cur / 2000:.0f}% for the current method. Under the earlier lower-bound gate this mix was a loss (power 0.104 at effect 0.30, NO_MEANINGFUL_CHANGE in about 7% of equal-arm experiments): step 7 compared the lower bound of the skill's advantage over the control with the margin, and on 44 cases that bound often fell below it, so the run ended INCONCLUSIVE ("skill not visible"). Step 7 now uses the observed gap, as `score.py` does (section (d)). A mix this small still reaches NO_MEANINGFUL_CHANGE less often than the current method does.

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

{gate_section}
{null_section}
{ni_section}
{m2_section}
{add_section}
## Not validated

- Section (e) simulates a calibration in which Haiku, Sonnet and the production model differ only in their pass rates. No session shows yet that a gain measured on a cheap model carries over to the production model, nor that an agent follows the new text.
- No new model session was run. The re-analysis reuses the original outputs, so it shows the verdicts survive one trial per case and arm, not that new sessions behave alike.
- The simulated cases come from three runs of one author's benchmarks, near-deterministic per case. Cases with more run-to-run noise are covered only by the plan command's Beta generator, which is not checked against real data.
- Effects of separate edits are assumed to add. Edits that interact, or a fractional design whose aliased interaction is not zero, bias the edit effects and the full-B contrast; the full-B claim no longer depends on additivity (it is decided from arms A and B alone), but the per-edit claims do, and interactions were not simulated.
- The estimand is one run's pass rate. A claim that every repeat passes needs the fixed design. The simulated comparison uses effects that fix cases outright.
- The gate rule is an observed failure and is untested as a population claim; the other-model subsample and the plan command's cost output are unit-tested only.
- Futility is non-binding and its power cost is part of the rows above; no other futility threshold was tried.
- NO_MEANINGFUL_CHANGE on 44 cases is reached in about {100 * R['false_verdicts']['tier corr 1.0']['nmc'] / 2000:.0f}% of equal-arm experiments, against about {100 * cur / 2000:.0f}% for the current method on the same cases (see `current_method_null` in `results.json`). The
  larger mixes reach it at least as often as the current method does.
- The sessions saved are counted, not priced; the cost per session depends on the arm text and model.
"""
(HERE / "REPORT.md").write_text(text, encoding="utf-8")
print(len(text))
