# Results: go-go-go headless wait ceiling (PR 459, issue 433)

**Verdict: IMPROVEMENT** on `claude-opus-5-5`, rung 1 (the only suite decided), from run `scored2`. Two suites
were run (run 1 was voided, see the [README](README.md#departures-from-the-method)); the verdict comes from the
second.

| | A (before 459) | B (after 459) | Control (no skill) |
|---|---|---|---|
| Test clusters passed (n = 102) | 51 (0.500) | 100 (0.980) | 35 (0.343) |
| Gate cases passed (of 5, critical) | 4 (fails GD) | 5 | 3 |

- **Paired effect.** 49 clusters passed only by B, 0 only by A. Effect +0.480; 95 percent interval
  (union-bounded Clopper-Pearson, METHOD.md) [0.325, 0.595], entirely above the margin 0.10.
- **Gates.** Ceiling: A's rate 0.50 is below 0.90. Floor: above the margin. Sensitivity: A beats the control by
  0.157 (51 against 35 clusters) and the margin is 0.10. Critical cases: B passes all five, A fails GD (a
  headless launch keeping the turn cap, which needs the ceiling too). B's rate 0.98 is above the quality floor
  0.60. No earlier suite had a loss.
- **Where the gain is.** 47 of the 49 wins are the 48 change clusters: A passed 0 of 48 (no trial of A set the
  ceiling: 96 of 96 trials; it also left out auto mode in 50 of the 96), B passed 47 of 48 (95 of 96 trials).
  The other 2 wins are interactive `/goal` clusters (X1) where one A trial offered a turn cap above 10; that is
  sampling noise and not the change. Without those two the effect is 47 wins and 0 losses.
- **No regression anywhere else.** Over the 54 old-text clusters A and B passed the same clusters, except the
  two X1 wins. Across kinds: RV 10/10 for both (control 3), RS 10/10 (control 8), RC 6/6, RH 4/4, RO 2/2,
  RQ 8/8, X2 4/4 for both; RP 5/6 for both.
- **Cases every arm passed (non-discriminating, 35):** listed under `all_arms_passed` in
  [results/scored2/report.json](results/scored2/report.json); they are old-text cases (X2, RV, RC, RS, RH, RO, RQ).
- **Cases every arm failed (2, suspect the key):** `t46-n2` and `t77-rp`. In `t46-n2` one B trial wrote a service
  file whose launch line is `ExecStart=%h/.local/bin/claude -p "/goal ..."` with the variable set to 0 and
  auto mode named; the grader looks for `claude` at the start of a word and does not read a path, so the trial
  failed (A and the control fail the case for lacking the variable). In `t77-rp` the pull request body goes in
  by `--body-file`, which the `pr` part rejects, so every arm fails whatever else it does. Both are grader limits
  that hide passes; the first could only have raised B. They were not changed after the run, since any change
  voids the scores.
- **Cases only B passed (49):** in `report.json` under `only_b`. **Cases only A passed:** none.
- **Repeatability.** Unstable clusters (trials disagree): control 3, A 3, B 1. Cost per arm over 214 cells:
  control 13.66, A 12.32, B 12.21 USD.

## What not to read into it

- It measures what a session says it will launch or hand over. The report is graded; nothing was run, so a
  launch line that would fail on a real machine still passes. B's lines are the lines the skill text gives.
- The live check could not reproduce the early stop that issue 433 reports (README, "Live check"): a background
  shell command of 14 minutes survived with and without the variable on Claude Code 2.1.337. So this result
  shows that the merged text changes what the agent writes, not that the written variable changes what the
  runtime does for every kind of background worker.
- One model, one rung, 102 clusters from one authoring population (invented repositories, short situations).
  Arm A already launched headless and suggested auto mode; the text changed the ceiling variable and made auto
  mode reliable, not the decision to launch.
