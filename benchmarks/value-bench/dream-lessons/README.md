# dream-lessons value benchmark

Is the dream's lessons store worth having, compared with not remembering and with trivial memory? The store keeps short lessons in a per-repository folder and a hook injects the ones that match each prompt. It is the design in the dream skill's lessons scripts; this folder measures it. It reuses the [memory-palace](../memory-palace/README.md) experiment's 10,000 facts, its cases and its two baselines, and imports that adapter without editing it. The platform additions below changed `bench.py`, `driver.py` and `harness.py`, so the palace experiment was frozen again in the same change; its stage 2 had not run, so no result depended on the old freeze.

Stage 1 drives each store with scripts and no model; its numbers are in [RESULTS.md](RESULTS.md). Stage 2 runs real `claude -p` sessions. Suite 1 ran on 2026-12-24 on claude-haiku-5-5: the lessons arm passed 0 of 158 workloads, lost to built-in memory and was inconclusive against the notes file; the Opus 5.5 production run was not run (see [Stage 2 status](#stage-2-status)). Results: [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24). Nothing in this folder starts a session except `bench.py run`, which refuses without the owner's setup token.

The run above is reproducible at its own freeze commit only: check out `1b61f403a81cdaf2a901f5d6b28c1f8413163208` to score it again. `score` refuses it at a later commit, by design. Issue 608 then changed the platform (neutral paths, one seed date, kept stores, recall per fact), so this folder was frozen again; its cases, plan and recorded results did not change. Three things differ in this adapter: the store lies under `~/.agent-state/project/dream/lessons`, away from the work folder, as in real use; the dream prompt says to read the input file first; and a dream session that never opened its input is invalid. A dream opened its input when the output of a call shows a run of 40 characters of it, however the command wrote the path; listing the file does not count (issue 616).

## Arms

| Arm | Store | In stage 2 |
|---|---|---|
| none | nothing; the control | no memory duty, auto memory off |
| notes | the palace experiment's `~/notes.md` | the trivial baseline |
| automem | Claude Code's own auto memory | native, not emulated |
| palace-plain | the unencrypted palace | stage 1 only, as a reference |
| lessons | the dream's lessons store: `lessons.mjs add`, `forget`, `find`; the `hook` command runs on every prompt | the subject |

The skill folder is pinned to the git tree named in [plan.json](plan.json); `check()` refuses a run when `dream/` differs from it or has uncommitted changes.

## What is different from the palace experiment

- **Recall is a hook, not a tool call.** The lessons arm's stage 1 recall runs one hook process per prompt: `I need the <label> of <entity>.` The prompt must name the entity and its attribute, because a lesson is shown only when the prompt matches at least two of its keywords. Calls per recall are 0.
- **The agent writes the lessons.** After every session of a lessons workload but the last, a budgeted dream session reads a digest of the session that just ended and writes lessons with the store's commands. That session's cost counts as the arm's. The driver reserves its hold in the budget before the workload starts.
- **Prompts that ask for no fact are measured.** A hook that fires on every prompt costs something on prompts that need nothing: 132 seeded prompts, scripted sessions of 10 prompts (2 fact queries, 8 others), file paths named without a prompt match, queries lost to the caps, and damage to each file of the store.
- **A valid lessons session must have fired the hook**: the log of the store has to grow, otherwise the session is invalid and does not score.

## Pilot only

The adapter sets `PILOT_ONLY`. `bench.py run` refuses every split but `dev` for it, before it reads the token, except the scored split `test-L3` (`--split test --level L3`) for the two runs the plan declares: there the adapter runs like the palace's, its workloads in parallel and scored, with its dream sessions between workload sessions and counted in its cost. A dev run is descriptive: `run.json` carries `"descriptive": true` and `score` prints counts, with no verdict, no interval and no claim. The plan's budget is $145.44, 1.5 times the projected cost of the two declared scored runs. The pilot's holds: a session cap of $0.50 plus $0.25 headroom is a $0.75 hold, one workload of four arms (5 sessions each, the lessons arm with 4 dream sessions more) reserves 24 holds, about $18, and one workload runs at a time.

The scored runs of this adapter are declared, sized and frozen with the palace's ([Scored runs](#scored-runs)); the wording of the dream's skill text is not changed by them.

## Stage 1 measurements

Everything the palace stage 1 measures (setup, seeding, disk, startup load, recall correctness and cost, updates, forgets and residue, damage), run on the same seeded facts, with the lessons arm added and the palace in its plain form. Then, on the 10 seeded records of the smallest scale up to 10,000:

| Cell | What it counts |
|---|---|
| Prompts that ask for no fact | how many of 132 prompts inject a lesson; bytes per prompt |
| Scripted sessions | 50 seeded sessions of 10 prompts under one session id; context bytes (with the startup load) and seconds, median and p95, per arm; fact queries starved by the per-session cap |
| Path only | facts named only in a file path: injections by the hook (it sees the prompt alone), recall of a lookup on the path's terms, and false positives on 20 unrelated paths |
| Capped misses | queries where a full scan finds the target passing the show rule and the hook's 64 candidates did not; index reads and bytes per run |
| Update residue | replaced values still in a file of the store |
| Damage per file | at 1,000 memories: each of the six files of the live generation, with one byte flipped, cut to half and deleted |

The scripts' terms function is mirrored in Python (`terms`) for the full scan, and a test checks that the two agree.

## Stage 2 status

Suite 1 of the scored run ran on 2026-12-24 and is written up in [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24); the production run was skipped under a rule set after the runs started and before any score was read (no improvement on Haiku, no Opus run). A run needs a long-lived token from `claude setup-token`; the owner provides it. The jail, the budget guard and the freeze are the platform's. The one thing added is a settings file: the lessons arm's session gets `--settings <file>` with the hook commands, and `--setting-sources ""` still keeps every other setting out.

```sh
python3 benchmarks/value-bench/bench.py templates --adapter dream-lessons      # no model
python3 benchmarks/value-bench/bench.py smoke --adapter dream-lessons          # no model; scripted agent
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter dream-lessons --run-id lessons-pilot --split dev --arms none,notes,automem,lessons --token-file <token file>
python3 benchmarks/value-bench/bench.py score --adapter dream-lessons --run-id lessons-pilot
```

## Scored runs

Frozen on 2026-12-24 with the palace experiment, on the same sealed L3 split `test-L3`, the same two declared runs and the same case lists (`plan.json`, `stage2.runs[model].cases`, identical to the palace's). The lessons arm is the subject, against the same baselines, and its run is separate from the palace's, because a run holds one subject. Suite 1 ran on the same day (see [Stage 2 status](#stage-2-status)); the production run did not. The declarations, the size (160 workloads, 130 clusters, +0.20 over each baseline at alpha/2) and the reasons are in [the palace's README](../memory-palace/README.md#scored-runs-declared-sized-and-frozen) and [CALIBRATION.md](../memory-palace/CALIBRATION.md).

- **Dream sessions** run between the workload sessions as designed, and their cost, time and tool calls count in the arm. A lessons workload is 5 sessions and 4 dream sessions.
- **Suite 1** (Haiku): none, notes, automem, lessons; 8 workers hold at most $7.20 in flight. **Production** (Opus): notes, automem, lessons; 6 workers hold at most $15.20 in flight, under the declared $16. Projected cost: $7.88 and $89.08, budget $145.44 (1.5 times).
- **Templates**: `bench.py templates --adapter dream-lessons --state <state>` seeds the notes, automem and lessons stores at four scales in about a second. The notes and automem stores are the palace experiment's.

```sh
export VB_CLAUDE=<private copy of claude>
python3 benchmarks/value-bench/bench.py templates --adapter dream-lessons --state <state>
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter dream-lessons --state <state> --run-id lessons-suite1 --split test --level L3 --model claude-haiku-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter dream-lessons --state <state> --run-id lessons-production --split test --level L3 --model claude-opus-5-5 --arms notes,automem,lessons --workers 6 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py score --adapter dream-lessons --state <state> --run-id lessons-suite1
python3 benchmarks/value-bench/bench.py score --adapter dream-lessons --state <state> --run-id lessons-production
```

The canary file and the token file are as for the palace. `run` refuses `test-L3` without `--canary`.

## Not measured

Remote or shared stores, two writers at once, encryption (the store is plain and 0600), other models and efforts, and the agent's own judgment about what is worth a lesson (only stage 2 sees that).

## Run

```sh
python3 -m unittest discover -s tests -p 'test_value_bench*.py'
python3 benchmarks/value-bench/dream-lessons/stage1.py run --scales 10,100,1000,10000
python3 benchmarks/value-bench/dream-lessons/stage1.py report <state>/stage1.json
```
The state folder defaults to `~/.agent-state/skills/benchmark-skill/value-bench/dream-lessons/`. Run on an idle machine; the CPU and the load average are recorded.
