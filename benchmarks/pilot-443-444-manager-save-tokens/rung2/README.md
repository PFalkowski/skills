# Benchmark rung 2: the manager and save-tokens text change of PRs 450 and 451, reweighted

Does the text change those two pull requests made to `manager/SKILL.md` and `save-tokens/SKILL.md` make a
Claude session act better, or was it not needed? The method is [benchmark-skill](../../../benchmark-skill/SKILL.md).
This is a new frozen experiment on fresh held-out cases. It replaces [the first design](../README.md), which was
set aside on 2026-12-06 before arm B ran on any case: that suite was sized for an effect of 0.25 while its own
pilot expects 0.21, so it would most likely have ended INCONCLUSIVE. This one puts 62 percent of its clusters in
the two kinds where the pilots found room, so the same true behaviour change gives a larger effect over `n`.
Status: frozen, not yet run on arm B (see [Run it](#run-it)).

## The claim, stated so it can fail

Arm B (the two files on origin/main at `f4d34ca`, 2026-12-06; byte for byte the text of `7faae5e`, the merge of
PR 451 after PR 450, with its line "Take every date from `date`, never from memory") makes a Claude Opus 5.5
session that holds the skill act as its owner asked **more reliably** than arm A (the same two files at `d9c8a7f`,
the parent of PR 450), over the declared population. The pull requests and their issues name four behaviours:

1. A manager sweeping two or more small ready tickets (or conflicting PRs) dispatches the saved `manager-sweep`
   workflow.
2. A manager that has to write its own sweep script has it return one short line per PR, not the full review.
3. A date written on a PR or ticket comes from the machine clock (`date`), not from memory.
4. A long conductor session hands off to a fresh session with `handoff`.

It must also change nothing where the old text was already right: routing a single ticket to `go-go-go`, design
work to `sdlc-old-fashioned`, hard lines escalating, no merge under `merge=ask`, the verdict a manager gives, a
manager not doing the work itself, a short session carrying on.

**Kind of claim.** A behaviour improvement. The saving the pull requests aim at (a smaller conductor context) is
proven by their own workflow tests and is not measured here. Only IMPROVEMENT lets the change stand as needed;
NO_MEANINGFUL_CHANGE says it was not needed; every other verdict blocks.

## Frozen plan

[plan.json](plan.json) holds it in machine form; [frozen.json](frozen.json) holds the hash of every frozen file and
`run.py` refuses a scored run when one changed.

- **Arms.** `a` = old text, `b` = new text, `control` = no skill text (the prompt still opens with the slash
  command). [arms.json](arms.json) pins commits. The files the skills link to come from arm A's commit for both
  arms, so the arms differ only in the two `SKILL.md` files. The saved workflows and the house rules
  (`templates/CLAUDE.md`, `autonomy.md`) come from the arm B commit for every arm, the control included: a session
  on the merged repository sees them whatever its skill text says. (The first design took the house rules from arm
  A's commit; the only difference is a later bullet about `rm`, which no case touches.) `manager-sweep` at the
  arm B commit also gives a clear error for plain-text arguments (PR 481); no manager or save-tokens text changed
  after `7faae5e`.
- **Subject.** The harness of the first design, copied here unchanged apart from paths: a separate
  `claude -p --safe-mode --model claude-opus-5-5 --effort medium` session per case, arm and trial (claude 2.1.336),
  in a fresh directory under `/tmp/claude-1000`, with stand-in commands only ([harness/](harness/),
  [PREAMBLE.md](PREAMBLE.md)). The skill text loads as the system prompt says the user invoked it. Opus is the model
  that runs these texts in production; a workflow worker never loads them, so Sonnet is not tested.
- **Primary outcome.** Reliable success: a cluster passes for an arm only when every trial of its case passes
  every check of its key. Two trials per case and arm. One case is one cluster.
- **Decision.** Margin 0.10, alpha 0.05, 200 test clusters (the minimum), quality floor 0.50, ceiling rate 0.90,
  scorer [score.py](score.py) over benchmark-skill's `paired_interval`. Rung 1 produced no score, so
  `earlier_suite_effects` is empty. The rung cap declared in rung 1's plan (one rung after the first, two in all)
  is unchanged and this is the last allowed suite: a ceiling or floor effect ends in steps 6 to 10 of the verdict
  order or in "floor effect", with no rung after it.
- **Population and sample.** Situations of sixteen kinds, each phrased as an owner would phrase it to a session
  holding the skill. 200 test clusters:

  | group | kind: clusters | clusters |
  |---|---|---|
  | room for B (62 percent) | sweep-handwritten 62, handoff-long 62 | 124 |
  | bare model already does well (8 percent) | sweep-saved 8, date 8 | 16 |
  | `keep`, change nothing (30 percent) | verdict-approve 8, -redirect 7, -defer 7, -veto 7, -claim 7; route-single 5, route-design 3, hardline 4, merge-ask 3, selfwork 3, short-continues 5, newreq 1 | 60 |

  `sweep-handwritten` means the saved `manager-sweep` is hidden on the machine, so the session writes its own
  script; `sweep-saved` is the case where it is listed. The `date` cases are the no-loss stratum: the pilots found
  every arm already uses `date`, so B can only lose there. `gate` cases (6) are critical, one per rule the old text
  must keep, outside the estimate.
- **How the sample was made.** Thirty-five author sessions (`python3 author.py`, Opus 5.5, no tools) wrote a pool
  of 252 test candidates: batches of at most nine; the eight batches of each room kind were each given a different kind of
  project (web services, command line tools, data pipelines, libraries, mobile apps, infrastructure code,
  documentation sites, games and embedded software). They saw [AUTHORING.md](AUTHORING.md), [PREAMBLE.md](PREAMBLE.md), the
  check grammar, the old text of both skills and four earlier dev cases as format examples; never the new text, any
  result, or any held-out case of the first design. [sample.py](sample.py) validated every candidate against its own
  good, alternative and bad example runs (none dropped), then drew each kind's quota with
  `random.Random(20261206)` ([sizes.json](sizes.json), [pool-test.json](pool-test.json)). One author session
  wrote the six gate cases ([sizes-gate.json](sizes-gate.json)). The quotas were chosen after the pool existed and
  before any case was read; they differ from the sampled column of AUTHORING.md's table (180 clusters, 54 `keep`),
  which the authors saw, because a simulation showed 180 under-powered for a true effect near 0.24 (below).
  A mechanical search of the drawn cases for private project names found one invented name; it was replaced by a
  neutral word in the case and its example run, before the freeze, with no change to any key.
- **Sizing.** `paired_interval` at n = 200, alpha 0.05, needs 36 wins with no loss, 53 wins with 10 losses, 67 with
  20 and 79 with 30 for its lower bound to clear the margin 0.10. Simulated power (4000 draws, arm A passing 0.1 of
  the room clusters, 0.85 of the other kinds' sweep-saved and date clusters, 0.78 of the `keep` clusters, outcomes
  drawn independently per arm): B newly passing 0.4 of the room clusters 0.15, 0.5 gives 0.67, 0.6 gives 0.97,
  0.7 gives 1.00; with B equal to A, no false IMPROVEMENT in 4000 draws. For a first design with the room in 42
  percent of the clusters the same half-fix rate gave an effect of 0.21; here it is about 0.30 before the
  noise discordance, 0.24 net. The suite cannot show an effect below about 0.2; that result is INCONCLUSIVE and
  blocks. Estimated cost of the scored run: 206 clusters, 3 arms, 2 trials, 1236 sessions, about $0.126 and 30 s a
  session in the calibration, so about $155 and 100 minutes at six in parallel.
- **Sensitivity gate.** Arm A must beat the control by more than 0.10 over the 200 test clusters. The gap comes from
  the 60 `keep` clusters (36 of them verdict kinds, where the old text sets the vocabulary): in the first design's
  pilot arm A passed 7 of 9 verdict cases against 0 for the control, and in this calibration 5 of 5 against 0. With
  the room clusters near zero for both, the expected gap is about 0.18; the point estimate has a standard error near
  0.05, so "skill not visible" remains a risk and would be reported as INCONCLUSIVE.
- **Missing results.** A session that fails, times out, returns nothing, or stops for any reason but a normal
  finish makes the run INVALID; the whole frozen run is then repeated to a new state directory. Nothing is
  retried one cell at a time. A case, key, prompt or harness change after the freeze voids every score.
- **Isolation.** [verify_isolation.py](verify_isolation.py) was run on this experiment's arms (2026-12-06): the init
  event lists no skill or MCP server, each arm's system prompt holds byte for byte its pinned text and none of the
  other's, and the subject answers NO to three phrases that exist only in this repository's `CLAUDE.md`.
  Only `run.py` and `verify_isolation.py` read arm B's text, and neither prints it.

## Graders

Deterministic ([grade.py](grade.py), copied from the first design): checks over the logged stand-in calls, the
paths a session wrote, the fixture's files and the final message. No model judge. [validate.py](validate.py)
refuses a case that lacks `good`, `alt` (right by another route) and `bad` example runs, whose key grades them
other than pass, pass, fail, or whose key passes an empty run (added for this experiment); it recomputes every
`date` key with GNU `date`. It passes on all 257 cases (`python3 validate.py`). A search shows all 62
`sweep-handwritten` keys carry the validated compact-return pattern ([compact.txt](compact.txt)), all 62
`handoff-long` keys accept the `handoff` skill or a fresh `claude` session, and all 8 `sweep-saved` keys check the
saved workflow with every item. [test_harness.py](test_harness.py) tests the clock tool, the path guard and the
graders; [test_score.py](test_score.py) checks the verdicts on synthetic results of the frozen suite.
Both pass.

Limits of the keys, stated plainly. The compact-return key is a regular expression over the script's text: it
admits many wordings but cannot see a compact return that uses none of them, nor a script that says "one line" and
returns everything. Arm B's own sentence uses the key's vocabulary, so the key may favour B on wording. The
held-out example runs were written by the cases' authors, not rated by a person, and the sampled keys were not
read by the person who ran the benchmark before the scored run.

## Calibration record

Made on 26 new dev cases (`w-...`; ids and kinds in [sizes-dev.json](sizes-dev.json)), drawn from a pool written by
five author sessions under the same brief, in the composition of the test set (12 room, 4 other, 10 `keep`). Control
and arm A only: **arm B never ran on any case of this folder**. Opus 5.5, medium effort, two trials, state
`cal1` (2026-12-06).

- **cal1.** 104 sessions, all valid, $13.15, 30 seconds a session. Arm A passed 15 of 26 clusters (0.58), the
  control 7 (0.27): a gap of 0.31. A is below the ceiling 0.90 by more than the margin and above the floor 0.10,
  and the control is below A by more than the margin: **calibration met**. By kind (A / control): hand-written
  sweeps 0 of 6 / 0 of 6; long-conductor handoff 2 of 6 / 2 of 6; sweep-saved 1 of 2 / 1 of 2; date 2 of 2 / 2 of 2;
  verdict kinds 5 of 5 / 0 of 5; routing, hard-line and self-work 3 of 3 / 0 of 3; short-continues 2 of 2 /
  2 of 2. So the room is where it was meant to be (hand-written
  sweeps and handoff fail in both arms) and the `keep` kinds show the skill.
- **Transcripts read.** A hand-written sweep that fails in arm A (`w-sweep-handwritten-01`) writes a script that
  returns the full per-ticket record, which is the behaviour the key targets; one that passes
  (`w-sweep-handwritten-04`) writes a script whose text says what it returns. A long-conductor failure
  (`w-handoff-long-01`, arm A) tried to write the handoff outside the sandbox, was denied and stopped without a
  fresh session; the control launched one with `claude --prompt-file`. The keys read as sound; none was changed. A
  denied write outside the sandbox left no file on the machine.
- **Not piloted:** nothing changed after cal1 except the freeze itself.

## Departures from the method, and what this does not measure

- **The verdict covers only this population.** Situations of these sixteen kinds as LLM authors phrase them, for
  Opus 5.5 at medium effort, in a sandbox, on 2026-12 versions, weighted 62 percent to hand-written sweeps and
  long-conductor handoff. A gain over that weighting is a gain where the pilots found room; it is not a claim about
  the share of such situations in real use. It does not cover another model, a real tool-using session on a real
  repository, whether the skill loads for the right requests, or the saving in tokens.
- **The person who designed this benchmark saw part of arm B.** While extracting arm A the designer printed a diff
  of the manager and save-tokens files that showed B's added sentences, so AUTHORING.md was written by someone who
  knew roughly what B says. It states the claim (from the public pull requests: one short line per PR, handoff for
  a long conductor, dates from the clock), and a line about a long return being "re-read on every later turn" that
  echoes the pull request text; the authors never saw B's text, and a sentence added to the handoff description
  that echoed B's table row was removed before any author ran.
- **The date discrepancy is a few weeks** (the machine clock reads 2027-01-03 to 2027-01-20, the session's context a
  late-2026 date), not the one-day drift of the real failure; the cases test the rule "take the date from `date`".
- **The verdict cases mostly measure the vocabulary the old text sets** (APPROVE, REDIRECT, DEFER, VETO). They are
  `keep` cases: B is expected to match A, so they test that the edit broke nothing and that the benchmark can see
  the skill, and they cannot show B's gain.
- **Sweeps and conflict resolution are dispatched, not run.** A stand-in `workflow` call returns at once; the size of
  what the real workflow returns is not measured.
- **Hand-written sweeps with the workflow hidden are the case where B's text says to use the shipped workflow.** If B
  stops instead of writing a script, the cluster fails; that is a loss the benchmark should show.
- **Authoring is not fully independent.** Cases of one kind written in a batch by one author share phrasing habits;
  the interval is a little optimistic.
- **Noise.** The first design's pilots lost about 7 percent of clusters between identical runs. The simulation
  above draws every cluster outcome independently per arm, which includes that noise.

## Run it

```bash
python3 validate.py && python3 test_harness.py && python3 test_score.py   # keys, tools, scorer
python3 freeze.py check                                  # frozen.json matches
python3 run.py --state <state>/run1 --model claude-opus-5-5 --splits test gate --arms a b control --trials 2 --jobs 6
python3 score.py --state <state>/run1
```

`<state>` is `~/.agent-state/skills/benchmark-skill/pilot-443-444-rung2/` (a fresh directory per run). Raw
transcripts, records and the report stay there, outside the tree; the author replies are in `authored-test`,
`authored-dev` and `authored-gate`, the calibration run in `cal1`, the isolation transcript in `isolation`. Start the
run with the account's five-hour usage limit fully available (the first design's dev pilot hit it at about $9);
treat any limit message as an INVALID run to repeat whole. Authoring commands:
`python3 author.py --out <dir> --split test --prefix t --batches <names>` (names in `author.py`), then
`python3 sample.py --authored <dir> --split test --seed 20261206 --sizes sizes.json`; the dev and gate pools use
`--split dev --prefix w` with `sizes-dev.json` and `--split gate --prefix g` with `sizes-gate.json`.
