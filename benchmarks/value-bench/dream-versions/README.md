# dream-versions: two versions of the dream's lessons store

Does a new version of the [dream](../../../dream/SKILL.md) skill's lessons store make an agent recall more than the version on main, and how do both compare with a notes file, with Claude Code's own memory and with nothing? [dream-lessons](../dream-lessons/README.md) scored one version against the baselines, and its test pool is spent. This folder takes two pinned versions. **No session of this folder has run yet.**

It holds no second copy of anything. The cases, the pinning and the declaration come from [palace-versions](../palace-versions/README.md), the lessons arm, its dream sessions and the baselines from dream-lessons, and the driver and the scorer from the platform. [plan.json](plan.json) records a hash of each file it imports, and a run is refused when one changed.

## Arms

| Arm | What it is |
|---|---|
| `none` | no memory; the control |
| `notes` | `~/notes.md` |
| `automem` | Claude Code's own memory |
| `lessons-a` | version A: the scripts on main, pinned in [plan.json](plan.json) |
| `lessons-b` | version B: a commit of another branch, pinned by `declare.py`; empty until then |

A version is the folder `dream/scripts` of a commit, pinned by the commit and by a hash of its content. It is copied out of git and never read from a working tree. Each version's own scripts seed the store, run the prompt hook, write the digest and take the dream's commands. A lessons workload is five sessions with four dream sessions between them, and the dreams count in the arm's cost.

`score` prints the interval of B minus A and of B minus each baseline. B minus A decides; the others are reported.

## The pool, and when a test split may be scored twice

The cases are the 90 calibration and 450 test workloads of palace-versions, at the levels L1, L2 and L3 described [there](../palace-versions/README.md#the-pool). The direct cases call `/memory-palace` and are left out.

Both comparisons may score the same test split, because each has its own subjects. **The rule: one family's scored run leaves the split usable for the other only if nobody revised a version, of either skill, after reading results of that split.** Once somebody did, the split is spent for both, and the next comparison needs a fresh pool. So pin version B of both skills before the first score of either is read, or do not change a version after it.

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
| claude-opus-5-5 | $13.68 | 4 | 30 | no memory, notes and built-in memory measured, the lessons arms estimated the same way |

The limit is far above the projection because the guard also reserves the most that the running sessions could cost. All nine steps would cost about $66; the calibration budget is $100. Score each calibration run before `declare.py`, because `score` refuses a run recorded under another freeze.

## Scoring

```sh
git fetch origin <branch of version B>
python3 benchmarks/value-bench/dream-versions/declare.py --level <level> --model <model> --version-b <commit> --a-passed <n> --none-passed <n> --of 30
python3 $VB freeze --adapter dream-versions
git add benchmarks/value-bench/dream-versions && git commit -m "Declare the scored runs of the dream versions"
python3 $VB templates --adapter dream-versions --state <state>
python3 $VB smoke --adapter dream-versions --state <state> --split dev --level <level>
python3 $VB verify-jail --token-file <token file>
python3 $VB run --adapter dream-versions --state <state> --run-id versions-suite --split test --level <level> --model <model> --workers 10 --canary <canary file> --token-file <token file>
python3 $VB score --adapter dream-versions --state <state> --run-id versions-suite
python3 benchmarks/value-bench/dream-versions/injections.py --state <state> --run-id versions-suite
python3 $VB run --adapter dream-versions --state <state> --run-id versions-production --split test --level <level> --model claude-opus-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 $VB score --adapter dream-versions --state <state> --run-id versions-production
python3 benchmarks/value-bench/dream-versions/injections.py --state <state> --run-id versions-production
```

`declare.py` takes the arguments of the palace's and refuses for the same reasons, among them a version B with the scripts of version A. The suite is all 150 workloads of the level in five arms. When its model is not claude-opus-5-5, the production run is a seeded draw of 101 of those workloads in the two versions only, and only an interval below 0 blocks there.

The smoke after `declare.py` is the first time version B runs. It costs nothing, and it shows whether version B still takes the commands `add`, `find`, `forget`, `digest` and `hook`. It also asks the hook for each needed fact in the words the fact is stored under, and fails when the value is not shown, because the paraphrased prompts of L2 and L3 may rightly show nothing. The scripted agent also reads the line format of version A, so a failure there can be a fault of the agent and not of version B.

| Calibrated on | Suite | Production run | Budget for the scored runs (1.5 times) |
|---|---|---|---|
| claude-haiku-5-5 | $9.02 | $68.68 | $117 |
| claude-sonnet-5-6 | $99.00 | $68.68 | $252 |
| claude-opus-5-5 | $184.20 | none | $277 |

The size, the margin and alpha are those of [palace-versions](../palace-versions/README.md#scoring), and so is the power: 150 workloads show a true gain of 0.20 with a chance of 0.95 to 0.98 when A passes 0.15 to 0.60.

After a change to an imported file, put its new hash in `imports` of `plan.json` and run `bench.py freeze`.

## Not measured

- Anything version B changes outside `dream/scripts`, such as `SKILL.md`. Both versions get the same dream instruction, the one in the dream-lessons adapter, and the same hook events: every prompt, and session start after a clear or a compact.
- What an agent does with an injection that does not help, beyond the pass rate and the cost.
- Two writers, and models other than the three above.
