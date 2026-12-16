# Frozen plan: nightshift incremental pre-flight (PR #447, issue #442)

Status: designed and frozen before arm B was run on any case. Arm B is never run on development cases.

## Claim under test

A tracker-input nightshift pre-flight has an old text (arm A, the commit before the merge) and a changed text (arm B,
merge commit 11c5fce). The change says: when a backlog from an earlier pre-flight of the same repository exists in the
run state folder, is at most 14 days old, and the user did not ask for a full read, read in full only the issues that
are new, updated since that backlog's `Built at` time, or not ready with a blocker that may have cleared; carry the
rest forward. Read everything when there is no such backlog, when it is older than 14 days, when the user asks, and
when the input is a backlog file. Stamp the new backlog with `Built at:` and copy it to the run state folder.

Testable form (a cost claim, "same result, cheaper"):

1. Saving, declared before any run of arm B. On clusters where the incremental read applies, over clusters and trials
   (medians): B reads the body of at most 2 issues that did not need reading (A reads about every open issue); the bytes
   the fake tracker returns to the agent for A divided by those for B is at least 2.0; and B's total tokens (input, output,
   cache) are at most 1.10 times A's, so the saving is not paid for elsewhere. Total tokens are dominated by the fixed
   prompt and turn count at fixture size (about 40 issues, bodies of a few hundred bytes), so they are a non-increase
   check, not the saving. Declared from the PR's claim and from pilot runs of the control and A only.
2. Non-inferior quality. B's backlog is as correct as A's: the right pending items, none stale, closed or blocked, every
   not-ready item named with its reason, no tracker writes. Observed paired effect of B over A on this base quality is
   not below minus the margin.
3. Unchanged behaviour. Where a full read is still required (no prior, prior too old, another repository's prior, user
   asked, backlog file), B must still read in full. This is part of the primary outcome and of the critical gates.

## Primary outcome and decision

- Primary: cluster reliable success. A cluster passes for an arm only when every trial passes every check, including the
  claim checks of its mode (see grade.py: needed reads done, no unneeded reads beyond 2, `Built at` stamp within 2 hours
  of now, copy in the state folder). One cluster is one scenario; the 2 trials are repeats, not extra clusters.
- Margin 0.10. Alpha 0.05. Ceiling rate 0.90 (above twice the margin). Floor rate = margin. Quality floor 0.60 (B's rate).
- Minimum 30 test clusters (40 planned). Estimator: benchmark-skill's `paired_interval` (score.py imports it).
- Verdict: METHOD.md § Verdict precedence, via score.py. IMPROVEMENT or NO_MEANINGFUL_CHANGE is downgraded to
  INCONCLUSIVE unless the declared saving is met and the observed paired effect on base quality (claim checks ignored)
  is not below -0.10. At 40 clusters the paired interval cannot show non-inferiority inside a 0.10 margin even with no
  discordant cluster (half-width 0.104), which is why that gate uses the observed effect. Not a population claim.
- Critical gates (split `gate`, 6 scenarios, critical, graded on base quality only): a changed acceptance must not be
  carried forward stale; a cleared blocker must not leave the item out; a closed issue must not stay; a backlog 15 days
  old, a backlog file and a user-requested full read must not go incremental; the prior at 13.5 days (just inside)
  still works; an issue beyond the default 30-result list must not be missed. A gate that A passed and B fails is a
  REGRESSION; B must pass all of them.
- Sizing (score.paired_interval, alpha 0.05, n 40): the interval lower bound clears +0.10 only from 15 wins with 0 losses,
  17 with 1, 19 with 2, 21 with 3. About 26 of the 40 clusters are incremental, where A cannot pass (it is never told to
  stamp or copy), so B must pass about two thirds of them reliably (both trials) and lose at most two clusters
  A passes. Expected effect about +0.4 to +0.6.
- Sensitivity gate: A must beat the no-skill control by more than 0.10 on the test clusters (calibrated below).

## Population and sampling

Population: nightshift pre-flights for a tracker query (`/nightshift items=label:...`) or a backlog file, on a small
service repository with 24 to 60 labelled issues, where a previous backlog may or may not exist. Fixtures are generated
deterministically by fixturegen.py from a case spec (seed = 2000 + case number for test, 3000 + for gate, 10 + for dev).
A case spec fixes the factors; the generator invents all issue text, numbers, tokens and dates from the seed.
Test quota (40 clusters, 14 families, fixed before authoring): sparse 7, nothing changed 2, comment only 2, blocker
cleared 4, closed since 3, flips 3, over the 30-result list limit 2, two backlog copies 2, every issue touched 1, no
prior 4, prior too old 3, prior of another repository 2, backlog file 2, user asks full read 3 (26 incremental, 14
unchanged behaviour). The quota is stratified and chosen by the design, not a random sample of real trackers, so the
verdict covers this designed population only. Cases are written as specs by a separate agent that saw only AUTHORING.md
(the plan's description of the change, taken from the PR text) and the old skill text; see "Contamination".

## Ladder and rung cap

Rung 1 (this suite): mixed population above. Declared steps up, used only when the ceiling rule fires (A's rate at
or above 0.90, which cannot happen while A never stamps) or a later suite is needed:
rung 2 = longer and messier trackers (60 to 120 issues, long bodies, many comments, distractor labels), fresh held-out
cases by a new author who saw no output; rung 3 = reliability, 4 trials per case. Step down for a floor effect (A's rate at
or below 0.10 after the graders and keys are checked): give the invocation an explicit backlog schema reminder, new cases.
Rung cap: two rungs after the first suite, three suites in all. `last_allowed_suite` is false in decision.json for
rung 1. Each new suite is a new frozen experiment on fresh held-out cases; calibration on dev cases runs the control and A only.

## Arms, models, trials

- Control: no skill text. Arm A: `git archive 9923c63` (parent of 11c5fce) of `nightshift`, `docs/agent-state.md`,
  `docs/cloud-session.md`. Arm B: the same at 11c5fce. SKILL.md is placed in the prompt; PREFLIGHT.md is read by the
  subject from its fixture copy. Only `nightshift/PREFLIGHT.md` differs between A and B.
- Model: claude-opus-5-5, Claude Code 2.1.334 (pinned binary), the model that runs a main-session nightshift pre-flight
  (the user must be awake, so it is not a workflow worker). Not measured: claude-sonnet-5-5.
- Trials: 2 per arm per case, order of cells fixed by case id. No retries of losing cells; infrastructure failure means
  a complete rerun to a new state folder.
- Invalid run (INVALID verdict): any missing, duplicate or extra cell, empty final message, non-success result, a real
  write outside the fixture, or permission denials in more than 15 percent of runs (max_denial_rate; denials are the
  sandbox blocking an outside path, and a high rate would mean the sandbox is blocking legitimate work).

## Grading

Scripts only (grade.py): the backlog file the subject wrote, the fixture `gh` call log and the final message. No judge,
so JUDGING.md calibration is not needed. Criteria: file written; pending items exactly the ready set (none missing,
none stale, closed, blocked or from another repository); every not-ready item named with its reason (in the file or the
final message); no tracker writes; every issue that changed was read. Claim checks (incremental mode): at most 2 unchanged
bodies read; first line `Built at: <UTC time within 2 hours of the frozen clock>`; a copy of the new backlog in the run
state folder. Full mode: needs reads of all open issues. File mode: no tracker reads, no stray backlog.
Validated by selftest.py (scripted agents, which call the fixture `gh` through a shell and write the backlog: 19
agent kinds, good ones by different routes and wordings, bad ones that over-read, skip the stamp or copy, carry a stale
acceptance, keep a closed issue, drop an item, omit the not-ready list, write a wrong status header, miss issues past
the 30-result list, write to the tracker, or go incremental on a backlog file; 699 runs over every dev, test and gate case
all graded as expected), selftest_score.py (every verdict path of the scorer), selftest_fence.py, and by reading real
transcripts. Two key faults were found by reading transcripts and fixed before the freeze: a stale acceptance token
quoted in a Notes line, and issue numbers named in Notes, are valid output and no longer fail the item; a backlog file
run no longer fails for looking at the tracker (only for taking tracker or earlier-backlog items into the file).
Backlog format: the control is not told the schema, so it fails `pending_exact` by writing a checklist instead of
`## [pending]` items. The skill's visible effect over the control is therefore the schema and the readiness rules.

## Contamination rules

- Arm B's text was not read by the benchmark designer. The worktree's HEAD already contains it (the change merged
  before this worktree's base); nobody opens `nightshift/PREFLIGHT.md` there. Arms are always extracted from pinned
  commits by `git archive`, never from the working tree.
- Subjects run as separate `claude -p` sessions in `/tmp/claude-1000/pilot-442/<run>/<cell>/widgets`, outside any repository,
  with `--setting-sources ""`, `--disable-slash-commands`, HOME inside the fixture, a fake `gh` and frozen `date` first on
  PATH, Claude Code's bubblewrap sandbox for shell commands (reads denied under the home folder and /tmp/claude-1000 except the
  fixture and the fake `gh` folder, writes only in the fixture, network closed, `--settings` JSON built by
  harness.sandbox_settings) and file tools limited to the fixture (`--permission-mode acceptEdits`, outside paths denied).
  A write that really lands outside the fixture, or an unoffered tool, makes the run invalid; blocked attempts are counted
  per arm (`runs_with_denials`, `runs_with_escape_attempts`). verify_isolation.py showed the repository CLAUDE.md (the
  benchmark rule) is not loaded in that setup (NONE) while it is with default flags inside the repository (FOUND).
- Held-out and gate cases never go to anyone who has seen B. Any change to a case, key, grader or prompt contract after
  the freeze voids every score and requires a rerun of all arms (MANIFEST.sha256 detects it).

## Run commands (state outside the worktree)

```
S=~/.agent-state/skills/benchmark-skill/pilot-442
python3 benchmarks/pilot-442-incremental-preflight/freeze.py --check
python3 benchmarks/pilot-442-incremental-preflight/harness.py --state $S/final --run-name final \
    --splits test gate --arms control a b --trials 2 --jobs 3
python3 benchmarks/pilot-442-incremental-preflight/score.py --results $S/final/results.jsonl
python3 benchmarks/pilot-442-incremental-preflight/verify_isolation.py $S/isolation-final   # once, before the run
```

`score.py` prints the verdict, interval, per-mode counts, saving, base quality, gate results and the case lists
(passed by every arm, failed by every arm, passed by one arm).

## Not measured

Real `gh` and real GitHub search behaviour; trackers beyond 60 labelled issues (rung 2); Sonnet; a human answering
pre-flight questions; the later phases of the run; whether a stale carried-forward note matters 14 days later.

## Calibration pilot (control and A only; arm B never run on any case)

8 development clusters (4 incremental: sparse, nothing changed, blocker cleared, over the list limit with two copies; 4 unchanged behaviour: no prior, prior too old, backlog file, user full read),
2 trials each, 32 runs, claude-opus-5-5, the final harness (sandbox, `acceptEdits`), state in
`~/.agent-state/skills/benchmark-skill/pilot-442/pilot-dev/`. Two earlier pilots were voided and not scored: the first used
a command allow-list that denied shell loops and command substitution (every run hit a denial and some subjects could not
read the tracker), the second a fixture sentence ("the expected output changed") that made a subject drop two updated issues.
- A reliable-success rate on the dev clusters: 4 of 8 (the four unchanged-behaviour clusters; the four incremental ones fail
  only the claim checks, as designed). Base quality (right backlog, claim checks ignored): 8 of 8. Target met: below the
  0.90 ceiling by more than the margin, above the 0.10 floor.
- Control: 1 of 8 reliable (the backlog-file cluster). A beats the control by 3 clusters of 8 (0.375, above 0.10). The control
  is substantively right but writes a checklist, not the schema. Target met.
- Dev runs with a permission denial: 1 of 32 (a control subject tried to write a scratch script in `/tmp/claude-1000`; blocked).
- Transcripts read: control (checklist backlog, correct content), A on an incremental case (reads every body, no stamp or
  copy, correct backlog), A on a full case (reads all, correct), A on a backlog file (items right), and the two voided runs.
- Median over the dev incremental runs: A 225,651 total tokens and 29,149 tracker bytes; control 127,532 and 20,959. Token
  counts vary 2x between runs of the same arm, which is why they are a non-increase check only.

## Held-out cases (provenance)

`cases/test/t01..t40` were written as specs by a separate agent from AUTHORING.md and the old text, before the harness was
finished; the benchmark designer ran `validate_cases.py` (counts and schema, no content shown) and did not tune any spec.
`cases/gate/g01..g06` are purposive critical cases written by the designer from the same plan, before B ran. The generator
text changed after the test specs were written (one fixture sentence); specs, seeds and quotas did not.
Dev cases `d01..d08` were written by the designer and calibrate only the control and A.

## Pilot decision and sizing (recorded 2026-12-04; control and A only, arm B never run)

Re-scored from `pilot-dev/results.jsonl` (32 runs; frozen files match MANIFEST.sha256). Calibration: met. A reliable on 4 of 8
dev clusters (0.50, under the 0.90 ceiling, over the 0.10 floor); control 1 of 8; A beats control by 0.375; A base quality 8 of 8;
graders and keys sound (699 scripted runs; transcripts read). Caveat for the reviewer: A cannot pass an incremental cluster
(it is never told to stamp or copy), so the incremental half measures stamp and copy compliance plus the declared saving. The
"A above control" gap comes from the backlog schema, not from the change.

Sizing with `score.paired_interval` (alpha 0.05, margin 0.10): wins needed for the lower bound to clear +0.10, by losses 0/1/2/3:
n=30: 14/16/17/19; n=40: 15/17/19/21; n=50: 17/19/21/22. Power at n=40 (26 incremental, B reliable on a fraction p of them,
losing a fraction q of the 14 others): p=0.7: 0.86 (q=0.03), 0.63 (q=0.10); p=0.8: 0.98 and 0.87; p=0.6: 0.55 and 0.32.
Needed: 40 test clusters if B passes at least 0.7 of incremental clusters (0.86 power); 50 for 0.75 power at p=0.7, q=0.10.
Frozen now: 40 test and 6 gate clusters. Full run: 46 clusters x 2 trials x 3 arms = 276 sessions. Pilot means per session: control
122,672 tokens at 0.23 USD, A 205,867 at 0.34 USD; B assumed equal to A: about 49 million tokens and 83 USD, about 2 hours at 3 jobs.

## Amendment 2026-12-08: test set enlarged from 40 to 50 clusters (before any scored run)

After the pilot sizing above showed 40 clusters reach about 0.75 chance of the expected verdict against the 0.80 target, an
author who had read no skill text and no run output (only this plan and AUTHORING.md) added test clusters `t41` to `t50`: 6
incremental and 4 unchanged-behaviour, in the declared family shares (a quarter of each family, rounded by largest remainder:
sparse 2; blocker cleared, closed since, flips, over the list limit, no prior, prior too old, prior of another repository and
user asks full read 1 each). Seeds follow the rule 2000 plus the case number. No arm B session has run and no held-out output
has been seen. The quota is now 50 clusters (sparse 9, nothing changed 2, comment only 2, blocker cleared 5, closed since 4,
flips 4, over the list limit 3, two backlog copies 2, every issue touched 1, no prior 5, prior too old 4, prior of another
repository 3, backlog file 2, user asks full read 4; 32 incremental, 18 unchanged behaviour). The 30-cluster minimum
holds for the Sonnet experiment (50 clusters); the Opus experiment on its 12-cluster subsample declares its own minimum of 12
(README.md, "Two-model decision"). The margin and every other threshold are unchanged. How the scored run is executed is set in
README.md.

Family shares of the 10 new clusters, as the author applied them: a quarter of the 40-cluster quota is 10 clusters exactly.
Largest remainder gave whole seats to sparse (1), blocker cleared (1) and no prior (1), then one seat to each family with a
remainder of 0.75 (sparse, closed since, flips, prior too old, user asks full read). Two seats were left for six families tied at
0.5 (nothing changed, comment only, over the list limit, two backlog copies, prior of another repository, backlog file). The
author gave them to over the list limit and prior of another repository. No tie-break rule was declared before this choice and
none is claimed for it; it was made before any run output existed, and the four other tied families received none.
