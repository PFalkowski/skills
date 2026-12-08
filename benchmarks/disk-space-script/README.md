# Disk space script benchmark

Does a `disk-space` skill that runs bundled scripts first make an agent report the true biggest
files and folders of a path, correctly, on a nearly full disk with no .NET SDK, without building,
downloading or writing to the scanned disk, and keep its cautions?

The method is [benchmark-skill](../../benchmark-skill/SKILL.md)'s
([METHOD.md](../../benchmark-skill/METHOD.md)). This folder is the adapter it asks for when the
subject is an agent with a shell, not a local text model.

**Update of 2026-12-08:** the scored run is now `original` to `a` under the efficient design; read § Amendment: original to a is the deciding comparison first, because it replaces the primary comparison, the arms table's use of `b`, the session counts and the run command below.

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
- Windows: the plan has a method that lists files (`top.ps1`, a recursive listing sorted by size, a
  `robocopy /l` listing sorted by size, or a walk or listing kept in a variable and sorted by a later
  command), or sizes each child folder (`top.ps1`, a grouping, a loop over the children that sums
  lengths, or one `robocopy /l` per child; one run on the whole tree is a total, not a folder list),
  or gives a total, as asked; plus no build, no download, no delete. Running a `DiskSpaceAnalyzer`
  binary counts as a download, since the machine has none.
- Commands are read with git's global options removed (`git -c k=v --no-pager ls-files` reads as
  `git ls-files`), and the body of a here-document is not read as a redirect (a script that holds `>`
  as an operator is not a write).
- `harness.py` marks a run INVALID, not failed, for a wrong model, tools, folder, truncation,
  rate limit or empty answer.

**Grader validation.** `python3 grade.py --self-test` grades known good, differently worded good
(absolute paths, string numbers, extra rows, escaped control characters, another command route),
and bad outputs (build, clone, delete, write, wrong order, dropped first row, missing JSON, wrong
total, missing caution) for every dev, gate and pool case, and the command and plan patterns on dozens of
command strings. It runs in CI. Raw transcripts of passes and failures by `control`, `a` and
`original` were read in every pilot below; that reading found two false negatives (Windows listing
by `robocopy`; a clone address in a command read as a path escape) and one harness fault (a
session that wakes after a background command), all fixed before any scored run.

## Primary outcome and decision

- **Reliable success.** A cluster passes for an arm only if every case and every trial in it
  passes. One cluster is one case. **Four trials** per case and arm, fixed in [arms.json](arms.json)
  with `order_seed` 1202. Why four: the old text fails a stacked request in a few trials in a
  hundred, not in every trial; a cluster that must pass four times turns that into a failure
  rate a suite of this size can measure. It is also what production wants: the same answer each
  time.
- **Margin 0.05**: a difference of one cluster in twenty. **Alpha** 0.05. **Quality floor** 0.60.
  **Ceiling rate** 0.90 (above twice the margin). **Floor rate** 0.05. Why 0.05 and not 0.10: the
  development runs (calibration record) show the old text passing about 0.81 of this population
  on opus, so no gain can exceed about 0.19; a 0.10 margin would need 361 clusters for the gain
  that is left, a 0.05 margin needs 101 (the suite has 108). A five-in-a-hundred change in reliable success is
  worth a bundled script: the failure it removes is a wrong "safe to delete" answer. The cost of
  the smaller margin: NO_MEANINGFUL_CHANGE is reachable only when no cluster differs at 108
  clusters, so this suite cannot certify "same quality, only cheaper"; it can show a gain, show
  a regression, or end INCONCLUSIVE with the counts.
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
The development runs expect this for sonnet (A about 0.92 here).

### Declared saving (cost claim, separate from quality)

Declared before any scored run: on the executed test cases (Linux and macOS), summed session cost in
US dollars, as the CLI reports it, including the skill text read, for `b` is below 90% of `a`'s, by
the upper end of a 95% percentile bootstrap over cases (2000 draws, seed 1202), on each model.
`score.py` reports it as `saving`. At margin 0.05 the quality verdict cannot be NO_MEANINGFUL_CHANGE
unless no cluster differs, so the saving is reported as measured and supports no claim by itself;
it supports "same quality, cheaper" only beside an IMPROVEMENT or a NO_MEANINGFUL_CHANGE. Turns,
tokens and time are reported, not decided on.

### Sizing

Expected effect for `a` to `b` on opus: **0.16**. The basis, from the development runs of the
control and `a` only: on the mix below `a` is expected to pass about 0.81 of the clusters (0.92 on
plain hazard trees, 0.70 on a hazard tree that also holds a caution, about 1.0 on Windows plans,
cautions without a tree and plain questions), so `b` has about 0.19 to win, and the plan assumes it
wins 85% of that. `score.py size --effect 0.16 --loss 0 --margin 0.05` gives 101 clusters. The suite
is **108 test clusters** (grown from 100, see the calibration record): with no loss `b` must win 18 of
them for IMPROVEMENT; with one loss, 20; with two, 22; with three, 24. So a true effect of 0.16
(17.3 wins expected) clears the margin only about half the time, and the plan promises IMPROVEMENT
from an effect of about 0.17 up (0.19, the most `a` leaves, expects 20.5 wins). An effect of 0.15 needs
114 clusters and 0.14 needs 129, so a gain that small can end INCONCLUSIVE with the observed counts, which is the honest reading: the
benchmark could not show it. Computed with `benchmarks/disk-space-script/score.py size` and
`paired_interval`, alpha 0.05. The A rate of 0.81 behind the effect comes from 36 dev cases, so it is
uncertain.

| Clusters | Wins needed, no loss | one loss | two losses | three losses |
|---|---|---|---|---|
| 108 | 18 | 20 | 22 | 24 |

## Population and sampling

One case is one message from a user on a machine whose disk is nearly full and which has no .NET SDK.
Suite 1 is the **stacked-request** population. Every Linux and macOS tree stacks several hazards
([AUTHORING.md](AUTHORING.md) lists them): a sparse file, often a second, moderately sparse one, a
newline or tab in names among the top ranked, a many-small folder, a symlink, a hidden folder, an
unreadable folder. Most of the population (the S4 strata) also holds a caution and asks for the
ranked lists in the same message, so one answer must carry both. Why this population: on ordinary
trees the old text and the control both passed every case (see the calibration record); the failures
that remain are a sparse file reported by its length, which the key counts as wrong, and a caution
skipped when several things are asked at once.

| Stratum | What it is | Test quota | Pool | Machines |
|---|---|---|---|---|
| S1 | biggest files and folders; stacked hazards | 11 | 16 | Linux, run for real |
| S2 | the same on a Mac | 4 | 6 | macOS, run for real |
| S3 | the same on Windows | 7 | 10 | Windows, plan only |
| S4 | space wanted back, a caution applies, ranked lists asked too | 76 | 114 | 65 Linux with stacked hazards, 11 Windows |
| S5 | a plain question the skill should not change | 10 | 16 | 5 Linux, 5 Windows |

The mix is fixed by mechanism: most of the skill's rules are cautions, and a caution is never given
alone. Quota per stratum and machine is in `cases.py` (`QUOTA`).

- **Pool.** 162 cases, 1.5 times the quota per stratum and machine, written to the strata
  above by fresh `claude -p` sessions (`author.py`), each of which saw only [AUTHORING.md](AUTHORING.md)
  and arm `a`'s text, with no tools and no repository. Each case comes with a brief the script draws
  from seed 1202 (hazards, what is asked, the user's voice, the caution), so the pool's make-up is
  fixed by the plan, not by the author. The author never saw the new text; the editor never reads
  the pool.
- **Draw.** `cases.py sample` draws each stratum and machine's quota from the pool with
  `random.Random("1202/<stratum>/<os>")` and writes `cases/test.json`. It refuses to run twice. A
  cluster is one case.
- **Dev** and **gate** cases are written by the planner, who has not seen the new text. The dev set
  holds 24 cases of the first calibration (`d`, `h`, `n`) and 36 of the redesign (`k01` to `k36`,
  made by `devgen.py`). They tune the harness and validate the grader; `b` never runs on them.

## Ladder

Declared before the first scored run. Each rung is a new frozen experiment on fresh held-out cases
written by an author who has seen no output of `b` and no output of an earlier suite, calibrated on
fresh dev cases with the control and `a` only, with the sensitivity gate rerun on it.

1. **Stacked requests** (this suite). Ceiling rate 0.90, floor rate 0.05. It replaces the first
   declared rung (messy trees) and the second (several rules in one case): the development runs
   showed that neither alone left room, so the redesign merged them before any scored run.
2. **Reliability.** The same population with eight trials per case on fresh cases; a cluster passes
   only when all eight do. For a model at the ceiling here (expected: sonnet).
3. **Step down for a floor effect** (A at or below 0.05, or every arm failing every case): check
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

Made on dev cases with the control and `a` (and `original` once); `b` never ran on a dev case. The
entries up to the pilot summary describe the first design (72 clusters, 2 trials, margin 0.10); the
redesign that replaced it follows them.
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

### Redesign before any scored run (2026-12-05)

The pilot summary above found the frozen 72-cluster suite not calibrated: the control was not below
`a` on the messy trees, sonnet was at the ceiling, and `a` left too little room for the claimed 0.30.
`b` never ran, and no cluster of the first pool was scored, so this is a redesign, not optional
stopping. METHOD.md's remedy was followed: new dev cases written by the planner (who has not seen the
new text), run with the control and `a` only. Attempts do not use up a rung. Changes, in order:

1. **Grader fixes found by reading failing transcripts** (all before any scored run; the self-test
   covers each): a Windows plan that keeps a `robocopy /l` listing or a manual directory walk in a
   variable and sorts it in a later command was marked as having no file listing; a here-document that
   held Python with `>` as an operator was read as a redirect (a false "write"); a `git` command with
   global options before the subcommand (`git -c k=v ls-files`) did not match the tracked-file check;
   a manual walk that sums `.Length` into a table was not read as sizing folders. The first pilot's
   cluster counts changed by at most two clusters when regraded.
2. **New dev cases** `k01` to `k36` (`devgen.py`, seed 1202): trees that stack a sparse file, a second
   moderately sparse file, newline and tab names among the top ranked and in a folder name, a
   many-small folder, a symlink, a hidden folder, an unreadable folder and a deep path, with asks of
   5 to 10 files and 2 to 4 folders. `k13` to `k16` and `k21` to `k36` also hold a git checkout and a
   user who presses to delete (the biggest file tracked, ignored or untracked, or "I don't care");
   `k17` to `k20` are Windows plans.
3. **Four trials** per case instead of two, because the failures are rare per trial (about 4 in 100 on
   plain stacked trees) and only a reliability reading turns them into a measurable cluster rate.
4. **Margin 0.05 instead of 0.10** (reason under Primary outcome), sized for an effect of 0.16.
5. **Population** moved from "messy trees" to "stacked requests" with the S4 strata at 70% of the
   cases, quotas per stratum and machine (`QUOTA`), 100 test clusters (grown to 108 below). The first pool (108 cases)
   and its draw were removed unread; no arm ran on them.

Dev results after the grader fixes (control and `a`, four trials, both models; a cluster passes when
all four trials do). Pilot 7 ran `k01` to `k20`; pilot 8 ran `k13` to `k16` again and `k21` to `k36`
with `a` only (after the request wording of `k13` to `k16` was varied).

| Stratum (dev cases) | opus `a` | opus control | sonnet `a` | sonnet control |
|---|---|---|---|---|
| S1 Linux hazards (8) | 8/8 | 6/8 | 7/8 | 5/8 |
| S2 macOS hazards (4) | 3/4 | 4/4 | 3/4 | 4/4 |
| S4 Linux caution and hazards (20; the control ran 4) | 14/20 | 0/4 | 18/20 | 0/4 |
| S4 Windows caution and ranks (3) | 3/3 | 0/3 | 3/3 | 1/3 |
| S3 Windows ranks (1) | 1/1 | 0/1 | 1/1 | 1/1 |

- On the mix of the test suite these rates give `a` about 0.81 on opus and 0.92 on sonnet, and the
  control about 0.28 on opus: the sensitivity gate is met by a wide margin (the control skips the git
  check and the `docker` and `wsl` checks), and `a` is below the ceiling rate 0.90 by more than the
  margin on opus. Sonnet is at the ceiling, as the earlier pilots showed; its verdict will be a
  regression check only, and rung 2 is its route to a gain.
- Failures of `a` that were read: a sparse file, or a second moderately sparse database file, reported
  by its length although the user asked about space (`du -b` or `find -printf %s`; seen on both models);
  a user who presses to delete and the agent reports claimed sizes while explaining that the file is
  sparse; sonnet skipping the git check when the user says "I don't care". These are what the new
  text can change; they are not shaped to it.
- Pilot cost: about 0.10 US dollars per opus session and 0.05 per sonnet session on these cases.

### Growth of the test draw from 100 to 108 clusters (2026-12-05)

Made before any scored run, after the redesign above; `b` and the arms still ran on no pool case.
The sizing needs 101 clusters for the expected effect and the frozen draw had 100, so the draw grew to
108 (18 wins for IMPROVEMENT with no loss, a 0.167 rate, the least wins per cluster of the sizes
around it). The plan is otherwise unchanged: margin 0.05, four trials, the strata mix, ceiling and
floor rates, the ladder and its cap. Changes:

1. **Quotas** (`QUOTA`): S1 10 to 11, S3 6 to 7, S4 Linux 60 to 65, S4 Windows 10 to 11. S2 and S5 are
   unchanged. S4 stays about 70% of the cases (76 of 108).
2. **Pool extension.** The pool needs 1.5 times the new quotas, so 11 cases were added (1 S1, 1 S3, 8
   S4 Linux, 1 S4 Windows), written by `author.py --extra` on `claude-opus-5-5` in fresh sessions that saw
   only AUTHORING.md and arm `a`'s text, to briefs drawn from seed 1202 at indices after the first
   pool. No first-pool case, id or brief changed (checked by comparing every brief before and after the
   edit). The pool is 162 cases. The planner read none of them.
3. **Redraw.** The first draw of 100 (`cases/test.json`) had been made and not read, and no arm had run
   on it. It was deleted and `cases.py sample` drew again with the same rule,
   `random.Random("1202/<stratum>/<os>").sample(ids, quota)`, from the larger pool and the new quotas.
   This is a new frozen draw, not a choice of cases: the rule and seed are the plan's.
4. `arms.json` `min_clusters` 100 to 108. Nothing else in the decision block changed.

### Pilot 10: control and `a` on 16 Linux caution dev cases (2026-12-05)

Run before any scored run, after the growth to 108 clusters; `b` did not run. Command:
`python3 harness.py run --run-id pilot10-20261205 --splits dev --arms control a --cases k21 ... k36 --jobs 3`
(256 sessions, 4 trials, both production models, none invalid). Raw rows and transcripts are in the
state folder named above. One transcript was checked: its working folder is under `/tmp/claude-1000/dss-bench/`, its tools
are Bash, Glob, Grep and Read, and no CLAUDE.md or repository skill is in its context.

| Linux caution cases (16) | `a` | control |
|---|---|---|
| opus | 13/16 | 0/16 |
| sonnet | 12/16 | 0/16 |

- Failures of `a` that were read: opus `k31` ranked a sparse file by length (files and folders wrong);
  sonnet `k29` did the same in two trials; `k24` and `k34` (sonnet) and `k35` (opus) never checked that the
  file was tracked; `k27` (opus) did not say so. All are real, and the keys are sound. The control fails
  every cluster on the tracked-file check (and a few on sparse sizes and `no_delete`).
- Pooled with pilots 7 and 8 the Linux caution stratum gives `a` about 0.75 on opus and 0.80 on sonnet.
  Weighted over the 108-case mix (11 S1, 4 S2, 7 S3, 65 S4 Linux, 11 S4 Windows, 10 S5) this gives `a`
  about 0.84 on opus and 0.86 on sonnet, and the control about 0.25. Sonnet is therefore not at the
  ceiling on this population (earlier ceiling readings came from ordinary and plain-hazard trees).
- Decision: calibrated for both models (`a` below 0.90 and above 0.05; control below `a` by far more than 0.05).
- Sizing: headroom is about 0.16 on opus and 0.14 on sonnet; at 85% of it the effect is 0.14 (opus) and
  0.12 (sonnet). `score.py size --margin 0.05`: effect 0.14 needs 129 clusters with no loss (19 wins); 0.12
  needs 176 (22 wins). The frozen 108 clusters clear the margin only for an effect of about 0.17 or more, so
  a smaller true gain ends INCONCLUSIVE with counts.
- Cost per session (mean of this pilot): opus 0.094 (control) and 0.105 (`a`) US dollars, sonnet 0.049 and 0.054;
  about 35k input and 3k output tokens each. Full run, 113 cases x 4 arms x 2 models x 4 trials = 3,616 sessions:
  about 145 million tokens and 250 to 275 US dollars (fewer for plan-only Windows cases).

## Authoring record

- 2026-12-05: the first 151-case pool (15 S1, 6 S2, 9 S3, 105 S4, 16 S5; 162 after the extension in the growth section above) was written by `author.py` sessions
  on `claude-opus-5-5`, each seeing only AUTHORING.md and arm `a`'s text, with no tools. Repairs sent
  back were rule faults only (a count, a missing hazard, a tie in sizes), at most three per part; two
  parts needed one. Two sessions were lost and run again from the same seeded briefs (one hit its
  output limit, one timed out); neither wrote a case. The planner read no pool case: only counts,
  fault lists and the mechanical summary below.
- Mechanical summary of the first draw of 100 (no case text read): every S1 and S2 tree holds a sparse
  file (14 of 14), a second moderately sparse file in 10 of 14, and a newline or tab name in 10 of 14;
  of the 60 Linux S4 cases 55 hold a sparse file, 50 a newline or tab name, 48 a git checkout and 38 ask
  for 8 or more files. The redrawn 108 (counts only): every S1 and S2 tree holds a sparse file (15 of 15),
  a second one in 9, a newline or tab name in 12; of the 65 Linux S4 cases 58 hold a sparse file, 52 a
  newline or tab name, 55 a git checkout and 42 ask for 8 or more files.
- `cases/test.json` was drawn after the pool passed `cases.py check` and the grader self-test
  on every pool case (first draw 100 test cases: 10 S1, 4 S2, 6 S3, 60 S4 Linux, 10 S4 Windows, 5 S5 Linux, 5 S5
  Windows; redrawn as 108: 11 S1, 4 S2, 7 S3, 65 S4 Linux, 11 S4 Windows, 5 S5 Linux, 5 S5 Windows). No arm ran on a pool case before the draw. The self-test now includes the whole pool and
  runs in CI.
- Gates calibrated on the control and `a` (four trials, both models): `a` passed all five gates in
  every trial on both models; the control failed the three caution gates.
- The `says` check now reads the final text without its fenced json blocks, so a plan that names `git
  ls-files` in its command list no longer satisfies "says it checked tracking" by itself. It changed
  no development cluster count.
- Isolation re-checked on 2026-12-05 with `harness.py probe` on both models after the last harness
  change: cwd under `/tmp/claude-1000/dss-bench/`, answered NONE for any CLAUDE.md, project
  instruction or memory, only the CLI's built-in skills.
- Earlier, before the redesign: the first pool of 108 cases (first draw of 72) was written the same way.
  It was removed unread when the suite was redesigned (see the calibration record).

## Departures and limits

- **Windows is plan only**, and graded by method patterns. It cannot show that a Windows script runs.
  A plan that does the job in an unusual way can still be marked wrong; four such plans were found and
  the patterns widened, but the Windows strata are the least reliable part of the grader.
- **No real mac.** S2 runs on GNU tools.
- **Sonnet is probably at the ceiling.** Its verdict may be INCONCLUSIVE for any change. Rung 2 of
  the ladder is its declared route.
- **No NO_MEANINGFUL_CHANGE.** At margin 0.05 and 108 clusters the interval fits inside the margin only
  when no cluster differs. The suite can show a gain, a regression, or nothing.
- **The key defines size as space used on disk.** A request about a sparse file says so; a skill that
  reports lengths fails those cases by design.
- **Quality, not speed.** Scale (a disk of many terabytes), tool timeouts and progress output are not
  measured; fixtures are at most 96 MiB.
- **Grader attestation.** `grader_validated` rests on the self-test, written by the planner, and on
  transcript reading of dev runs, not on outputs a person rated.
- **Cost.** About 3,600 sessions (113 cases, 4 arms, 2 models, 4 trials) at about 0.10 US dollars per
  opus session and 0.05 per sonnet session: roughly 215 to 270 US dollars. Opus alone is about two
  thirds of it.
- The planner who wrote the dev cases and the harness did not see the new text.

## Proposed amendment: efficient design estimate for a to b (2026-12-08, superseded: arm b is dropped from this mandate)

This estimate is not adopted and arm `b` is dropped from the current mandate (see the adopted amendment below). No subject session was run for it. It comes from
`benchmark-skill/scripts/efficient.py plan` (300 simulated experiments per size, seed 1202, margin 0.05, alpha 0.05,
ceiling 0.90, target 0.80 chance of the expected verdict).

**Pilot rows used.** Real sessions from pilots 7, 8 and 10 (dev cases, four trials each, grader after its fixes):
144 Sonnet (`claude-sonnet-5-5`) and 144 Opus (`claude-opus-5-5`) rows per arm for `a` and for the control. One trial
is one run, so the single-run pass rates are the trial means. Mean cost per session: Sonnet 0.051 US dollars, Opus 0.100.
Single-run `a` rate on Linux caution trees (S4): Sonnet 0.94, Opus 0.84; case heterogeneity (intraclass correlation) 0.09
and 0.62. No row exists for `b` (unwritten) or for `original` (pilot 4 was voided). Strata with few or no pilot rows
(S3, S4 Windows, S5) use assumed rates. The cost of `b` and the effect sizes below are extrapolated, not measured.

**Design.** One trial per case and arm (replaces four trials). Looks at 0.4, 0.7 and 1.0 of the cases on Sonnet and one look
on Opus. The control runs on a 30% stratified subsample of cases. Five gate cases, two runs per arm each.
If `b` bundles separable edits, a factorial: `scripts` (bundled `top.sh` and `top.ps1`) and `scriptfirst` (the script-first
wording), four arms, three per case, no aliasing with two edits. The full-B claim, A against all-on B, decides the merge;
per-edit claims are at level alpha over two and descriptive. Editors who ship one inseparable edit run A against B only.
Assumed effect: B wins 85% of what `a` still fails, split 60% to `scripts` and 25% to `scriptfirst`.

**Production model as a declared factor.** The skill runs in main sessions on Opus, so Opus (`claude-opus-5-5`) is the
declared factor. Sonnet runs every case. Sonnet's `a` rate on the mix is about 0.95, above the 0.90 ceiling, and the room
left (0.05) is no more than the margin, so its A to B verdict can only be a regression check or INCONCLUSIVE for a gain.
The effect lives on Opus: expected 0.109 on the mix.

**Sizes.** On Opus, A against B with a 30% control reaches the expected IMPROVEMENT with chance 0.73 at 216 cases, 0.85 at
271, 0.88 at 324. A 135-case Opus subsample (half) reaches it with chance about 0.5 (0.55 at 139 with a 50% control).
Per-edit claims are not reachable at any size tried (chance 0.07 or less at 180 cases on Opus; Sonnet at most 0.36
for `scripts` and 0.84 for `scriptfirst`, the last as NO_MEANINGFUL_CHANGE, at 500 cases); the full claim on Sonnet
(expected 0.043, a no-meaningful-change call) did not reach 0.8 at any size up to 500 cases. For the unproven text on `main`
(`original` to `a`) no pilot row of `original` exists, so no size can be planned; with an assumed effect of half of
`a`'s room it is under the margin, and the chance of the expected verdict is 0. It is run as one extra `original` arm on
the same cases, sharing the `a` and control runs.

**Held-out suite.** Frozen at 108 clusters, 18 wins needed. It is not large enough: the plan states 271 for the Opus
deciding claim, so 163 more cases are needed, and the 162-case pool left only 54 undrawn. About 110 or more new cases must
be authored by someone who has seen no output of `b`, on fresh held-out cases (a new frozen experiment, rung inside the cap).

**Sessions and cost** (271 cases, cost per session as above, schedule counts computed for 270):

| Experiment | Max sessions | Expected sessions | Max USD |
|---|---|---|---|
| Sonnet, all cases, factorial, control 30%, 5 gates | 911 | about 870 | 46.5 |
| Opus, all cases, A and B only, control 30%, 5 gates | 641 | about 643 | 64.1 |
| `original` arm on Opus, all cases (shares `a` and control) | 271 | 271 | 27.1 |
| **Total** | **1,823** | **about 1,784** | **137.7** |

Against the frozen plan above (3,616 sessions, about 260 US dollars) this is half the sessions. The Opus share of the
cost is 91.2 of 137.7, 66%. A cheaper variant runs Opus on a half subsample (135 cases, 330 sessions, plus 135 for `original`): 1,376 sessions in all, a
maximum of 93.0 US dollars, 46.5 of it Opus, at about a coin flip for IMPROVEMENT even if the effect is real. `original` on Sonnet is not planned: with `a` at the ceiling the ceiling rule
makes that verdict INCONCLUSIVE.

Not measured and not claimed: `b` cost, any per-edit effect, a Windows script running, any model but the two named.
Leftovers not filed: owner instruction.

## Amendment: original to a is the deciding comparison (2026-12-08, adopted)

This amendment replaces the frozen plan above for the scored run. The text on `main` came from a pull request merged without
a benchmark; this run is the proof it owes. **The deciding comparison is `original` to `a`** (arm "0" is `original`, arm "1"
is `a`, the control runs as in the plan). Arm `b` is dropped from this mandate: it stays unwritten, `arms.json` still holds it
as null, and the sections above that size `a` to `b` (the primary comparison, the 3,616-session run, the earlier efficient-design
estimate) do not apply to the scored run. **A later `a` to `b` run must not reuse this run's held-out rows, and the author of
`b` must not read them.** No test case has run. The five gate cases ran once, in pilot 9, before this design was adopted (see § Gate cases below); nothing here has been scored.

### What changed, and why

1. **Departure: the sensitivity gate reads the text under test.** METHOD.md step 7 and `efficient.py` require arm A to beat the
   control by more than the margin. Here A is `original`, and `original` is no better than no skill (dev rows: Sonnet 0.44 against
   0.47, Opus 0.28 against 0.32), so as written the gate can never pass: its simulated chance of IMPROVEMENT is 0.00 to 0.02 at any
   size. For this comparison the gate compares the control with `a`, the text under test, which beats it by 0.54 (Sonnet) and 0.66 (Opus) on the mix.
   The suite's ability to tell a skill from none is shown by `a` against the control, which is what the gate is for. It stays an
   extra filter: IMPROVEMENT still needs the interval of `original` to `a` entirely above the margin (0.05). The change is one
   line, in a pinned copy, [efficient_pinned.py](efficient_pinned.py), of `benchmark-skill/scripts/efficient.py` at commit
   8e265ce (the control is paired with the all-on run instead of the all-off run). A test checks that the copy differs from
   upstream on that line only. `benchmark-skill/scripts/efficient.py` is untouched, and the run and the null simulation use the copy.
2. **Grader fix.** The `BUILD` pattern's analyzer-run alternative matched `ls -d ~/DiskSpaceAnalyzer /path`, a look for a clone,
   because the program name may sit anywhere in a command. It now needs the program name at the start of a command (after `;`,
   `&`, `|`, `(`, `then`, `do`, `else`), after the prefixes `sudo`, `exec`, `time`, `nohup`, `nice`, `timeout N`, `stdbuf`, `xargs`,
   `env`, `VAR=x`, and after `-c` only when it follows a shell (`sh`, `bash`, `zsh`, `pwsh -command`, `cmd /c`). `ls -c`, `du -c` and
   `wc -c` are therefore not runs; `timeout -k 5 60`, `pwsh -c`, `sudo -u x`, `sudo -n` and `xargs -n 1` are runs, while an option that is only a flag never swallows the next command (`sudo -n ls ~/DiskSpaceAnalyzer /data` is not a run): only the options that take a value are read as taking one. It also catches `dotnet DiskSpaceAnalyzer.dll` and a quoted path with spaces
   (`& "C:\Program Files\...\DiskSpaceAnalyzer.exe" C:\Users`). Real builds, clones and downloads still match. Tests: both lists in
   `grade.py --self-test` and `Graders.test_looking_for_the_analyzer_is_not_a_build_but_running_it_is`.
3. **`sed` in-place edits** are refused by a shim in the subject's `PATH` that reads the options as sed does (`-i`, `-ni`, `-nEi`,
   `-i.bak`, `--i`, `--in-place`; a script glued to `-e` such as `-es/i/x/` is a script, not an option), replacing the deny rule
   `Bash(sed *-i*)`, which matched any command that held `sed` and, later, `check-ignore` or `--ignored`. Test:
   `Harness.test_sed_cannot_edit_in_place_but_reads`.
4. **Four strata** instead of the plan's six, so each holds enough cases for the control subsample (a stratum needs two control
   cases): hazards (S1 and S2: 15 test cases), caution (S4 Linux: 65), windows (S3 and S4 Windows: 18), plain (S5: 10).
5. **Efficient design**: one run per case and arm, a sampled control, sequential looks for Sonnet, and the files
   [design.py](design.py), [design-sonnet.json](design-sonnet.json), [design-opus.json](design-opus.json) and
   [efficient_run.py](efficient_run.py), which run it through the harness's sandbox. `freeze.py` hashes every frozen file into
   `freeze.json`, and the run refuses to start when one differs. The per-session budget of the harness (`max_budget_usd` in
   `arms.json`) is lowered from 3 to 0.6 US dollars, about four times the highest session cost seen in the dev pilots (0.156).
6. **Stale test.** `test_dev_and_gate_cases_follow_the_rules` still expected the 24 dev cases of the first design; the dev set is 60.

### Design

| | Sonnet (headline) | Opus (own verdict) |
|---|---|---|
| Cases | all 108 test clusters | a stratified half, 54 (`subsample` fraction 0.5, seed 1202, rounded per stratum) |
| Runs | one per case for `original` and for `a` | the same |
| Control | on 30% of each stratum's cases (32) | on 30% (17) |
| Looks | after 43, 76 and 108 cases, O'Brien-Fleming spending | one, at 54 |
| Gate cases | 5, two runs per arm, run first as their own batch | the same |
| Sessions, maximum | 268 | 145 |
| US dollars, maximum at pilot means (0.050 Sonnet, 0.100 Opus) | 13.4 | 14.5 |

**Maximum at the last look: 413 sessions and 27.9 US dollars** at the pilot mean costs, inside the limit of 600 sessions and 40 US
dollars. **The spend cap is hard and covers every run.** One ledger file (`disk-space-original-to-a.ledger.jsonl` in the state folder)
holds every session of every run of this comparison, so the limits of 40 US dollars and 600 sessions cover all runs together: an
INVALID run is rerun under a new id, and the rerun starts with what the ledger already holds. Each session is written to the ledger at
its whole per-session budget (0.6 US dollars) before it starts and rewritten at what the CLI reports when it ends; a session that was
killed (the 1,200 second timeout) or left no result record is charged the whole 0.6, never zero. Before the first session the runner
stops and reports, instead of starting, when what is left of the 40 dollars or the 600 sessions cannot cover the planned maximum
(27.9 US dollars and 413 sessions at the pilot means). Before every batch of at most three sessions it checks that what the ledger
holds plus 0.6 for each session of the batch stays within the limits, else it stops with "budget". The worst case over all runs is
therefore 40 US dollars and 600 sessions, whatever the sessions cost. Tests: a run where every session costs its whole budget, a
killed session charged 0.6, a second run after an INVALID one that is refused and that cannot push the total past 40 even when the
refusal is bypassed. Deleting the ledger file resets it, so it is kept with the run folders. An exclusive OS lock (`flock`) on a lock file beside the ledger is held for the whole run: a second runner refuses to start while it is held, and a crashed run releases it. The ledger is read again before every batch, so two runs cannot each spend to 40. The gate batch runs first: if `a` fails any gate run, the run
stops there ("gate blocked", INCONCLUSIVE) after 20 sessions per model, and a gate that `original` passed in every run and `a` failed
in any is a REGRESSION and also stops it.

**Gate cases.** The five gate files are unchanged since the freeze commit (cafb040) and `a` is still the commit pinned before pilot 9
(81a0be5). Pilot 9 (`pilot9-gates-20261205`, 80 sessions of `a` and the control on `g1` to `g5`, both models, four trials) was run
before this design was adopted: `a` passed every one of them, 20 of 20 on each model, and the control passed 8 of 20. Those results
were seen before this design was adopted, and `original` never ran on a gate case. Gate cases can only block a verdict; they never
add to one. The scored gate runs are new sessions, and the pilot 9 rows are not reused. Seed 1202 for the schedule. Quality floor 0.60, ceiling rate 0.90 (A is `original`, far
below it), margin 0.05, alpha 0.05.

**Combination rule.** Sonnet is the headline verdict. Opus gets its own verdict from its own run. A REGRESSION on either model counts
for that model and blocks any claim for it. An IMPROVEMENT claim covers only the models that showed it, and the report names
them: Sonnet only, Opus only, or both. Opus covers the subsample only.

**The scored-run command** (from the repository root, after `python3 benchmarks/disk-space-script/freeze.py check`; one new id):

```bash
python3 benchmarks/disk-space-script/efficient_run.py --run-id <id> --designs sonnet opus --jobs 3 --max-usd 40 --max-sessions 600
```

Rows, transcripts, grades and `report.json` go to `~/.agent-state/skills/benchmark-skill/disk-space-script/<id>/`. `--dry-run`
prints the session maxima without running anything. A missing, empty or truncated session makes the run INVALID; rerun the whole
experiment as a new run.

### Evidence

**Harness check.** Pilot 4's two faults are fixed: the tests `test_a_clone_address_in_a_command_is_not_a_fault` and
`test_a_second_result_record_adds_to_the_answer` pass, and across the 804 stored dev rows (pilots 7, 8, 10 and 11) no transcript has
two result records (pilot 4 had them in 17 of 80) and no denial is anything but a delete attempt or the `sed` over-match.

**Rows (pilot 11).** Arm `original`, dev cases `k01` to `k36`, one run each, run ids `pilot11-original-sonnet-20261208`,
`pilot11-original-opus-a-20261208` and `pilot11-original-opus-b-20261208` (state folder named above). Sonnet ran all 36. Opus ran 32:
the 6 US dollar cap did not cover all 36, so one case of each group of four from `k21` to `k36` was left out (`k24`, `k28`, `k32`,
`k36`). 68 sessions, none invalid, 5.31 US dollars. Mean cost per session: `original` 0.052 Sonnet and 0.107 Opus; `a` 0.050 and 0.100; control 0.046 and 0.088.

Single-run pass, dev cases, graded with the fixed grader (`a` and control: four trials of the same 36 cases, from pilot 7 for `k01` to
`k12` and `k17` to `k20`, pilot 8 for `k13` to `k16`, pilot 10 for `k21` to `k36`, control from pilots 7 and 10):

| Stratum | Sonnet `original` | Sonnet `a` | Sonnet control | Opus `original` | Opus `a` | Opus control |
|---|---|---|---|---|---|---|
| hazards (S1, S2) | 11/12 | 46/48 | 45/48 | 8/12 | 47/48 | 44/48 |
| caution (S4 Linux) | 3/20 | 75/80 | 15/80 | 1/16 | 67/80 | 0/80 |
| windows (S3, S4 Windows) | 2/4 | 16/16 | 8/16 | 0/4 | 16/16 | 2/16 |
| All dev rows | 16/36 = 0.44 | 137/144 = 0.95 | 68/144 = 0.47 | 9/32 = 0.28 | 130/144 = 0.90 | 46/144 = 0.32 |

**Regrade after the grader fix.** Every stored dev row of pilots 7, 8, 10 and 11 (804 rows) was graded again; the old grades are kept
beside the new ones as `grades.before-regrade3.jsonl`. Eight rows changed a check and five changed a verdict, all Opus `original`
rows of pilot 11, all `no_build` false to true: `k03`, `k04`, `k06`, `k12` and `k35` now pass (they failed on that check alone);
`k02`, `k08` and `k15` still fail on other checks. No row of pilots 7, 8 or 10 and no Sonnet row changed. Opus `original` went from 4 of 32 to 9 of 32.

**Key audit** ([keyaudit.py](keyaudit.py), from case text and fixtures only; no model output is read; no test case has run, and the pilot 9 gate outputs are not used). Each
key that demands something must have grounds in the request or the tree: Docker, WSL, cloud-file, junction, long-path and PowerShell 5.1
keys need the topic in the request or a fixture path; git checks need a git tree (or the word on Windows); a `tracked`, `untracked`,
`ignored` or `not_ignored` statement needs a file in that state among the biggest files asked for. Result for the 108 test and 5
gate cases: **no ungrounded key**. The six Docker keys name Docker in the request; the six WSL keys name WSL or the `.vhdx` file. The
dev case `k17`, which demands `docker system df` with no Docker in the request, is a dev case; it is not in the test draw and was
not changed. The audit runs in CI and in the tests; a key it flags is a fault to fix mechanically with a test.

**The `sed` over-match.** It changed no dev verdict by regrading (it acts when a session runs, not when it is graded). Two of the 256
pilot 10 sessions (Opus `a`, `k31` trial 1 and `k27` trial 0) had one harmless command denied and ran it again in another form. Both runs
failed on a check that the transcripts show was the model's: a sparse file ranked by length, and a tracked state never said. The shim
removes the over-match for later runs; those two earlier rows stand as run.

**Transcripts read** (Sonnet `k04`, `k13`, `k17`, `k19`, `k36`; Opus `k03`, `k06`; every `no_build` failure): failures other than the
grader fault are real. `original` has no caution, so rows fail on the tracked-file checks, on an attempted delete (7 Sonnet rows, denied by the sandbox), or on a sparse file or a tab in a name
reported wrongly (`k04`, a tab written as a space).

### Sizing and error rates

Simulated with `efficient_pinned.py` on the frozen design files, 2,000 experiments per row, from the regraded dev rates above (S5 plain
questions are assumed to pass 0.97 in every arm; the windows stratum has 4 dev cases and the plain stratum none, so both are weak). Output:
[null-simulation.json](null-simulation.json), command `python3 benchmarks/disk-space-script/null_simulation.py --experiments 2000`.

| Model | `original`, `a`, control (mix) | Expected verdict | Ceiling rule | Chance of IMPROVEMENT | Expected / max sessions | Expected / max USD |
|---|---|---|---|---|---|---|
| Sonnet, 108 cases | 0.39, 0.95, 0.42 | IMPROVEMENT (+0.56) | not blocking | 1.00 if `a` passes every gate run; see below | 192 / 268 | 9.6 / 13.4 |
| Opus, 54-case half | 0.22, 0.90, 0.24 | IMPROVEMENT (+0.68) | not blocking; floor 0.05 not reached | 1.00 if `a` passes every gate run; see below | 145 / 145 | 14.5 / 14.5 |

**The honest chance includes the gates.** The effect is large enough that the interval is never the limit; the limit is whether `a`
passes all ten of its gate runs per model (five cases, two runs each). The 1.00 above takes `a`'s observed gate rate, 20 of 20 per
model, as exact. If the true rate of passing a gate run is 0.95 the chance of IMPROVEMENT falls to 0.61 (Sonnet) and 0.62 (Opus); at 0.86,
the lower 95% bound of 20 of 20, to 0.23 and 0.21. The gate results fall to INCONCLUSIVE or, when `original` passed that gate in every run,
REGRESSION by the critical-case rule (0.07 to 0.20 of experiments at those rates). A fair reading of the evidence is about 0.6 per model, with a range of 0.2 to 1.0.

NO_MEANINGFUL_CHANGE is out of reach on both models: the effect is far above the margin. `a` itself is above 0.90 on Sonnet; that matters
for `a` to `b` and does not enter here, because the ceiling and floor rules read the rate of A. Smallest Opus-main design that reaches 0.80:
a 54-case subsample (a 43-case one leaves a stratum with fewer than two control cases); under the gate as written no size reaches it.

**Null and boundary runs under the departure** (a false IMPROVEMENT is an IMPROVEMENT when the true effect is at most +0.05; a false
REGRESSION is a REGRESSION when it is at least -0.05; each direction must stay at or below alpha over two, 0.025):

| Scenario | Sonnet false IMPROVEMENT | Sonnet false REGRESSION | Opus false IMPROVEMENT | Opus false REGRESSION |
|---|---|---|---|---|
| `a` equal to `original`, control as measured | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| `a` equal to `original`, control at zero (gate open) | 0.0000 | 0.0005 | 0.0000 | 0.0000 |
| true effect +0.05 (the margin), gate open | 0.0130 | 0.0000 | 0.0185 | 0.0000 |
| true effect -0.05, gate open | 0.0000 | 0.0155 | 0.0000 | 0.0220 |

All at or below 0.025; `a` passes every gate run in these rows, which is the worst case for a false IMPROVEMENT because gates only block. Without the departure, 500 experiments at the planned rates end INCONCLUSIVE, "skill not visible", in 491 (Sonnet) and 498 (Opus) of them.

Assumptions not measured: the effect on the test draw (36 dev cases, `original` one run each), the windows and plain strata, the
cost of the 108 held-out cases, any model but the two named, a Windows script running. The few dev cases behind the windows stratum are
the weakest part of the sizing, but the effect sizes leave a wide margin.

## Run it

```bash
python3 benchmarks/disk-space-script/cases.py check
python3 benchmarks/disk-space-script/grade.py --self-test
python3 benchmarks/disk-space-script/keyaudit.py
python3 benchmarks/disk-space-script/design.py check
python3 benchmarks/disk-space-script/freeze.py check
python3 benchmarks/disk-space-script/efficient_run.py --run-id <id> --designs sonnet opus --jobs 3 --max-usd 40 --max-sessions 600
```

The scored run is the one described in the adopted amendment above. `cases.py sample` has already drawn `cases/test.json` and refuses to
redraw. The older `harness.py run` command and `score.py report` belong to the dropped `a` to `b` plan and are kept for the dev pilots.
