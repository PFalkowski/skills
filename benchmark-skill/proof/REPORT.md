# Proof report: efficient design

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

12000 experiments with B equal to A, sequential looks included. In every one the claim was neither IMPROVEMENT nor REGRESSION: 0 false IMPROVEMENT and 0 false REGRESSION
in 12000 (the 95% upper bound on a rate of 0 in 2000 is 0.15% per scenario), against the declared 2.5% per direction.

| Case mix | Truth | Experiments | False IMPROVEMENT | False REGRESSION | NO_MEANINGFUL_CHANGE | Mean sessions of plan |
|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | B equal to A | 2000 | 0 | 0 | 1999 | 166.4 of 232 |
| slice review (2 strata, 72 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1999 | 166.3 of 232 |
| filing bar (3 strata, 78 cases) | B equal to A | 2000 | 0 | 0 | 1820 | 222.5 of 250 |
| filing bar (3 strata, 78 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1667 | 228.3 of 250 |
| light tier (2 strata, 44 cases) | B equal to A | 2000 | 0 | 0 | 141 | 147.3 of 148 |
| light tier (2 strata, 44 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 148 | 147.2 of 148 |

The edge check puts the true effect exactly at the margin, where a verdict in that direction is an error, and at 0.15, where
NO_MEANINGFUL_CHANGE is an error. The worst false IMPROVEMENT rate at +0.10 is 19 of 2000 (0.95%), the worst false REGRESSION at -0.10 is
13 (0.65%), and the worst false NO_MEANINGFUL_CHANGE at +0.15 or -0.15 is 6 (0.30%), each under the declared 2.5%. At 0.15 an IMPROVEMENT or REGRESSION is a correct call.
(At 0.10 a NO_MEANINGFUL_CHANGE is correct too.)

| Case mix | True effect | Experiments | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE |
|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | +0.10 | 2000 | 19 | 0 | 83 |
| slice review (2 strata, 72 cases) | -0.10 | 2000 | 0 | 13 | 86 |
| slice review (2 strata, 72 cases) | +0.15 | 2000 | 288 | 0 | 2 |
| slice review (2 strata, 72 cases) | -0.15 | 2000 | 0 | 303 | 6 |
| filing bar (3 strata, 78 cases) | +0.10 | 2000 | 18 | 0 | 47 |
| filing bar (3 strata, 78 cases) | -0.10 | 2000 | 0 | 11 | 59 |
| filing bar (3 strata, 78 cases) | +0.15 | 2000 | 335 | 0 | 0 |
| filing bar (3 strata, 78 cases) | -0.15 | 2000 | 0 | 255 | 2 |
| light tier (2 strata, 44 cases) | +0.10 | 2000 | 1 | 0 | 2 |
| light tier (2 strata, 44 cases) | -0.10 | 2000 | 0 | 11 | 3 |
| light tier (2 strata, 44 cases) | +0.15 | 2000 | 10 | 0 | 1 |
| light tier (2 strata, 44 cases) | -0.15 | 2000 | 0 | 170 | 0 |

Factorial null: edits with no effect are never called IMPROVEMENT or REGRESSION. Each edit's claim has level alpha divided by the number of edits.

| Scenario (2000 experiments each) | Claim | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE | INCONCLUSIVE |
|---|---|---|---|---|---|
| two edits, both zero | e1 | 0 | 0 | 1617 | 383 |
| two edits, both zero | e2 | 0 | 0 | 1622 | 378 |
| two edits, both zero | full | 0 | 0 | 1824 | 176 |
| two edits, e1 +0.30, e2 zero | e1 | 1787 | 0 | 0 | 213 |
| two edits, e1 +0.30, e2 zero | e2 | 0 | 0 | 1689 | 311 |
| two edits, e1 +0.30, e2 zero | full | 1815 | 0 | 0 | 185 |
| three edits, full factorial, e1 +0.30, others zero | e1 | 1806 | 0 | 0 | 194 |
| three edits, full factorial, e1 +0.30, others zero | e2 | 0 | 0 | 1600 | 400 |
| three edits, full factorial, e1 +0.30, others zero | e3 | 0 | 0 | 1600 | 400 |
| three edits, full factorial, e1 +0.30, others zero | full | 1834 | 0 | 0 | 166 |
| three edits, full factorial, all zero | e1 | 0 | 0 | 1621 | 379 |
| three edits, full factorial, all zero | e2 | 0 | 0 | 1610 | 390 |
| three edits, full factorial, all zero | e3 | 0 | 0 | 1602 | 398 |
| three edits, full factorial, all zero | full | 0 | 0 | 1817 | 183 |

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
| slice review (2 strata, 72 cases) | 0.25 | 0.342 | 0.928 | 183 | 0.992 | 147 | 294 |
| slice review (2 strata, 72 cases) | 0.30 | 0.778 | 0.990 | 161 | 1.000 | 147 | 242 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.000 | 0.010 | 169 | 0.010 | 159 | 330 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.002 | 0.198 | 181 | 0.390 | 159 | 395 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.042 | 0.590 | 204 | 0.946 | 159 | 374 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.422 | 0.880 | 202 | 0.998 | 159 | 298 |
| filing bar (3 strata, 78 cases) | 0.30 | 0.912 | 0.926 | 187 | 0.998 | 159 | 246 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.000 | 105 | 0.002 | 91 | 191 |
| light tier (2 strata, 44 cases) | 0.15 | 0.000 | 0.008 | 110 | 0.024 | 91 | 218 |
| light tier (2 strata, 44 cases) | 0.20 | 0.004 | 0.022 | 123 | 0.090 | 91 | 265 |
| light tier (2 strata, 44 cases) | 0.25 | 0.038 | 0.050 | 136 | 0.170 | 91 | 276 |
| light tier (2 strata, 44 cases) | 0.30 | 0.156 | 0.104 | 142 | 0.182 | 91 | 278 |

Margin 0.05, where an effect of 0.10 to 0.15 is beyond the margin.

| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.10 | 0.002 | 0.144 | 169 | 0.508 | 147 | 404 |
| slice review (2 strata, 72 cases) | 0.15 | 0.102 | 0.636 | 200 | 0.972 | 147 | 354 |
| slice review (2 strata, 72 cases) | 0.20 | 0.496 | 0.928 | 187 | 1.000 | 147 | 297 |
| slice review (2 strata, 72 cases) | 0.25 | 0.882 | 1.000 | 161 | 1.000 | 147 | 241 |
| slice review (2 strata, 72 cases) | 0.30 | 0.996 | 1.000 | 138 | 1.000 | 147 | 196 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.004 | 0.180 | 186 | 0.438 | 159 | 402 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.080 | 0.706 | 214 | 0.962 | 159 | 367 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.520 | 0.916 | 197 | 1.000 | 159 | 294 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.918 | 0.992 | 176 | 1.000 | 159 | 235 |
| filing bar (3 strata, 78 cases) | 0.30 | 1.000 | 0.994 | 160 | 1.000 | 159 | 214 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.014 | 102 | 0.092 | 91 | 235 |
| light tier (2 strata, 44 cases) | 0.15 | 0.010 | 0.080 | 124 | 0.372 | 91 | 263 |
| light tier (2 strata, 44 cases) | 0.20 | 0.086 | 0.224 | 140 | 0.550 | 91 | 262 |
| light tier (2 strata, 44 cases) | 0.25 | 0.296 | 0.300 | 141 | 0.530 | 91 | 256 |
| light tier (2 strata, 44 cases) | 0.30 | 0.596 | 0.304 | 140 | 0.578 | 91 | 246 |

On the 44-case light-tier mix the new design has less power than the current method at an effect of 0.30 (0.104 against 0.156), and it reaches NO_MEANINGFUL_CHANGE in about 7% of equal-arm experiments, against about 68% for the current method. The cause is the verdict's step 7, which compares the lower bound of the skill's advantage over the control with the margin: on this mix the lower bound often falls below it, and the run ends INCONCLUSIVE ("skill not visible"). The current method (`score.py`) and its simulation use the point estimate there. This is a loss of the design on small mixes, not a measured gain; a mix of about 44 cases cannot settle a margin of 0.10 either way with this design.

## (c) The scored runs on main

Re-analysed as if run with the efficient design: seeded case order, one trial drawn at random for each case and arm, the control on every case,
gate cases with both trials, 250 seeds. Original sessions are 3 arms by 2 trials by every case, gates included, per model.

| Scored run | Original verdict | Seeds | New verdicts | Match | Original sessions | Median new sessions (range) | Saved |
|---|---|---|---|---|---|---|---|
| 439 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 115 (115 to 178) | 76% |
| 439 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 115 (115 to 178) | 76% |
| 440 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 492 | 181 (109 to 250) | 63% |
| 440 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 492 | 181 (109 to 250) | 63% |
| 441 claude-opus-5-5 | REGRESSION | 250 | REGRESSION 250 | 1.000 | 312 | 32 (32 to 32) | 90% |
| 441 claude-sonnet-5-5 | INCONCLUSIVE | 250 | INCONCLUSIVE 250 | 1.000 | 312 | 164 (86 to 164) | 47% |

Total: 2556 original sessions against a median of 788 (69% saved).
The light-tier run on Opus was REGRESSION from a critical gate case that A passed in both trials and B failed; the new design reproduces it at look 0 after the
gate sessions alone, so that saving is real but specific to a gate stop. Without it the saving is about 63% for the two filing-bar runs, 76% for the two slice-review
runs and 47% for the light-tier run on Sonnet. That run's INCONCLUSIVE ("skill not visible", step 7) comes from the control alone: with the control on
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
- NO_MEANINGFUL_CHANGE on 44 cases is reached in about 7% of equal-arm experiments, against about 68% for the current method on the same cases (see `current_method_null` in `results.json`). The
  larger mixes reach it about as often as the current method does.
- The sessions saved are counted, not priced; the cost per session depends on the arm text and model.
