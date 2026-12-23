# Proof report: efficient design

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

12000 experiments with B equal to A, sequential looks included. In every one the claim was neither IMPROVEMENT nor REGRESSION: 0 false IMPROVEMENT and 0 false REGRESSION
in 12000 (the 95% upper bound on a rate of 0 in 2000 is 0.15% per scenario), against the declared 2.5% per direction.

| Case mix | Truth | Experiments | False IMPROVEMENT | False REGRESSION | NO_MEANINGFUL_CHANGE | Mean sessions of plan |
|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | B equal to A | 2000 | 0 | 0 | 2000 | 166.0 of 232 |
| slice review (2 strata, 72 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 2000 | 166.0 of 232 |
| filing bar (3 strata, 78 cases) | B equal to A | 2000 | 0 | 0 | 1985 | 217.2 of 250 |
| filing bar (3 strata, 78 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1823 | 224.3 of 250 |
| light tier (2 strata, 44 cases) | B equal to A | 2000 | 0 | 0 | 1124 | 147.3 of 148 |
| light tier (2 strata, 44 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1023 | 147.2 of 148 |

The edge check puts the true effect exactly at the margin, where a verdict in that direction is an error, and at 0.15, where
NO_MEANINGFUL_CHANGE is an error. The worst false IMPROVEMENT rate at +0.10 is 21 of 2000 (1.05%), the worst false REGRESSION at -0.10 is
13 (0.65%), and the worst false NO_MEANINGFUL_CHANGE at +0.15 or -0.15 is 6 (0.30%), each under the declared 2.5%. At 0.15 an IMPROVEMENT or REGRESSION is a correct call.
(At 0.10 a NO_MEANINGFUL_CHANGE is correct too.)

| Case mix | True effect | Experiments | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE |
|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | +0.10 | 2000 | 19 | 0 | 83 |
| slice review (2 strata, 72 cases) | -0.10 | 2000 | 0 | 13 | 86 |
| slice review (2 strata, 72 cases) | +0.15 | 2000 | 289 | 0 | 2 |
| slice review (2 strata, 72 cases) | -0.15 | 2000 | 0 | 303 | 6 |
| filing bar (3 strata, 78 cases) | +0.10 | 2000 | 21 | 0 | 50 |
| filing bar (3 strata, 78 cases) | -0.10 | 2000 | 0 | 11 | 71 |
| filing bar (3 strata, 78 cases) | +0.15 | 2000 | 374 | 0 | 0 |
| filing bar (3 strata, 78 cases) | -0.15 | 2000 | 0 | 255 | 3 |
| light tier (2 strata, 44 cases) | +0.10 | 2000 | 4 | 0 | 15 |
| light tier (2 strata, 44 cases) | -0.10 | 2000 | 0 | 11 | 10 |
| light tier (2 strata, 44 cases) | +0.15 | 2000 | 62 | 0 | 1 |
| light tier (2 strata, 44 cases) | -0.15 | 2000 | 0 | 170 | 0 |

Factorial null: edits with no effect are never called IMPROVEMENT or REGRESSION. Each edit's claim has level alpha divided by the number of edits.

| Scenario (2000 experiments each) | Claim | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE | INCONCLUSIVE |
|---|---|---|---|---|---|
| two edits, both zero | e1 | 0 | 0 | 1765 | 235 |
| two edits, both zero | e2 | 0 | 0 | 1773 | 227 |
| two edits, both zero | full | 0 | 0 | 1980 | 20 |
| two edits, e1 +0.30, e2 zero | e1 | 1971 | 0 | 0 | 29 |
| two edits, e1 +0.30, e2 zero | e2 | 0 | 0 | 1888 | 112 |
| two edits, e1 +0.30, e2 zero | full | 1994 | 0 | 0 | 6 |
| three edits, full factorial, e1 +0.30, others zero | e1 | 1968 | 0 | 0 | 32 |
| three edits, full factorial, e1 +0.30, others zero | e2 | 0 | 0 | 1761 | 239 |
| three edits, full factorial, e1 +0.30, others zero | e3 | 0 | 0 | 1754 | 246 |
| three edits, full factorial, e1 +0.30, others zero | full | 1994 | 0 | 0 | 6 |
| three edits, full factorial, all zero | e1 | 0 | 0 | 1781 | 219 |
| three edits, full factorial, all zero | e2 | 0 | 0 | 1773 | 227 |
| three edits, full factorial, all zero | e3 | 0 | 0 | 1766 | 234 |
| three edits, full factorial, all zero | full | 0 | 0 | 1984 | 16 |

The gate rule (step 2) is an observed failure, not a population test, so the simulated gates pass in both arms. A gate that A passes in every trial and B fails in any trial stops the run
with REGRESSION at look 0, as in the current method.

## (b) Power

Verdict IMPROVEMENT, 500 experiments per row. "Current method" is two trials per arm on every case, all arms on every case, a cluster passing only when every
trial passes, the interval of `score.py`; its session count is 6 per case plus the gates. "New, same cases" runs the same cases once per arm. "New, same
sessions" gives the new design as many cases as the current method's sessions pay for (at the planned maximum, with no credit for early stops), which needs about 2.0 to 2.1 times the cases to author. The effect is the change in one run's pass rate; the current
method sees it as a change in all-trials-pass, which is a little smaller when cases are not deterministic, as the real ones mostly are.

Margin 0.10 (the margin of the three scored runs). At an effect equal to the margin no design should call IMPROVEMENT.

| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.10 | 0.000 | 0.012 | 172 | 0.004 | 147 | 281 |
| slice review (2 strata, 72 cases) | 0.15 | 0.000 | 0.150 | 183 | 0.296 | 147 | 344 |
| slice review (2 strata, 72 cases) | 0.20 | 0.036 | 0.590 | 198 | 0.888 | 147 | 358 |
| slice review (2 strata, 72 cases) | 0.25 | 0.342 | 0.928 | 182 | 0.992 | 147 | 294 |
| slice review (2 strata, 72 cases) | 0.30 | 0.778 | 0.990 | 161 | 1.000 | 147 | 242 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.000 | 0.010 | 169 | 0.012 | 159 | 330 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.002 | 0.212 | 180 | 0.390 | 159 | 394 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.042 | 0.642 | 200 | 0.948 | 159 | 366 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.422 | 0.958 | 190 | 0.998 | 159 | 284 |
| filing bar (3 strata, 78 cases) | 0.30 | 0.912 | 1.000 | 168 | 1.000 | 159 | 221 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.000 | 105 | 0.008 | 91 | 191 |
| light tier (2 strata, 44 cases) | 0.15 | 0.000 | 0.036 | 110 | 0.140 | 91 | 216 |
| light tier (2 strata, 44 cases) | 0.20 | 0.004 | 0.152 | 121 | 0.516 | 91 | 247 |
| light tier (2 strata, 44 cases) | 0.25 | 0.038 | 0.424 | 131 | 0.794 | 91 | 239 |
| light tier (2 strata, 44 cases) | 0.30 | 0.156 | 0.616 | 132 | 0.836 | 91 | 221 |

Margin 0.05, where an effect of 0.10 to 0.15 is beyond the margin.

| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.10 | 0.002 | 0.144 | 169 | 0.508 | 147 | 404 |
| slice review (2 strata, 72 cases) | 0.15 | 0.102 | 0.636 | 200 | 0.972 | 147 | 354 |
| slice review (2 strata, 72 cases) | 0.20 | 0.496 | 0.928 | 187 | 1.000 | 147 | 297 |
| slice review (2 strata, 72 cases) | 0.25 | 0.882 | 1.000 | 160 | 1.000 | 147 | 241 |
| slice review (2 strata, 72 cases) | 0.30 | 0.996 | 1.000 | 138 | 1.000 | 147 | 196 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.004 | 0.180 | 186 | 0.438 | 159 | 402 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.080 | 0.708 | 212 | 0.962 | 159 | 365 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.520 | 0.930 | 194 | 1.000 | 159 | 290 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.918 | 0.998 | 171 | 1.000 | 159 | 232 |
| filing bar (3 strata, 78 cases) | 0.30 | 1.000 | 1.000 | 147 | 1.000 | 159 | 210 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.056 | 102 | 0.180 | 91 | 232 |
| light tier (2 strata, 44 cases) | 0.15 | 0.010 | 0.280 | 121 | 0.704 | 91 | 246 |
| light tier (2 strata, 44 cases) | 0.20 | 0.086 | 0.644 | 132 | 0.948 | 91 | 226 |
| light tier (2 strata, 44 cases) | 0.25 | 0.296 | 0.836 | 127 | 0.986 | 91 | 207 |
| light tier (2 strata, 44 cases) | 0.30 | 0.596 | 0.914 | 118 | 0.988 | 91 | 186 |

On the 44-case light-tier mix, at an effect of 0.30, the new design has power 0.616 against 0.156 for the current method, and it reaches NO_MEANINGFUL_CHANGE in about 56% of equal-arm experiments, against about 68% for the current method. Under the earlier lower-bound gate this mix was a loss (power 0.104 at effect 0.30, NO_MEANINGFUL_CHANGE in about 7% of equal-arm experiments): step 7 compared the lower bound of the skill's advantage over the control with the margin, and on 44 cases that bound often fell below it, so the run ended INCONCLUSIVE ("skill not visible"). Step 7 now uses the observed gap, as `score.py` does (section (d)). A mix this small still reaches NO_MEANINGFUL_CHANGE less often than the current method does.

## (c) The scored runs on main

Re-analysed as if run with the efficient design: seeded case order, one trial drawn at random for each case and arm, the control on every case,
gate cases with both trials, 250 seeds. Original sessions are 3 arms by 2 trials by every case, gates included, per model.

| Scored run | Original verdict | Seeds | New verdicts | Match | Original sessions | Median new sessions (range) | Saved |
|---|---|---|---|---|---|---|---|
| 439 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 115 (115 to 115) | 76% |
| 439 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 115 (115 to 115) | 76% |
| 440 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 492 | 181 (109 to 181) | 63% |
| 440 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 492 | 181 (109 to 181) | 63% |
| 441 claude-opus-5-5 | REGRESSION | 250 | REGRESSION 250 | 1.000 | 312 | 32 (32 to 32) | 90% |
| 441 claude-sonnet-5-5 | INCONCLUSIVE | 250 | INCONCLUSIVE 250 | 1.000 | 312 | 164 (86 to 164) | 47% |

Total: 2556 original sessions against a median of 788 (69% saved).
The light-tier run on Opus was REGRESSION from a critical gate case that A passed in both trials and B failed; the new design reproduces it at look 0 after the
gate sessions alone, so that saving is real but specific to a gate stop. Without it the saving is about 63% for the two filing-bar runs, 76% for the two slice-review
runs and 47% for the light-tier run on Sonnet. That run's INCONCLUSIVE ("skill not visible", step 7) comes from the control alone: with the control on
every case it holds in about 246 of 250 seeds (futility in the rest), with no critical case involved. The control runs on every case because a
quarter-sized subsample passed the sensitivity gate in about 40% of draws on this run and made several runs fall to INCONCLUSIVE. No seed turned the light-tier REGRESSION into IMPROVEMENT, or any other verdict
into IMPROVEMENT.

## (d) The observed-gap gate

Claim, frozen in `gate-plan.json` before the run: the observed-gap gate keeps false IMPROVEMENT and false REGRESSION each at or below alpha/2 per direction, and it raises the chance of a decisive verdict.
The owner decided on 2026-12-09 that step 7 compares the observed gap (A minus control, averaged over the mix) with the margin, as the fixed design does. Before that, step 7 used the one-sided lower bound of the gap.
`gate_proof.py` runs both rules on the same simulated experiments, looks and futility stops included: each experiment's schedule, case probabilities and run outcomes are drawn once and analysed twice.
Five case mixes (the three above, the rung 2 design of the manager and save-tokens benchmark, the disk-space design), alpha 0.05, 2000 experiments per false-verdict row and 1000 per power row, gate-proof-20261209 seeds, 31 seconds. Every rate is k of n with its Wilson 95% interval. "Old" is the lower-bound rule, "new" the observed gap.
The old rule is reproduced by `gate_proof.py` from the pre-change script's lower bound; the two give identical reports on 900 experiments (`--check-old`).
The A-to-control gap and the B-minus-A effect are exact in expectation over the case draw (an effect of "exactly the margin" varies a little from draw to draw), and the effect is spread over strata in proportion to the room each has.

**Pass criteria, declared before the run.**
- C1 passed: in all 80 cells (40 null and boundary rows, two directions each) the new rule's false-verdict rate has a Wilson upper bound at or below 0.025; the worst is 2.25%.
- C2 passed: the new rule's IMPROVEMENT count is at least the old rule's on all 30 power rows, and its NO_MEANINGFUL_CHANGE count on all 20 equal-arm rows.
- C3 passed: IMPROVEMENT is higher in the sum and in at least one row on the light-tier mix (1872 to 2967 of 6000, 6 of 6 rows higher) and on the rung 2 mix (3870 to 5609 of 6000, 4 of 6 rows higher).

**C1 is a per-cell bound.** With 80 cells at 2000 experiments each, at the false-verdict rates measured here and treating the cells as independent, all cells pass together only about half to two thirds of the time (about 52% to 67%, depending on which runs' rates are used), although every true rate is below 2.5%. An independent rerun on fresh seeds missed one cell: disk-space, `boundary-margin-gaplarge` (true effect -margin, A-to-control gap 0.30), false REGRESSION 41 of 2000 (28 of 2000 in this run). The change cannot move that cell (REGRESSION was identical under both rules in 20000 paired runs), and a 20000-experiment follow-up put it at 307 of 20000 (Wilson 1.37 to 1.71%), under 2.5%. The plan and the results above are unchanged.

**False verdicts.** Null rows are B equal to A at the true gap named; boundary rows are a true effect of +margin or -margin at gap 0.30 or margin plus 0.05. A verdict is false when it names a direction the truth is not beyond. The gate cannot block REGRESSION (step 4 comes first): the two rules give the same count in every row (0 experiments differ on REGRESSION in 110000).

| Case mix | Scenario | New: false IMPROVEMENT | Old | New: false REGRESSION | Old |
|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | null-gap0.05 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| slice review (2 strata, 72 cases) | null-gap0.1 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| slice review (2 strata, 72 cases) | null-gap0.15 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| slice review (2 strata, 72 cases) | null-gap0.3 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | null-gap0.05 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | null-gap0.1 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | null-gap0.15 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | null-gap0.3 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | null-gap0.05 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | null-gap0.1 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | null-gap0.15 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | null-gap0.3 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | null-gap0.05 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | null-gap0.1 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | null-gap0.15 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | null-gap0.3 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | null-gap0.0 | 0/2000 (0.0 to 0.2%) | 0 | 1/2000 (0.0 to 0.3%) | 1 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | null-gap0.05 | 0/2000 (0.0 to 0.2%) | 0 | 4/2000 (0.1 to 0.5%) | 4 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | null-gap0.1 | 0/2000 (0.0 to 0.2%) | 0 | 1/2000 (0.0 to 0.3%) | 1 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | null-gap0.3 | 0/2000 (0.0 to 0.2%) | 0 | 1/2000 (0.0 to 0.3%) | 1 |
| slice review (2 strata, 72 cases) | boundary+margin-gaplarge | 11/2000 (0.3 to 1.0%) | 11 | 0/2000 (0.0 to 0.2%) | 0 |
| slice review (2 strata, 72 cases) | boundary+margin-gapmargin+0.05 | 7/2000 (0.2 to 0.7%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| slice review (2 strata, 72 cases) | boundary-margin-gaplarge | 0/2000 (0.0 to 0.2%) | 0 | 11/2000 (0.3 to 1.0%) | 11 |
| slice review (2 strata, 72 cases) | boundary-margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 10/2000 (0.3 to 0.9%) | 10 |
| filing bar (3 strata, 78 cases) | boundary+margin-gaplarge | 14/2000 (0.4 to 1.2%) | 14 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | boundary+margin-gapmargin+0.05 | 15/2000 (0.5 to 1.2%) | 5 | 0/2000 (0.0 to 0.2%) | 0 |
| filing bar (3 strata, 78 cases) | boundary-margin-gaplarge | 0/2000 (0.0 to 0.2%) | 0 | 6/2000 (0.1 to 0.7%) | 6 |
| filing bar (3 strata, 78 cases) | boundary-margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 12/2000 (0.3 to 1.1%) | 12 |
| light tier (2 strata, 44 cases) | boundary+margin-gaplarge | 2/2000 (0.0 to 0.4%) | 2 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | boundary+margin-gapmargin+0.05 | 7/2000 (0.2 to 0.7%) | 3 | 0/2000 (0.0 to 0.2%) | 0 |
| light tier (2 strata, 44 cases) | boundary-margin-gaplarge | 0/2000 (0.0 to 0.2%) | 0 | 13/2000 (0.4 to 1.1%) | 13 |
| light tier (2 strata, 44 cases) | boundary-margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 8/2000 (0.2 to 0.8%) | 8 |
| rung 2 design (4 strata, 200 cases, Sonnet) | boundary+margin-gaplarge | 27/2000 (0.9 to 2.0%) | 27 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | boundary+margin-gapmargin+0.05 | 26/2000 (0.9 to 1.9%) | 1 | 0/2000 (0.0 to 0.2%) | 0 |
| rung 2 design (4 strata, 200 cases, Sonnet) | boundary-margin-gaplarge | 0/2000 (0.0 to 0.2%) | 0 | 27/2000 (0.9 to 2.0%) | 27 |
| rung 2 design (4 strata, 200 cases, Sonnet) | boundary-margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 25/2000 (0.9 to 1.8%) | 25 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | boundary+margin-gaplarge | 2/2000 (0.0 to 0.4%) | 1 | 0/2000 (0.0 to 0.2%) | 0 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | boundary+margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 0/2000 (0.0 to 0.2%) | 0 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | boundary-margin-gaplarge | 0/2000 (0.0 to 0.2%) | 0 | 28/2000 (1.0 to 2.0%) | 28 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | boundary-margin-gapmargin+0.05 | 0/2000 (0.0 to 0.2%) | 0 | 32/2000 (1.1 to 2.2%) | 32 |

**Power.** True effect and A-to-control gap per row; "gap margin+0.05" is a skill the control only just trails. Mean sessions are per experiment, paired.

| Case mix | Effect, gap | Old: IMPROVEMENT | New: IMPROVEMENT | Old sessions | New sessions |
|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.2, gap large | 577/1000 (54.6 to 60.7%) | 578/1000 (54.7 to 60.8%) | 199.8 | 199.3 |
| slice review (2 strata, 72 cases) | 0.2, gap margin+0.05 | 103/1000 (8.6 to 12.3%) | 527/1000 (49.6 to 55.8%) | 213.4 | 200 |
| slice review (2 strata, 72 cases) | 0.25, gap large | 906/1000 (88.6 to 92.3%) | 908/1000 (88.8 to 92.4%) | 183.5 | 181.6 |
| slice review (2 strata, 72 cases) | 0.25, gap margin+0.05 | 159/1000 (13.8 to 18.3%) | 816/1000 (79.1 to 83.9%) | 221.4 | 190.9 |
| slice review (2 strata, 72 cases) | 0.3, gap large | 994/1000 (98.7 to 99.7%) | 996/1000 (99.0 to 99.8%) | 163 | 158.9 |
| slice review (2 strata, 72 cases) | 0.3, gap margin+0.05 | 173/1000 (15.1 to 19.8%) | 911/1000 (89.2 to 92.7%) | 224.7 | 172.3 |
| filing bar (3 strata, 78 cases) | 0.2, gap large | 650/1000 (62.0 to 67.9%) | 657/1000 (62.7 to 68.6%) | 201.9 | 200.4 |
| filing bar (3 strata, 78 cases) | 0.2, gap margin+0.05 | 122/1000 (10.3 to 14.4%) | 595/1000 (56.4 to 62.5%) | 223.5 | 206.8 |
| filing bar (3 strata, 78 cases) | 0.25, gap large | 947/1000 (93.1 to 95.9%) | 951/1000 (93.6 to 96.3%) | 192.2 | 188.9 |
| filing bar (3 strata, 78 cases) | 0.25, gap margin+0.05 | 184/1000 (16.1 to 20.9%) | 876/1000 (85.4 to 89.5%) | 240.1 | 201.3 |
| filing bar (3 strata, 78 cases) | 0.3, gap large | 993/1000 (98.6 to 99.7%) | 999/1000 (99.4 to 100.0%) | 175.2 | 166.8 |
| filing bar (3 strata, 78 cases) | 0.3, gap margin+0.05 | 221/1000 (19.6 to 24.8%) | 936/1000 (91.9 to 95.0%) | 239.3 | 180.5 |
| light tier (2 strata, 44 cases) | 0.2, gap large | 202/1000 (17.8 to 22.8%) | 206/1000 (18.2 to 23.2%) | 123 | 122.5 |
| light tier (2 strata, 44 cases) | 0.2, gap margin+0.05 | 40/1000 (2.9 to 5.4%) | 210/1000 (18.6 to 23.6%) | 125.8 | 123.9 |
| light tier (2 strata, 44 cases) | 0.25, gap large | 552/1000 (52.1 to 58.3%) | 555/1000 (52.4 to 58.6%) | 130.1 | 129.6 |
| light tier (2 strata, 44 cases) | 0.25, gap margin+0.05 | 91/1000 (7.5 to 11.0%) | 454/1000 (42.3 to 48.5%) | 135.6 | 129.5 |
| light tier (2 strata, 44 cases) | 0.3, gap large | 835/1000 (81.1 to 85.7%) | 840/1000 (81.6 to 86.1%) | 127.3 | 125.3 |
| light tier (2 strata, 44 cases) | 0.3, gap margin+0.05 | 152/1000 (13.1 to 17.6%) | 702/1000 (67.3 to 73.0%) | 142 | 129.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.2, gap large | 899/1000 (87.9 to 91.6%) | 899/1000 (87.9 to 91.6%) | 476.2 | 472.8 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.2, gap margin+0.05 | 237/1000 (21.2 to 26.4%) | 824/1000 (79.9 to 84.6%) | 587.3 | 493.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.25, gap large | 995/1000 (98.8 to 99.8%) | 997/1000 (99.1 to 99.9%) | 376.3 | 367.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.25, gap margin+0.05 | 362/1000 (33.3 to 39.2%) | 934/1000 (91.7 to 94.8%) | 574.3 | 410.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.3, gap large | 1000/1000 (99.6 to 100.0%) | 1000/1000 (99.6 to 100.0%) | 297.5 | 286.7 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.3, gap margin+0.05 | 377/1000 (34.8 to 40.8%) | 955/1000 (94.0 to 96.6%) | 556.7 | 335.5 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.2, gap large | 348/1000 (31.9 to 37.8%) | 422/1000 (39.2 to 45.3%) | 237.3 | 230.9 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.2, gap margin+0.05 | 46/1000 (3.5 to 6.1%) | 319/1000 (29.1 to 34.8%) | 250.1 | 240.3 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.25, gap large | 730/1000 (70.2 to 75.7%) | 843/1000 (81.9 to 86.4%) | 235.6 | 222 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.25, gap margin+0.05 | 67/1000 (5.3 to 8.4%) | 652/1000 (62.2 to 68.1%) | 261 | 237.1 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.3, gap large | 837/1000 (81.3 to 85.9%) | 971/1000 (95.9 to 98.0%) | 231.8 | 212.4 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.3, gap margin+0.05 | 96/1000 (7.9 to 11.6%) | 730/1000 (70.2 to 75.7%) | 263.1 | 229.7 |

**Equal arms, and what the change costs.** At a true gap at or below the margin the run cannot show the skill, and the old rule almost always stopped it. The new rule lets it through in a share of runs: at a true gap equal to the margin the gate is open at the stopping look in 20% to 56% of runs (old 1% to 3%), at margin minus 0.05 in 4% to 13% (old 0% to 1%), and an open gate on equal arms usually ends as NO_MEANINGFUL_CHANGE. That is the point-estimate rule of the fixed design, accepted by the owner on 2026-12-09; it is the price of the gain on the power rows above. The disk-space rows cannot end NO_MEANINGFUL_CHANGE (0 of 2000 in all): the quality floor of 0.6 exceeds the arms' pass rate of about 0.4.

| Case mix | True gap | Old: NO_MEANINGFUL_CHANGE | New: NO_MEANINGFUL_CHANGE | Old: gate open | New: gate open | Old sessions | New sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.05 | 0/2000 (0.0 to 0.2%) | 83/2000 (3.4 to 5.1%) | 0/2000 | 83/2000 | 232 | 229.6 |
| slice review (2 strata, 72 cases) | 0.1 | 23/2000 (0.8 to 1.7%) | 1042/2000 (49.9 to 54.3%) | 23/2000 | 1042/2000 | 231.5 | 205.6 |
| slice review (2 strata, 72 cases) | 0.15 | 343/2000 (15.6 to 18.9%) | 1810/2000 (89.1 to 91.7%) | 343/2000 | 1810/2000 | 225.5 | 179.1 |
| slice review (2 strata, 72 cases) | 0.3 | 1989/2000 (99.0 to 99.7%) | 2000/2000 (99.8 to 100.0%) | 1989/2000 | 2000/2000 | 168.3 | 166 |
| filing bar (3 strata, 78 cases) | 0.05 | 0/2000 (0.0 to 0.2%) | 144/2000 (6.2 to 8.4%) | 0/2000 | 149/2000 | 249.2 | 246.8 |
| filing bar (3 strata, 78 cases) | 0.1 | 24/2000 (0.8 to 1.8%) | 1113/2000 (53.5 to 57.8%) | 25/2000 | 1121/2000 | 249.4 | 233 |
| filing bar (3 strata, 78 cases) | 0.15 | 401/2000 (18.4 to 21.9%) | 1839/2000 (90.7 to 93.1%) | 404/2000 | 1855/2000 | 245.3 | 219.6 |
| filing bar (3 strata, 78 cases) | 0.3 | 1955/2000 (97.0 to 98.3%) | 1976/2000 (98.2 to 99.2%) | 1975/2000 | 1999/2000 | 216.8 | 214.9 |
| light tier (2 strata, 44 cases) | 0.05 | 1/2000 (0.0 to 0.3%) | 106/2000 (4.4 to 6.4%) | 1/2000 | 146/2000 | 147.4 | 147.4 |
| light tier (2 strata, 44 cases) | 0.1 | 26/2000 (0.9 to 1.9%) | 737/2000 (34.8 to 39.0%) | 34/2000 | 943/2000 | 147.2 | 147.2 |
| light tier (2 strata, 44 cases) | 0.15 | 283/2000 (12.7 to 15.8%) | 1317/2000 (63.7 to 67.9%) | 359/2000 | 1698/2000 | 147.3 | 147.3 |
| light tier (2 strata, 44 cases) | 0.3 | 1537/2000 (75.0 to 78.6%) | 1558/2000 (76.0 to 79.7%) | 1967/2000 | 2000/2000 | 147.3 | 147.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.05 | 0/2000 (0.0 to 0.2%) | 190/2000 (8.3 to 10.9%) | 0/2000 | 197/2000 | 618.1 | 601.3 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.1 | 61/2000 (2.4 to 3.9%) | 1082/2000 (51.9 to 56.3%) | 63/2000 | 1110/2000 | 616.3 | 538.8 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.15 | 654/2000 (30.7 to 34.8%) | 1830/2000 (90.2 to 92.6%) | 667/2000 | 1862/2000 | 582.1 | 476.8 |
| rung 2 design (4 strata, 200 cases, Sonnet) | 0.3 | 1954/2000 (97.0 to 98.3%) | 1954/2000 (97.0 to 98.3%) | 1994/2000 | 2000/2000 | 464.3 | 464 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0 | 0/2000 (0.0 to 0.2%) | 0/2000 (0.0 to 0.2%) | 19/2000 | 253/2000 | 139.7 | 139.7 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.05 | 0/2000 (0.0 to 0.2%) | 0/2000 (0.0 to 0.2%) | 18/2000 | 410/2000 | 139.6 | 139.6 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.1 | 0/2000 (0.0 to 0.2%) | 0/2000 (0.0 to 0.2%) | 42/2000 | 456/2000 | 137.6 | 137.6 |
| disk-space design (4 strata, 108 cases, control on 30%, Sonnet) | 0.3 | 0/2000 (0.0 to 0.2%) | 0/2000 (0.0 to 0.2%) | 411/2000 | 755/2000 | 138.9 | 138.9 |

**Not measured here.** No model session was run. The cases are simulated: the three pool mixes from the real pass rates above, the other two from Beta draws with the declared intraclass correlation. The control is a uniformly weaker version of A (its pass probability is A's times a constant), not a skill that fixes particular cases. Gate cases always pass. The disk-space and rung 2 mixes are Sonnet only. Margins are 0.10 (0.05 on the disk-space mix). Interactions among edits and other control fractions (the disk-space mix uses 0.3, the rest 1.0) were not varied. Sections (a) to (c) above were rerun under the new rule (their code is the same); the verdicts of the three scored runs do not change.

## (e) IMPROVEMENT rejects "B does nothing"

Since 2026-12-19 IMPROVEMENT means that the interval of B minus A lies above 0; before, it had to lie above the margin, which tested "more than 10 points better".
The plan and its pass criteria, `null-plan.json`, were committed before the scored run of `null_proof.py` (37 minutes on a busy 32-core machine; raw counts in `null_results.json`).
It is the second one: a review of the first (plan b6e159a, results bc58f95) found faults in the rule, so the code changed and everything was run again.
After its scored run the stratum rule moved out of `call`, because the finished e2 experiment replaces that function, and the rule for the production model changed. `production_run` and C9 were added to the plan and frozen in df7b537 before the run reported here. It used the same seeds, and every earlier count came out the same.
Every simulated verdict comes from the shipped `efficient.py`. The gates are switched off except in the stratum and production rows, because the test has to hold without them.
Sections (a) to (d) are the record of the design under the rule of their time; rebuild their numbers with the scripts of commit 25d3e78.

**Pass criteria.**
- C1 passed: when B does nothing, false IMPROVEMENT is at most its level, by exact enumeration and in all 220 simulated rows (baselines 5% to 95%, 20 to 160 cases, one to four strata, unequal weights, cases that flip, one and three looks, 20000 experiments each). The worst simulated row is 1.96%.
- C2 passed: when B helps some strata and harms others so that the average is 0, the worst of 228 rows is 2.05% (200 of them are randomly drawn designs, the rest include the reviewer's). A per-edit claim exceeds its own level by 0.32 points at worst. Both tests are approximate and had half a point of slack declared.
- C3 passed: false REGRESSION when B does nothing is 0.55% at worst. At a true loss of exactly the margin the new rule calls it 1.04% of the time and the old rule 1.44%, over 248 rows. The worst single-stratum row is 2.95% (old 2.95%) and the worst drawn design 3.04% (old 4.06%): the t interval is loose on the loss side, as it was before. That error blocks a change, so it was left alone.
- C4 passed: the new rule needs fewer cases in all 171 cells.
- C5 passed: after calibration, choice of the level and sizing, the scored run's false IMPROVEMENT is 1.39%.
- C6 passed: with a new suite after every INCONCLUSIVE one, false IMPROVEMENT over the whole ladder is 1.75% at worst with two or three declared suites. Without splitting alpha the one row tried gives 4.70%.
- C7 passed: the stratum rule stops at most 0.60% of the IMPROVEMENTs of a harmless change. The reviewer's case, ten old cases that all break beside 110 that gain, ends as IMPROVEMENT 0.09% of the time instead of 52.60%.
- C8 passed: with 450 cases and three looks on the production model, a loss of 20 points ends as REGRESSION at least 82.64% of the time. This is the rule that C9 replaced.
- C9 passed: with `production` set, 101 cases and one look, a loss of 20 points blocks at least 80.40% of the time and a B that does nothing at most 1.81%, by enumeration at 14 baselines from 30% to 95% and three spreads. The shipped scorer is within 1.2 points of that in all 90 simulated rows.

**Why the exact test.** One stratum, 6 to 400 cases, any share of cases that only one arm passes, by enumeration. The t interval alone is too loose, so the full claim's lower end counts as above 0 only when the exact paired test agrees at the same level.

| Level | t interval alone, worst | t interval alone, worst with at most half the cases differing | With the exact test, worst |
|---|---|---|---|
| 2.50% | 3.58% | 2.69% | 2.29% |
| 0.04% | 0.29% | 0.06% | 0.03% |
| 0.70% | 1.82% | 0.88% | 0.64% |
| 1.76% | 3.31% | 2.31% | 1.61% |

**Cases for 80% power**, one suite, one look, margin 0.10, by enumeration. Case difficulty varies (logit-normal, standard deviation 1); the gains are 14, 23 and 34 points at a baseline of 50% and smaller toward the ends. The last column is the cases for an 80% chance of NO_MEANINGFUL_CHANGE or IMPROVEMENT when B does nothing, which is what a same-behaviour claim costs.

| Baseline (A) | Small gain, new / old | Medium gain, new / old | Large gain, new / old | Same behaviour |
|---|---|---|---|---|
| 5% | 614 / over 3000 | 189 / over 3000 | 58 / 230 | 105 |
| 10% | 355 / over 3000 | 114 / 1151 | 38 / 77 | 175 |
| 20% | 230 / over 3000 | 77 / 240 | 29 / 43 | 292 |
| 30% | 189 / 2728 | 68 / 168 | 27 / 39 | 369 |
| 40% | 175 / 1843 | 66 / 162 | 28 / 41 | 415 |
| 50% | 182 / 1993 | 68 / 182 | 31 / 50 | 432 |
| 60% | 197 / over 3000 | 77 / 249 | 38 / 68 | 415 |
| 70% | 230 / over 3000 | 94 / 505 | 46 / 118 | 369 |
| 80% | 315 / over 3000 | 133 / over 3000 | 68 / 415 | 292 |
| 90% | 568 / over 3000 | 249 / over 3000 | 133 / over 3000 | 175 |
| 95% | 1064 / over 3000 | 486 / over 3000 | 259 / over 3000 | 105 |

**The target band** is every baseline that needs at most 1.5 times the fewest cases, for all three gains and three spreads of difficulty (standard deviation 0.5, 1 and 3): 20% to 60%.

**Cases for the medium gain by declared suites.** One look unless the column says otherwise. The three-look columns give the smallest of four sizes tried that keeps 80%, and the mean sessions with three runs per case.

| Baseline (A) | Old rule | 1 suite | 2 suites | 3 suites | 1 suite, three looks (mean sessions) | 3 suites, three looks (mean sessions) | `score.py`, 1 suite |
|---|---|---|---|---|---|---|---|
| 20% | 240 | 77 | 90 | 97 | 85 (204) | 107 (265) | 128 |
| 40% | 162 | 66 | 77 | 83 | 73 (176) | 91 (226) | 105 |
| 60% | 249 | 77 | 90 | 101 | 92 (219) | 111 (276) | 128 |
| 80% | over 3000 | 133 | 156 | 168 | 146 (370) | 185 (483) | 230 |

**The stratum rule.** Three looks, difficulty correlation 0.5, 10000 experiments per row. A stratum of six cases is too small to show that it broke, and one of ten misses a loss of half its cases more often than not.

| B is | Cases per stratum | True effect per stratum, points | IMPROVEMENT, rule off | IMPROVEMENT, rule on |
|---|---|---|---|---|
| harmful | 110 / 10 | +23 / -90 | 52.6% | 0.1% |
| harmful | 110 / 10 | +55 / -90 | 100.0% | 0.1% |
| harmful | 110 / 6 | +40 / -90 | 100.0% | 46.7% |
| harmful | 110 / 10 | +40 / -50 | 100.0% | 63.2% |
| harmful | 110 / 20 | +40 / -50 | 99.5% | 7.4% |
| harmless | 110 / 10 | +23 / +0 | 95.9% | 95.9% |
| harmless | 110 / 10 | +40 / +0 | 100.0% | 100.0% |
| harmless | 40 / 40 | +40 / +0 | 79.1% | 78.9% |
| harmless | 60 / 60 | +40 / +0 | 98.8% | 98.5% |
| harmless | 60 / 20 / 20 | +40 / +0 / +0 | 98.2% | 97.9% |
| harmless | 40 / 40 / 40 / 40 | +50 / +0 / +0 / +0 | 74.2% | 73.8% |
| harmless | 100 / 100 | +30 / +0 | 94.6% | 94.0% |

It does not block NO_MEANINGFUL_CHANGE: a small stratum can break while the average stays inside the margin, as before. `analyze` now prints it.

**The production model.** The cases each possible blocking rule needs so that a true loss of 20 points blocks 80% of the time, one look, the largest over three spreads of difficulty. Two sessions per case.

| What blocks | A at 40% | A at 60% | A at 80% | A at 95% | Sessions at the largest size | Blocks a B that does nothing there, at most |
|---|---|---|---|---|---|---|
| REGRESSION | 303 | 369 | 303 | 182 | 738 | 0.0% |
| interval below 0 | 90 | 101 | 90 | 54 | 202 | 1.8% |
| interval below 0, one-sided 5% | 71 | 83 | 71 | 46 | 166 | 3.7% |
| observed loss above 10 points | 26 | 34 | 26 | 16 | 68 | 22.8% |

The method uses the second rule, with 101 cases and one look. The first rule would cost more than most runs that show a gain. How often a run of 101 cases blocks, the lowest of three spreads of difficulty (for a loss of 0, the highest):

| True loss | A at 30% | A at 40% | A at 50% | A at 60% | A at 70% | A at 80% | A at 95% | Worst baseline of all |
|---|---|---|---|---|---|---|---|---|
| 20 points | 94% | 87% | 82% | 80% | 82% | 87% | 98% | 80.4% |
| 15 points | 69% | 60% | 56% | 55% | 57% | 64% | 90% | 54.8% |
| 10 points | 33% | 29% | 27% | 27% | 29% | 33% | 61% | 26.8% |
| 5 points | 10% | 9% | 9% | 9% | 9% | 10% | 20% | 8.8% |
| 0 points | 1.7% | 1.8% | 1.8% | 1.8% | 1.7% | 1.5% | 1.0% | 1.8% |

Losses under 20 points can pass. If every case were equally hard, a loss of 20 points would block only 78% of the time at the worst baseline (`blocks_there((0.2, 0.6, 0.0))`).

**Calibration.** 40000 simulated worlds, three models by three levels, 30 cases of A per level tried, B doing nothing.
- It used 58 sessions of A on average (a change also runs the control, which doubles that) and found a level in the band in 94.22% of worlds. The true baseline was then in the band in 86.55% and between 10% and 75% in 99.50%; the medium gain needs 1.08 times the fewest cases there on average.
- Sizing for the measured rate and both ends of its range gives 103 cases on average. A level measured at 6 to 8 of 30 turns out to be at the floor in the scored run 3.96% of the time.
- Choosing a level and rerunning A on fresh cases: false IMPROVEMENT 1.39%. Keeping the cases A failed and reusing that score: 33.91%. Keeping those cases and rerunning A: 0.44%. Reusing A's score on a whole level: 0.95% (30 cases, one look).

**The gates.** The sensitivity, ceiling and floor rules can only block an IMPROVEMENT, so the new null needs no change to them, with one exception: a new skill is compared with no skill, so A cannot also beat the control, and the sensitivity gate is skipped. The floor rule stays because REGRESSION keeps its margin and cannot show when A is at or below it. The ceiling rule stays as the route to a harder level; its old reason, that IMPROVEMENT is out of reach above one minus the margin, no longer holds and was removed.

**Past scored runs, for information only.** No published verdict changes; each run keeps the rule it was frozen under. `null_past.py` reads the stored results and splits alpha over the suites each stored design declares.

| Scored run | Published verdict | Effect | Interval | Under the new rule |
|---|---|---|---|---|
| slice review (439), claude-opus-5-5 | IMPROVEMENT | +0.486 | [0.279, 0.636] | IMPROVEMENT |
| filing bar (440), claude-opus-5-5 | IMPROVEMENT | +0.359 | [0.186, 0.492] | IMPROVEMENT |
| light tier (441), claude-opus-5-5 | REGRESSION | +0.273 | [0.041, 0.449] | REGRESSION |
| slice review (439), claude-sonnet-5-5 | IMPROVEMENT | +0.500 | [0.305, 0.636] | IMPROVEMENT |
| filing bar (440), claude-sonnet-5-5 | IMPROVEMENT | +0.333 | [0.163, 0.465] | IMPROVEMENT |
| light tier (441), claude-sonnet-5-5 | INCONCLUSIVE | +0.295 | [0.059, 0.473] | INCONCLUSIVE |
| go-go-go background wait, claude-opus-5-5 | IMPROVEMENT | +0.480 | [0.325, 0.595] | IMPROVEMENT |
| manager modes, main to pr418 | INCONCLUSIVE | +0.450 | [0.010, 0.712] | IMPROVEMENT (changes) |
| manager modes, main to pr417 | INCONCLUSIVE | +0.400 | [-0.027, 0.668] | INCONCLUSIVE |
| manager modes, main to pr416 | INCONCLUSIVE | +0.400 | [-0.027, 0.668] | INCONCLUSIVE |
| manager modes, main to pr419 | INCONCLUSIVE | +0.400 | [-0.072, 0.711] | INCONCLUSIVE |
| manager modes, pr416 to pr419 | INCONCLUSIVE | +0.000 | [-0.279, 0.279] | INCONCLUSIVE |
| unslop on real prose | REGRESSION | +0.167 | [-0.128, 0.411] | REGRESSION |
| sweep fallback (e2), sonnet, missing workflow; interval as published, its rows are not in the repository | IMPROVEMENT | +0.516 | [0.276, 0.756] | IMPROVEMENT |
| sweep fallback (e2), sonnet, the other strata; interval as published, its rows are not in the repository | NO_MEANINGFUL_CHANGE | +0.021 | [-0.045, 0.088] | NO_MEANINGFUL_CHANGE |
| sweep fallback (e2), opus, missing workflow; interval as published, its rows are not in the repository | IMPROVEMENT | +0.400 | [0.171, 0.629] | IMPROVEMENT |
| manager and save-tokens, rung 2, sonnet | INCONCLUSIVE | +0.101 | [-0.112, 0.314] | the run would go on (changes) |
| disk-space script, sonnet | INCONCLUSIVE | +0.287 | [0.162, 0.412] | INCONCLUSIVE |
| incremental preflight (442), sonnet | INCONCLUSIVE | +0.066 | [-0.212, 0.345] | INCONCLUSIVE |
| manager and save-tokens, rung 2, opus | INCONCLUSIVE | -0.155 | [-0.505, 0.195] | INCONCLUSIVE |
| disk-space script, opus | INCONCLUSIVE | +0.222 | [0.042, 0.402] | INCONCLUSIVE |
| incremental preflight (442), opus | INCONCLUSIVE | +0.080 | [-0.587, 0.747] | INCONCLUSIVE |

**What is lost.** A real gain smaller than the margin now passes. The report names it ("small gain") when the whole interval lies inside the margin, and prints the effect and interval in every case.

## (f) NON_INFERIOR for a same-behaviour claim

A claim of the same behaviour at lower cost now declares `non_inferior` and passes as NON_INFERIOR when the lower end of the interval of B minus A lies above minus the margin, or as IMPROVEMENT. Before, it needed NO_MEANINGFUL_CHANGE (both ends inside the margin) or IMPROVEMENT.
The plan and its pass criteria, `ni-plan.json`, were committed before the scored run of `ni_proof.py` (71 minutes on a busy 32-core machine; raw counts in `ni_results.json`). Every simulated verdict comes from the shipped `efficient.py` of commit 2eb513b; the old rule is `efficient.py` of commit aae424b, read from git. A false pass is NON_INFERIOR or IMPROVEMENT for the new rule and NO_MEANINGFUL_CHANGE or IMPROVEMENT for the old one, when B is truly worse than A by exactly the margin of 0.10.

**Pass criteria.**
- C1 passed: by exact enumeration over one stratum, 6 to 500 cases and every share of differing cases on a 1000-point grid, a false pass is at most 2.50% at level 2.5% (220 cases). At the other levels (each look's, 1.25% and 0.83%) it is at most 1.0003 times the level, inside the declared 1.01. A larger loss passes less often (at most 2.04% at a loss of 12 points).
- C2 passed: one stratum and three looks, baselines 10% to 95%, 20 to 400 cases, three difficulty correlations (165 rows): the exact bound is at most 2.35%. The simulated rows give at most 2.08% (10000 experiments each); the old rule gave up to 5.30%.
- C3 passed: several strata, unequal mix weights, strata at a 5% baseline, one and three looks (284 rows, 200 of them randomly drawn designs, 20000 experiments each): at most 2.42% (loss in every stratum, [60, 60, 60] cases), against a declared 3.0%; the old rule gave up to 4.69%.
- C4 passed: on the production model (24 rows, 101 cases, one look, gates on) the exact bound is at most 2.46%; the simulated rate is at most 2.60%, within the chance error of 10000 experiments of its row's bound.
- C5 passed: the reviewer's case, 20 cases that all break beside 400 that do not change, passes at most 0.00% of the time in every one of its rows; the old rule passed it 30.13% to 67.76%.
- C6 passed: the stratum rule stops at most 0.91% of the passes of a harmless B.
- C7 passed: the issue's suite of 131 cases with 30% of them differing passes a B that does nothing 53.65% of the time (old rule 11.13%) and a B 5 points better 87.35% (old 19.99%).
- C8 passed: the new rule needs fewer cases than the old in all 102 power cells with a baseline from 10% to 90%. It needs more in 2 cells outside, at 5% and 95% with the widest spread, where the old rule's interval was too loose: 77 against 71, 77 against 71.

**Why the exact test.** One stratum, one look, a loss of exactly the margin, the worst over 6 to 500 cases and every share of differing cases. The t interval alone is too loose when few cases differ, so the lower end counts as above minus the margin only when the exact unconditional score test agrees at the same level.

| Level | New rule, worst | Over its level | t interval alone, worst | Old rule (NO_MEANINGFUL_CHANGE or IMPROVEMENT), worst |
|---|---|---|---|---|
| 2.50% | 2.50% | 0.9982 | 8.80% | 8.80% |
| 0.04% | 0.04% | 1.0003 | 0.81% | 0.81% |
| 0.70% | 0.70% | 0.9994 | 4.65% | 4.65% |
| 1.76% | 1.76% | 0.9986 | 7.30% | 7.30% |
| 1.25% | 1.25% | 1.0001 | 6.43% | 6.43% |
| 0.83% | 0.83% | 0.9997 | 4.97% | 4.97% |

**Cases for 80% power by enumeration**, one look, margin 0.10. Case difficulty varies (logit-normal, standard deviation 0.5, 1 and 3). B does nothing:

| Baseline | Old, sd 0.5 | New, sd 0.5 | Old, sd 1 | New, sd 1 | Old, sd 3 | New, sd 3 |
|---|---|---|---|---|---|---|
| 5% | 105 | 97 | 105 | 94 | 71 | 77 |
| 10% | 189 | 156 | 175 | 150 | 109 | 97 |
| 15% | 259 | 205 | 240 | 189 | 144 | 123 |
| 20% | 315 | 249 | 292 | 230 | 175 | 150 |
| 25% | 369 | 292 | 328 | 259 | 197 | 162 |
| 30% | 415 | 328 | 369 | 292 | 213 | 168 |
| 35% | 449 | 355 | 399 | 315 | 222 | 182 |
| 40% | 467 | 369 | 415 | 328 | 240 | 189 |
| 45% | 486 | 384 | 432 | 328 | 240 | 189 |
| 50% | 486 | 384 | 432 | 328 | 240 | 197 |
| 55% | 486 | 384 | 432 | 328 | 240 | 189 |
| 60% | 467 | 369 | 415 | 328 | 240 | 189 |
| 65% | 449 | 355 | 399 | 315 | 222 | 182 |
| 70% | 415 | 328 | 369 | 292 | 213 | 168 |
| 75% | 369 | 292 | 328 | 259 | 197 | 162 |
| 80% | 315 | 249 | 292 | 230 | 175 | 150 |
| 85% | 259 | 205 | 240 | 189 | 144 | 123 |
| 90% | 189 | 156 | 175 | 150 | 109 | 97 |
| 95% | 105 | 97 | 105 | 94 | 71 | 77 |

B is 5 points better at a baseline of 50%, less toward the ends; the old rule then needs IMPROVEMENT or an upper end inside the margin:

| Baseline | Old, sd 0.5 | New, sd 0.5 | Old, sd 1 | New, sd 1 | Old, sd 3 | New, sd 3 |
|---|---|---|---|---|---|---|
| 5% | 118 | 86 | 109 | 83 | 77 | 61 |
| 10% | 213 | 118 | 205 | 109 | 133 | 71 |
| 15% | 303 | 133 | 280 | 123 | 182 | 77 |
| 20% | 399 | 150 | 355 | 133 | 213 | 83 |
| 25% | 467 | 156 | 415 | 144 | 240 | 86 |
| 30% | 505 | 162 | 449 | 150 | 259 | 90 |
| 35% | 546 | 168 | 486 | 150 | 280 | 90 |
| 40% | 568 | 168 | 505 | 150 | 292 | 90 |
| 45% | 591 | 168 | 505 | 150 | 292 | 90 |
| 50% | 591 | 168 | 505 | 150 | 292 | 90 |
| 55% | 568 | 168 | 505 | 150 | 292 | 90 |
| 60% | 546 | 168 | 486 | 150 | 280 | 90 |
| 65% | 525 | 168 | 467 | 150 | 259 | 90 |
| 70% | 467 | 162 | 415 | 144 | 249 | 90 |
| 75% | 415 | 156 | 369 | 133 | 222 | 83 |
| 80% | 341 | 144 | 315 | 128 | 189 | 83 |
| 85% | 259 | 133 | 240 | 118 | 156 | 77 |
| 90% | 182 | 109 | 175 | 97 | 114 | 71 |
| 95% | 97 | 83 | 90 | 77 | 68 | 61 |

**What `plan` prints.** The cases at which `plan` first gives an 80% chance of a pass for a B that does nothing: one stratum, the control 30 points below A, difficulty correlation 0.3, three looks, 1000 simulations per size, sizes in steps of 20. The sessions are the mean that `plan` reports.

| A passes | Old rule: NO_MEANINGFUL_CHANGE or IMPROVEMENT | New rule: NON_INFERIOR or IMPROVEMENT |
|---|---|---|
| 40% | 420 (1078 sessions) | 320 (745 sessions) |
| 60% | 400 (1046 sessions) | 340 (787 sessions) |
| 80% | 280 (722 sessions) | 240 (559 sessions) |

**A B that breaks one stratum.** Three looks unless the table says one, futility 0.05, gates on, 10000 experiments per row. A stratum of six cases is too small to show that it broke.

| Design | Cases per stratum | A passes | B minus A | Difficulty correlation | Looks | Old rule passes | New, stratum rule off | New rule passes |
|---|---|---|---|---|---|---|---|---|
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.1 | 1 | 44.1% | 40.9% | 0.0% |
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.1 | 3 | 35.6% | 32.2% | 0.0% |
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.3 | 1 | 53.2% | 48.5% | 0.0% |
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.3 | 3 | 45.9% | 40.6% | 0.0% |
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.5 | 1 | 67.8% | 60.8% | 0.0% |
| reviewer | [400, 20] | [0.4, 0.9] | [0.0, -0.9] | 0.5 | 3 | 60.1% | 52.5% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.1 | 1 | 38.3% | 34.4% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.1 | 3 | 31.8% | 27.7% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.3 | 1 | 47.2% | 41.2% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.3 | 3 | 40.0% | 33.4% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.5 | 1 | 61.1% | 53.0% | 0.0% |
| reviewer | [400, 20] | [0.4, 1.0] | [0.0, -1.0] | 0.5 | 3 | 53.4% | 44.7% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.1 | 1 | 42.5% | 39.5% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.1 | 3 | 33.4% | 31.2% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.3 | 1 | 52.8% | 48.3% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.3 | 3 | 43.4% | 37.9% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.5 | 1 | 66.7% | 60.3% | 0.0% |
| reviewer | [400, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.5 | 3 | 58.7% | 51.3% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.1 | 1 | 36.8% | 33.4% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.1 | 3 | 30.1% | 26.7% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.3 | 1 | 45.5% | 39.8% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.3 | 3 | 38.6% | 32.4% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.5 | 1 | 59.2% | 51.1% | 0.0% |
| reviewer | [400, 20] | [0.5, 1.0] | [0.0, -1.0] | 0.5 | 3 | 51.2% | 42.3% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.1 | 1 | 44.0% | 41.0% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.1 | 3 | 36.4% | 33.1% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.3 | 1 | 53.4% | 48.7% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.3 | 3 | 45.2% | 39.8% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.5 | 1 | 67.7% | 61.4% | 0.0% |
| reviewer | [400, 20] | [0.6, 0.9] | [0.0, -0.9] | 0.5 | 3 | 60.4% | 52.5% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.1 | 1 | 38.7% | 34.7% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.1 | 3 | 31.0% | 26.8% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.3 | 1 | 47.6% | 41.5% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.3 | 3 | 40.3% | 33.6% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.5 | 1 | 61.3% | 53.3% | 0.0% |
| reviewer | [400, 20] | [0.6, 1.0] | [0.0, -1.0] | 0.5 | 3 | 53.1% | 43.3% | 0.0% |
| strata | [400, 10] | [0.5, 0.9] | [0.0, -0.9] | 0.3 | 3 | 67.4% | 67.0% | 0.2% |
| strata | [400, 6] | [0.5, 0.9] | [0.0, -0.9] | 0.3 | 3 | 75.1% | 77.5% | 37.8% |
| strata | [200, 20] | [0.5, 0.9] | [0.0, -0.9] | 0.3 | 3 | 4.1% | 2.9% | 0.0% |
| strata | [110, 10] | [0.4, 0.9] | [0.0, -0.9] | 0.3 | 3 | 0.1% | 2.7% | 0.0% |
| strata | [200, 100, 20] | [0.5, 0.6, 0.9] | [0.0, 0.0, -0.9] | 0.3 | 3 | 21.0% | 17.7% | 0.0% |
| gain beside it | [400, 20] | [0.5, 0.9] | [0.05, -0.9] | 0.3 | 3 | 80.9% | 89.7% | 0.0% |

**A harmless B.** The stratum rule stops at most 0.91% of its passes.

| Design | Cases per stratum | A passes | B minus A | Difficulty correlation | Looks | Old rule passes | New, stratum rule off | New rule passes |
|---|---|---|---|---|---|---|---|---|
| strata | [80] | [0.5] | [0.0] | 0.1 | 3 | 1.5% | 20.4% | 20.4% |
| strata | [80] | [0.5] | [0.0] | 0.5 | 3 | 1.4% | 31.0% | 31.0% |
| strata | [200] | [0.5] | [0.0] | 0.1 | 3 | 2.8% | 46.1% | 46.1% |
| strata | [200] | [0.5] | [0.0] | 0.5 | 3 | 49.4% | 70.9% | 70.9% |
| strata | [400] | [0.6] | [0.0] | 0.1 | 3 | 63.2% | 79.3% | 79.3% |
| strata | [400] | [0.6] | [0.0] | 0.5 | 3 | 95.2% | 95.8% | 94.9% |
| strata | [200, 20] | [0.5, 0.9] | [0.0, 0.0] | 0.1 | 3 | 10.8% | 52.6% | 52.5% |
| strata | [200, 20] | [0.5, 0.9] | [0.0, 0.0] | 0.5 | 3 | 63.6% | 77.3% | 77.2% |
| strata | [100, 100] | [0.4, 0.8] | [0.0, 0.0] | 0.1 | 3 | 16.5% | 57.0% | 57.0% |
| strata | [100, 100] | [0.4, 0.8] | [0.0, 0.0] | 0.5 | 3 | 68.5% | 80.3% | 80.0% |
| strata | [60, 20, 20] | [0.4, 0.5, 0.9] | [0.0, 0.0, 0.0] | 0.1 | 3 | 1.3% | 26.6% | 26.5% |
| strata | [60, 20, 20] | [0.4, 0.5, 0.9] | [0.0, 0.0, 0.0] | 0.5 | 3 | 6.9% | 43.9% | 43.7% |
| strata | [40, 40, 40, 40] | [0.4, 0.5, 0.5, 0.5] | [0.0, 0.0, 0.0, 0.0] | 0.1 | 3 | 1.4% | 39.8% | 39.4% |
| strata | [40, 40, 40, 40] | [0.4, 0.5, 0.5, 0.5] | [0.0, 0.0, 0.0, 0.0] | 0.5 | 3 | 28.7% | 62.4% | 62.1% |
| strata | [200, 20] | [0.5, 0.9] | [0.05, 0.0] | 0.1 | 3 | 17.7% | 84.2% | 84.1% |
| strata | [200, 20] | [0.5, 0.9] | [0.05, 0.0] | 0.5 | 3 | 47.0% | 96.9% | 96.9% |
| strata | [100, 100] | [0.4, 0.8] | [0.1, 0.0] | 0.1 | 3 | 21.6% | 89.1% | 88.6% |
| strata | [100, 100] | [0.4, 0.8] | [0.1, 0.0] | 0.5 | 3 | 48.1% | 98.0% | 97.3% |

**The production model.** A B worse by the margin ends as REGRESSION, the only verdict that blocks there, at least 27.14% of the time, so it is not blocked up to 72.86% of the time, as before; with `non_inferior` set the run reports NON_INFERIOR for it at most 2.46% of the time.

**Past scored runs, for information only.** No published verdict changes; each run keeps the rule it was frozen under. `ni_past.py` reruns the stored rows of the efficient-design runs with `non_inferior` set, splitting alpha over the suites each design declares, as `null_past.py` does; the disk-space script declared a same-behaviour route beside its gain claim, and the incremental preflight run's follow-up names one.

| Scored run | Published verdict | Old rule now | Declared `non_inferior` | Effect and interval |
|---|---|---|---|---|
| disk-space script, sonnet | INCONCLUSIVE | INCONCLUSIVE skill not visible | INCONCLUSIVE skill not visible | +0.287, [0.162, 0.412] |
| incremental preflight (442), sonnet | INCONCLUSIVE | INCONCLUSIVE futility | the run would go on waiting for look 2 (changes) | +0.066, [-0.212, 0.345] |
| disk-space script, opus | INCONCLUSIVE | INCONCLUSIVE skill not visible | INCONCLUSIVE skill not visible | +0.222, [0.042, 0.402] |
| incremental preflight (442), opus | INCONCLUSIVE | INCONCLUSIVE quality floor or critical case not met | INCONCLUSIVE quality floor or critical case not met | +0.080, [-0.587, 0.747] |
| sweep fallback (e2), sonnet, step 2; interval as published, its rows are not in the repository, so neither the exact test nor the stratum rule could be applied | NO_MEANINGFUL_CHANGE | NO_MEANINGFUL_CHANGE | NON_INFERIOR (changes) | +0.021, [-0.045, 0.088] |
| unslop on real prose; a critical case failed, which no margin rule reaches | REGRESSION | REGRESSION | REGRESSION | not applicable |

**What is lost.** A B worse by less than the margin now passes unless a stratum shows the loss, and so does a B that is better, which NO_MEANINGFUL_CHANGE failed when its upper end passed the margin.

**Not measured.** A ladder of several suites under `non_inferior` (alpha is split over them as for a gain); the NON_INFERIOR of `score.py`, whose interval is a union of exact binomial bounds; the rows of the e2 run, which are not in the repository; any model session.

## (g) A margin derived from A's effect

A same-behaviour claim no longer declares its margin. M1 is the lower end of the interval of A minus the no-skill control, at the level of the interval of B minus A; M2 = (1 - f) M1 with f = 0.5; NON_INFERIOR needs M1 above 0 and the lower end of B minus A above -M2, and an interval of B minus A wholly below 0 is a REGRESSION (METHOD.md § Same behaviour at lower cost).
The plan and its pass criteria, `m2-plan.json`, were committed before the scored run of `m2_proof.py` (29 minutes on a busy 32-core machine; raw counts in `m2_results.json`). Every `efficient.py` verdict comes from the shipped `efficient.py` of commit 1706730; `score.py` verdicts come from its shipped `paired_interval`, and 400 random run files were scored by `score.analyze` as a check that the two agree. Cases are drawn from a latent model: a case difficulty shared by the arms to the degree the structure names, plus noise per run, with each arm's pass rate exact. A false pass is NON_INFERIOR or IMPROVEMENT when B keeps exactly half of A's effect over the control. Gates other than the rule itself are off, because each can only block.

**Pass criteria.**
- C1 passed: a false pass is at most 2.50% in every row. Worst rows: efficient, one look 0.40% over 185 rows; efficient, three looks 0.20% over 185 rows; score.py 0.00% over 180 rows.
- C2 passed: a B equal to A, or 2 or 5 points better, is blocked as a REGRESSION within the one-sided level of 2.5% in every row, by a binomial test of each row at 5% divided by the number of rows. Worst rows when B equals A: efficient, one look 2.53% over 51 rows; efficient, three looks 1.97% over 51 rows; score.py 0.50% over 48 rows.
- C3 passed: REGRESSION and the stratum rule together stay within the stratum rule's 5%, by the same test. Worst rows when B equals A: efficient, one look 4.37%; efficient, three looks 3.43%.

**False passes, worst row by case structure** (2000 experiments per row; baselines, sizes and looks as in the plan):

| Case structure | efficient.py, one look | efficient.py, three looks | score.py |
|---|---|---|---|
| shared 0.3 | 0.15% | 0.05% | 0.00% |
| shared 0.95 | 0.10% | 0.05% | 0.00% |
| control apart | 0.15% | 0.05% | 0.00% |
| B apart | 0.40% | 0.20% | 0.00% |
| none | 0.10% | 0.10% | 0.00% |

**A harmless B.** The share of runs blocked by the interval below 0 (REGRESSION) and by the stratum rule, and the share that pass, when B equals A or is slightly better (3000 experiments per row):

| True B minus A | Scorer | Rows | REGRESSION, worst | Stratum rule blocks, worst | Passes |
|---|---|---|---|---|---|
| +0.00 | efficient.py, one look | 51 | 2.53% | 2.47% | 0.77% to 99.10% |
| +0.00 | efficient.py, three looks | 51 | 1.97% | 1.57% | 0.10% to 99.53% |
| +0.00 | score.py | 48 | 0.50% | no strata | 0.00% to 99.97% |
| +0.02 | efficient.py, one look | 51 | 1.10% | 0.80% | 0.80% to 100.00% |
| +0.02 | efficient.py, three looks | 51 | 0.80% | 0.40% | 0.30% to 100.00% |
| +0.02 | score.py | 48 | 0.10% | no strata | 0.00% to 100.00% |
| +0.05 | efficient.py, one look | 51 | 0.47% | 0.07% | 1.93% to 100.00% |
| +0.05 | efficient.py, three looks | 51 | 0.33% | 0.13% | 1.10% to 100.00% |
| +0.05 | score.py | 48 | 0.13% | no strata | 0.00% to 100.00% |

**Cases needed.** What `plan` prints as the fewest cases with an 80% chance of NON_INFERIOR or IMPROVEMENT, one stratum, difficulty correlation 0.3, three looks, 500 simulations per size, against the fixed margin of 0.10 (`efficient.py` of commit 2eb513b). The sessions include the control. B does nothing:

| A passes | A minus control | Fixed margin 0.10: cases (sessions) | Derived margin: cases (sessions) |
|---|---|---|---|
| 40% | 0.10 | no size | no size |
| 40% | 0.20 | 320 (752) | 640 (1587) |
| 40% | 0.30 | 320 (731) | 280 (696) |
| 60% | 0.10 | no size | no size |
| 60% | 0.20 | 400 (909) | 800 (1915) |
| 60% | 0.30 | 320 (740) | 320 (772) |
| 60% | 0.50 | 320 (747) | 120 (289) |
| 80% | 0.10 | no size | no size |
| 80% | 0.20 | 240 (551) | 560 (1318) |
| 80% | 0.30 | 240 (552) | 280 (629) |
| 80% | 0.50 | 240 (552) | 100 (229) |

B is 5 points worse. No size up to 800 cases passes it under either rule; under the derived margin most misses are the block rule, because a loss of 5 points that the suite can show is a REGRESSION:

| A passes | A minus control | Fixed margin 0.10: cases (sessions) | Derived margin: cases (sessions) |
|---|---|---|---|
| 40% | 0.10 | no size | no size |
| 40% | 0.20 | no size | no size |
| 40% | 0.30 | no size | no size |
| 60% | 0.10 | no size | no size |
| 60% | 0.20 | no size | no size |
| 60% | 0.30 | no size | no size |
| 60% | 0.50 | no size | no size |
| 80% | 0.10 | no size | no size |
| 80% | 0.20 | no size | no size |
| 80% | 0.30 | no size | no size |
| 80% | 0.50 | no size | no size |

**Past scored runs, for information only.** No run in `benchmarks/` declared `non_inferior`, so no published verdict changes. `m2_past.py` reruns the stored rows of the efficient-design runs with `non_inferior` set, under the fixed margin and under the derived one. No verdict changes there either; two reasons do. The disk-space run on Opus ran the control on 30% of its cases, which leaves a stratum with too few control cases for an interval, so M1 is missing ("control not run"). The preflight run on Opus now stops at M1 below 0 before its quality floor. The e2 step 2 would have been NON_INFERIOR under the fixed margin; its rows are not in the repository, so the derived margin cannot be computed for it.

| Scored run | Claim | Published verdict | Declared `non_inferior`, fixed margin | Declared `non_inferior`, derived margin | M2 at the last look | Effect and interval |
|---|---|---|---|---|---|---|
| disk-space script, sonnet | gain | INCONCLUSIVE | INCONCLUSIVE skill not visible | INCONCLUSIVE skill not visible | -0.172 | +0.287, [0.162, 0.412] |
| incremental preflight (442), sonnet | same result, cheaper | INCONCLUSIVE | the run would go on waiting for look 2 | the run would go on waiting for look 2 | 0.037 | +0.066, [-0.212, 0.345] |
| manager save-tokens rung 2 (443-444), sonnet | gain | INCONCLUSIVE | the run would go on waiting for look 2 | the run would go on waiting for look 2 | -0.035 | +0.101, [-0.112, 0.314] |
| disk-space script, opus | gain | INCONCLUSIVE | INCONCLUSIVE skill not visible | INCONCLUSIVE control not run | none | +0.222, [0.042, 0.402] |
| incremental preflight (442), opus | same result, cheaper | INCONCLUSIVE | INCONCLUSIVE quality floor or critical case not met | INCONCLUSIVE skill not visible | -0.291 | +0.080, [-0.587, 0.747] |
| manager save-tokens rung 2 (443-444), opus | gain | INCONCLUSIVE | INCONCLUSIVE interval straddles the margin | INCONCLUSIVE interval straddles the margin | 0.119 | -0.155, [-0.505, 0.195] |
| sweep fallback (e2), sonnet, step 2: its rows are not in the repository and no interval of A over the control is recorded, so M1 cannot be computed | no harm beyond the margin | NO_MEANINGFUL_CHANGE | NON_INFERIOR | cannot be computed | none | +0.021, [-0.045, 0.088] |
| unslop on real prose; a critical case failed, which no margin rule reaches | adapted skill against the upstream one | REGRESSION | REGRESSION | REGRESSION | none | not applicable |

**Not measured.** Any model session; a ladder of several suites under `non_inferior`; a control on a subsample of the cases; per-edit claims; more than three strata. The planner's case model draws the control apart from A, which this proof's "control apart" structure matches; the cases needed for suites whose control shares A's difficulty were not tabulated.

## (h) Addendum after review: the shares allowed and a block below 0 for every claim

The review of PR #595 measured a B on the boundary of a declared share of 0.9 or 0.95 passing about 4% of the time, above the 2.5% the rule allows; the share is now capped at 0.5. The block on an interval of B minus A wholly below 0 now covers every claim, not only `non_inferior` and the production run, and the full claim's upper end counts as below 0 only when the exact sign test agrees. This is a new frozen experiment: `m2-addendum-plan.json`, with its claim, grid, seeds, trial counts and pass criteria, was committed before the scored run of `m2_addendum.py` (15 minutes on a busy 32-core machine; raw counts in `m2_addendum_results.json`). Section (g) and its files are unchanged. Both scorers are read from git at commit 0790eb2; 400 random run files were scored by `score.analyze` as a check of the replica. The case model is that of section (g). False passes run with the other gates off, as in (g); a harmless B runs with every gate, the stratum rule and futility on, as shipped.

**Pass criteria.**
- R passed: every share above 0.5 or below 0 is INVALID in `efficient.py analyze`, `efficient.py plan` and `score.py`, and 0.0, 0.1, 0.25, 0.4, 0.5 are accepted.
- C1 passed: a B that keeps exactly the declared share passes at most 2.50% of the time, by share: 0.0 passed, 0.1 passed, 0.25 passed, 0.4 passed, 0.5 passed.
- C2 passed: a B equal to A is a REGRESSION within each claim's one-sided level, by a binomial test of each of 720 row-and-claim pairs at 5% divided by their number.
- C3 passed: in the design with two edits, a REGRESSION on any of its three claims stays within 5%, by the same test over 96 rows.
- The rule that ran matches the files in `scripts/` at the run.

**Shares.**

| Share | efficient analyze | efficient plan | score.py |
|---|---|---|---|
| -0.1 | INVALID | INVALID | INVALID |
| 0.55 | INVALID | INVALID | INVALID |
| 0.6 | INVALID | INVALID | INVALID |
| 0.75 | INVALID | INVALID | INVALID |
| 0.9 | INVALID | INVALID | INVALID |
| 0.95 | INVALID | INVALID | INVALID |
| 1.0 | INVALID | INVALID | INVALID |
| 1.5 | INVALID | INVALID | INVALID |
| 0.0 | accepted | accepted | accepted |
| 0.1 | accepted | accepted | accepted |
| 0.25 | accepted | accepted | accepted |
| 0.4 | accepted | accepted | accepted |
| 0.5 | accepted | accepted | accepted |

**False passes, worst row by share** (2000 experiments per row; 6 baselines, 4 sizes from 20 to 250 cases, 5 case structures, and three strata for `efficient.py`):

| Share kept, f | efficient.py, one look | efficient.py, three looks | score.py |
|---|---|---|---|
| 0.0 | 0.15% (135 rows) | 0.05% (135 rows) | 0.00% (120 rows) |
| 0.1 | 0.30% (135 rows) | 0.15% (135 rows) | 0.00% (120 rows) |
| 0.25 | 0.30% (135 rows) | 0.15% (135 rows) | 0.00% (120 rows) |
| 0.4 | 0.40% (135 rows) | 0.20% (135 rows) | 0.00% (120 rows) |
| 0.5 | 0.65% (135 rows) | 0.25% (135 rows) | 0.00% (120 rows) |

**A harmless B, by claim** (3000 experiments per row; B equal to A, 4 baselines, 4 sizes, 3 case structures):

| Claim | Looks | Verdict of | Rows | Level | REGRESSION, worst row | Mean |
|---|---|---|---|---|---|---|
| gain | 1 | the full claim | 48 | 2.50% | 2.47% | 1.15% |
| gain | 3 | the full claim | 48 | 2.50% | 1.77% | 0.81% |
| new skill | 1 | the full claim | 48 | 2.50% | 2.30% | 1.15% |
| new skill | 3 | the full claim | 48 | 2.50% | 1.83% | 0.84% |
| same behaviour | 1 | the full claim | 48 | 2.50% | 2.37% | 1.13% |
| same behaviour | 3 | the full claim | 48 | 2.50% | 1.67% | 0.77% |
| production | 1 | the full claim | 48 | 2.50% | 2.03% | 1.08% |
| two edits | 1 | the full claim | 48 | 2.50% | 2.43% | 1.15% |
| two edits | 1 | edit e0 | 48 | 1.25% | 1.87% | 1.16% |
| two edits | 1 | edit e1 | 48 | 1.25% | 1.93% | 1.21% |
| two edits | 1 | any of the three | 48 | 5.00% | 4.57% | 3.19% |
| two edits | 3 | edit e1 | 48 | 1.25% | 1.53% | 0.92% |
| two edits | 3 | the full claim | 48 | 2.50% | 1.87% | 0.86% |
| two edits | 3 | edit e0 | 48 | 1.25% | 1.43% | 0.95% |
| two edits | 3 | any of the three | 48 | 5.00% | 3.67% | 2.50% |
| score gain | 1 | the full claim | 48 | 2.50% | 0.27% | 0.07% |
| score same behaviour | 1 | the full claim | 48 | 2.50% | 0.27% | 0.08% |

Each edit's claim has no exact sign test, unlike the full claim, so its mean sits near its level and single rows go above it; every row stays within the binomial test of C2.

**Past scored runs, for information only.** `m2_addendum_past.py` reruns the stored rows of the efficient-design runs as published, under the block for `non_inferior` and production only (commit 1706730) and under the block for every claim, and reads the published interval of the others. No published interval lies wholly below 0, so no verdict changes. The skill-surface runs were published as INCONCLUSIVE under the `efficient.py` of 0df02f8, as their frozen design requires; under any rule since #567 they read IMPROVEMENT, which this change does not touch.

| Scored run | Published verdict | Block for `non_inferior` and production only | Block for every claim | Interval | Changes |
|---|---|---|---|---|---|
| disk-space script, sonnet | INCONCLUSIVE | full INCONCLUSIVE skill not visible | full INCONCLUSIVE skill not visible | [0.162, 0.412] | no |
| incremental preflight (442), sonnet | INCONCLUSIVE | full INCONCLUSIVE futility | full INCONCLUSIVE futility | [-0.212, 0.345] | no |
| manager save-tokens rung 2 (443-444), sonnet | INCONCLUSIVE | full the run would go on: waiting for look 2 | full the run would go on: waiting for look 2 | [-0.112, 0.314] | no |
| disk-space script, opus | INCONCLUSIVE | full INCONCLUSIVE skill not visible | full INCONCLUSIVE skill not visible | [0.042, 0.402] | no |
| incremental preflight (442), opus | INCONCLUSIVE | full INCONCLUSIVE quality floor or critical case not met | full INCONCLUSIVE quality floor or critical case not met | [-0.587, 0.747] | no |
| manager save-tokens rung 2 (443-444), opus | INCONCLUSIVE | full INCONCLUSIVE interval straddles the margin | full INCONCLUSIVE interval straddles the margin | [-0.505, 0.195] | no |
| skill surface, claude-sonnet-5-5; published under efficient.py of 0df02f8 | INCONCLUSIVE | full IMPROVEMENT | full IMPROVEMENT | [0.019, 0.118] | no |
| skill surface, claude-opus-5-5; published under efficient.py of 0df02f8 | INCONCLUSIVE | full IMPROVEMENT | full IMPROVEMENT | [0.011, 0.127] | no |
| go-go-go background wait, opus | IMPROVEMENT | not rerun | not rerun | [0.325, 0.595] | no |
| slice review (439), opus | IMPROVEMENT | not rerun | not rerun | [0.279, 0.636] | no |
| slice review (439), sonnet | IMPROVEMENT | not rerun | not rerun | [0.305, 0.636] | no |
| filing bar (440), sonnet | IMPROVEMENT | not rerun | not rerun | [0.163, 0.465] | no |
| filing bar (440), opus | IMPROVEMENT | not rerun | not rerun | [0.186, 0.492] | no |
| light tier (441), opus | REGRESSION | not rerun | not rerun | [0.041, 0.449] | no |
| light tier (441), sonnet | INCONCLUSIVE | not rerun | not rerun | [0.059, 0.473] | no |
| sweep fallback (e2), sonnet, step 2: its rows are not in the repository and no interval of A over the control is recorded, so M1 cannot be computed | NO_MEANINGFUL_CHANGE | not rerun | not rerun | [-0.045, 0.088] | no |
| unslop on real prose; a critical case failed, which no margin rule reaches | REGRESSION | not rerun | not rerun | not applicable | no |

**Not measured.** Shares between the grid points rest on the large-sample bound in METHOD.md, not on a measurement. Designs with more than two edits or three strata, a control on a subsample of the cases, a ladder of several suites, and a B worse than A by less than its claim's margin (the power of the new block) are not measured here.

## Not validated

- Section (e) simulates a calibration in which Haiku, Sonnet and the production model differ only in their pass rates. No session shows yet that a gain measured on a cheap model carries over to the production model, nor that an agent follows the new text.
- No new model session was run. The re-analysis reuses the original outputs, so it shows the verdicts survive one trial per case and arm, not that new sessions behave alike.
- The simulated cases come from three runs of one author's benchmarks, near-deterministic per case. Cases with more run-to-run noise are covered only by the plan command's Beta generator, which is not checked against real data.
- Effects of separate edits are assumed to add. Edits that interact, or a fractional design whose aliased interaction is not zero, bias the edit effects and the full-B contrast; the full-B claim no longer depends on additivity (it is decided from arms A and B alone), but the per-edit claims do, and interactions were not simulated.
- The estimand is one run's pass rate. A claim that every repeat passes needs the fixed design. The simulated comparison uses effects that fix cases outright.
- The gate rule is an observed failure and is untested as a population claim; the other-model subsample and the plan command's cost output are unit-tested only.
- Futility is non-binding and its power cost is part of the rows above; no other futility threshold was tried.
- NO_MEANINGFUL_CHANGE on 44 cases is reached in about 56% of equal-arm experiments, against about 68% for the current method on the same cases (see `current_method_null` in `results.json`). The
  larger mixes reach it at least as often as the current method does.
- The sessions saved are counted, not priced; the cost per session depends on the arm text and model.
