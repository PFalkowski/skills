# dream-versions: two versions of the dream's lessons store

Does a new version of the [dream](../../../dream/SKILL.md) skill's lessons store make an agent recall more than the version on main, and how do both compare with a notes file, with Claude Code's own memory and with nothing? [dream-lessons](../dream-lessons/README.md) scored one version against the baselines, and its test pool is spent. This folder takes two pinned versions. The three scored runs, of 2026-12-29, are in [RESULTS.md](RESULTS.md). The last version B is on main now.

It holds no second copy of anything. The cases, the pinning and the declaration come from [palace-versions](../palace-versions/README.md), the lessons arm, its dream sessions and the baselines from dream-lessons, and the driver and the scorer from the platform. [plan.json](plan.json) records a hash of each file of another experiment it uses, directly or through that experiment's own freeze or seal, and a run is refused when one changed. The one exception is `palace-versions/plan.json`: that file changes when the palace versions are declared, and this folder uses its own plan instead. The platform's files are in `FROZEN.sha256`.

## Arms

| Arm | What it is |
|---|---|
| `none` | no memory; the control |
| `notes` | `~/notes.md` |
| `automem` | Claude Code's own memory |
| `lessons-a` | version A: a commit of the scripts, pinned in [plan.json](plan.json); the plan holds the last one declared, which main has replaced |
| `lessons-b` | version B: a commit of another branch, pinned by `declare.py`; the plan holds the last one declared |

A version is the folder `dream/scripts` of a commit, pinned by the commit and by a hash of its content. It is copied out of git and never read from a working tree. Each version's own scripts seed the store, run the prompt hook, write the digest and take the dream's commands. A lessons workload is five sessions with four dream sessions between them, and the dreams count in the arm's cost.

`score` prints the interval of B minus A and of B minus each baseline. B minus A decides; the others are reported.

## The pool, and when a test split may be scored twice

The cases are the 90 calibration and 450 test workloads of one pool of palace-versions, the one `pool` in this folder's [plan.json](plan.json) names, at the levels L1, L2 and L3 described [there](../palace-versions/README.md#the-pools). The direct cases call `/memory-palace` and are left out.

Both comparisons may score the same test split, because each has its own subjects. **The rule: one family's scored run leaves the split usable for the other only if nobody revised a version, of either skill, after reading results of that split.** Once somebody did, the split is spent for both, and the next comparison needs a fresh pool: `declare.py --pool second`. Each folder's `declare.py` refuses only the pools its own plan has used, so the other folder's use is yours to check. So pin version B of both skills before the first score of either is read, or do not change a version after it.

## The index at session start

Both lessons arms register the version's hook for a normal session start, a clear and a compact (matcher `startup|clear|compact`), and for every prompt. Every session of a run is a new `claude -p` conversation, and Claude Code gives its hook the source [`startup`](https://code.claude.com/docs/en/hooks#sessionstart). Version A prints nothing then. A version B may print an index.

The cell record keeps what the hook printed under `session_start` of each session, read from the session's own event stream, apart from the prompt injections. `injections.py` counts it under `session_starts`: the sessions, how many showed a text, and its bytes. A session with no such event did not run the hook and is invalid. The dream sessions run no hooks.

`declare.py` takes `--b-start-text`, a phrase that only version B's index holds, or an empty string when version B prints nothing at a normal start. The smoke test fires the hook as a new session does, and fails when the phrase is missing, or when a version declared silent prints something.

## Injections that do not help

In both lessons arms the harness keeps what the prompt hook showed on every prompt, whatever the version writes in its own log. `injections.py` counts, per arm over the valid cells:

- prompts that need a fact: how many got an injection, how many of those hold the value the prompt needs, and how many **did not help**, with those that hold only the replaced value apart;
- prompts that need no fact (the two sessions that state and change facts): how many got an injection;
- lessons shown, and how many of them did not help. A lesson is a line that starts with a dash.

The value must stand in the text as it was stated. These counts are descriptive and in no verdict. A session whose hook left no output, not even an empty one, did not run the hook and is invalid.

A dream session is invalid when it did not open its input. It opened it when the output of a call shows a run of 40 characters of the input, however the command wrote the path. Listing the file does not count.

## Calibration

It runs version A and the control, never version B, on the cheapest model first ([METHOD.md](../../../benchmark-skill/METHOD.md)). Take the first level where A passes 20 to 60 percent and beats the control by more than 0.10. Start at L1 on Haiku, because version A passed 0 of 158 workloads at L3 there in the first experiment. Above 60 percent go to L2, then to L3. When no level fits, go to the next model. When no model has one, there is no scored run: `declare.py` refuses a version A at the floor.

```sh
export VB_CLAUDE=<private copy of claude>
VB=benchmarks/value-bench/bench.py
python3 $VB templates --adapter dream-versions --state <state>
python3 $VB smoke --adapter dream-versions --state <state> --split dev --level L1
python3 $VB verify-jail --token-file <token file>
python3 $VB run --adapter dream-versions --state <state> --run-id cal-haiku-L1 --split dev --level L1 --model claude-haiku-5-5 --arms none,lessons-a --workers 8 --max-spend-usd 10 --token-file <token file>
python3 $VB score --adapter dream-versions --state <state> --run-id cal-haiku-L1
python3 benchmarks/value-bench/dream-versions/injections.py --state <state> --run-id cal-haiku-L1
```

`templates` and `smoke` start no session and take seconds. One step is 30 workloads in two arms, 300 sessions and 120 dream sessions:

| Model | Projected cost of a step | `--workers` | `--max-spend-usd` | Where the price comes from |
|---|---|---|---|---|
| claude-haiku-5-5 | $0.69 | 8 | 10 | measured in the earlier scored runs |
| claude-sonnet-5-6 | $7.50 | 4 | 24 | notes and built-in memory measured, no memory estimated; the lessons arms estimated from Haiku's ratio of 1.34 to built-in memory |
| claude-opus-5-5 | $10.68 | 4 | 33 | measured in the earlier scored runs |

The limit is far above the projection because the guard also reserves the most that the running sessions could cost. All nine steps would cost about $57; the calibration budget is $100. On Opus a lessons workload costs $0.240 in version A and $0.323 in version B, the means of the 101 each in the production run, dream sessions included. Score each calibration run before `declare.py`, because `score` refuses a run recorded under another freeze.

## Scoring

```sh
git fetch origin <branch of version B>
python3 benchmarks/value-bench/dream-versions/declare.py --pool <first or second> --level <level> --model <model> --version-b <commit> --a-passed <n> --none-passed <n> --of 30 --b-start-text <phrase>
python3 $VB freeze --adapter dream-versions
git add benchmarks/value-bench/dream-versions && git commit -m "Declare the scored runs of the dream versions"
python3 $VB templates --adapter dream-versions --state <state>
python3 $VB smoke --adapter dream-versions --state <state> --split dev --level <level>
python3 $VB verify-jail --token-file <token file>
python3 $VB run --adapter dream-versions --state <state> --run-id versions-suite --split test --level <level> --model <model> --workers 12 --canary <canary file> --token-file <token file>
python3 $VB score --adapter dream-versions --state <state> --run-id versions-suite
python3 benchmarks/value-bench/dream-versions/injections.py --state <state> --run-id versions-suite
python3 $VB run --adapter dream-versions --state <state> --run-id versions-production --split test --level <level> --model claude-opus-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 $VB score --adapter dream-versions --state <state> --run-id versions-production
python3 benchmarks/value-bench/dream-versions/injections.py --state <state> --run-id versions-production
```

`declare.py` takes the arguments of the palace's and refuses for the same reasons, among them a version B with the scripts of version A. The suite is all 150 workloads of the level in five arms. When its model is not claude-opus-5-5, the production run is a seeded draw of 101 of those workloads in the two versions only, and only an interval below 0 blocks there.

The smoke after `declare.py` is the first time version B runs. It costs nothing, and it shows whether version B still takes the commands `add`, `find`, `forget`, `digest` and `hook`. It also checks the index at session start, and asks the hook for each needed fact in the words the fact is stored under. It fails when the hook does not show the value for those stored words. It does not fail when the hook shows nothing for the reworded prompts of L2 and L3, because a version may rightly show nothing there. The scripted agent reads a lesson line with its ID behind the rule, with the ID inside the brackets, or with none. Another format fails there as a fault of the agent, not of version B.

| Calibrated on | Suite | Production run | Budget for the scored runs (1.5 times) |
|---|---|---|---|
| claude-haiku-5-5 | $9.02 | $56.86 | $99 |
| claude-sonnet-5-6 | $99.00 | $56.86 | $234 |
| claude-opus-5-5 | $166.65 | none | $250 |

The two Haiku suites cost $6.02 and $6.17, with an index of 3.5 KB in each session of version B. Claude Code bounds an index: of a text over [10,000 characters](https://code.claude.com/docs/en/hooks#json-output) a session gets a file path and a preview of at most 2,000 characters, while the cell record keeps the whole text.

The size, the margin and alpha are those of [palace-versions](../palace-versions/README.md#scoring), and so is the power: 150 workloads show a true gain of 0.20 with a chance of 0.95 to 0.98 when A passes 0.15 to 0.60.

### Before the next comparison

Main now holds the last version B, so `declare.py` refuses with "the skill on origin/main is no longer version A". It also refuses both pools, because each has had a declared version B here. A next comparison needs:

1. A third pool in [palace-versions](../palace-versions/README.md#the-pools), known to its `pool.py` and `declare.py`.
2. In [plan.json](plan.json), `versions.a` set to the commit of main to compare against and the content hash of its `dream/scripts`. That is `1deb30f1f0c83a63c0d7b30c1ccd7dadafc7da428782fb48bf182ad3ad88d7bc` as long as the folder is the one the last runs scored; `start_text` moves with it. Set `versions.b` to `null`, `calibration.open` to `true` and `calibration.result` to `null`, and leave `spent_pools` as it is.
3. A new calibration of version A. The new version A passed 141 of 150 at L1 on Haiku, above the band, so expect to start at L2.

By the rule above, the L1 test split of the second pool is also spent for a palace version that is revised after these results were read.

After a change to an imported file, put its new hash in `imports` of `plan.json` and run `bench.py freeze`.

## Not measured

- Anything version B changes outside `dream/scripts`, such as `SKILL.md`. Both versions get the same dream instruction, the one in the dream-lessons adapter, and the same hook events. No session of a run is cleared or compacted on purpose, so what a version does then is not measured.
- What an agent does with an injection that does not help, beyond the pass rate and the cost.
- The store's own search in a session that needs a fact. The scripts refuse it outside a git repository, and the work folder of a session is not one ([#632](https://github.com/PFalkowski/skills/issues/632)). In 8 Opus sessions that changed a fact, the agent named the store itself and the search worked ([RESULTS.md](RESULTS.md#what-the-hook-injected)).
- Two writers, and models other than the three above.
