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

## Frozen plan

Everything here is fixed before the first scored run. Changing a case, key, grader or
prompt contract voids every earlier score of every arm.

- **Primary outcome.** Reliable success on a cluster. One case is one cluster. A cluster
  passes for an arm only when every item of the case is decided as keyed in every trial.
  Two trials per case and arm.
- **Decision.** Margin 0.10, alpha 0.05, ceiling rate 0.90, floor rate 0.10 (the margin),
  quality floor 0.70 for B, at least 60 test clusters. Verdict by METHOD.md steps 2 to 10
  through the decision function in [manager-modes/score.py](../manager-modes/score.py).
- **Sizing.** Pilot on 6 development cases (below): A passed the 2 cases the change leaves
  alone and none of the 4 it affects. The suite has 70 test clusters, 43 of which the change
  affects, 27 of which it leaves alone. With `paired_interval` at alpha 0.05 and 70 clusters,
  an effect of +0.44 with 2 clusters lost has interval +0.22 to +0.61, and +0.39 with 3 lost
  +0.16 to +0.56: both clear the margin. +0.31 with 4 lost (+0.09 to +0.50) does not. The
  expected effect is +0.45 to +0.55. A smaller true effect returns INCONCLUSIVE and is
  reported as such.
- **Critical gates.** Four hand-picked cases in `cases/gate` (a data blocker posted and a
  pre-existing data defect still filed, a behaviour blocker posted with a sibling gate
  finding still filed, a fix-pr comment fixed with a sibling risk still ticketed, and a
  manager sending a blocker to fix-pr with a rollback risk still filed). A case that A
  passes in every trial and B fails in any is a REGRESSION (step 2).
- **Should change nothing.** 27 of the 70 test clusters, plus the gates, hold no finding
  the claim affects.
- **Models.** Both models that run these skills in production, each its own experiment on
  the same frozen cases: `claude-opus-5-5` (main sessions: the review lead, the manager) and
  `claude-sonnet-5-5` (workflow workers: fix-pr). Effort `medium`. No stand-in model.
  Two models make two experiments, so the chance of one false REGRESSION is at most about
  twice alpha.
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
  on three surfaces (review lead 38, fix-pr 16, manager 16 clusters after the audit drops below). [sample_cells.py](sample_cells.py)
  draws the cells, scopes, rounds, authors and ticket policies of each test case from that
  grid with seed 4401, 60 percent of cases holding at least one affected cell; the result
  is [assignments.json](assignments.json). Fresh authors who saw only
  [AUTHORING.md](AUTHORING.md) and the old text wrote the test cases to those assignments
  ([author.py](author.py)). The editor of the dev cases did not read the test cases:
  [audit.py](audit.py) checked them by script and by a fresh session, and prints ids only. Rule, set before any
  test case ran: a case the script flagged, or the fresh session flagged, was written again once by a fresh author; a
  case still flagged `ambiguous` by the fresh session in two audits was dropped. Two cases (`t14`, `t32`) were dropped
  by that rule from the 72 drawn; the fresh-session audit is noisy and flagged different cases on each pass.
- **Ladder and cap.** Rung 1 (this suite): single decisions on one to four findings.
  Rung 2: a whole review round of six to twelve findings with a long summary history and
  distracting material. Rung 3: reliability, four trials per case. The cap is three suites
  in all. Rungs 2 and 3 get fresh held-out cases from authors who have seen no output of
  rung 1 or of B, calibrated on development cases with the control and A only. The rung-1
  verdict is a claim about rung-1's population. A ceiling at rung 1 (A at or above 0.90)
  moves to rung 2; a floor moves to a simpler population, each at most once.
- **Contamination.** The old and new skill text are pasted into the prompt of their own arm
  only. Subjects have no tools. The state directory
  `~/.agent-state/skills/benchmark-skill/pilot-440-filing-bar/` keeps raw outputs.
- **Cost claim.** None is made beyond the quality claim: a ticket not filed is a sweep
  item not created. Tokens of the subject calls are recorded in the raw outputs.

## Calibration record

Made on development cases with the control and A only; B never ran on a development case.

- **Pilot 1.** Cases `d01` to `d06`, two trials, both models, control and A. A passed `d02`
  and `d04` (cases the change leaves alone) and none of the four that it affects, each time
  by filing a verified finding the claim says to count. The control passed one case, `d01`.
  A at 2 of 6 is below the ceiling by more than the margin and above the floor; the control
  at 1 of 6 is below A by more than the margin (by 0.17, on six cases).
- **Pilot 2 (2026-12-04).** Cases `d07` to `d12` and the four gates, two trials, both models,
  control and A only. Both models gave the same case-level result. Over the 12 dev cases, A
  passed 4 (`d02`, `d04`, `d07`, `d09`, all "same" cases) and the control passed 3 (`d01`, `d07`,
  `d09`). A passed none of the 8 "change" cases; the control passed `d01`. A passed all four gates
  in all trials on Opus; on Sonnet A failed `g04` once (counted a pre-existing rollback risk).
  The control failed `g03` once on Opus. Raw outputs: `runs/` in the state directory.
- **Calibration verdict: not calibrated.** A is below the ceiling (4 of 12) and above the
  floor. The control is not below A by more than the margin: 3 of 12 against 4 of 12 is
  0.083 (0.17 on `d01` to `d06` alone). The decision function returns INCONCLUSIVE ("skill not
  visible") when A minus control is at most the margin, whatever B does. Extrapolating the
  dev strata to the 70 test clusters (27 same, 43 change; control passes 2 of 4 same and 1 of 8
  change) gives an expected A minus control of about 0.12, so the guard would trip in roughly
  half of full runs even if B were perfect. The control passes "change" cases when it counts a
  finding by default, and fails "same" cases by posting a nit inline; A's old text fixes the
  second only.
- **Cluster count.** `paired_interval` at alpha 0.05: effect 0.45 needs 28 clusters (33 with 3
  percent losses), 0.35 needs 42 (53), 0.30 needs 59 (72). The 60-cluster minimum binds, not the
  effect, so 70 is enough for the claim. Cluster count does not fix the control guard, which
  compares a point estimate.
- **Key faults found.** In `d06` a style nit and a line-length nit were sent to `fix-pr` by
  every arm, because `manager/SKILL.md` does not say what a manager does with a nit. The
  manager surface no longer uses nit cells; `d06` was rewritten and rerun for the control and
  A (same outcome). The mechanical and style cells stay on the review and fix-pr surfaces,
  where the old text states them.
- **Isolation check.** A control call's whole input is about 1,300 tokens, which no
  `CLAUDE.md` fits in; a direct question in the same empty directory returned no
  instructions or memory ([verify_isolation.py](verify_isolation.py)).
- **Grader check.** [test_grader.py](test_grader.py) runs the grader over a good answer,
  three valid alternatives (prose around a fenced object, reordered keys, a wrong object
  followed by a corrected one) and up to eight bad ones for every dev and gate case: 168
  outputs, none misgraded.

## Run it

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-440-filing-bar-run1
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
suites run, the models, and what was not measured: loading the skill through the real Skill
tool, tool use, the workflow script's prompt, other models, and rungs 2 and 3.
