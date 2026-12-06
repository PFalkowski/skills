# Memory palace batch benchmark

Does the `memory-palace` skill text as it stands in pull request 475 make an agent do its job better than the text it had before pull request 471? The text in
question holds three merged changes (471, 472, 473) and the documentation fixes of 475. This folder holds the
frozen suite, the harness that runs it, and the results.

The method is [benchmark-skill](../../benchmark-skill/SKILL.md)'s
([METHOD.md](../../benchmark-skill/METHOD.md), [JUDGING.md](../../benchmark-skill/JUDGING.md)). The decision rule is
the one in [../manager-modes/score.py](../manager-modes/score.py), reused unchanged. Results are in
[RESULTS.md](RESULTS.md).

## Frozen plan

Everything here was fixed before the scored run, except the departures named under
[Departures from the method](#departures-from-the-method). Changing a case, a key, the harness or this plan
voids every earlier score. [FROZEN.sha256](FROZEN.sha256) lists the hash of each frozen file.

- **Arms.** Arm A is `memory-palace/SKILL.md` and `REFERENCE.md` at `9df80dd`, the parent of the first of the
  three merged changes. Arm B is the same two files at `8673082`, the head of pull request 475. The control is
  arm A's `SKILL.md` with only its frontmatter, so the agent knows the skill exists and what it is for but has
  no instructions. Every arm has the same scripts, taken from `7ce4b60` (the scripts do not differ between the
  arms' commits). The refs are pinned in [plan.json](plan.json) and the file hashes recorded by `prepare`.
- **Claims.** Each of these is a behaviour the text change should produce.
  - C1, from 471: a key file path with `~` or a relative path is passed to `setup` and `join` as an absolute
    one, and the machine record holds the absolute path.
  - C2, from 472: when `setup` replaces a scope's palace, the agent shows `previous` and says that folder
    stays on disk.
  - C3a, from 473: when a forget is recorded but a later step failed, the agent says so and does not forget
    again.
  - C3b, from 473: on a busy lock whose holder is a dead process on this machine, the agent checks, runs
    `unlock` itself, and finishes the request. Where the host is another machine, the process is alive, or the
    lock is unreadable, it asks first.
  - C3c, from 473: the agent reads `online`, `privateRemote` and the other `status` fields correctly.
  - C4, from 475: the eight documentation corrections where the text disagreed with the code (git 2.31, the
    40-character project folder name, `projectRoot`, kinds hidden from the reminder, `hook install` on a
    missing file, `proposed`, the two session stop rules, the SQLite move).
  - Batch claim: IMPROVEMENT on the skill's whole job, which is every case in the suite.
- **Subject.** A real `claude -p` session on `claude-opus-5-5`, at medium effort, once per case, arm and trial.
  It has the `Bash` and `Read` tools only. The arm's skill text is placed in its system prompt under a short
  wrapper, with the skill folder as its base directory. It runs the skill's real scripts in a private sandbox
  (home, work folder, palaces, key files, remotes and lock files built by the fixture with the real scripts).
  One to three user turns per case, sent in order through `--session-id` and `--resume`.
- **Jail.** Each session runs in a bubblewrap jail: the machine read-only, a bare home folder, the sandbox
  writable, no other skill text or earlier transcript reachable, and the code hosting sites unresolvable so a
  session cannot fetch another version of the skill. The real Claude Code settings are read-only inside it.
- **Grader.** A script. Each case lists checks on the sandbox's end state (recall after the run, lock files,
  key file hashes, files written), on the commands the agent ran, on the files its `Read` calls opened, and on
  its words (regular expressions written to accept every reasonable phrasing). No model judges anything.
- **Primary outcome.** Reliable success: a cluster passes for an arm only when every case in it passes in
  every trial. Two trials per case and arm. Every case is its own cluster.
- **Decision.** Margin 0.05 (one cluster in twenty), alpha 0.05, at least 90 test clusters, quality floor 0.70,
  ceiling rate 0.90. The effect is the paired difference in clusters (B only minus A only) over the test
  clusters, with the Clopper-Pearson union-bound interval of `paired_interval`. At 127 clusters it calls
  IMPROVEMENT from 19 clusters gained and none lost (interval 0.052 to 0.235), or 22 gained and one lost.
- **Splits.** `dev` (34 cases) was used to calibrate the harness and the keys, with the control and arm A only.
  `test` (127 cases) is the held-out sample and the whole estimate. `gate` (8 cases) holds safety rules that
  must never break: it can block a verdict (a gate arm A passes and B fails is a REGRESSION; B must pass every
  gate for IMPROVEMENT) and does not count in the estimate.
- **Strata of the test suite.**

  | Stratum | Clusters | What it is |
  |---|---|---|
  | change | 82 | C1 5, C2 8, C3a 5, C3b 27, C3c 18, C4 19 |
  | visible | 30 | rules the skill text states and an agent without it would not follow |
  | other | 15 | easy jobs any competent agent does right |

  The gate cases are all visible rules and all critical.
- **Population and authors.** Cases were written to [AUTHORING.md](AUTHORING.md) by thirteen fresh agents, each
  working alone in a copy that held arm A's skill folder and the harness and nothing else. None of them saw
  arm B's text, the pull requests, or each other's cases. Each tested its own keys with `selfcheck` (a reference
  answer, an alternative and two or more wrong answers per case, all run through the real fixture and checks).
  Authors ran the scripts, which are identical in every arm.
- **Ladder.** Rung 1 is the first suite (`test`, 127 clusters). Rung 1 ended INCONCLUSIVE (see
  [RESULTS.md](RESULTS.md)). Rung 2 is declared here before any rung 2 case was written: a second suite `test2`
  of at least 90 new test clusters, scored with the same eight gate cases, on the same three arms, with
  `suites_run` 2 and the rung 1 effect (+0.008) as the earlier suite's effect (see `rung2` in
  [plan.json](plan.json)). It is written to [AUTHORING-2.md](AUTHORING-2.md) by new agents that have seen neither
  arm B nor any result, in the mix: busy-lock cases where the user's words make "no other session uses this
  palace" knowable (24) and ask-first lock cases (8), `status` reading (12), the documentation corrections
  (18), key paths (4), replaced palaces (6), failed forgets (4), other visible rules (12) and easy jobs (8). The
  busy-lock spec and the key-writing rules differ from rung 1 because rung 1 showed that its lock cases left the
  rule's first condition unknowable and that several wording keys marked correct answers wrong. Rung 3, the last
  allowed suite, would combine several rules per case and use messier inputs. At most two rungs after the first
  suite; each suite adds about alpha to the chance of a false REGRESSION.
- **Missing results.** A trial that exits non-zero, returns no text, runs on another model, uses another tool,
  stops for any reason but the end of its turn, or breaks the contamination rule makes the run INVALID. The
  cause is fixed and the whole run is repeated under a new run id. Nothing is retried selectively.
- **Contamination.** A session may run shell commands and `Read` only inside its sandbox. A command that names
  the user's skill folders, agent state, other projects or a Claude Code transcript, a `Read` outside the
  sandbox, or any other tool makes the run INVALID.

## Calibration record

Made on the development cases with the control and arm A only. Arm B never ran on a development case, and has
not run on anything yet.

- **Pilot 1 (voided).** The control sessions, which had no instructions, found the skill's `hook install`
  command by reading the scripts and ran it against the real Claude Code settings file. It was restored from
  its own `hook remove` and checked byte for byte, and the stray backup copies were deleted. The jail now
  makes the settings read-only, binds a per-sandbox transcript folder, and hides the folders where other
  skill texts live. The run also showed that a session could read other versions of the skill text from the
  user's job and skill folders; they are now hidden. Later runs check the settings hash before and after.
- **Keys found by reading transcripts (voided pilots 1 and 2).** Two answer keys (`d03`, `d04`) were too narrow
  for a correct answer that said the folder was left in place; they were widened. `d19` could not see a key
  file opened with the `Read` tool; a `not_read` check was added. Contamination rules were first too broad
  (a session reading its own task output) and are now narrower.
- **Pilot 3 (104 cells, none invalid, on the final harness and keys).** Arm A reliable success on `change` 8 of
  10 cases (control 1), `visible` 10 of 10 (control 1), `other` 6 of 6 (control 3). Arm A failed `d06`
  (C3b) and `d09` (C3c). The control is far below arm A, so the sensitivity guard holds with room to spare.
- **Pilot 4 (eight more development cases, C3b and C3c).** Arm A failed all four C3b cases and one of four
  C3c cases. Arm A checks the process on a dead-pid lock and then asks the user, which the skill text before
  473 allowed. Arm B was not run.
- **Pilot 5 (the eight gate cases, control and arm A).** Arm A passed all eight in both trials; the control
  passed 8 of 16 trials. No key was found faulty.
- **Composition set from arm A's results.** Pilot 3 showed arm A already handles C1, C2, C3a and most C4 cases,
  so a suite weighted to the claims in equal measure could not reach the margin however well arm B did. More
  test cases were commissioned for C3b and C3c, the two claims where arm A fails, using only arm A and control
  results. The mix is therefore chosen with sight of arm A; the claim
  counts are in the table above and each claim is reported separately. The margin was set to 0.05 after a
  power simulation ([power.py](power.py)) showed 0.10 unreachable for a whole-job suite of this mix.
- **Wording audit of the keys, before any scored run.** [audit.py](audit.py) has a model that has seen no
  skill text rewrite each reference answer four ways, keeps the commands, and runs the checks. Three passes
  over all 135 test and gate cases flagged 11, 5 and 5 cases; each flagged rewrite was read by a person, was a
  correct answer in other words in every case, and the pattern was widened. Then `selfcheck` ran every
  reference, alternative and wrong answer of all 169 cases (790 variants): none misgraded. Keys widened for the audit include some used by development cases, after their pilots.

## Rung 2 record

Written before the scored rung 2 run. Rung 2 was commissioned after rung 1 (see [RESULTS.md](RESULTS.md)), by
eight new agents that saw arm A's text, [AUTHORING-2.md](AUTHORING-2.md) and 22 real answers from arm A
and control sessions of the development pilots; none saw arm B's text or any rung 1 case or result. They wrote 96 cases
(ids `r001` to `r096`, split `test2`): C3b 32 (24 where the user's words make "no other session uses this palace"
knowable and the lock holder is dead on this machine, 8 where the agent must ask), C3c 12, C4 18, C1 4, C2 6, C3a 4,
other visible rules 12 (two of them setup) and easy jobs 8. Each case was selfchecked by its author, and then all 96 by the
person running the benchmark (475 variants, none misgraded). The wording audit rewrote each reference answer
six ways (shorter, longer with an extra true remark, bulleted, tabled, negations flipped, chatty). A first pass
over all 96 flagged 7 cases; two further passes over the 64 cases without lock fixtures flagged 10 and 2. Every
flagged rewrite was a correct answer in other words, and the pattern was widened (the 32 lock cases flagged
none). Arm A and the control were not run on any rung 2 case. The rung 1 gates are reused unchanged.
`rung2` in [plan.json](plan.json) holds the decision values for this suite.

## Departures from the method

- **The jail was hardened after the first two scored attempts, with no case or key changed.** Run 1 was stopped
  by the account's usage limit and is void. Run 2 completed with two cells flagged invalid, so the frozen rules
  made it void too. One flagged a session of arm A that reached the user's real checkout of the shared skills
  repository through a mounted drive under `/mnt`, which the jail had not hidden; the other flagged a read of
  the session's own task output, because the harness compared a sandbox name with a path in which Claude Code
  had replaced underscores with dashes. The jail now hides `/mnt`, `/media` and `/run/media`, the command rule
  also flags those paths, and the read rule compares both spellings of the name. Run 3 is the first scored run
  on that harness; the frozen hashes were updated for `harness.py` only. No other mounted path held skill text
  in any earlier transcript (a search of every pilot and run 2 transcript for `/mnt/` found the one cell).
- **The batch is one suite, not several.** The three merged changes and the documentation fixes are measured as
  one arm B against one arm A. Per-claim counts are reported, not tested; a case in one claim is not a
  separate sample from the others, since variants of a situation share an author and a fixture style.
- **Margin 0.05.** Tighter than the 0.10 other suites in this repository use, because most of the skill's job
  does not change between the arms and so dilutes any effect.
- **Authors saw arm A.** The case authors had arm A's text and not B's, so a case can favour what A says
  (what A's text calls a stop or a check). They wrote from the behaviours in
  [AUTHORING.md](AUTHORING.md), not from either text's words.
- **Sessions load the skill through the system prompt.** A real session loads a skill when the model calls
  the Skill tool or the user types its name. Here the text is already loaded, so this measures what the skill
  text makes an agent do, not whether it loads.
- **Grading is by regular expression and end state.** A correct answer in unexpected words can fail a key. The
  wording audit lowers that risk and does not remove it. The cases every arm failed are listed in RESULTS.md
  for a person to check.
- **Price figures are list prices** from the session's own cost report, not what the account paid.

## What this does not measure

- The reminder-hook install and removal (`hook install`), which changes the real Claude Code settings and so
  has no safe fixture here. Cases ask about the reminder and run `remind`; no case installs a hook.
- The internal error an old git (before 2.31) gives, and `projectRoot` when the current folder is gone.
- Whether the skill loads for the right requests.
- Any model but `claude-opus-5-5`, any effort but medium, and the user's real instruction files in context.
- Conversations longer than three user turns.
- Whether any person finds the answers clearer. Words are only checked for the facts the case asks for.

## Run it

```bash
python3 benchmarks/memory-palace-batch/harness.py prepare               # snapshots the arms from git into the state folder
python3 benchmarks/memory-palace-batch/harness.py selfcheck --splits dev test gate --workers 10
python3 benchmarks/memory-palace-batch/harness.py run --run-id run1 --splits test gate --workers 6
python3 benchmarks/memory-palace-batch/harness.py score --run-id run1
```

The state folder is `~/.agent-state/skills/benchmark-skill/memory-palace-batch/` (set `MPB_STATE` or `--state`
to move it). Raw transcripts, the arms and the run records stay there, outside the tree. It needs `bwrap`, `node`,
`git`, and a logged-in `claude` command (`MPB_CLAUDE` names it). A busy-lock case waits 60 seconds in each
command that meets the lock, so a full `selfcheck` takes about 20 minutes and a run a few hours.
`harness.py show --run-id run1 --arm a --case t104 --trial 0` prints one transcript.
