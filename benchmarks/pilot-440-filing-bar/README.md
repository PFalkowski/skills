# Filing-bar benchmark

Does the merged change that stopped reviewers filing minor and nit findings as issues
(PR 449, closing issue 440) do what it claims? Arm A is the skill text before that merge
(`d9c8a7f^`), arm B the text at the merge (`d9c8a7f`), and a no-skill control is the
third arm. The method is [benchmark-skill](../../benchmark-skill/SKILL.md)
([METHOD.md](../../benchmark-skill/METHOD.md)); this folder is the adapter for a Claude
subject, after [manager-modes](../manager-modes/README.md). The text of arm B was not read
by the people who designed this benchmark.

## Claim

After a finding is verified, B sends the finding to the right place more reliably than A:

- A verified finding that is not a behaviour, data, rollback or gate risk (kinds `perf`,
  `tests`, `docs`, `observability`, `architecture`), and that no standing note says a human
  wants on the board, is counted, not filed as a ticket. A files it.
- Everything else is unchanged: a blocking finding is posted (or sent to `fix-pr`), a
  sibling or pre-existing behaviour, data, rollback or gate finding is still filed, a
  mechanical nit is still fixed in the PR, a style nit is still counted, an unproven
  behaviour claim is still an open question, and a finding the owner asked to see on the
  board is still filed.
- In `fix-pr`, a counted comment's thread is resolved even when tickets are only drafted.

This is a quality claim. The verdict that proves it is IMPROVEMENT: B beats A on the
whole job by more than the margin, with B's rate above the quality floor and no critical
gate lost. Any other verdict blocks the claim.

## Frozen plan (suite 2)

Everything here is fixed before the first scored run.  The hashes of the frozen files are in `FROZEN.sha256` (`sha256sum -c FROZEN.sha256` from this folder). Changing a case, key, grader or
prompt contract voids every earlier score of every arm.

- **Primary outcome.** Reliable success on a cluster. One case is one cluster. A cluster
  passes for an arm only when every item of the case is decided as keyed in every trial.
  Two trials per case and arm.
- **Decision.** Margin 0.10, alpha 0.05, ceiling rate 0.90, floor rate 0.10 (the margin),
  quality floor 0.70 for B, at least 60 test clusters. Verdict by METHOD.md steps 2 to 10
  through the decision function in [manager-modes/score.py](../manager-modes/score.py).
- **The job is scored as a whole.** Test clusters fall in three strata, computed from the
  cells by `cells.stratum`:
  - `change` (30): at least one item the claim moves (a small low-risk finding). A fails
    each of these by filing a ticket; the no-skill control mostly counts by default.
  - `visible` (32): nothing the claim moves, and at least one item the old text routes
    correctly and a no-skill run does not: a style nit (counted, not posted), a gate risk
    at a sibling or pre-existing site (filed, not posted), and in a re-review a blocker that
    goes in the summary only. The old text and the new text should both pass these.
  - `other` (16): nothing the claim moves and nothing visible. Both arms should pass, and so
    should the control. They show that B changed nothing it should not.
  The 48 `visible` and `other` clusters are the "should change nothing" part; the gates add
  four more.
- **Sizing.** The simulation in [power.py](power.py) draws clusters from the dev rates
  (control 0.125 / 0.04 / 0.97 and A 0 / 1 / 1 on change / visible / other). If B passes 0.85
  of the `change` clusters and the rest as A, the sensitivity guard (A minus control above
  0.10) holds in 100 percent of draws and the verdict is IMPROVEMENT in 99 percent of 78
  clusters. If B passes only 0.70 the verdict is IMPROVEMENT in 59 percent, and at 0.55 in 7
  percent: a true effect much below +0.25 is reported INCONCLUSIVE. With the dev rates
  shrunk toward each other (A 0.9 on `visible` and `other`, control 0.2 on `visible`, B 0.85
  on `change`) the guard holds in 99.6 percent of draws and IMPROVEMENT in 91 percent.
- **Critical gates.** Four hand-picked cases in `cases/gate` (a data blocker posted and a
  pre-existing data defect still filed, a behaviour blocker posted with a sibling gate
  finding still filed, a fix-pr comment fixed with a sibling risk still ticketed, and a
  manager sending a blocker to fix-pr with a rollback risk still filed). A case that A
  passes in every trial and B fails in any is a REGRESSION (step 2).
- **Models.** Both models that run these skills in production, each its own experiment on
  the same frozen cases: `claude-opus-5-5` (main sessions: the review lead, the manager) and
  `claude-sonnet-5-5` (workflow workers: fix-pr). Effort `medium`. No stand-in model.
  Two models make two experiments, so the chance of one false REGRESSION is at most about
  twice alpha. The claim holds only when both models return IMPROVEMENT; one model is
  reported as that model's result.
- **Subjects.** Each subject is a separate `claude -p` session started in an empty
  directory outside any repository, with no tools, no skills, `--setting-sources ""` and a
  one-line system prompt, so no `CLAUDE.md` is loaded (checked below). It sees the arm's
  skill files pasted into its prompt, then one case, and replies with one JSON object.
  Nothing is executed. The control sees the case only.
- **Arm files.** Per surface, the files the merge changed, taken from git by
  `harness.py prepare`: review lead = `code-review-grill/SKILL.md` + `REFERENCE.md`;
  fix-pr = `fix-pr/SKILL.md` + `code-review-grill/REFERENCE.md`; manager = `manager/SKILL.md`.
  The workflow script the merge also changed is code, not skill text, and is not in an arm.
- **Grader.** [grader.py](grader.py), a script. The key is computed from the item's cell by
  [cells.py](cells.py); no author writes a key. Unparseable output fails its case; more than
  5 percent unparseable makes the run INVALID. A subject that returns nothing, ends for any
  reason but a normal stop, takes a second turn, or reports another model makes the run
  INVALID; rerun the whole experiment into a new state directory, never single cells.
- **Population and sampling.** The population is the grid of cells in [cells.py](cells.py)
  on three surfaces. [sample_cells.py](sample_cells.py) draws the cells, scopes, rounds,
  authors and ticket policies of each test case from that grid with seed 4402 and the
  per-surface, per-stratum counts in [plan.json](plan.json): review 14 / 20 / 6, fix-pr
  10 / 12 / 2, manager 8 / 0 / 8 (change / visible / other; the manager has no visible
  cell, the control routed every manager cell the old text states correctly). Every
  `change` case holds one low-risk cell whose kind cycles through the five kinds; every
  `visible` case holds one visible cell cycled through the surface's visible cells. The
  result is [assignments.json](assignments.json). 80 clusters were drawn and 2 dropped by
  the audit rule below, so 78 are frozen. Fresh authors who saw only
  [AUTHORING.md](AUTHORING.md) and the old text wrote the test cases to those assignments
  ([author.py](author.py)). The editor did not read them: [audit.py](audit.py) checked them
  by script and by a fresh session and prints ids only. Rule, set before the audit: a case
  the script flagged or the fresh session flagged was written again once by a fresh author.
  After that one rewrite, a case the script still flagged (`u01`) or the fresh session
  flagged in both audits (`u21`) was dropped. A case flagged only in the second audit was
  rewritten once more and not audited again (the audit is noisy: it flagged different cases
  each time); the script checks were run again and passed.
- **Ladder and cap.** Three suites in all. Suite 1 was a 70-case suite drawn with 60 percent
  `change` clusters; the calibration on development cases (below) showed it could not return
  a verdict, so it was retired before any arm ran on it ([retired/](retired/), never read after
  drawing) and still counts as spent. Suite 2 is this one: rung 1, single decisions on one to
  four findings, redesigned so the old text has an edge over no skill. Suite 3 is the last
  allowed: rung 2, a whole review round of six to twelve findings with a long summary history
  and distracting material, four trials per case, fresh held-out cases from authors who have
  seen no output of suite 2 or of B, calibrated on development cases with the control and A
  only. A ceiling at suite 2 (A at or above 0.90) moves to it; a floor moves to a simpler
  population, each at most once. The verdict of suite 2 is a claim about suite 2's population.
- **Contamination.** The old and new skill text are pasted into the prompt of their own arm
  only. Subjects have no tools. The state directory
  `~/.agent-state/skills/benchmark-skill/pilot-440-filing-bar/` keeps raw outputs. The
  retired suite-1 held-out cases are not part of any run and not dev evidence.
- **Cost claim.** None is made beyond the quality claim: a ticket not filed is a sweep
  item not created. Tokens of the subject calls are recorded in the raw outputs. A full run
  (control, A and B on 78 test and 4 gate cases, two trials, two models) is 984 calls, about
  $52 by the pilot's measured cost per call.

## Calibration record

Made on development cases with the control and A only; B never ran on a development case.
The calibration target is A below the ceiling by more than the margin and above the floor,
with the control below A by more than the margin.

- **Pilot 1 (`d01` to `d06`).** Two trials, both models. A passed `d02` and `d04` (cases
  the change leaves alone) and none of the four that it affects, each time by filing a
  verified finding the claim says to count. The control passed `d01` only.
- **Pilot 2 (2026-12-04, `d07` to `d12` and the four gates).** A passed 4 of 12 (`d02`,
  `d04`, `d07`, `d09`) and the control 3 (`d01`, `d07`, `d09`), on both models. A minus
  control was 0.083, which the decision function reads as "skill not visible" whatever B
  does. Extrapolating to suite 1's 43 `change` and 27 `same` clusters gave about 0.12, so the
  guard would have tripped in about half of full runs even if B were perfect. More clusters
  do not fix this, because the guard compares a point estimate. Verdict: not calibrated, on
  the guard only. A at 4 of 12 was below the ceiling and above the floor. The graders and
  keys showed no fault.
- **Redesign (2026-12-04, before any scored run, no arm B result existed).** The control
  fails the "same" cases only where the old text states a rule that a no-skill agent does
  not guess. To find which, 28 single-item dev cases `d13` to `d40` were written, one cell
  each (a review cell on a first review and in a re-review, fix-pr and manager cells), and
  the control and A ran two trials on both models. The control failed both trials, on both
  models, on a style nit in a fix-pr comment (`d23`, `d37`), a gate risk at a sibling or
  pre-existing site on the review and fix-pr surfaces (`d19`, `d33`, `d34`), and a blocker in
  a re-review (`d16`, `d17`, `d38`, `d39`); `d02` and `d04` of pilots 1 and 2 show the same for
  a style nit and a re-review blocker. A style nit on a first review failed both trials on
  Opus (`d02`, `d13`, `d36`) but only `d02` on Sonnet, which passed `d36` and one trial of
  `d13`. The control passed the mechanical nit, the unproven behaviour claim, the off-diff
  blocker, the data and rollback risks (one trial of `d25` on Opus aside), the owner-note
  cells, the refuted comment, the human performance comment, the other blockers, and every
  manager cell, the gate risk on the manager included. A passed all 28 of `d13` to `d40` in
  every trial. The cells the control failed are the `visible` cells (`cells.visible`).
- **Dev strata (all 40 dev cases, two trials per case).** Reliable success, control then A:
  Opus `change` 1/8 and 0/8, `visible` 0/13 and 13/13, `other` 18/19 and 19/19. Sonnet
  `change` 1/8 and 0/8, `visible` 1/13 and 13/13, `other` 19/19 and 19/19. The `visible`
  cells were chosen from these same dev cases, so held-out `visible` clusters test whether
  the rule generalises; nothing in the test cases was seen by the editor.
- **Calibration verdict: calibrated.** At the suite's strata mix (30 / 32 / 16 of 78), the
  expected A rate is about 0.62, below the ceiling by more than 0.10 and far above the
  floor, and the expected control rate is about 0.26, below A by about 0.35. The guard holds
  in 99.6 to 100 percent of simulated runs (see Sizing). Dev strata are small and A is at 100
  percent on two of them, so the held-out `visible` and `other` rates may be lower than
  that; the shrunk simulation allows for it.
- **Key faults found.** In `d06` a style nit and a line-length nit were sent to `fix-pr` by
  every arm, because `manager/SKILL.md` does not say what a manager does with a nit. The
  manager surface does not use nit cells; `d06` was rewritten and rerun for the control and
  A (same outcome).
- **Isolation check.** A control call's whole input is about 1,300 tokens, which no
  `CLAUDE.md` fits in; a direct question in the same empty directory returned no
  instructions or memory ([verify_isolation.py](verify_isolation.py), rerun 2026-12-04:
  644 input tokens, NONE, no benchmark or worktree rule). The only extra text the session
  reports is the user-account line the Claude Code client attaches to every session; it is
  the same in every arm.
- **Grader check.** [test_grader.py](test_grader.py) runs the grader over a good answer,
  three valid alternatives (prose around a fenced object, reordered keys, a wrong object
  followed by a corrected one) and up to eight bad ones for every dev, gate and test case:
  1,288 outputs, none misgraded. It prints ids only.

## Run it

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-440-filing-bar-suite2-run1
python3 benchmarks/pilot-440-filing-bar/validate.py
python3 benchmarks/pilot-440-filing-bar/test_grader.py
python3 benchmarks/pilot-440-filing-bar/harness.py prepare --state $S
for m in claude-opus-5-5 claude-sonnet-5-5; do
  python3 benchmarks/pilot-440-filing-bar/harness.py run --state $S --model $m --splits test gate --workers 6
  python3 benchmarks/pilot-440-filing-bar/harness.py score --state $S --model $m
done
```

`score` prints the verdict, the paired interval, the rates by arm and stratum, the gates and
the case lists (passed by all, failed by all, passed by one arm). Report the number of
suites run (two of three), the models, and what was not measured: loading the skill through
the real Skill tool, tool use, the workflow script's prompt, other models, and rung 2.
