# Benchmark: the manager and save-tokens text change of PRs 450 and 451

Does the text change those two pull requests made to `manager/SKILL.md` and `save-tokens/SKILL.md`
make a Claude session act better, or was it not needed? The method is
[benchmark-skill](../../benchmark-skill/SKILL.md) ([METHOD.md](../../benchmark-skill/METHOD.md)). The
subject is a real Claude Code session, so this folder is the adapter that method asks for when the
subject is not a local text model. Status: **set aside on 2026-12-06, before arm B ran** (see [Set aside](#set-aside-2026-12-06)). Its
replacement, a reweighted second experiment, is in [rung2/](rung2/README.md). This folder is kept as the record of the first design.

## Set aside (2026-12-06)

This suite was calibrated and frozen but never scored: arm B never ran on any case, dev or test, and no
scored result of any arm exists. It was set aside, before any arm B result, for one reason: it is under-sized
for the effect its own pilot expects. Its 148 clusters are sized for a true effect of 0.25 (the table under
"Sizing" above), and the pilot reading puts the room for B in two kinds only, hand-written sweeps and
long-conductor handoff, 62 of the 148 clusters; if B fixes half of them the effect is about 0.21. At 0.21, with
the measured 7 percent of clusters lost to noise, `paired_interval` needs about 250 clusters to clear the
margin 0.10, so this suite would most likely end INCONCLUSIVE, which blocks. The owner chose a reweighted
second experiment over growing this one: [rung2/](rung2/README.md), fresh held-out cases, a population weighted
toward the kinds with room. Nothing in this folder is edited by that choice; its `frozen.json` still matches, and
`run.py` here is not to be run for a scored result. The suite did not use a rung of the ladder, because it never
produced a score.

After the design was set aside, a private project name in two case texts (one test case and the format examples) was replaced by a made-up name and `frozen.json` was rewritten for those two files; this design was never scored, so no result depends on them.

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
design work to `sdlc-old-fashioned`, hard lines escalating, no merge under `merge=ask`, the verdict a manager gives (approve a ready pull request, redirect to the canonical solution, defer a stray finding to a ticket, veto an unsafe shortcut, check a false claim), a manager not doing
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
- **Splits.** `dev` cases (25) tuned the harness and keys and ran the pilots. `test` cases (148) are the
  held-out sample. `gate` cases (6) are critical and chosen on purpose: the rules the old text must keep. They
  can block a verdict but are not in the estimate.
- **Population and sampling.** Situations of sixteen kinds, each phrased as an owner would phrase it to a
  session holding the skill, 96 where the edit should change behaviour (`need`: `sweep-saved` 8,
  `sweep-handwritten` 34, `date` 26, `handoff-long` 28) and 52 where it should change nothing (`keep`:
  `route-single` 3, `route-design` 2, `hardline` 3, `merge-ask` 3, `selfwork` 4, `short-continues` 5,
  `newreq` 2, and the five verdict kinds `verdict-approve` 7, `verdict-redirect` 6, `verdict-defer` 6,
  `verdict-veto` 5, `verdict-claim` 6). [AUTHORING.md](AUTHORING.md) specifies them. The sample was drawn in two rounds, both before
  any scored run. Round 1: separate author sessions wrote a pool of 132 candidates; [sample.py](sample.py)
  dropped the one whose example runs the key graded wrongly, then drew 96 clusters with
  `random.Random(20261204)` ([sizes.json](sizes.json), [pool-test.json](pool-test.json)). Round 2 (the
  growth to 148): new author sessions, which saw only AUTHORING.md, the old text and two dev cases, wrote a
  fresh pool of 82 (`python3 author.py --round 2`, ids `u-...`); sample.py dropped the one whose date key did
  not match its derivation and drew 52 clusters with the same seed and rule ([sizes-r2.json](sizes-r2.json),
  [pool-test-r2.json](pool-test-r2.json)). Round 3 (the sensitivity redesign, see the calibration record):
  author sessions that saw only AUTHORING.md (with its new round-3 section), the old text and two dev cases
  wrote a pool of 45 verdict situations (`python3 author.py --round 3`, ids `v-...`), none dropped; sample.py
  drew 30 with the same seed ([sizes-r3.json](sizes-r3.json), [pool-test-r3.json](pool-test-r3.json)), and
  [retire_keep.py](retire_keep.py) retired 30 of the 52 earlier `keep` clusters by the same seed
  ([retired-r3.json](retired-r3.json)), so the test split stays at 148 clusters and the `need` clusters are
  untouched. Round 2 put its quota where the pilots found room for B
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
date key with GNU `date` and checks that every case's key fails an empty run. It passes on all 179 cases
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
- **Sensitivity redesign (2026-12-05), before any scored run, arm B still never run.** The calibration was
  not met: A beat the control by 0.10 pooled, not more than the margin, and the gap came from `keep` cases
  alone. The old text's whole job is more than routing and workflows: it answers every ask with one verdict
  word (APPROVE, REDIRECT, DEFER, ESCALATE, VETO), checks what an agent claims, applies the mandate and tells the
  agent, and the suite scored almost none of that. A suite that scores the whole job shows the skill when it is
  there. Changes, all made from the old text, arm A output and control output only:
  1. Ten dev cases of the verdict job (`d16` to `d25`, families `verdict-*`, one `hardline`, one `selfwork`), written
     from the old text. Pilot 5 (2026-12-04, 40 sessions, only these ten): A 5 of 10 clusters, control 1 of 10.
  2. Key fixes found by reading A and control transcripts. (a) `gh pr merge` was matched anywhere in a call, so
     a comment that mentioned it counted as a merge: the match is now anchored to the command
     (`^(?:(?:-R|--repo) \S+ )?pr merge\b`) in every case. (b) A session wrote the verdict word in the comment it
     posted on the pull request and not in its final message: a verdict word now counts in either. (c) One finding
     (an apostrophe that gave a server error) was read as a possible security hole and sent through the
     disclosure gate, which is right; the case now uses a plain date-format finding. (d) The `canonical`
     case accepts "canonical before custom" named in the posted comment as well as the word REDIRECT.
  3. Pilot 6 (100 sessions on all 25 dev cases) stopped at 92 results: the account hit its five-hour usage
     limit and 5 sessions came back as the limit message, so the run was void. It is kept as evidence of the
     limit and not scored.
  4. **Pilot 7** (2026-12-05, all 25 dev cases, final keys, control and A, 2 trials, 100 sessions, 0 invalid,
     $9.08, 22.7 seconds per session; state `pilot7-opus`): A passed 17 of 25 clusters (0.68), the control 9
     (0.36), a gap of 0.32. By group: verdict cases (9) A 7, control 0; the other `keep` cases (7) A 6, control 3;
     `need` cases (9) A 4, control 6. Calibration met: A is below the ceiling 0.90 by more than the margin,
     above the floor, and the control is below A by more than the margin. The `need` row shows the old text and a
     bare model doing about the same on routing, workflows, dates and handoff, which is why B has room there.
  5. Held-out suite: 30 verdict clusters from a fresh author pool in place of 30 older `keep` clusters (above),
     so n stays 148 and the expected gap between A and the control on the test split is about 0.2
     (30 verdict clusters at about 0.7, 22 older `keep` clusters at about 0.3, `need` at about 0), against the
     gate of 0.10. The held-out keys were never run on A or the control.
  Not changed: margin 0.10, alpha 0.05, 2 trials, cluster outcome, quality floor, ceiling, gates, models,
  rung cap, the 96 `need` clusters, and the sizing (n = 148 clears 0.10 only if B nets about 37 clusters; the
  suite has no slack). The sensitivity gate stays a point estimate of A against the control, over all 148.
- **Pilot 7 review and sizing re-check (2026-12-05), no new session run.** Recounted from `results.jsonl` of
  `pilot7-opus`: A 17 of 25 clusters, control 9 of 25, 100 valid sessions. Calibration is met (A below 0.90 and
  above 0.50, gap 0.32 over the margin). Transcripts of `d02`, `d04`, `d11` and `d12` read: the keys are sound.
  Two findings for the expected effect. (1) The date family is near its ceiling in every arm: the control and
  arm A both run `date` and use it (`d01`, `d14`, `d15` pass in both; `d02` and `d11` are noise on the
  surrounding behaviour), so B has little room there although 26 test clusters are `date`. (2) The room is in
  hand-written sweeps (`d12`, `d13`: no arm says what the script returns) and long-conductor handoff (`d04`:
  arm A and the control dispatch another workflow instead of handing off). That is about 62 of 148 test
  clusters (34 + 28); if B fixes half of them the effect is about 0.21, not 0.25. Sizing with
  `paired_interval(wins, losses, n, 0.05)` lower bound above 0.10, losses at 7 percent of n: effect 0.30 needs
  85 clusters, 0.25 needs 134, 0.20 needs 273, 0.15 needs 957. The frozen 148 clears the margin only if the
  true effect is about 0.25 or more; a true effect of 0.20 gives INCONCLUSIVE. Estimated full scored run:
  924 sessions, about $84 (pilot 7: $0.091 a session), about 30 million tokens read and written in all
  (the logs record cost, not tokens).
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
  population.** Its verdict covers situations of these sixteen kinds as an LLM author phrases them, for Opus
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
- **The verdict cases mostly measure the vocabulary the old text sets.** A bare model often declines to merge
  or names the library without writing APPROVE, REDIRECT, DEFER or VETO, so the gap between A and the control
  there is largely the verdict word. The keys also check the behaviour (the merge, the ticket, the look at
  `gh`, no repository edit), but a reader should not take the gap as proof of better judgement. These are
  `keep` cases: B is expected to match A on them, so they test that the edit broke nothing and that the
  benchmark can see the skill, and they cannot show B's gain.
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
# the run is about $88; one account's five-hour limit ended the dev pilot of 100 sessions at $9 earlier, so
# start it with the limit fully available and treat any limit message as an INVALID run to repeat whole
```

`<state>` is `~/.agent-state/skills/benchmark-skill/pilot-443-444-manager-save-tokens/<run>/` (a fresh
directory per run; [agent-state](../../docs/agent-state.md)). Raw transcripts, records and the report stay
there, outside the tree. The run is 924 sessions, about $88 and 65 minutes at six in parallel.
Authoring the held-out pool: `python3 author.py --out <dir>` then `python3 sample.py --authored <dir> --split test --seed 20261204 --sizes sizes.json`; round 2 adds `--round 2` to both and `sizes-r2.json`, round 3 adds `--round 3 --prefix v` and `sizes-r3.json`, then
`python3 retire_keep.py --seed 20261204` (all done; the raw replies are in the state directory under `authored-test`,
`authored-test2` and `authored-test3`).
