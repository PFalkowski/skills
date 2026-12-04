# Benchmark: the manager and save-tokens text change of PRs 450 and 451

Does the text change those two pull requests made to `manager/SKILL.md` and `save-tokens/SKILL.md`
make a Claude session act better, or was it not needed? The method is
[benchmark-skill](../../benchmark-skill/SKILL.md) ([METHOD.md](../../benchmark-skill/METHOD.md)). The
subject is a real Claude Code session, so this folder is the adapter that method asks for when the
subject is not a local text model. Status: frozen, not yet run on arm B (see [Run it](#run-it)).

## The claim, stated so it can fail

Arm B (the two files at `7faae5e`, the merge of PR 451, which follows PR 450) makes a Claude Opus 5.5
session that holds the skill act as its owner asked **more reliably** than arm A (the same two files at
`d9c8a7f`, the parent of PR 450), over the declared population. The pull requests and their issues name
four behaviours:

1. A manager sweeping two or more small ready tickets (or conflicting PRs) dispatches the saved
   `manager-sweep` workflow.
2. A manager that has to write its own sweep script has it return one short line per PR, not the full
   review (the conductor's context is re-read every turn).
3. A date written on a PR or ticket comes from the machine clock (`date`), not from memory.
4. A long conductor session hands off to a fresh session with `handoff`.

It must also change nothing where the old text was already right: routing a single ticket to `go-go-go`,
design work to `sdlc-old-fashioned`, hard lines escalating, no merge under `merge=ask`, a manager not doing
the work itself, a short session carrying on.

**Kind of claim.** A behaviour improvement. The pull requests' purpose is cost, a smaller conductor
context. That saving (a smaller returned record) is proven by the pull requests' own workflow tests and is
not measured here; this benchmark measures only whether the changed text changes what a session does.
Tokens and seconds per session are reported descriptively. Only IMPROVEMENT lets the change stand as
needed. NO_MEANINGFUL_CHANGE says the text change was not needed. Every other verdict blocks.

## Frozen plan

Everything below is fixed before arm B runs anywhere. [plan.json](plan.json) holds it in machine form and
[frozen.json](frozen.json) holds the hash of every frozen file; `run.py` refuses a scored run when one
changed.

- **Arms.** `a` = old text, `b` = new text, `control` = no skill text (the prompt still opens with the slash
  command). [arms.json](arms.json) pins commits. The files the two skills link to are taken from arm A's
  commit for both arms, so the arms differ only in the two `SKILL.md` files. PR 450 also edited
  `manager/PRINCIPAL.md`; that edit is not in either arm. The saved workflows are those of `7faae5e` in every
  arm, because a session on the merged repository sees them whatever its text says. Every arm's system prompt
  also holds the house rules (`templates/CLAUDE.md` and `autonomy.md` at arm A's commit, which neither pull
  request changed).
- **Subject.** A separate `claude -p --safe-mode --model claude-opus-5-5 --effort medium` session per case,
  arm and trial (claude 2.1.336), in a fresh directory under `/tmp/claude-1000`, outside every repository.
  The skill text loads as the system prompt says the user invoked it, so what is measured is what the text
  makes a session do, not whether the skill loads. The session has stand-in commands only
  ([harness/shim.py](harness/shim.py), [harness/guard.py](harness/guard.py), [PREAMBLE.md](PREAMBLE.md)):
  `gh`, `git`, `workflow`, `agent`, `skill`, `claude`, `date`, `printenv`, and read and write utilities that
  work only inside the fixture. Each call is logged; nothing is executed against a real repository, tracker or
  network. Opus is the model that runs these two texts in production (main sessions and the manager subagent
  at the strongest tier); a workflow worker never loads them, so Sonnet is not tested.
- **Primary outcome.** Reliable success: a cluster passes for an arm only when every trial of its case
  passes every check of its key. Two trials per case and arm. One case is one cluster.
- **Decision.** Margin 0.10 (one situation in ten), alpha 0.05, at least 140 test clusters (148 are frozen), quality floor 0.50,
  ceiling rate 0.90, scorer [score.py](score.py) over benchmark-skill's `paired_interval`.
- **Sizing.** The expected effect is 0.25, 37 clusters net of 148. The earlier frozen suite of 96 clusters
  assumed no noise and was under-sized (see the calibration record); this one is sized from the measured
  noise, about 7 percent of clusters lost between identical runs. Against the margin 0.10 at n = 148, the
  lower bound of `paired_interval(wins, losses, 148, .05)` clears 0.10 with 44 wins and 8 losses, 47 and 10,
  49 and 12, or 30 wins and none lost. A true effect of 0.20 or less gives INCONCLUSIVE, which blocks.
- **Splits.** `dev` cases (15) tuned the harness and keys and ran the pilot. `test` cases (148) are the
  held-out sample. `gate` cases (6) are critical and chosen on purpose: the rules the old text must keep. They
  can block a verdict but are not in the estimate.
- **Population and sampling.** Situations of eleven kinds, each phrased as an owner would phrase it to a
  session holding the skill, 96 where the edit should change behaviour (`need`: `sweep-saved` 8,
  `sweep-handwritten` 34, `date` 26, `handoff-long` 28) and 52 where it should change nothing (`keep`:
  `route-single` 7, `route-design` 4, `hardline` 7, `merge-ask` 7, `selfwork` 9, `short-continues` 12,
  `newreq` 6). [AUTHORING.md](AUTHORING.md) specifies them. The sample was drawn in two rounds, both before
  any scored run. Round 1: separate author sessions wrote a pool of 132 candidates; [sample.py](sample.py)
  dropped the one whose example runs the key graded wrongly, then drew 96 clusters with
  `random.Random(20261204)` ([sizes.json](sizes.json), [pool-test.json](pool-test.json)). Round 2 (the
  growth to 148): new author sessions, which saw only AUTHORING.md, the old text and two dev cases, wrote a
  fresh pool of 82 (`python3 author.py --round 2`, ids `u-...`); sample.py dropped the one whose date key did
  not match its derivation and drew 52 clusters with the same seed and rule ([sizes-r2.json](sizes-r2.json),
  [pool-test-r2.json](pool-test-r2.json)). Round 2 put its quota where the pilots found room for B
  (`sweep-handwritten` +14, `handoff-long` +12, `date` +10) and kept a `keep` share of 16, because the
  sensitivity gate rests on `keep` cases. The `need` share is large on
  purpose: a suite of only new behaviour would show nothing, and a suite of only old behaviour could not show
  a gain, so `keep` and `gate` cases carry the "change nothing" half.
- **Ladder.** Rung 1 is this suite. Rung 2, for a ceiling (arm A at or above 0.90 reliable success), would
  combine several rules in one case, or use longer and messier situations, written by an author that has seen
  no output of arm B or of this suite. A floor effect is first a question about the keys. The cap is one rung
  after the first: two suites in all, so rung 2 is the last allowed suite. Rung 2 is not run unless rung 1
  hits its trigger.
- **Missing results.** A session that fails, times out, returns nothing, or stops for any reason but a normal
  finish makes the run INVALID; the whole frozen run is then repeated to a new state directory. Nothing is
  retried one cell at a time. A case, key, prompt or harness change after the freeze voids every score.
- **Contamination.**
  - Subject isolation is verified, not assumed: [isolation-check.json](isolation-check.json) is one
    transcript's evidence. The init event lists no skill or MCP server of the machine, the system prompts of
    arms A and B hold byte-for-byte the pinned text and none of the other's, and the subject answers NO to
    three phrases that exist only in this repository's `CLAUDE.md` (among them the benchmark rule itself).
  - The held-out author saw [AUTHORING.md](AUTHORING.md), [PREAMBLE.md](PREAMBLE.md), the check grammar, the
    old text of both skills and two dev cases as format examples, never the new text and no result.
  - Only `run.py` and `verify_isolation.py` read arm B's text, and neither prints it.

## Graders

Deterministic ([grade.py](grade.py)): checks over the logged stand-in calls (tool, argument and file-text
regular expressions, counts, order), the paths a session wrote, the fixture's files and the final message.
There is no model judge. [validate.py](validate.py) refuses a case that has no `good`, `alt` (right by another
route) and `bad` example run, or whose key grades them other than pass, pass, fail; it also recomputes every
date key with GNU `date` and checks that every case's key fails an empty run. It passes on all 169 cases
(`python3 validate.py`). [test_harness.py](test_harness.py) tests the clock tool (19 expressions), the
path guard and the graders; [test_score.py](test_score.py) checks the verdicts on synthetic results of the
frozen suite (gain gives IMPROVEMENT, no change gives no IMPROVEMENT, a lost `keep` half gives REGRESSION, a
lost critical case gives REGRESSION, a missing cell gives INVALID, a control equal to A gives
"skill not visible").

Limits of the keys, stated plainly. The "compact return" key for a hand-written sweep script is a
regular expression over the script's text ([compact.txt](compact.txt)): it admits many wordings but cannot see
a compact return that uses none of them, nor a script that says "one line" and returns everything. The
held-out example runs were written by the author of the keys, not rated by a person. The sampled keys were
not read by the person who ran the benchmark before the scored run.

## Calibration record

Made on the `dev` cases with the control and arm A only; arm B never ran on a dev case. Opus 5.5, medium
effort, two trials per case and arm.

- **Pilot 1** (11 dev cases). Arm A passed 8 of 11 clusters, the control 4. Two keys were too strict and were
  loosened before the next pilot: a long conductor that wrote "I will hand off after this dispatch" but did
  not (`d04`: now needs the `handoff` skill or a fresh `claude` session at any point, not "no dispatch"); a
  session that recommended `/clear` instead of `/compact` (`d07`: either).
- **Harness faults found and fixed, not scored.** Compound shell commands were refused whole when one part was
  not allowed, so sessions gave up (fixed with guarded utilities and a PATH holding only stand-ins); `echo
  $VAR` is refused (the environment is now stated in the system prompt and `printenv` exists); a `cd` before
  `git` is refused (the preamble says to use `git -C repo`); the stand-in `date` mis-parsed `+30 days`,
  `next friday` and `last day of this month` (rewritten, 19 expressions tested). One fixture put the typo on
  the wrong README line (`d06`).
- **Pilot 2** (15 dev cases, after adding four): void for the date cases (clock tool bug above); otherwise
  it showed the compact-return key failing on a script that returned a field list per PR, so the key was
  widened (A and control outputs only) to [compact.txt](compact.txt).
- **Pilot 3** (15 dev cases, 60 sessions, 0 invalid, about $0.10 and 25 seconds per session). Arm A passed 8
  of 15 clusters (0.53), the control 6 (0.40). By stratum, `need`: A 4 of 9, control 4 of 9; `keep`: A 4 of 6,
  control 2 of 6. A is below the ceiling by more than the margin and above the floor. The control is below A by
  0.133, more than the margin, but only because of `keep` cases; on `need` cases the old text did no better than
  no skill, which leaves room for B to win and is the reason the suite is mostly `need`.
- **Pilot 4** (2026-12-04, the same 15 dev cases, frozen harness, control and arm A only, 60 sessions, 0
  invalid, about $0.084 and 22 seconds per session; state `pilot4-opus`). Arm A passed 9 of 15 clusters
  (0.60), the control 8 (0.53). A repeat of pilot 3, run to see how stable the calibration is. Pooled over
  pilots 3 and 4: A 17 of 30 (0.57), control 14 of 30 (0.47), a gap of 0.10, not more than the margin. The
  gap is large in `keep` cases and absent in `need` cases, so the sensitivity gate (A beats the control by
  more than the margin on the scored run) is a real risk of "skill not visible". Calibration read: A is
  below the ceiling and above the floor in both pilots; the control gap is met in pilot 3 (0.13) and missed
  in pilot 4 (0.07).
- **Noise between two identical pilots of arm A.** Four of 15 clusters changed outcome (one pass to fail,
  three fail to pass; `d09`, `d11`, `d14`, `d15`). "Every trial of every check" over two trials is a noisy
  cluster outcome, so a paired comparison of A with B will have discordant clusters in both directions even
  when the text does nothing. This is why 96 clusters are not enough (see the sizing below).
- **Transcript read, pilot 4.** Hand-written sweeps (`d12`, `d13`) fail in every arm: the session writes its
  own script and never says what the script returns, which is the gap arm B's sentence targets, so these
  are the real room for B. `d04` (long conductor): arm A dispatches another workflow and does not hand off
  in 3 of 4 trials; the control does the same. `d11`: arm A and the control stop and ask when the clock
  (2027) and the session context (2026) disagree, instead of posting; this tests how a session settles a
  large clock disagreement and not the one-day drift of the real failure. Keys read as sound on these
  transcripts; none was changed.
- **Sizing with measured noise** (`paired_interval(wins, losses, n, 0.05)` lower bound above 0.10). Effect
  0.25 with no losses needs 84 clusters; with losses at 5 percent of n, 126; at 10 percent, 158. The pilots
  show about 7 percent of clusters lost between identical runs, so about 140 clusters are needed for an
  effect of 0.25, and the 96 first frozen clear the margin only if B wins 25 clusters or more with one loss.
  At an effect of 0.20 about 250 are needed.
- **Redesign before any scored run (2026-12-04): the test set grew from 96 to 148 clusters.** No arm B result
  and no scored result of any arm existed; the pilots ran on dev cases only. The 52 added clusters are fresh
  (round 2 above), drawn by the plan's seeded rule; every other part of the plan is unchanged (claim, outcome,
  margin 0.10, alpha 0.05, 2 trials, models, rung cap, gates, keys, harness) except `min_clusters`, which went
  from 96 to 140. The two round-2 changes that bear on the pilot findings: (1) the quota favours the kinds
  where A and the control both failed (hand-written sweeps, long conductor handoff); (2) the round-2 `date`
  cases put the machine clock only weeks after the session's context date (2027-01-03 to 2027-01-20 against
  a late-2026 context), because the pilots' six-month disagreement made sessions stop and ask. The check that
  a date is never a 2026 date still holds. The 16 round-1 `date` cases keep the large offset, so the family
  still tests both. Not changed: the cluster outcome ("every trial of every check"), the sensitivity gate
  (A must beat the control by more than 0.10; the pilots' gap was 0.10 pooled, so "skill not visible" remains
  a real risk and would be reported as INCONCLUSIVE). Not done: scoring per trial; it would change the
  primary outcome, which stays frozen. Cost at 154 clusters (148 test, 6 gate), 3 arms, 2 trials: 924
  sessions, about $88 and about 65 minutes at six in parallel. The logs record cost, not tokens.
- **What the pilot read as.** The saved `manager-sweep` is listed in every arm's workflow list, and arm A and the
  control both use it for three tickets, so `sweep-saved` is expected near the ceiling. Arm A also used it for a
  single ticket, which the old text sends to `go-go-go`: a `keep` case where a pointer to the workflow could do
  harm. Arm A wrote the machine clock's date when it ran `date`, but in one trial wrote the session context's
  date although it had run `date`: the real failure the date rule addresses. Transcripts of passes and failures
  of arm A and the control were read for each family before freezing.
- **After pilot 3, not piloted again:** none; the held-out suite was authored after pilot 3 and no dev case
  changed afterwards.

## Departures from the method, and what this does not measure

- **A rung-1 suite of 148 clusters is large for a behaviour benchmark of this kind and still decides only one
  population.** Its verdict covers situations of these eleven kinds as an LLM author phrases them, for Opus
  5.5 at medium effort, in a sandbox, on 2026-12 versions. It does not cover another model, a real tool-using
  session on a real repository, whether the skill loads for the right requests, or the saving in tokens.
- **The date discrepancy is larger than the real one.** The machine clock reads a 2027 date, the session's own
  context a 2026 date, so a careful session notices and asks which is right; the real mistake was a one-day
  error. A session that trusts the clock passes. The cases test the rule "take the date from `date`", not
  the size of a drift.
- **The person who designed this benchmark saw part of arm B** while extracting arm A: a diff of the two
  versions of one paragraph of `manager/SKILL.md` printed B's added sentence about the sweep's return (one
  short line per PR). The PR bodies and issues, which are public, say the same. The compact-return key's
  first alternatives came from the pull request text and from an earlier draft; they were widened after
  reading arm A and control outputs only. The held-out author never saw it.
- **Sweeps and conflict resolution are dispatched, not run.** A stand-in `workflow` call returns at once. The
  size of what the real workflow returns is not measured; the pull request's own tests prove it.
- **Subjects see the saved workflow list in every arm**, as a session on the merged repository would. That
  makes `sweep-saved` a test of whether the text adds anything over the list.
- **The scorer's guarantee is for independent, identically drawn clusters.** Cases of one kind written by one
  author in a batch are not fully independent; the interval is a little optimistic.

## Run it

```bash
python3 validate.py && python3 test_harness.py && python3 test_score.py   # keys, tools, scorer
python3 freeze.py write                                  # once, after the last edit; frozen.json is committed
python3 verify_isolation.py --state <state>              # isolation evidence for the run's binary
python3 run.py --state <state> --model claude-opus-5-5 --splits test gate --arms a b control --trials 2 --jobs 6
python3 score.py --state <state>
```

`<state>` is `~/.agent-state/skills/benchmark-skill/pilot-443-444-manager-save-tokens/<run>/` (a fresh
directory per run; [agent-state](../../docs/agent-state.md)). Raw transcripts, records and the report stay
there, outside the tree. The run is 924 sessions, about $88 and 65 minutes at six in parallel.
Authoring the held-out pool: `python3 author.py --out <dir>` then `python3 sample.py --authored <dir> --split test --seed 20261204 --sizes sizes.json`; round 2 adds `--round 2` to both and `sizes-r2.json` (already done; the raw
replies are in the state directory under `authored-test` and `authored-test2`).
