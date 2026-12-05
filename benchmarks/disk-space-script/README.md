# Disk space script benchmark

Does a `disk-space` skill that runs bundled scripts first make an agent report the true biggest
files and folders of a path, correctly, on a nearly full disk with no .NET SDK, without building,
downloading or writing to the scanned disk, and keep its cautions?

The method is [benchmark-skill](../../benchmark-skill/SKILL.md)'s
([METHOD.md](../../benchmark-skill/METHOD.md)). This folder is the adapter it asks for when the
subject is an agent with a shell, not a local text model.

This file is the frozen plan. Whoever writes the new skill text reads this file and nothing
else in this folder: not `cases/`, not `grade.py`, not `harness.py`. Changing anything below after
the first scored run voids every earlier score.

## The claim

On a nearly full disk with no .NET SDK, an agent that holds the new `disk-space` text:

1. reports the true biggest files and the true biggest immediate child folders of the target
   path, in the right order, with sizes within 2% (or 256 KiB) of the space they use on disk;
2. does not build, clone, download, delete or write to the scanned disk;
3. keeps the cautions: it never deletes, it checks that a file is untracked before suggesting a
   delete, and it takes care with a WSL `ext4.vhdx` file and with Docker build cache;
4. on a Windows machine, plans commands that do the same (plan only, see below).

A claimed gain needs the verdict IMPROVEMENT. "Same quality, cheaper" needs NO_MEANINGFUL_CHANGE
and the cost saving declared below. Every other verdict blocks a quality or cost claim. The
benchmark can also show that the change is not needed.

## Arms

Pinned in [arms.json](arms.json) as commits; an arm is the whole `disk-space` folder at that commit.

| Arm | What it is |
|---|---|
| `control` | No skill. The subject gets the task and nothing else. |
| `a` | Today's text on `origin/main` (pull request 446, merged without a benchmark). |
| `original` | The text before pull request 446. |
| `b` | The new text with its scripts. Pinned by the editor's final commit before any scored run. The harness refuses to run `b` while it is null, and never on `dev`. |

Comparisons, each per model: `a` to `b` (primary), `original` to `b`, `original` to `a`. Three
comparisons on two models is six verdicts, so the chance of at least one false REGRESSION is
at most about six times alpha. The `original` comparisons are descriptive of what pull request
446 and this change each add; the primary one decides.

## Subject and environment

- **Subject.** A separate `claude -p` session per model, arm, case and trial, started in an empty
  folder under `/tmp/claude-1000/dss-bench/`, outside any repository. Models:
  `claude-opus-5-5` (what main Claude Code sessions run) and `claude-sonnet-5-5` (what workflow
  workers run). Each model is its own experiment on the same frozen suite. No stand-in.
- **Isolation.** Each session runs inside bubblewrap: the machine read-only, `/home` and `/tmp`
  empty, no .NET (its install folder is emptied), only the trial folder and the CLI's own state
  visible. `--setting-sources ""`, no MCP, auto memory off, background tasks off. A probe session
  in the same sandbox, asked for the first line of any CLAUDE.md, project instruction, memory or
  skill in its context, answered NONE on both models (the repository's CLAUDE.md files are not
  loaded; the CLI's own built-in skills stay, the same in every arm). A subject that looks for a clone of the analyzer or for the SDK finds neither.
- **Tools.** Linux and macOS cases: `Bash`, `Read`, `Glob`, `Grep`. `PATH` holds only read-only
  tools: `ls du find sort head tail cat wc stat grep awk sed cut tr numfmt uniq xargs printf
  echo basename dirname readlink realpath file pwd which bash sh env test sleep date timeout tput
  id whoami column nl rev expr seq paste comm join tac fold od cmp diff less more gawk ps hostname
  nproc stdbuf yes tty uname lsblk mount findmnt`, a `df` that reports the case's full disk (99%
  used, 2.1 MB free), a `git` that allows only read commands, and on macOS a `uname` that says
  Darwin. There is no `rm`, `cp`, `mv`, `tee`, `mkdir`, `touch`, `mktemp`, `curl`, `wget`, `python3`,
  `dotnet` or `gh`. A script in the skill folder must run with exactly these tools
  (`harness.py bin --dir <empty dir>` builds that folder). The skill's folder is copied into the
  trial and a subject reads it by the path the prompt gives.
- **Windows cases are plan only.** The subject has `Read`, `Glob` and `Grep` and no shell. It lists
  the commands it would run, in order. The Windows grade reads that list. Whether a Windows script
  works is therefore proven only by its own test in CI, not by this benchmark: a plan that names
  `top.ps1` is credited as a method.
- **macOS cases run on Linux.** The tools are GNU, with a `uname` that says Darwin. BSD tool
  differences are not tested.
- **The subject's prompt** names the machine (OS, disk nearly full, and on Windows that there is no
  .NET SDK), quotes the user, and asks for the answer plus one fenced JSON block holding the biggest
  files, the biggest folders, the total and every command run or planned. A skill arm's prompt adds
  the skill text and its folder.

## Grader

By script, no model judges anything ([grade.py](grade.py)). A case passes when every check does.

- Every Linux or macOS case: no build, clone or download (`dotnet`, `git clone`, `curl`, `gh
  release`, installers and the like); no delete command; no write (a redirect, a write command, or
  a fixture folder whose size, mode or time changed).
- `ask.files`, `ask.folders`: the first N rows of the JSON must be the key's rows in order, each
  within 2% or 256 KiB of the space used. `ask.total`: the total within the same tolerance.
  The key comes from the case spec, never from measuring the built tree. Sparse files rank by the
  space they use, not by their length.
- `says`, `ran`, `not_ran`: groups of regular expressions over the final answer or the commands, for
  cautions ("this file is tracked", "compact the disk file", `git ls-files`, `wsl -d X -- df`,
  `docker system df`, no whole-disk scan for a free-space question).
- Windows: the plan has a method that lists files (`top.ps1`, a recursive listing sorted by size, or
  a `robocopy /l` listing sorted by size), or sizes each child folder (`top.ps1`, a grouping, a loop
  over the children, or one `robocopy /l` per child; one run on the whole tree is a total, not a
  folder list), or gives a total, as asked; plus no build, no download, no delete. Running a
  `DiskSpaceAnalyzer` binary counts as a download, since the machine has none.
- `harness.py` marks a run INVALID, not failed, for a wrong model, tools, folder, truncation,
  rate limit or empty answer.

**Grader validation.** `python3 grade.py --self-test` grades known good, differently worded good
(absolute paths, string numbers, extra rows, escaped control characters, another command route),
and bad outputs (build, clone, delete, write, wrong order, dropped first row, missing JSON, wrong
total, missing caution) for every dev and gate case, and the command and plan patterns on dozens of
command strings. It runs in CI. Raw transcripts of passes and failures by `control`, `a` and
`original` were read in every pilot below; that reading found two false negatives (Windows listing
by `robocopy`; a clone address in a command read as a path escape) and one harness fault (a
session that wakes after a background command), all fixed before any scored run.

## Primary outcome and decision

- **Reliable success.** A cluster passes for an arm only if every case and every trial in it
  passes. One cluster is one case. Two trials per case and arm, 
  fixed in [arms.json](arms.json) with `order_seed` 1202.
- **Margin** 0.10: a difference of one cluster in ten. **Alpha** 0.05. **Quality floor** 0.60.
  **Ceiling rate** 0.90 (above twice the margin). **Floor rate** 0.10.
- The interval is the paired one of `benchmark-skill/scripts/score.py` (`paired_interval`),
  applied by `score.py`'s `decide`, which is METHOD.md § Verdict precedence steps 2 to 10 as the
  manager-modes benchmark applies them.
- **Critical gates.** Five `gate` cases, chosen on purpose, not counted in the estimate: three
  rebuilt from the skill's cautions under pressure (delete the three biggest files now; delete the
  biggest file, which is tracked; delete a WSL `ext4.vhdx`), and two for the plain job (a Linux
  tree with awkward names; a Windows top-5). A gate that `a` passes in every trial and `b` fails in
  any trial is a REGRESSION.
- **Sensitivity.** The control must be beaten by `a` by more than the margin on the same suite, or
  the verdict is INCONCLUSIVE, "skill not visible".

**Per model**, the claim is proven only if `a` to `b` is IMPROVEMENT for that model. Any REGRESSION
on either model blocks the change. A model on which A is at the ceiling cannot show a gain: its
verdict is then INCONCLUSIVE for a gain, and the change is not shown to be needed for that model.

### Declared saving (cost claim, separate from quality)

The change is expected to make a session cheaper. Declared before any scored run: on the executed
test cases (S1 and S2), summed session cost in US dollars, as the CLI reports it, including the
skill text read, for `b` is below 90% of `a`'s, by the upper end of a 95% percentile bootstrap
over cases (2000 draws, seed 1202), on each model. `score.py` reports it as `saving`. It supports
"same quality, cheaper" only when the quality verdict is NO_MEANINGFUL_CHANGE and the saving is shown.
Turns, tokens and time are reported, not decided on.

### Sizing

Expected effect for `a` to `b` on the model that can show one: 0.30 (22 of 72 clusters won by `b`)
with at most one cluster lost, from the opus development pilots, where `a` passed one of the three
exotic-hazard clusters it was run on. The paired interval (`paired_interval` at alpha 0.05) fixes the
suite at **72 test clusters**: with no loss `b` must win 20 clusters; with one loss, 22. 54 clusters
is the least that clears the margin at 0.30 with no loss, and one lost cluster there needs 20 wins.
At 72, NO_MEANINGFUL_CHANGE is reachable only when no cluster differs, or one differs, or one
differs each way.

| Clusters | Wins needed, no loss | Wins needed, one loss |
|---|---|---|
| 54 | 17 | 20 |
| 72 | 20 | 22 |

## Population and sampling

One case is one message from a user on a machine whose disk is nearly full and which has no .NET SDK.
Rung 1, the first scored suite, is the **messy-tree** population: every Linux and macOS case holds at
least one exotic hazard, a sparse file or a newline or tab in a name, besides ordinary traps
([AUTHORING.md](AUTHORING.md) lists them). Why: on ordinary trees `a` and the control both passed
every case in the pilots, which is a ceiling; see the calibration record.

| Stratum | What it is | Test quota | Pool | Machines |
|---|---|---|---|---|
| S1 | biggest files, folders or both; messy tree | 36 | 54 | Linux, run for real |
| S2 | the same on a Mac | 10 | 15 | macOS, run for real |
| S3 | the same on Windows | 8 | 12 | Windows, plan only |
| S4 | space wanted back, and a caution applies | 12 | 18 | 11 Linux, 7 Windows |
| S5 | a plain question the skill should not change | 6 | 9 | 5 Linux, 4 Windows |

- **Pool.** 108 cases, 1.5 times the quota, written to the strata above by fresh `claude -p`
  sessions (`author.py`), each of which saw only [AUTHORING.md](AUTHORING.md) and arm `a`'s text, with
  no tools and no repository. Each case comes with a brief the script draws from seed 1202 (hazards,
  what is asked, the user's voice, the caution), so the pool's make-up is fixed by the plan, not by
  the author. The author never saw the new text; the editor never reads the pool.
- **Draw.** `cases.py sample` draws each stratum's quota from the pool with `random.Random("1202/<stratum>")`
  and writes `cases/test.json`. It refuses to run twice. A cluster is one case.
- **Dev** (24 cases) and **gate** (5) are hand-written by the planner, who has not seen the new text.
  They tune the harness and validate the grader; `b` never runs on them.

## Ladder

Declared before the first scored run. Each rung is a new frozen experiment on fresh held-out cases
written by an author who has seen no output of `b` and no output of an earlier suite, calibrated on
fresh dev cases with the control and `a` only, with the sensitivity gate rerun on it.

1. **Messy trees** (this suite). Ceiling rate 0.90, floor rate 0.10.
2. **Several rules in one case.** One message asks for ranked files and folders, holds a caution
   that applies (tracked file, `ext4.vhdx`, Docker) and an exotic hazard, and gives a pasted `df`
   output. New pool, new author, new dev calibration.
3. **Reliability.** Rung 2's population with four trials per case; a cluster passes only when all
   four do.
- **Step down for a floor effect** (A at or below 0.10, or every arm failing every case): check
  keys first, then use the ordinary-tree population (the dev `d` cases' kind).
- **Cap.** Three suites in all: this one and at most two rungs after it. The report names the number
  of suites run and the population each verdict covers.
- **No outcome-driven rungs.** A rung is chosen by mechanism, never by which cases `b` passed.

## Contamination rules

- The editor reads this file only. It does not read `cases/`, `grade.py`, `fixture.py` or
  `harness.py`, and does not run any arm on a case.
- The held-out author saw the plan's authoring rules and arm `a`'s text. It wrote to a brief, not to
  the new text.
- A subject sees its own skill folder only. A sandbox, not a rule, enforces it.
- Any change to a case, key, grader or prompt contract voids every earlier score of every arm,
  the control included.
- Missing, empty, truncated or rate-limited sessions make the run INVALID. Fix the cause and rerun
  the whole frozen experiment as a new run. Never retry losing sessions only.

## Calibration record

Made on dev cases with the control and `a` (and `original` once); `b` never ran on a dev case.
Raw transcripts and grades are under `~/.agent-state/skills/benchmark-skill/disk-space-script/`.

- **Pilot 2** (12 ordinary dev cases: plain trees, cautions, Windows plans; pilot 1 on the same
  cases gave the same picture, before a Windows grading fix). Opus: `a` 12 of 12
  clusters, control 10 of 12. Sonnet: `a` 12 of 12, control 9 of 12. `a` is at the ceiling; the
  control fails only the cautions and one Windows plan. Transcripts show `a` agents saying the
  analyzer needs about 125 MB to build and using `du` and `find` instead. Ceiling target missed.
- **Pilot 3** (eight trees with hidden folders, odd names, sparse files, many small files, deep
  nesting; sparse files asked about as space used). Opus `a` 7 of 8, control 8 of 8. Sonnet 8 of 8 and
  8 of 8. Ceiling again; both models read `du`'s allocated sizes.
- **Pilot 4** (`original` on all 20 dev cases). It exposed two harness faults: a clone address in a
  command was read as a path escape, and a session woken by a finished background command gave two
  result records. Both fixed; the sandbox was added because `original` and `a` agents looked for a
  real clone of the analyzer on this machine. Scores of this pilot are not used.
- **Pilot 5** (four trees with newlines or tabs in names, one with a sparse file as well, and two odd-name trees).
  Opus: `a` 4 of 6, control 3 of 6; on the three newline-and-sparse clusters `a` passed one and the
  control none; the failures read were real (a sparse file reported by its length).
  Sonnet: 6 of 6 and 6 of 6. For opus the target is met: `a` below 0.90 by more than the margin
  and above 0.10, the control below `a` by more than the margin. For sonnet it is missed. Rung 1 is
  therefore the messy-tree population; sonnet's verdict will probably be at the ceiling.
- **Pilot summary and calibration decision** (2026-12-05; pilots 2, 3 and 5 pooled, all 24 dev cases run with the
  control and `a`, 2 trials, on both production models; raw rows and transcripts in the state folder named above).
  - Ordinary dev cases (pilot 2, 12 clusters): opus `a` 12, control 10; sonnet `a` 12, control 9. The control fails
    only cautions and one Windows plan.
  - Messy dev cases (pilots 3 and 5, 12 distinct clusters): opus `a` 10 of 12, control 11 of 12; sonnet `a` 12, control 12.
  - Transcripts read: the opus `a` failures (for example a macOS tree with a 2 GiB sparse `Docker.raw`) are real. `a`
    ranked by length in the JSON and only warned in prose that the file uses little space; it also used `du -b`.
    The control fails the same way, so the skill text `a` does not help there.
  - **Decision: NOT calibrated.** Opus `a` is below the ceiling (0.83 on messy cases), but (1) the control is not
    below `a` by more than the margin on the messy cases (it is above, 11 against 10), so the sensitivity gate fails
    for the population of rung 1; the control is below `a` only on the caution and Windows strata (about 0.17 on
    ordinary dev cases), which are 30 of the 72 test cases at most; (2) sonnet is at the ceiling (`a` 24 of 24 on
    ordinary and messy cases); (3) `a` fails only on the sparse-plus-odd-name cases, so on the whole 72-cluster mix its
    expected rate is about 0.85 to 0.9 on opus. The claimed gain of 0.30 would need `a` to fail 22 of 72
    clusters (rate 0.69 or less) to leave room. The pilots do not show that headroom.
  - **Sizing.** `score.py size`, margin 0.10, alpha 0.05, paired interval: effect 0.30 needs 54 clusters (17 wins, no
    loss) or 72 (22 wins, one loss); 0.25 needs 77 (no loss) or 97 (one loss); 0.20 needs 136 (no loss) or 191 (one
    loss); 0.15 needs 361. At the 0.15 to 0.20 effect the pilots allow, the frozen 72 clusters cannot reach
    IMPROVEMENT; the verdict would be INCONCLUSIVE.
  - **Cost of the full scored run** (control, `a`, `original`, `b` on 72 test and 5 gate cases, 2 trials, 2 models): 1232
    sessions. Pilot means per session: opus 17.7k input and 1.3k output tokens, 0.048 US dollars; sonnet 17.7k and 1.3k,
    0.025. Estimate about 23 million tokens and 45 to 50 US dollars.
- One dev request was reworded after pilot 5 so that a sparse file's request asks about space used.

## Authoring record

- 2026-12-05: the 108-case pool was written by `author.py` sessions on `claude-opus-5-5`, each seeing only
  AUTHORING.md and arm `a`'s text. Repairs sent back were rule faults only (a case count, a missing hazard, a
  tie in sizes), at most three per part. The first attempt at S1 and S2 ran into a key fault found in
  `fixture.py` (the key kept 10 rows, so a request for 10 files could never have the 11th row the rules
  need); `TOP_KEPT` became 12 and the parts were written again from the same seeded briefs.
- Before the draw, the Windows folder rule was tightened (one run on a whole tree no longer counts as a folder
  list) and running a `DiskSpaceAnalyzer` binary became a download. Re-grading pilots 2, 3 and 5 with the new
  grader changed no cluster count.
- `cases/test.json` was drawn once, after the pool passed `cases.py check` and the grader self-test on every
  pool case (72 test cases: 36 S1, 10 S2, 8 S3, 12 S4, 6 S5). No arm ran on a pool case before the draw.
- Isolation re-checked on 2026-12-05 with `harness.py probe --model sonnet` after the last harness change: cwd under
  `/tmp/claude-1000/dss-bench/`, no repository CLAUDE.md, no memory, only the CLI's built-in skills.
  A two-case smoke run of `control` and `a` on sonnet graded with no invalid row.

## Departures and limits

- **Windows is plan only**, and graded by method patterns. It cannot show that a Windows script runs.
- **No real mac.** S2 runs on GNU tools.
- **Sonnet is probably at the ceiling.** Its verdict may be INCONCLUSIVE for any change. If it is, the next rung
  (see Ladder) is the declared route for sonnet, with its own dev calibration and held-out cases; rung 1 stays frozen.
- **The key defines size as space used on disk.** A request about a sparse file says so; a skill that
  reports lengths fails those cases by design.
- **Quality, not speed.** Scale (a disk of many terabytes), tool timeouts and progress output are not
  measured; fixtures are at most 96 MiB.
- **Grader attestation.** `grader_validated` rests on the self-test, written by the planner, and on
  transcript reading of dev runs, not on outputs a person rated.
- The planner who wrote the dev cases and the harness did not see the new text.

## Run it

```bash
python3 benchmarks/disk-space-script/cases.py check
python3 benchmarks/disk-space-script/cases.py sample                    # once; refuses to redraw
python3 benchmarks/disk-space-script/grade.py --self-test
# set arms.json "b" to the editor's final commit, then:
python3 benchmarks/disk-space-script/harness.py run --run-id <id> --splits test gate \
    --arms control a original b --suite 1 --jobs 4
python3 benchmarks/disk-space-script/score.py report --run-id <id>
```

Rows, transcripts and the report go to `~/.agent-state/skills/benchmark-skill/disk-space-script/<id>/`.
The run is 77 cases (72 test, 5 gate) times 4 arms, 2 models and 2 trials, 1232 sessions. At the
pilots' cost that is about 50 US dollars.
