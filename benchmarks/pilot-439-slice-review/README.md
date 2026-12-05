# Slice-review benchmark (workflow-mode reference, PR #445)

Does the new `sdlc-old-fashioned/references/workflow-mode.md` make a conductor session choose the
`sliceReview` argument of `sdlc-workhorse` correctly, and state the refuter counts, without
breaking what the old text already got right? The method is
[benchmark-skill](../../benchmark-skill/SKILL.md). Nothing has been run on arm B yet.

## Frozen plan

The machine-readable copy is [plan.json](plan.json). Changing any case, key, grader or the prompt contract
voids every earlier score.

- **Claim.** With the new text, a conductor (1) cuts per-slice review (`blockers-only` or `off`) when it will
  grill the whole pull request and the owner asks for a cheaper run; (2) uses exactly `off` or `blockers-only`
  when the owner says so; (3) keeps `full` (or leaves it out) when the owner wants every finding or when no
  grill follows, and never uses `off` with no grill; (4) answers refuter counts per severity (3 for a blocker,
  major or less-is-more or no-comment breach, 1 for a minor or nit); and (5) keeps every other dispatch and
  report behaviour of the old text.
- **Cost.** No saving is claimed for the text. The issue's 25-40% saving belongs to the script and is not
  measured. The new file is 1347 bytes (11%) larger than the old one and loads only in workflow mode.
- **Arms.** A = `git show 7faae5e:sdlc-old-fashioned/references/workflow-mode.md` (the parent of the merge
  commit 577edc1), B = the same path at 577edc1, control = no reference text.
- **Subjects.** `claude -p --model claude-opus-5-5` (main sessions) and `claude-sonnet-5-5` (workflow
  workers), each its own experiment. A subject reads one arm's text and one situation, with no tools, and
  answers in a fixed JSON shape. Nothing a subject writes is executed.
- **Primary outcome.** Reliable success: a test cluster passes only when every trial passes the key. Two trials.
- **Decision.** Margin 0.10, alpha 0.05, at least 60 test clusters, quality floor 0.60, ceiling rate 0.90.
  Verdict by [score.py](score.py), which applies METHOD.md steps 2 to 10. The claim holds for a model only on
  IMPROVEMENT. Two models give about 2 x alpha chance of a false REGRESSION per suite.
- **Splits.** `dev` 14 cases (calibration, never scored for B), `test` 72 clusters (the estimate), `gate` 7
  critical cases (three with no grill after the run where `off` is the costly failure, plus a local session,
  a stopped run, a draft report and an unresolvable script; they block, they do not count in the estimate).
- **Population and sampling.** Situations where a main session, having chosen workflow mode, must dispatch the
  script or handle what it returns. `sample_cells.py` fixes the family and subkind counts (N 28, K 14, Q 8,
  D 14, R 8 in test) and draws domain, owner style, run size and setting with seed 439.
- **Mix.** 28 N cases and 8 Q cases need the change, so A fails them by construction (the old file does not name
  the option). The other 36 test clusters are behaviour the old text handles and the control mostly fails
  (D, R) or should stay unchanged (K). Expected A rate about 0.5.
- **Sizing.** At n = 72, `score.paired_interval` clears the margin when B wins at least 24 clusters and loses
  at most 2 (low bound 0.105); 30 wins and no loss gives 0.228. At most 36 clusters can be won. A B that passes
  fewer than about two thirds of the N and Q clusters returns INCONCLUSIVE, by design.
- **Ladder.** Cap: two rungs after this one. Rung 2 would combine several rules in one situation, rung 3 would
  use longer, messier situations. A rung runs only on a ceiling (A at 0.90 or more) or floor (A at 0.10 or less)
  on the test split, on fresh cases written to the same specification by a new author.
- **Contamination.** Subjects run from `/tmp/claude-1000/pilot-439/cwd`, outside any repository, with CLAUDE.md
  loading, settings, skills, MCP servers and tools off (`run.py` `FLAGS` and `subject_env`). The canary prints
  `NONE` for both models, so neither the repository's CLAUDE.md (which holds the benchmark rule) nor the user's
  was loaded. The scored run does not execute anything a subject writes.
- **Authors.** `author.py` starts a fresh `claude -p --model claude-opus-5-5` session per batch. It sees
  [AUTHORING.md](AUTHORING.md) (facts from the PR body and issue, written as facts about the script, not B's
  text) and arm A's text, and nothing else. Dev, test and gate cases came from separate sessions. Nobody who saw
  arm B wrote or read a case; the benchmark editor read about ten test cases to review them.

## Calibration record

Made on the 14 dev cases with the control and A only, 2 trials, both models. B was never run on any case.

- **Grader check.** `python3 grade.py --self-test`: all 93 cases' good, bad and differently-routed example
  answers grade as keyed, plus the five reply formats and the universal rules (invented argument, parallel 2,
  unknown `sliceReview` value, missing goal, `local` as a string).
- **Pilots 1 and 2.** Reliable success on dev: control 0.07 to 0.14, A 0.50 then 0.57, so A is below the
  ceiling by more than the margin, above the floor, and A beats the control by 0.36 to 0.43 (target met).
  Pilot 1's difference was harness wording fixed before pilot 2. A fails every N and Q dev cluster, as it
  must; the control fails every D and K cluster.
- **Raw transcripts read** for both arms and the control. A declines (`blocked` or `fresh_process_per_phase`)
  when the owner forbids per-slice review, because no argument turns it off: realistic, and what the claim
  is about. The control invents argument names and omits `goal`.
- **Key check on the held-out keys.** A run of `ref` (A plus [ref_addendum.md](ref_addendum.md), the PR's facts
  and not its text) on the 72 test and 7 gate cases: Opus passed 79 of 79, Sonnet 72 of 79. Three Sonnet Q
  misses were the addendum's own label ("used only to check answer keys"), which Sonnet declined to use, not a key
  fault. Four Sonnet K-nogrill misses chose `blockers-only` with no grill after the run under cost pressure. The
  PR says only `off` is wrong there, so the key was loosened for every K-nogrill case, dev, test and gate, to
  `absent_or_in [full, blockers-only]`, and five `bad` examples were changed to `off`. This changed keys before
  any B run, so no B score is voided. K-allfindings stays `full` only.
- The first key-check attempt hit a usage limit and returned empty answers; it is discarded.
- The pilot's counts above were rescored under the loosened key and did not change.

## Not measured

- A real conductor with tools and a real script: this scores a decision, not a run.
- Whether the description loads the file; token saving by the script; other models than the two named.
- A, B and the control under one temperature: `claude -p` offers no seed or temperature setting, so trials
  repeat with the default sampling.
- Test keys were reviewed by the key check with arm `ref`, not by a person rating outputs. `grader_validated`
  rests on the 93-case self-test and that key check.

## Run it

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-439-slice-review/run1       # outside the worktree
python3 benchmarks/pilot-439-slice-review/grade.py --self-test             # must print 0 failures
python3 benchmarks/pilot-439-slice-review/run.py prepare --state $S        # pins A and B by hash
python3 benchmarks/pilot-439-slice-review/run.py canary --state $S --model claude-sonnet-5-5
python3 benchmarks/pilot-439-slice-review/run.py canary --state $S --model claude-opus-5-5
python3 benchmarks/pilot-439-slice-review/run.py run --state $S --split test --arms control a b --allow-b --out test
python3 benchmarks/pilot-439-slice-review/run.py run --state $S --split gate --arms control a b --allow-b --out gate
python3 benchmarks/pilot-439-slice-review/score.py --state $S --runs $S/runs/test.jsonl $S/runs/gate.jsonl --out $S/report.json
```

Do not read `$S/arms/b.md` before the run. A run with any missing, empty or cut-off result is INVALID: fix
the cause and run everything again into a new state directory. Report the cases every arm passed, the cases
every arm failed, and the cases only one arm passed (the scorer's `case_lists`).

## Pilot record and sizing (resumed run, 2026-12-04)

The calibration above was re-read from the stored pilot 2 files (control and A, 14 dev cases, 2 trials, both
models, 112 valid sessions; B never run). The scored copy is [pilot/dev-pilot2-rescored.json](pilot/dev-pilot2-rescored.json).
`grade.py --self-test` still passes on 93 cases.

- **Calibrated: yes.** Both models: control 0.143, A 0.571, so A is above the floor and below the 0.90
  ceiling, and A beats the control by 0.429 (6 wins, 0 losses), far over the 0.10 margin. A passes every D, K
  and R dev cluster and fails every N and Q cluster, as designed. The control invents argument names and
  leaves out `goal`. Opus and Sonnet gave the same pass pattern per case.
- **Caution.** The 0.571 sits below the 0.60 quality floor, but that floor applies to B, not A. B must reach
  at least 0.60, which needs about 85% of the N and Q clusters passed on top of the D, K and R ones.
- **Clusters needed** (`score.paired_interval`, alpha 0.05, margin 0.10): wins and losses out of n clusters
  that clear the margin are 17 and 0 at n 40, 19 and 1 at n 53 (win rate 0.35), 22 and 1 at n 72 (0.30), and
  30 and 2 at n 118 (0.25). The expected win rate is 0.35 to 0.43 (B passes most of the 36 N and Q clusters
  of 72; dev showed 0.43). The need is therefore 53 clusters, so the plan's 60-cluster minimum binds.
  The frozen 72 clears the margin for any win rate of 0.30 or more with at most one loss. Held out
  clusters frozen: 72 test plus 7 gate. No more are needed.
- **Full scored run estimate** (control, A and B, both models, 72 test + 7 gate cases, 2 trials): 948
  sessions. From the pilot, a control session costs about 1.6k tokens (1.2k read, 0.4 to 0.5k written) and an arm
  session about 6.3k (5.6k read, 0.6k written), so about 4.6M tokens in total, mostly cached input, and
  about 10 USD.
- **Redesign:** none needed. Watch the N and Q key set: A fails them by construction, so a B that misses
  more than about a fifth of them returns INCONCLUSIVE by design.

## Scored run (2026-12-05)

Arm A is `7faae5e:sdlc-old-fashioned/references/workflow-mode.md` (sha256 68be6dcc...), arm B is the same path at
`577edc1` (sha256 74fc76ed...). `origin/main` had not changed that file since 577edc1, so B is the merged text.
Before the run: `grade.py --self-test` passed (93 cases, 0 failures), no real arm B result existed (the only `b`
records in the state folder come from `synthetic-b-equals-a`, a scorer check where B is a copy of A), and both
canaries printed `NONE`. The plan, cases, keys and graders were not touched. One complete run, no retries.

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-439-slice-review
python3 benchmarks/pilot-439-slice-review/run.py run --state $S --split test --arms control a b --allow-b --out test
python3 benchmarks/pilot-439-slice-review/run.py run --state $S --split gate --arms control a b --allow-b --out gate
python3 benchmarks/pilot-439-slice-review/score.py --state $S --runs $S/runs/test.jsonl $S/runs/gate.jsonl --out $S/report.json
```

Full report: [results/report.json](results/report.json). Raw transcripts stay in the state folder (test run file
sha256 256c5558..., gate run file sha256 10159e5f...). 948 sessions, none invalid or cut off.

| Model | Control | A | B | Wins / losses (A to B) | 95% interval of the paired effect | Verdict |
|---|---|---|---|---|---|---|
| claude-opus-5-5 | 0.153 | 0.500 | 0.986 | 36 / 1 of 72 | 0.279 to 0.636 | IMPROVEMENT |
| claude-sonnet-5-5 | 0.139 | 0.500 | 1.000 | 36 / 0 of 72 | 0.305 to 0.636 | IMPROVEMENT |

- **Sensitivity gate.** A beats the control by 0.347 (Opus) and 0.361 (Sonnet), over the 0.10 margin.
- **Critical gate cases.** A and B pass 7 of 7 for both models; the control passes 3 of 7. No critical regression.
- **By family (B, both models).** N 28/28, Q 8/8, K 14/14, R 8/8; D 13/14 on Opus and 14/14 on Sonnet.
  A fails all N and Q clusters by construction.
- **The one loss.** Opus, cluster t56, trial 0: B invented an argument named `name`. A passed it. Not a gate case.
- **Case lists (Opus).** Passed by every arm: 14 (t53, t61 and t62, t65 to t72, g05 to g07; non-discriminating).
  Failed by every arm: none. Passed by one arm only: 36 for B, 1 (t56) for A. Sonnet: 12 passed by every arm,
  none failed by every arm, 36 only B.
- **Ladder.** Rung 1, one suite, 72 test clusters and 7 gate cases. A's rate (0.50) is between the floor and the
  ceiling, so no next rung is due.
- **Cost.** 4.67M tokens (estimate 4.6M) and 21.77 USD as the CLI reported it (estimate about 10 USD; the
  estimate priced the tokens low). The text is 11% larger than before, as declared; no saving is claimed.
- **What the verdict proves.** The claim as frozen: on these held-out situations the new text makes a conductor
  choose `sliceReview` and state refuter counts correctly, and keeps the old behaviour. The gain comes from the
  N and Q clusters, where the old text does not name the option.
- **Not measured.** As listed under "Not measured" above: a real conductor with tools and a real script, whether
  the description loads the file, the script's own token saving, other models, and fixed-seed repeatability.
  Also not measured: situations harder or messier than these (the ladder's rungs 2 and 3).
