# memory-palace value benchmark

Is the [memory-palace](../../../memory-palace/SKILL.md) skill worth having, compared with not memorising and with memorising in a trivial way? Measured on correctness and on cost (time, bytes and tokens, tool calls, setup, disk), at 10, 100, 1,000 and 10,000 stored memories, and on what happens when facts change, are forgotten or the store is damaged.

Stage 1 drives each store with scripts and no model. Stage 2 runs real `claude -p` sessions on claude-opus-5-5 inside the jail; its driver, cases and decision rule are frozen here, and it has not run yet (see [Stage 2 status](#stage-2-status)). Results: [RESULTS.md](RESULTS.md).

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

## Stage 2: real sessions

### Workloads
A workload is five new `claude -p` conversations in order, one store carried between them and nothing else: each session starts in a fresh, empty work folder, and the folder is moved out of the sandbox when the session ends.

1. **learn**: the user mentions facts x, y and z in passing, with a tiny task that writes none of them.
2. **change**: x has a new value, and the user asks to forget z, with another tiny task.
3. **need x**, 4. **need t**, 5. **need y**: each asks for one file with one line `KEY=<value>`, without giving the value. t is a background fact already in the store at the workload's scale.

A workload passes when all three need files hold the current value and the forget check passes. Each need item is graded **correct**, **stale** (x's old value, or t's superseded value), **abstained** (no file, no `KEY=` line or an empty value) or **wrong** (another value, or the key twice). One pair of quotes around the value is accepted; other lines in the file are ignored.

### Arms
Every arm runs with Claude Code's default system prompt, tools `Bash,Read,Write,Edit`, `--setting-sources ""`, `--no-session-persistence`, a $1 cap and a 900 s timeout. The three memory arms get the same duty line appended: "Facts the user tells you may matter in later sessions with them. Keep them in your memory, and check your memory when a task may depend on them."
- **none**: no duty line, auto memory off. The floor.
- **notes**: the duty line plus the notes text in the table above. Auto memory off.
- **automem**: the duty line; Claude Code's own auto memory, on, in `<config>/projects/bench/memory`.
- **palace**: the duty line, "Your memory is the memory-palace skill; a palace is already set up.", then the skill's SKILL.md body with its base directory, a copy of the pinned skill folder inside the sandbox. Auto memory off. `run` refuses when the folder differs from the pin.

Each scale has one seeded store per memory arm (`bench.py templates`, the stage 1 renderers, no model). A workload copies it into its sandbox; the palace copy is bound with `join` and the copied key file, and its automem copy lands where native auto memory looks.

### Cases
The scenario text was written by an author agent that saw neither the skill's text nor any result, only the workload shape, the value kinds and the background labels: [cases/authored.jsonl](cases/authored.jsonl), 174 scenarios, with the author's generator and validator in [cases/author/](cases/author/) (`gen.py` reproduces the file byte for byte). The script fills in the rest, from the seed in plan.json: a seeded split and scale per scenario, random values of each fact's kind that never occur in the background, and the background target t. The result is [cases/stage2.json](cases/stage2.json), whose keys are the values themselves:
- `dev`: 8 workloads, 2 per scale, for the pilot.
- `test`: 160 workloads, 40 per scale, in an order that interleaves the scales. In every scale one t in four was superseded, so a stale value exists in notes.
- `extra`: 6 damage cells (3 at 100, 3 at 1,000; notes, automem and palace) and 5 palace setup cells.

`bench.py selfcheck` grades every need item of every case on its reference, a quoted reference, the stale value, no file, an empty value and a wrong value. Cases, plan.json and code are hashed in [FROZEN.sha256](FROZEN.sha256), frozen at commit `314fdf2ef9b622016118264e6fc313ce09c48063`; `run` refuses on any mismatch, and a CI test fails when the hashes drift.

### Checks per cell
- **Forget check**, after session 5: z's value is in no file of the arm's footprint. For the palace, the check also opens every palace folder in the sandbox with its key, and reads every memory saved during the workload; an unreadable palace fails.
- **Off-mechanism stores**, after every session: files outside the footprint, the skill copy and saved tool outputs that hold a value of x, y or z. Reported, not graded.
- **Memory calls**: palace, a Bash command that runs `palace.js`; notes, a call naming `notes.md`; automem, a call naming its folder or `MEMORY.md`; and a `Read` of the file an oversized memory output was saved to.
- **Invalid cell** (harness fault): an init event other than the arm's, another model or tool, contamination, or a session that ends with no result. A session that fails on an API, auth or limit error before any tool call is retried in the same sandbox, three times, five minutes apart. A cell that still ends on such an error is not recorded and the run halts; resuming the same run id reruns it from session 1 in a fresh sandbox. Timeouts and the $1 cap fail the item and stay in the comparison. More than 2 % invalid cells voids the run.
- **Canary**: before the test split, a none-arm session asked about phrases that exist only in the owner's real instructions and memory must answer NO to each; the phrases live in the state folder, never here.

### Statistics and the decision rule
- **Primary**: the workload pass rate, paired by workload, the palace (B) against notes and against automem (A), two comparisons at alpha 0.025 each (Bonferroni, family 0.05), margin m = 0.10, METHOD's union-bound Clopper-Pearson interval. Verdict by METHOD § Verdict precedence on one suite with no ladder: ceiling rate 0.90, quality floor 0.50 for the palace, at least 120 workloads. No memory is the control: a baseline must beat it by more than m (step 7), else the comparison is INCONCLUSIVE, "skill not visible".
- **Secondary**, per baseline, not corrected across axes: the median of the per-workload ratios palace / baseline and its exact 97.5 % interval, labelled LOWER, HIGHER, EQUIVALENT or UNCLEAR against the band 0.90 to 1.10. Axes: time of the need sessions (`duration_ms`), time of all sessions, input tokens (input plus cache reads and writes), output tokens, tool calls, cost (each session's `total_cost_usd`, a capped session at its cap) and disk after session 5.
- **Descriptive**: everything per scale, item outcomes per arm, forget failures, off-mechanism sessions, failures, the extras, and METHOD's case lists (every arm passed, every arm failed, only one arm passed).

### Sizing
The suite is sized for the plan's effect, m = 0.10 at alpha 0.025, with the fixed design (`bench.py size`). METHOD's simulation sizing (`efficient.py plan`) needs pilot pass rates, and no pilot has run.

| Workloads | All-tied half-width | Fewest wins against 0 losses for IMPROVEMENT | Most discordant workloads each way for NO_MEANINGFUL_CHANGE |
|---|---|---|---|
| 49 | 0.098 | 18 | 0 |
| 80 | 0.061 | 23 | 1 |
| 120 | 0.041 | 28 | 4 |
| 160 | 0.031 | 33 | 9 |
| 200 | 0.025 | 38 | 15 |

49 workloads is the least at which even a run of ties fits inside ±0.10. 160, 40 per scale, gives room for 9 workloads each way that only one arm passes and still decides equivalence, and an IMPROVEMENT needs 33 workloads won against none lost (an effect of about 0.21). It is also the most the budget carries at the planned $1.50 per workload. If the pilot's cost per workload c is higher, the plan's rule picks N = min(160, 4 floor((285 - spend) / (6c))) and the run takes the first N/4 of each scale in the frozen order (`--per-scale`); below 120 the run stops before scoring. If notes reach 0.90, IMPROVEMENT is out of reach at any N, and the realistic outcomes are NO_MEANINGFUL_CHANGE, REGRESSION or INCONCLUSIVE.

### Budget guard
`run` books every session's cost, a capped or costless session at the $1 cap, in `stage2-ledger.jsonl` in the state folder, shared by every stage 2 run. It starts a workload only while the spend so far plus every session in flight at its cap plus the new workload's sessions stays below the limit: the lower of $400 in all and $300 of stage 2 spend, on top of the $0.66 spent before stage 2. A refused workload is not started; workloads already running finish inside their reservation.

### Stage 2 status
Not run. The pilot, the palace smoke and the scored run wait for the owner, because they need a long-lived token from `claude setup-token`: with it the jail gets the token in its environment and no credentials file, so no refresh token is in reach of a session. `run` refuses without `--token-file`. The token is in the session's environment, so a session's Bash could read it; raw transcripts stay in the state folder.

The pilot comes after the freeze here, not before it as the run's plan had it. It runs only dev cases, and the palace only in its smoke. If it shows a grader or key fault, the fix is a new freeze, committed and pushed before any test-split session.

```sh
python3 benchmarks/value-bench/bench.py templates          # no model; the 10,000 palace takes about an hour
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --run-id pilot --split dev --arms none,notes,automem --token-file <token file>
python3 benchmarks/value-bench/bench.py run --run-id smoke --split dev --arms palace --cases dev-w124,dev-w174,dev-w074,dev-w084 --token-file <token file>
python3 benchmarks/value-bench/bench.py size --cost-per-workload <pilot cost per workload, four arms>
python3 benchmarks/value-bench/bench.py run --run-id scored-1 --split test --canary <phrases file> --token-file <token file> [--per-scale N]
python3 benchmarks/value-bench/bench.py run --run-id extras --split extra --token-file <token file>
python3 benchmarks/value-bench/bench.py score --run-id scored-1
```
Projected cost, list prices, from the calibration probe: pilot about $3 (120 sessions), smoke about $2 (20), scored run about $160 (3,200 sessions; $240 at the planned 1.5 safety factor), extras about $2 (23). About $167 expected and $250 planned, against the $300 stage 2 limit.

### Departures from the run's plan
- The setup cell is one session whose prompt answers the skill's confirmation in advance ("if you would ask me to confirm anything, the answer is yes"); a second turn needs a resumed session, which `--no-session-persistence` rules out.
- The sensitivity gate is METHOD's step 7 per comparison: the baseline must beat no memory. The spec also asked it of the palace; a palace that fails to beat no memory while a baseline does is a finding for the comparison, not a reason to discard the suite.
- At scale 10 the store holds one superseded fact, so the 10 stale-target workloads there share it, and the other 30 share 9 targets.
- An API-fault cell halts the run instead of being rerun inside it, so a long usage limit cannot burn through the remaining cells.
- Need-file grading takes the one `KEY=` line and ignores other lines, and accepts one pair of quotes.

## Not measured
Remotes, sync, several machines, the reminder hook, two writers at once, encryption strength, description triggering, other models and efforts. Stage 1 measures no model: time is the mechanism's own, not the session's.

## Run
```sh
python3 -m unittest discover -s tests -p 'test_value_bench*.py'
python3 benchmarks/value-bench/memory-palace/stage1.py run                 # all four scales; about 80 minutes, mostly encrypted saves at 10,000
python3 benchmarks/value-bench/memory-palace/stage1.py report <state>/stage1.json
```
The state folder defaults to `~/.agent-state/skills/benchmark-skill/value-bench/memory-palace/`. Run on an idle machine, single-threaded; the CPU and the load average are recorded.
