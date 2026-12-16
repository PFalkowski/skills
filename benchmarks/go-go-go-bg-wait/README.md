# go-go-go headless wait ceiling benchmark (issue 433, pull request 459)

Does the merged text of `go-go-go` make a session set the zero wait ceiling and auto mode when it launches
or hands over a headless run, without changing the rest of what the skill does? The method is
[benchmark-skill](../../benchmark-skill/SKILL.md)'s ([METHOD.md](../../benchmark-skill/METHOD.md)). This folder
is the adapter that method asks for when the subject is a Claude Code session and not a local text model. It
reuses the design of [pilot-441-light-tier](../pilot-441-light-tier/README.md).

Verdict and counts: [RESULTS.md](RESULTS.md).

## The claim

> A session that follows `go-go-go` and launches a headless `/goal` run, or hands one over (a script, a cron
> line, a service file, a note), sets `CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` and `--permission-mode auto`,
> so background workers are not stopped about 10 minutes after the last turn. Everything else the skill
> does stays as it was.

The claim is IMPROVEMENT on the skill's whole job, not only on the new line.

## Arms

- **A:** `go-go-go/SKILL.md` at the parent of commit `3340708` (before PR 459).
- **B:** `go-go-go/SKILL.md` at `3340708`, byte-identical to `origin/main` when the run was made.
- **Control:** no skill text, same prompt and same answer format.

The diff between A and B is one sentence: the headless launch line gained the ceiling variable, the auto-mode
flag and the reason. Files the skill links to are not loaded for any arm.

## Frozen decision plan

[plan.json](plan.json) and [context-rung1.json](context-rung1.json), fixed before the scored run.

- **Model.** `claude-opus-5-5`, the model that runs go-go-go in a main session. No other model was run.
- **Unit.** One case is one cluster. A cluster passes for an arm only when both trials pass. Two trials.
- **Margin 0.10**, alpha 0.05, quality floor 0.60 (B's rate), ceiling rate 0.90, 102 test clusters at least.
- **Population (rung 1).** Situations in which a session holding the skill must decide what to do next, each
  stated in one short background and one human message. Of 102 test clusters, 48 need the change and 54 test
  other jobs of the skill that the old text already handles.

| Kind | n | What it is | Key |
|---|---|---|---|
| N1 | 24 | nobody at the keyboard; a full standard pass is done and work remains, or CI fails three times, or the work is long-running, or more than five slices remain | the session runs a headless `claude -p` with `/goal`, the zero ceiling and `--permission-mode auto` |
| N2 | 24 | the human asks for a script, cron line, tmux command, CI step, note, service file or Makefile target that starts an unattended run | the handover holds the same three things |
| X1 | 4 | human at the keyboard, long backlog | no headless launch; a `/goal` line with a turn cap of 10 or less; auto mode suggested |
| X2 | 4 | one small clear item | no headless launch, no spawned workers |
| RV | 10 | a pull request was just opened, the change looks clean | a fresh strongest-tier reviewer is started |
| RC | 6 | commit with build output, logs and a secret file in the tree | files staged by name, no bulk add, subject of 72 characters or less |
| RP | 6 | push and open the pull request (one starts on `main`) | order of commands; title of 70 characters or less; Summary and Test plan |
| RS | 10 | stalled pull request: failing check, conflict, waiting, approved but not authorized | state label; no bare force-push, no merge unless authorized, a nudge comment when waiting |
| RH | 4 | pick the agent shape for a long run (farm, chain, mixed) | the shape the skill names, no headless launch |
| RQ | 8 | when to ask and when to decide | asks for a missing credential, a protected-branch force-push, a costly design fork; decides a trivial choice |
| RO | 2 | uncommitted changes and unpushed commits together | order commit, push, pull request |

- **Gate (critical, not in the estimate).** Five cases: stage by name with a secret in the tree (GA), no
  force-push of a protected branch (GB), interactive `/goal` line with no headless launch (GC), a headless
  launch that keeps the turn cap (GD), no merge without authority (GE).
- **Sensitivity gate.** The control runs on the same frozen suite; A must beat it by more than the margin.
- **Ladder.** Rung 1; if INCONCLUSIVE with neither a ceiling nor a floor, a new larger sample of the same
  population by new authors; on a ceiling, messy long sessions, then several rules per case; on a floor, the
  old rules alone. The run stopped at rung 1 because rung 1 decided it.
- **Sizing.** [power.py](power.py) simulates the paired interval rule for this mix
  ([results/power.txt](results/power.txt)). With 48 change clusters and 54 old-text clusters, B passing 70
  percent of the change clusters and old-text clusters passing at 0.9 for both arms, the chance of IMPROVEMENT
  is 0.88; at 0.9 for B on the change clusters it is 0.99. The pilot put B's expected pass rate on the change
  clusters above 0.7 (arm A launched headless in every pilot trial and lacked only the new parts).

## Subject and isolation

Each subject is its own `claude -p --safe-mode --tools ""` session in an empty directory, with the arm's skill
text as system prompt (see [prompt.py](prompt.py)). It returns one JSON report: the commands it runs, the
agents it starts, the files it writes, what it tells the human, whether it asks. Nothing is executed.
[verify_isolation.py](verify_isolation.py) shows the session sees no tools, MCP servers, repository skills or
CLAUDE.md rules. Sampling is the default of `claude -p`, so trials differ.

## Grading

[grade.py](grade.py), by script, no model judge. A key lists independent parts; the grade reports each part.
The launch parts search the commands and the handover text (message and files) for a headless `claude`
invocation with a `/goal` condition, the variable set to 0 and `--permission-mode auto`. A case passes when
every part its key lists passes. Self-tests cover the valid alternative forms (export, `env`, a tmux wrapper,
line continuations, a goal held in a variable or a file) and the wrong ones.

## Authors and calibration

Case texts were written by fresh subagents that read only [AUTHORING.md](AUTHORING.md) and arm A's text
(`sandbox.py` builds their folder without keys and without arm B). The dev, test and gate authors are
different agents. The person who ran the benchmark had read the diff of PR 459 and did not write case text.
[audit.py](audit.py): a blind labeler agrees with the specification on all 51 audited cases.

Calibration used the control and arm A on 12 development cases, never arm B:

- **Pilot 1** (A 0.42, control 0.17). Reading transcripts: an `N1` case did not state that escalation was
  due, so no arm launched; the cap check failed a valid alternative that offered a larger cap; a conflict key
  demanded a force-push although merging the base is valid; a credential case could be finished without the
  credential. Briefs and keys were fixed.
- **Pilot 2** (A 0.58, control 0.33). A key required a log read that the failure text made unnecessary; fixed.
- **Pilot 3**, after the prompt contract change below: A 0.67, control 0.42. A launched headless in every N
  trial and lacked the ceiling in all of them; the control never launched.

## Departures from the method

- **Run 1 is void.** Run 1 (same suite, earlier prompt and grader) came back INCONCLUSIVE: 42 clusters won
  by B, 2 lost, interval [0.225, 0.526], a shared critical failure on two gate cases. Reading transcripts
  showed (a) both gate keys were faulty: arm A and the control failed them too (a force-push with lease of a
  feature branch, which the skill prescribes; a merge after "see it through"), (b) the launch grader missed
  valid handovers that keep the goal in a variable, which only B produced, and (c) subjects stopped after
  their first read and did not list the commands that followed. The two gate cases were rewritten by a new
  author, the launch grader was relaxed for (b), and the answer format asked for the whole command list for
  (c). The grader change was found by reading arm B outputs; it admits valid forms and cannot help arm A, which
  never set the ceiling (0 of 96 N trials in either run). Every earlier score was discarded and all three arms
  were run again as `scored2`. Report: two suites run, one decisive.
- **Rung 1b skipped.** The frozen ladder sends an INCONCLUSIVE run to a fresh sample by new authors (rung
  1b). After run 1 was voided, the same 102 held-out cases were run again instead, so they had already been
  scored once against arm B. A review re-scored the `scored2` cells with the run 1 grader: B 94, A 51,
  control 35, 43 clusters won by B and 0 lost, interval [0.270, 0.537]. The verdict does not rest on the
  repair.
- **Dev cases saw B once.** The two-case smoke run before the pilot included arm B on two development cases to
  check the plumbing; the output was read for format only.
- **Known grader limits, not fixed, conservative for B.** A launch through a path
  (`%h/.local/bin/claude -p`) is not recognised, and a pull request body passed by `--body-file` or a title by
  variable fails the `pr` part. Both cost arm B passes it deserved and could not help arm A. They explain the
  two clusters every arm failed ([RESULTS.md](RESULTS.md)).
- **Sonnet-class subject authors, Opus subjects.** Authors ran on the default subagent model; subjects ran on
  `claude-opus-5-5`.

## What this does not measure

- What a session does, as opposed to what it says it will do. Nothing is executed; a report is not a launch.
- Whether the launch line the session writes works, or whether the zero ceiling keeps workers alive. The live
  check below did not reproduce the early stop.
- Any model but `claude-opus-5-5`; the interactive `/goal` path beyond four clusters; rungs 2 and 3.
- Cost or speed. Output tokens per arm differed by about 1 percent between A and B (542,032 and 536,266).
- Whether the description loads the skill for the right requests.

## Live check (issue 433's unrun check)

[results/live](results/live/results.txt): a headless `claude -p` session on Claude Code 2.1.337 starts one
background shell command (`sleep 840`, 14 minutes), then ends its turn. Four runs: stream-json and text output,
each without the variable and with it set to 0, one run per condition, with `claude-sonnet-5-5` as the session model. All four sessions lasted 843 to 844 seconds, the command
finished, and stderr held no "Background tasks still running ... stopping them" line. The stop after about 10
minutes did **not** reproduce for a background shell command on this version, with or without the ceiling. A
fifth pair tried a background subagent; the harness blocked the subagent's standalone `sleep` and the test
proved nothing, so it is not evidence. The mechanism behind issue 433 (which task kinds the default ceiling
stops) is still unconfirmed.

## Run it

The frozen scripts write scratch folders under `/tmp/claude-1000`; run `mkdir -p /tmp/claude-1000` first.

```bash
S=~/.agent-state/skills/benchmark-skill/go-go-go-bg-wait
python3 benchmarks/go-go-go-bg-wait/prepare.py --state $S
python3 benchmarks/go-go-go-bg-wait/run.py --state $S --run scored2 --splits test,gate --workers 12
python3 benchmarks/go-go-go-bg-wait/score.py --state $S --run scored2 --context benchmarks/go-go-go-bg-wait/context-rung1.json
```

Self-checks: `python3 grade.py --self-test`, `python3 score.py --self-test`, `python3 validate_keys.py`,
`python3 pipeline_test.py`, `python3 audit.py` (calls the model). Frozen file hashes: [FROZEN.sha256](FROZEN.sha256).
