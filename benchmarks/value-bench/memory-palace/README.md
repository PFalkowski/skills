# memory-palace value benchmark

Is the [memory-palace](../../../memory-palace/SKILL.md) skill worth having, compared with not memorising and with memorising in a trivial way? Measured on correctness and on cost (time, bytes and tokens, tool calls, setup, disk), at 10, 100, 1,000 and 10,000 stored memories, and on what happens when facts change, are forgotten or the store is damaged.

Stage 1 (this folder today) drives each store with scripts and no model. Stage 2, real `claude -p` sessions on claude-opus-5-5, comes in a later change with its own frozen plan. Results: [RESULTS.md](RESULTS.md).

## Arms

| Arm | Store | In stage 2 |
|---|---|---|
| none | nothing; the control | no memory duty, auto memory off |
| notes | `~/notes.md`, one line per fact `- YYYY-MM-DD <topic>: <fact>`; recall greps the topic and the latest line wins; forget deletes the topic's lines | the trivial baseline |
| automem | Claude Code's own auto memory: `MEMORY.md` indexing topic files | native, not emulated |
| palace | the skill's scripts as shipped, with the palace `setup {}` proposes: global, folder, encrypted with the machine key file, no remote | the subject |
| palace-plain | the same palace with `"passphrase": null` | stage 1 only, to show what encryption costs |

The skill folder is pinned to `memory-palace/` at `6c0533d`; stage 1 records the folder's git tree hash it ran.

## Background facts

`adapter.records()` builds 10,000 facts from the seed in [plan.json](plan.json): 30 families (service ports, on-call people, build flags, deadlines, ...) crossed with 1,000 generated entity names, so many facts look alike and differ only by entity and attribute. Values are random and unique (ports, names, tokens, dates), so nothing passes by guessing. Scale N uses the first N facts. Every tenth fact, from the fourth, was superseded: it is saved with an older value, then again with its current one, through the arm's own save. notes keeps both lines, as append-only notes do; automem and the palace keep only the latest, because their save replaces. The list's hash is pinned in plan.json and checked by the tests.

## Stage 1: scripted policies

Each arm's policy is the commands a competent agent would run, written once:
- **notes**: save appends a line; recall is `grep -F ' <topic>: ' ~/notes.md`, last match wins; forget rewrites the file without the topic's lines.
- **automem**: the store is rendered the way auto memory's limits make it converge: `MEMORY.md` of at most 200 lines and 25 KB, one index line per topic file, one topic file per family with one line per fact (labelled "emulated layout"). The head of `MEMORY.md` is the startup load. Recall `cat`s the topic file the index names, falling back to `grep -rlF` over the folder; save adds or replaces the fact's line; forget deletes it.
- **palace** and **palace-plain**: `status` once at session start (the startup load), then per recall `browse {"place": "<area>/<entity>"}` and `recall` of the place whose title is the topic; save, forget and setup are the skill's own commands. HOME, every XDG folder and `CLAUDE_CONFIG_DIR` point at scratch; the tests check that.
- **none** stores nothing; every recall misses.

Measured per scale and arm: setup time and bytes (5 fresh stores), seeding time per memory, disk (`du` apparent and allocated, file count), startup load, then 100 recall queries (25 of superseded facts where the scale has any) after 5 warm-ups, the arms in a seeded random order per query: correct, stale, miss or wrong; wall time from the first command's start to the last one's exit; bytes of standard output read; commands run. Tokens are estimated as bytes / 4. Then 20 updates each followed by a recall, and 20 forgets each followed by the forget check: the arm's recall finds nothing, and no version of the fact (`<topic>: <value>`, current or older) is left in the arm's files. An encrypted palace holds no plaintext, so its residue is "not measurable"; palace-plain stands in. At 1,000 memories, damage on copies: D1 flips one byte, D2 cuts a file to half, D3 deletes a file, each on 10 seeded files of the store, then 50 recalls each, classed correct, detected (an error), silent miss or silent wrong. For the palace arms, `join` on a copy of the palace with its key file in a fresh home is timed and followed by a recall.

Secondary comparisons pair the queries: per query the ratio palace / baseline, the median ratio, its exact distribution-free 97.5 % interval from binomial order statistics, and a label: LOWER (palace uses less) when the interval lies wholly below 0.90, HIGHER wholly above 1.10, EQUIVALENT wholly inside, otherwise UNCLEAR. These are not corrected across axes. Correctness counts, disk, setup, residue and damage counts are deterministic for the store and are reported as measured.

### Bias, stated
- The palace's stage-1 correctness is an upper bound: a script never fails to load the skill or to follow it. Its calls and turns in stage 2 are understated by about one per session (no Skill call), and sessions that need no memory, where real use pays only the skill's description, are not sampled.
- The notes text gives notes the stale and forget strategies, which makes it a strong trivial baseline.
- The policies know each store's naming: notes the topic, automem the family's topic file, the palace the entity's room. In stage 2 the agent has to find them.
- notes and automem saves and forgets are file writes made in the measuring process, as Claude Code's Write and Edit tools make them; every palace command is a node process, as the agent runs it.

### Departures from the run's plan
- automem topic files are grouped by family only, one per family, which keeps the index at 30 lines at every scale.
- D2 cuts a seeded file to half, ten files like D1 and D3, instead of the largest file ten times.
- Residue looks for the fact as stored, `<topic>: <value>`, in every version, not for the bare value: a five-digit port would otherwise match inside other numbers.
- Stage 1 is its own script, not a `bench.py` command, so the platform knows nothing of stores.

## Not measured
Remotes, sync, several machines, the reminder hook, two writers at once, encryption strength, description triggering, other models and efforts. Stage 1 measures no model: time is the mechanism's own, not the session's.

## Run
```sh
python3 -m unittest discover -s tests -p 'test_value_bench*.py'
python3 benchmarks/value-bench/memory-palace/stage1.py run                 # all four scales; about 80 minutes, mostly encrypted saves at 10,000
python3 benchmarks/value-bench/memory-palace/stage1.py report <state>/stage1.json
```
The state folder defaults to `~/.agent-state/skills/benchmark-skill/value-bench/memory-palace/`. Run on an idle machine, single-threaded; the CPU and the load average are recorded.
