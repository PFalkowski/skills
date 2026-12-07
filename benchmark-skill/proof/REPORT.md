# Proof report: efficient design

Everything here is simulated or re-analysed from the three scored runs on main; no new session was run. Rebuild with
`python3 simulate.py`, `python3 reanalyse.py`, `python3 make_report.py` in this folder (stdlib only, seeded). Raw numbers:
`results.json`, `real_results.json`. The scored runs' per-trial pass bits are in `real_runs.json` (rebuilt by `extract_real.py`).

## Design declared before the proof runs

Alpha 0.05 (so each direction 0.025), margin 0.10, looks at 0.4, 0.7 and 1.0 of the cases, control on 0.25 of each stratum,
futility 0.05, two arms per case, four gate cases that both arms always pass, one run per case and arm. Cases are drawn from the pass
rates of the real runs: the stratum mixes, and each case's A rate and control rate, both models pooled.

Two design changes came after full runs, and both are disclosed. The first full run had zero false verdicts but never
reached NO_MEANINGFUL_CHANGE: the futility check projected the tied-run variance floor at the first look's tiny level, so every
null ended in "futility". The projection now uses the last look's level. The second run reached NO_MEANINGFUL_CHANGE on the larger mixes but not on
the 44-case mix, because the floor was taken per stratum and added in quadrature; it is now taken on the stratified effective number of
cases. Neither change loosened the false-verdict check, and the results below come from a third run with fresh seeds.

## (a) False verdicts

12000 experiments with B equal to A, sequential looks included. In every one the claim was neither IMPROVEMENT nor REGRESSION: 0 false IMPROVEMENT and 0 false REGRESSION
in 12000 (the 95% upper bound on a rate of 0 in 2000 is 0.15% per scenario), against the declared 2.5% per direction.

| Case mix | Truth | Experiments | False IMPROVEMENT | False REGRESSION | NO_MEANINGFUL_CHANGE | Mean sessions of plan |
|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | B equal to A | 2000 | 0 | 0 | 1998 | 129.1 of 178 |
| slice review (2 strata, 72 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1999 | 129.2 of 178 |
| filing bar (3 strata, 78 cases) | B equal to A | 2000 | 0 | 0 | 1926 | 168.5 of 192 |
| filing bar (3 strata, 78 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1785 | 175.1 of 192 |
| light tier (2 strata, 44 cases) | B equal to A | 2000 | 0 | 0 | 1152 | 113.6 of 114 |
| light tier (2 strata, 44 cases) | B equal to A in effect, half the cases flip | 2000 | 0 | 0 | 1075 | 113.3 of 114 |

The edge check puts the true effect exactly at the margin, where a verdict in that direction is an error, and at 0.15, where
NO_MEANINGFUL_CHANGE is an error. The worst false IMPROVEMENT rate at +0.10 is 19 of 2000 (0.95%), the worst false REGRESSION at -0.10 is
17 (0.85%), and the worst false NO_MEANINGFUL_CHANGE at +0.15 or -0.15 is 6 (0.30%), each under the declared 2.5%. At 0.15 an IMPROVEMENT or REGRESSION is a correct call.
(At 0.10 a NO_MEANINGFUL_CHANGE is correct too.)

| Case mix | True effect | Experiments | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE |
|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | +0.10 | 2000 | 19 | 0 | 85 |
| slice review (2 strata, 72 cases) | -0.10 | 2000 | 0 | 13 | 92 |
| slice review (2 strata, 72 cases) | +0.15 | 2000 | 284 | 0 | 2 |
| slice review (2 strata, 72 cases) | -0.15 | 2000 | 0 | 306 | 6 |
| filing bar (3 strata, 78 cases) | +0.10 | 2000 | 19 | 0 | 53 |
| filing bar (3 strata, 78 cases) | -0.10 | 2000 | 0 | 17 | 61 |
| filing bar (3 strata, 78 cases) | +0.15 | 2000 | 383 | 0 | 1 |
| filing bar (3 strata, 78 cases) | -0.15 | 2000 | 0 | 263 | 3 |
| light tier (2 strata, 44 cases) | +0.10 | 2000 | 4 | 0 | 14 |
| light tier (2 strata, 44 cases) | -0.10 | 2000 | 0 | 10 | 10 |
| light tier (2 strata, 44 cases) | +0.15 | 2000 | 84 | 0 | 1 |
| light tier (2 strata, 44 cases) | -0.15 | 2000 | 0 | 156 | 0 |

Factorial null: edits with no effect are never called IMPROVEMENT or REGRESSION. Each edit's claim has level alpha divided by the number of edits.

| Scenario (2000 experiments each) | Claim | IMPROVEMENT | REGRESSION | NO_MEANINGFUL_CHANGE | INCONCLUSIVE |
|---|---|---|---|---|---|
| two edits, both zero | e1 | 0 | 0 | 1398 | 602 |
| two edits, both zero | e2 | 0 | 0 | 1364 | 636 |
| two edits, both zero | full | 0 | 0 | 1113 | 887 |
| two edits, e1 +0.30, e2 zero | e1 | 1895 | 0 | 0 | 105 |
| two edits, e1 +0.30, e2 zero | e2 | 0 | 0 | 1184 | 816 |
| two edits, e1 +0.30, e2 zero | full | 1837 | 0 | 0 | 163 |
| three edits in a half fraction, e1 +0.30, others zero | e1 | 1861 | 0 | 0 | 139 |
| three edits in a half fraction, e1 +0.30, others zero | e2 | 0 | 0 | 873 | 1127 |
| three edits in a half fraction, e1 +0.30, others zero | e3 | 0 | 0 | 876 | 1124 |
| three edits in a half fraction, e1 +0.30, others zero | full | 1797 | 0 | 0 | 203 |
| three edits in a half fraction, all zero | e1 | 0 | 0 | 1276 | 724 |
| three edits in a half fraction, all zero | e2 | 0 | 0 | 1239 | 761 |
| three edits in a half fraction, all zero | e3 | 0 | 0 | 1270 | 730 |
| three edits in a half fraction, all zero | full | 0 | 0 | 817 | 1183 |

The gate rule (step 2) is an observed failure, not a population test, so the simulated gates pass in both arms. A gate that A passes in every trial and B fails in any trial stops the run
with REGRESSION at look 0, as in the current method.

## (b) Power

Verdict IMPROVEMENT, 1000 experiments per row. "Current method" is two trials per arm on every case, all arms on every case, a cluster passing only when every
trial passes, the interval of `score.py`; its session count is 6 per case plus the gates. "New, same cases" runs the same cases once per arm. "New, same
sessions" gives the new design as many cases as the current method's sessions pay for (at the planned maximum, with no credit for early stops), which needs about 2.7 times the cases to author. The effect is the change in one run's pass rate; the current
method sees it as a change in all-trials-pass, which is a little smaller when cases are not deterministic, as the real ones mostly are.

Margin 0.10 (the margin of the three scored runs). At an effect equal to the margin no design should call IMPROVEMENT.

| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.10 | 0.000 | 0.009 | 131 | 0.013 | 196 | 293 |
| slice review (2 strata, 72 cases) | 0.15 | 0.001 | 0.144 | 141 | 0.458 | 196 | 362 |
| slice review (2 strata, 72 cases) | 0.20 | 0.042 | 0.590 | 153 | 0.970 | 196 | 327 |
| slice review (2 strata, 72 cases) | 0.25 | 0.339 | 0.914 | 141 | 0.999 | 196 | 256 |
| slice review (2 strata, 72 cases) | 0.30 | 0.781 | 0.994 | 125 | 1.000 | 196 | 207 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.000 | 0.007 | 128 | 0.009 | 212 | 331 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.001 | 0.187 | 141 | 0.543 | 212 | 399 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.045 | 0.615 | 155 | 0.980 | 212 | 335 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.436 | 0.934 | 150 | 0.999 | 212 | 253 |
| filing bar (3 strata, 78 cases) | 0.30 | 0.906 | 0.979 | 135 | 0.995 | 212 | 216 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.003 | 82 | 0.002 | 121 | 191 |
| light tier (2 strata, 44 cases) | 0.15 | 0.000 | 0.032 | 87 | 0.176 | 121 | 227 |
| light tier (2 strata, 44 cases) | 0.20 | 0.002 | 0.166 | 96 | 0.610 | 121 | 249 |
| light tier (2 strata, 44 cases) | 0.25 | 0.033 | 0.418 | 102 | 0.771 | 121 | 231 |
| light tier (2 strata, 44 cases) | 0.30 | 0.156 | 0.627 | 103 | 0.794 | 121 | 210 |

Margin 0.05, where an effect of 0.10 to 0.15 is beyond the margin.

| Case mix | True effect | Current method | New, same cases | Mean sessions | New, same sessions | Cases | Mean sessions |
|---|---|---|---|---|---|---|---|
| slice review (2 strata, 72 cases) | 0.10 | 0.002 | 0.144 | 129 | 0.554 | 196 | 378 |
| slice review (2 strata, 72 cases) | 0.15 | 0.106 | 0.628 | 154 | 0.985 | 196 | 319 |
| slice review (2 strata, 72 cases) | 0.20 | 0.491 | 0.928 | 145 | 0.998 | 196 | 254 |
| slice review (2 strata, 72 cases) | 0.25 | 0.889 | 0.996 | 125 | 1.000 | 196 | 205 |
| slice review (2 strata, 72 cases) | 0.30 | 0.993 | 1.000 | 108 | 1.000 | 196 | 192 |
| filing bar (3 strata, 78 cases) | 0.10 | 0.002 | 0.204 | 145 | 0.596 | 212 | 407 |
| filing bar (3 strata, 78 cases) | 0.15 | 0.086 | 0.690 | 164 | 0.993 | 212 | 336 |
| filing bar (3 strata, 78 cases) | 0.20 | 0.529 | 0.944 | 151 | 0.999 | 212 | 249 |
| filing bar (3 strata, 78 cases) | 0.25 | 0.916 | 0.992 | 137 | 1.000 | 212 | 212 |
| filing bar (3 strata, 78 cases) | 0.30 | 1.000 | 0.996 | 118 | 1.000 | 212 | 208 |
| light tier (2 strata, 44 cases) | 0.10 | 0.000 | 0.045 | 81 | 0.254 | 121 | 232 |
| light tier (2 strata, 44 cases) | 0.15 | 0.006 | 0.241 | 96 | 0.747 | 121 | 239 |
| light tier (2 strata, 44 cases) | 0.20 | 0.079 | 0.526 | 103 | 0.887 | 121 | 217 |
| light tier (2 strata, 44 cases) | 0.25 | 0.263 | 0.712 | 102 | 0.900 | 121 | 195 |
| light tier (2 strata, 44 cases) | 0.30 | 0.592 | 0.773 | 98 | 0.915 | 121 | 168 |

## (c) The scored runs on main

Re-analysed as if run with the efficient design: seeded case order and control subsample, one trial drawn at random for each case and arm, the control on 0.25
of the cases, gate cases with both trials, 250 seeds. Original sessions are 3 arms by 2 trials by every case, gates included, per model.

| Scored run | Original verdict | Seeds | New verdicts | Match | Original sessions | Median new sessions (range) | Saved |
|---|---|---|---|---|---|---|---|
| 439 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 93 (89 to 141) | 80% |
| 439 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 250 | 1.000 | 474 | 93 (89 to 142) | 80% |
| 440 claude-opus-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 248, INCONCLUSIVE 2 | 0.992 | 492 | 139 (81 to 192) | 72% |
| 440 claude-sonnet-5-5 | IMPROVEMENT | 250 | IMPROVEMENT 243, INCONCLUSIVE 7 | 0.972 | 492 | 139.5 (81 to 192) | 72% |
| 441 claude-opus-5-5 | REGRESSION | 250 | REGRESSION 250 | 1.000 | 312 | 32 (32 to 32) | 90% |
| 441 claude-sonnet-5-5 | INCONCLUSIVE | 250 | INCONCLUSIVE 250 | 1.000 | 312 | 130 (71 to 130) | 58% |

Total: 2556 original sessions against a median of 626.5 (76% saved).
The light-tier run on Opus was REGRESSION from a critical gate case that A passed in both trials and B failed; the new design reproduces it at look 0 after the
gate sessions alone, so that saving is real but specific to a gate stop. Without it the saving is about 72% for the two filing-bar runs, 80% for the two slice-review
runs and 58% for the light-tier run on Sonnet, whose INCONCLUSIVE ("skill not visible") needs the whole plan to establish. No seed turned the light-tier REGRESSION into IMPROVEMENT, or any other verdict
into IMPROVEMENT.

## Not validated

- No new model session was run. The re-analysis reuses the original outputs, so it shows the verdicts survive one trial per case and arm, not that new sessions behave alike.
- The simulated cases come from three runs of one author's benchmarks, near-deterministic per case. Cases with more run-to-run noise are covered only by the plan command's Beta generator, which is not checked against real data.
- Effects of separate edits are assumed to add. Edits that interact, or a fractional design whose aliased interaction is not zero, bias the edit effects and the full-B contrast; this was not simulated.
- The estimand is one run's pass rate. A claim that every repeat passes needs the fixed design. The simulated comparison uses effects that fix cases outright.
- The gate rule is an observed failure and is untested as a population claim; the other-model subsample and the plan command's cost output are unit-tested only.
- Futility is non-binding and its power cost is part of the rows above; no other futility threshold was tried.
- NO_MEANINGFUL_CHANGE on 44 cases is reached in about 58% of equal-arm experiments, against about 68% for the current method on the same cases (see `current_method_null` in `results.json`). The
  larger mixes reach it about as often as the current method does.
- The sessions saved are counted, not priced; the cost per session depends on the arm text and model.
