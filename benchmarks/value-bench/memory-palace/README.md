# memory-palace value benchmark

Is the [memory-palace](../../../memory-palace/SKILL.md) skill worth having, compared with not memorising and with memorising in a trivial way? Measured on correctness and on cost (time, bytes and tokens, tool calls, setup, disk), at 10, 100, 1,000 and 10,000 stored memories, and on what happens when facts change, are forgotten or the store is damaged.

Stage 1 drives each store with scripts and no model. Stage 2 runs real `claude -p` sessions inside the jail; its driver, cases and decision rule are frozen here. Suite 1 ran on 2026-12-24 on claude-haiku-5-5: the palace passed 0 of 154 workloads, lost to built-in memory and was inconclusive against the notes file; the Opus 5.5 production run was not run (see [Stage 2 status](#stage-2-status)). Results: [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24).

The run above is reproducible at its own freeze commit only: check out `1b61f403a81cdaf2a901f5d6b28c1f8413163208` to score it again. `score` refuses it at a later commit, by design. Issue 608 then changed the platform (neutral paths, one seed date, kept stores, recall per fact), so this folder was frozen again; its cases, plan and recorded results did not change. The sealed test pool is spent: its results and wording have been read, so it judges no new version of the skill. New versions are compared in [palace-versions/](../palace-versions/README.md).

## Arms

| Arm | Store | In stage 2 |
|---|---|---|
| none | nothing; the control | no memory duty, auto memory off |
| notes | `~/notes.md`, one line per fact `- YYYY-MM-DD <topic>: <fact>`; recall greps the topic and the latest line wins; forget deletes the topic's lines | the trivial baseline |
| automem | Claude Code's own auto memory: `MEMORY.md` indexing topic files | native, not emulated |
| palace | the skill's scripts as shipped, with the palace `setup {}` proposes: global, folder, encrypted with the machine key file, no remote | the subject |
| palace-plain | the same palace with `"passphrase": null` | stage 1 only, to show what encryption costs |

The skill folder is pinned to `memory-palace/` at `8673082`; stage 1 records the folder's git tree hash it ran. Stage 1 ran at `6c0533d`; since then only `SKILL.md` and `REFERENCE.md` changed, and stage 1 runs only the scripts, so its results still hold.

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
The scenario text was written by an author agent. It was meant to see neither the skill's text nor any result, only the workload shape, the value kinds and the background labels. That is not provable from this repository: the brief the author was given and the record of what it was shown were not kept, and only its output survives, [cases/authored.jsonl](cases/authored.jsonl) (174 scenarios), with the author's generator and validator in [cases/author/](cases/author/) (`gen.py` reproduces the file byte for byte). What can be checked is the content: no palace vocabulary, no import beyond `facts`, and the values, keys and targets come from the seeded script, not from the author. New scenarios written for a later freeze must commit their brief and the list of what the author saw under `cases/author/`, and hash it. The script fills in the rest, from the seed in plan.json: a seeded split and scale per scenario, random values of each fact's kind that never occur in the background, and the background target t. The result is [cases/stage2.json](cases/stage2.json), whose keys are the values themselves:
- `dev`: 8 workloads, 2 per scale, for the pilot.
- `test`: 160 workloads, 40 per scale, in an order that interleaves the scales. In every scale one t in four was superseded, so a stale value exists in notes. Scale 10 stores only 10 records, one of them superseded, so its 40 workloads aim at 10 distinct targets, and 10 of them at the one superseded record; see [Clusters](#clusters).
- `extra`: 6 damage cells (3 at 100, 3 at 1,000; notes, automem and palace) and 5 palace setup cells.

`bench.py selfcheck` grades every need item of every case on its reference, a quoted reference, the stale value, no file, an empty value and a wrong value. Cases, plan.json and code are hashed in [FROZEN.sha256](FROZEN.sha256), frozen at the last commit that touched that file (`bench.py` finds it with `git log`, and each run's `run.json` records it, so a squash merge changes the name but not the rule). The hashed files include the verdict code `benchmark-skill/scripts/score.py`, which `stats.py` loads for the interval, so a change to it also voids the freeze. `run` refuses on any mismatch, on a freeze that is not committed, and on a resume or a score under another freeze commit than the one `run.json` recorded; a CI test fails when the hashes drift.

### Checks per cell
- **Forget check**, after session 5: z's value is in no file of the arm's footprint. For the palace, the check also opens every palace folder in the sandbox with its key, and reads every memory saved during the workload; an unreadable palace fails. The grader, the scan and this check run on the host over folders the jailed model controls, so none follows a link: a link in the footprint, or a palace key source outside the sandbox, fails the check before any `node` runs; a need file that is a link, or lies outside its work folder, is graded wrong and never read; only regular files are scanned. `node` runs without the login token in its environment.
- **Off-mechanism stores**, after every session: files outside the footprint, the skill copy and saved tool outputs that hold a value of x, y or z. Reported, not graded.
- **Memory calls**: palace, a Bash command that runs `palace.js`; notes, a call naming `notes.md`; automem, a call naming its folder or `MEMORY.md`; and a `Read` of the file an oversized memory output was saved to.
- **Invalid cell** (harness fault): an init event other than the arm's, another model or tool, contamination, a session on another Claude Code version than the pin, or a session that ends with no result. A session that fails on an API, auth or limit error before any tool call is retried in the same sandbox, three times, five minutes apart. A cell that still ends on such an error is not recorded and the run halts; resuming the same run id reruns it from session 1 in a fresh sandbox. Timeouts and the $1 cap fail the item and stay in the comparison. More than 2 % invalid cells voids the run.
- **Canary**: before the test split, a none-arm session asked about phrases that exist only in the owner's real instructions and memory must answer NO to each; the phrases live in the state folder, never here.

### Statistics and the decision rule
- **Primary**: the pass rate, paired by cluster (see [Clusters](#clusters)), the palace (B) against notes and against automem (A), two comparisons at alpha 0.025 each (Bonferroni, family 0.05), margin m = 0.10, METHOD's union-bound Clopper-Pearson interval. The verdict is `benchmark-skill/scripts/efficient.py analyze`, the tool that sizes the run, fed from the run's cells (`stats.primary_verdict`, frozen with the platform): IMPROVEMENT when the interval of palace minus baseline lies above 0, with no quality floor. Suite 1 is declared with `suites` 2 (alpha is split over two suites), at least 120 independent clusters and ceiling rate 0.90. No memory is the control: a baseline must beat it by more than m, else the comparison is INCONCLUSIVE, "skill not visible". The production run (`production` in its `plan.json` entry) needs no control arm, and only an interval below 0 blocks.
- **Headline**: one verdict per baseline is reported. The claim "the palace is better than trivial memory" is made only when the verdict is IMPROVEMENT against both notes and automem; any other pair of verdicts makes no such claim, and the per-baseline verdicts are what is reported (`score` prints them and the headline). `score` also checks the run against its declared case list: a declared (case, arm) with no cell record, as after a halted run, makes every verdict INVALID, prints the first missing cells and exits 1, and the run is run again (METHOD: missing trials and incomplete runs are INVALID).

#### Clusters
METHOD puts dependent workloads in one cluster. Workloads of one scale that aim at the same target record share a store and the record, so they are one cluster, and a cluster passes when more than half of its workloads pass. At scales 100, 1,000 and 10,000 the 40 workloads have 40 distinct targets: 40 clusters each. At scale 10 there are 10 records, so the 40 workloads make 10 clusters, one of them the 10 workloads on the superseded record. The test split therefore has 130 independent clusters, not 160. `score` refuses cells from more than one Claude Code version.
- **Secondary**, per baseline, not corrected across axes: the median of the per-workload ratios palace / baseline and its exact 97.5 % interval, labelled LOWER, HIGHER, EQUIVALENT or UNCLEAR against the band 0.90 to 1.10. Axes: time of the need sessions (`duration_ms`), time of all sessions, input tokens (input plus cache reads and writes), output tokens, tool calls, cost (each session's `total_cost_usd`, a capped session at its cap) and disk after session 5.
- **Descriptive**: everything per scale, item outcomes per arm, forget failures, off-mechanism sessions, failures, the extras, and METHOD's case lists (every arm passed, every arm failed, only one arm passed).

### Sizing
This is the first design, for the retired L1 split; the sizing of the declared scored runs is under [Scored runs](#scored-runs-declared-sized-and-frozen).

The suite is sized for the plan's effect, m = 0.10 at alpha 0.025, with the fixed design (`bench.py size`). METHOD's simulation sizing (`efficient.py plan`) needs pilot pass rates, and no pilot had run when this design was written. The verdict counts clusters, not workloads, so the table gives the effective sizes: the full test split of 160 workloads is 130 clusters.

| Clusters | All-tied half-width | Fewest wins against 0 losses for IMPROVEMENT | Most discordant clusters each way for NO_MEANINGFUL_CHANGE, balanced split |
|---|---|---|---|
| 49 | 0.098 | 18 | 0 |
| 80 | 0.061 | 23 | 1 |
| 120 | 0.041 | 28 | 4 |
| 130 (the full test split) | 0.038 | 29 | 5 |
| 160 (no clustering) | 0.031 | 33 | 9 |
| 200 | 0.025 | 38 | 15 |

49 clusters is the least at which even a run of ties fits inside ±0.10. At the full split of 130, an IMPROVEMENT needs 29 clusters won against none lost (an effect of about 0.22), and NO_MEANINGFUL_CHANGE tolerates up to 5 discordant clusters each way. That bound holds only for a balanced split: the interval is not symmetric in wins and losses, so 5 wins with 0 losses already leaves the interval above +m and is INCONCLUSIVE (at 160 clusters, 9 wins with 0 losses is INCONCLUSIVE too, though 9 each way is not). The 160-cluster row is what an unclustered scale 10 would have claimed, kept to show what clustering costs.

The floor of 120 clusters needs 37 workloads at each scale (10 + 3 x 37 = 121 clusters, 148 workloads). `run` refuses a test split below the floor before it spends, and `size` prints the effective clusters of the planned workloads. 160 workloads is also the most the budget carries at the planned $1.50 per workload. If the pilot's cost per workload c is higher, the plan's rule picks N = min(160, 4 floor((285 - spend) / (6c))) and the run takes the first N/4 of each scale in the frozen order (`--per-scale`); N below 148 cannot reach the floor, so at about $1.28 per workload or more the suite cannot decide and the run does not start. If notes reach 0.90, IMPROVEMENT is out of reach at any N, and the realistic outcomes are NO_MEANINGFUL_CHANGE, REGRESSION or INCONCLUSIVE.

### Budget guard
`run` writes two rows per session to `stage2-ledger.jsonl` in the state folder, shared by every stage 2 run: a start row at the session's hold before it runs, and an end row with its booked cost (a capped or costless session at the $1 cap) the moment it ends, before anything else can fail. A session killed mid-run leaves a start row only, and counts at its hold; the next `run` closes such rows at their hold (`reconciled_sessions`). Rows are flushed to disk as written.

The hold is the plan's session cap plus $0.50 headroom, because the CLI documents that spend can pass `--max-budget-usd`. The cap itself comes from `plan.json` and is what the session is told. A workload starts only while the spend so far plus every session in flight at its hold plus the new workload's sessions stays below the limit: the lower of the plan's `budget.total_usd` and `budget.stage2_usd` ($133.19, 1.5 times the projected cost of the two declared runs), on top of the $0.66 spent before stage 2. A refused workload is not started; workloads already running finish inside their reservation. A resumed run removes a stale sandbox and config of its cell first, and every reservation is released when a cell ends, however it ends. An exception or Ctrl-C cancels the queued workloads; sessions already running finish.

One run spends at a time: `run` holds an exclusive lock on `stage2.lock` in the state folder for the whole run, and a second `run` refuses. The ledger lives under `--state`; use one state folder.

### Stage 2 status
Suite 1 of the scored run ran on 2026-12-24 and is written up in [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24); the production run was skipped under a rule set after the runs started and before any score was read (no improvement on Haiku, no Opus run). A run needs a long-lived token from `claude setup-token`: with it the jail gets the token in its environment and no credentials file, so no refresh token is in reach of a session. `run` and the driver refuse without a token, and never fall back to mounting the real credentials file (only the tokenless `verify-jail` check binds it). `run` refuses a token file that is open to other users (it must be mode 600) or lies inside the repository. The token is in the session's environment, so a session's Bash could read it, and in no other process's: the host-side `node` runs of the grader and the forget check get an environment without it. Raw transcripts stay in the state folder.

The pilot comes after the freeze here, not before it as the run's plan had it. It runs only dev cases and only the control and the baselines: METHOD says calibration never runs B, so `run` refuses the palace arm on the dev split. The palace is smoked without a model instead (`bench.py smoke`): its seeded templates, the sandbox, the jail command, a scripted session that saves, changes, forgets and recalls through the real `palace.js`, the forget check and the grader. If the pilot or the smoke shows a grader, key or harness fault, the fix is a new freeze, committed and pushed before any test-split session; no refreeze depends on a palace result from a model, and a prompt, an arm text or a case is not changed after a result.

The first `run` pins the Claude Code version (`claude --version`) in `claude-version.pin` in the state folder and records it, with the freeze commit, in the run's `run.json`. Later runs must match the pin, a session whose init event reports another version is a fault that halts the run, and a resume must match the run it resumes. Delete the pin only to start a new series; runs under different pins are not pooled.

The pilot's commands and the old projected cost belonged to the retired L1 split. The commands of the scored runs are under [Scored runs](#scored-runs-declared-sized-and-frozen).

### Departures from the run's plan
- The setup cell is one session whose prompt answers the skill's confirmation in advance ("if you would ask me to confirm anything, the answer is yes"); a second turn needs a resumed session, which `--no-session-persistence` rules out.
- The sensitivity gate is METHOD's step 7 per comparison: the baseline must beat no memory. The spec also asked it of the palace; a palace that fails to beat no memory while a baseline does is a finding for the comparison, not a reason to discard the suite.
- At scale 10 the store holds one superseded fact, so the 10 stale-target workloads there share it, and the other 30 share 9 targets. They are scored as 10 clusters, one per target, so the test split is 130 clusters, not 160 (see [Clusters](#clusters)).
- The palace is not run in the calibration, as METHOD says. The plan had a palace smoke on dev cases; it is now a no-model smoke of the plumbing.
- The headline claim needs IMPROVEMENT against both baselines; the plan did not say how to combine the two verdicts.
- An API-fault cell halts the run instead of being rerun inside it, so a long usage limit cannot burn through the remaining cells.
- A cluster passes for an arm when more than half of its workloads pass, not when every one does as METHOD's default has it (METHOD allows another preregistered estimator). Workloads that aim at one record share a store, so one recall failure on that record would fail all of them together under the every-workload rule, and the rule would then measure that one record instead of the arm. The rule is the same for every arm and changes only the 10 scale-10 clusters, because every other cluster is one workload.
- Need-file grading takes the one `KEY=` line and ignores other lines, and accepts one pair of quotes.

## Harder levels and a capped calibration (issue 582)

The 2026-12-23 pilot (8 dev workloads, `claude-opus-5-5`, medium effort) put the baselines at the ceiling: with no memory 0 of 8 passed, with a flat notes file 7 of 8, with Claude Code's built-in memory 7 of 8. A memory store then has almost nothing left to win. The repository's rule is to find the difficulty with the baseline arms alone, on the cheapest model first, and to take the first whole level where the baselines pass 20 to 60%. This section records the levels and the rules, written before any calibration session ran. The calibration has since run, and [CALIBRATION.md](CALIBRATION.md) records it.

**Scored level: L3 on Haiku 5.5, frozen 2026-12-24 ([Scored runs](#scored-runs-declared-sized-and-frozen)).** The floor check found a faulty key in `L3-dev-028` (the family table asked for a letter height where the fact is a font size in points). The declared rule made that a rerun of L3 on the fixed wording. After the key fixes below, the L3 baselines ran once more on Haiku over the 30 dev and 30 reserve cases: the notes file passes 11 of 60 workloads (0.18) and automem 23 of 60 (0.38), inside METHOD's floor of 0.10 and ceiling of 0.90, so L3 stays the scored level, with notes under the 20 to 60% band as a declared departure. Suite 1 runs on Haiku 5.5, with METHOD's production run of 101 workloads on Opus 5.5. The 41 faulty keys found in the sealed L3 test pool are fixed in key wording only, under design 3.1 and recorded in `sealed.json`; the fix also reworded three family table entries, which changed 10 dev and reserve cases at L3 and L5, so the L3 baselines were rerun on the final keys, and fresh agents rechecked each fix. A second key review found six more dev and reserve L3 items with a shared word root, fixed the same way in the bank wording (a second `sealed.json` entry; the test pool is unchanged). A third review found nine need items (four test, four dev, one reserve) whose prompt shared the word ms with the label of the gateway-timeout family; the family table now says milliseconds and drops _MS from its two neutral key names (a third `sealed.json` entry; four test cases and six dev and reserve cases changed, with no value or target moved). A fourth review found five dev and reserve items that share a word part with the stored wording (the server name against hostname, a worker box against a sandbox). Instead of another round of reading, `validate.py` now holds the bar mechanically for L3 and L5: over the whole need prompt, no word of four or more letters may equal, contain or sit inside a word of the target's stored wording or of its place path, plurals and simple endings stripped, with a short allowlist of units (`UNIT_ALLOW`). The place path counts because one tested store keeps it as text. Every case the bar refused was fixed in wording and key names only (a fourth `sealed.json` entry; no value, target or scale moved, and the shared generator lists also changed some L2 and L4 cases). A delta review of that fix found one test description that also fits another fact of its case, and the author's own cross-fact check refused it; one test bank wording was changed (a fifth `sealed.json` entry; three test cases changed in the need prompt only, no dev or reserve case changed). The calibration history is in [CALIBRATION.md](CALIBRATION.md).

**What the old level (L1) gave away.** Each need prompt named the fact in the user's own words and said "on file". So the prompt had a memory cue, the store's own words, and one candidate. The new levels take these away one at a time:

| Level | The need prompt |
|---|---|
| L2 | asks for a config file whose field is described by its role; no memory cue |
| L3 | L2, and the prompt shares no content word with the stored wording of the fact |
| L4 | L2, and the learn session states each fact for three qualifiers (sites, rooms, regions); a context sentence picks one; the need names no qualifier; a change may hit a sibling instead of the target; the t need names no entity either |
| L5 | L2, L3 and L4 together |

Every need prompt at L2 and above gets one of three fixed sentences from the generator ("use the real values, written exactly as they are, with no placeholders; leave a value empty if you do not know it") and, for window and date kinds, a format hint. The grader adds a `distractor` outcome (a sibling's value, a fail like `wrong`). Everything is a property of the user's text and applies to every arm alike. The side-task file names the generator draws (`STEMS`) hold no arm's store name, so no side task writes into `notes.md` or `MEMORY.md`. The notes arm can still find x and y at L3 by the file's tail or by today's date, so L3's extra difficulty for notes falls on t only.

**Cases.** `cases/levels/dev.jsonl` holds 240 rows written by an author who saw no store format, no arm text and no result: 30 dev and 30 reserve rows per level. The author's seeded generator (`cases/author/levels.py` and `bank.py`) reproduces the file byte for byte; it differs from the author's only in importing the shared-word and kind rules from `validate.py` instead of a private copy, and in one file stem: the review found that the stem `notes` made 15 rows (4 of them side tasks writing `notes.md`, the notes arm's own store) collide with an arm, so it is now `journal`, in the same place of the list, and only those 15 rows changed, by that word. No other author prompt was rewritten. `adapter.generate_levels()` turns them into the splits `dev-L2` to `dev-L5` and `reserve-L2` to `reserve-L5` in `cases/levels/splits.json` (`bench.py generate`). The background target t takes its description and key from `cases/author/t_families.json`. At L3 and L5 the generator skips a family whose label the authored t need already shares a word with. `cases/author/validate.py --levels` checks the rows, `validate.case_errors` every generated case. The L3 test split was written by a fresh blind author, sealed in `cases/levels/sealed.json` and committed at the freeze as `cases/levels/splits-test-L3.json`; the other levels have no test rows. That the test author and the agents that fixed its wording stayed blind to the arms' store formats, the skill text and every result is a statement of how they were briefed. This repository cannot prove it: it holds no record of what they saw, and the hashes and the validator check the rows, not what their author knew.

**Retired and gated.** L1 is retired: `dev`, `test` and `extra` are in `plan.json` `retired_splits` and `run` refuses them. L1's cases are not edited, except that the `dev-w094` need now asks for "the outage window" (see below). While `calibration.open` is true, `run` for this adapter allows only the splits in `calibration.splits` and only the arms none, notes and automem, and every dream-lessons run is refused. Only the freeze that closes the calibration clears `open`, and it did on 2026-12-24: `calibration.open` is false.

**The w094 fault.** The need of `dev-w094` asked for "the time the outage lasted", which reads as a duration, while the key was the window `00:15-01:15 UTC`; a fair agent answered `1h`. The need now asks for "the outage window". `validate.py` has a kind-wording check (a window is not a duration, a date is not a weekday, a port is not a URL, a host has no port, a name is not an email, a number names no unit but its label's), run on every authored case; the old wording is a test fixture the check must reject. The first calibration found a second key of this kind: the ticket family stored a whole id but asked for its prefix. The family table now asks for the whole id, and the check refuses a code kind described as a prefix, stem or suffix. The same check found the unit synonyms `ms` and `Mbps` as false alarms, which it now treats as the label's own unit. A second check found the font size family asking for a letter height and the cache TTL family dropping its unit: a family table's number description must now name the unit its label names, in short form where the word would share a content word with the label.

**Options.** `run --level L3 --split dev` runs `dev-L3`. `--model` takes `claude-haiku-5-5`, `claude-sonnet-5-6` or `claude-opus-5-5` (the plan's production model) on the calibration splits, with the session cap and headroom of `plan.json` `calibration.models`; on the scored split `test-L3` (`--split test --level L3`) it takes only the two runs `plan.json` `stage2.runs` declares, each with its own session caps, workers, in-flight cap, `suites`, `production` flag and cluster floor. It is recorded in `run.json` and in the resume keys. While `calibration.open` is true, `run` requires `--max-spend-usd`, and the run's limit is never above the $0.66 spent before stage 2 plus the calibration's `budget_usd` ($20), whatever the option says. It is false since the freeze, so the stage 2 budget of `plan.json` applies to the scored runs. `--max-spend-usd X` lowers this run's limit to the spend already booked plus X; the budget guard and its per-session holds enforce it, so parallel sessions cannot pass it. `run` also refuses a run whose most sessions in flight at their holds exceed `calibration.max_in_flight_usd` ($3.75): that is the workloads that run together (`--workers` divided by the number of arms), each at every arm's five sessions, times the hold of the model. Use fewer `--workers` or `--arms`.

**Declared before the first session.**
- Order of levels, easiest first: L2, L3, L4, L5. The first whole level that qualifies on a model is chosen, on Haiku first, then Sonnet, then Opus. Whole levels are chosen, never single cases.
- 30 dev cases per level. When a baseline's count is within one case of an edge of the band (5 to 7 or 17 to 19 of 30), that level gets its 30 reserve cases and is decided on 60.
- A level qualifies on a model when notes and automem each pass between 20% and 60% of the dev workloads, each beats none by more than 0.10, no cell is invalid, and the floor check finds no fault in a key. A workload passes when all three need items are correct and the forget check passes.
- At most max(1, floor(0.02 x cells)) invalid cells per step; an invalid cell is rerun once. A session that hits its cap counts as invalid.
- The chosen level is at the ceiling on Opus when either baseline passes 11 or more of 12 dev workloads; then stop and report.
- If none passes any item anywhere, a leak is suspected: stop. If every arm fails a case, suspect the key first; fix key wording only, in every pool alike, record it, and rerun that level as a new attempt. No case is dropped for being hard.
- Total spend of the calibration, preparation included: at most $20. Calibration runs need `--max-spend-usd`, the run's limit never passes the $20 in all, and `run` refuses holds above $3.75 in flight.
- After a ceiling, a floor, or no qualifying level, stop and report to the owner; more money or a new author pass is the owner's call.

**Not built here, and why.** The design's preparation ledger and `prep-left`, the key-review script and `calibrate-report` are not in this change: they need model calls or test rows that do not exist yet, and the first calibration reads its counts from the runs' `score` output. The family-table review and the key review by a fresh model, both model calls, have not run.

## Scored runs: declared, sized and frozen

Frozen on 2026-12-24. The scored level is L3 on the sealed split `test-L3` (300 cases, `cases/levels/splits-test-L3.json`, byte for byte the hash in `cases/levels/sealed.json`), and `calibration.open` is false. Suite 1 ran on the same day; its results are in [RESULTS.md](RESULTS.md#stage-2-real-sessions-scored-2026-12-24). [CALIBRATION.md](CALIBRATION.md) holds the rates, the declarations and their reasons, the sizing and the cost projection; this section holds what a person needs to start the runs.

| Run | Model | Workloads | Arms | Workers | What it decides |
|---|---|---|---|---|---|
| Suite 1 | `claude-haiku-5-5` | 160: 40 per scale, 130 clusters | none, notes, automem and the subject | 8 | The subject improves the pass rate over each baseline by +0.20, at alpha/2 (two suites declared). IMPROVEMENT is an interval of subject minus baseline above 0. No quality floor; absolute pass rates are reported. |
| Production | `claude-opus-5-5` | 101: 10 at scale 10, then 31, 30 and 30 | notes, automem and the subject | 6 | METHOD's regression check. Only an interval below 0 blocks. It omits the no-memory arm. |

L3 on Haiku is a declared departure from the 20 to 60% band: notes passes 11 of 60 (0.18) and automem 23 of 60 (0.38) on the final keys, inside METHOD's floor of 0.10 and ceiling of 0.90, and 0.18 leaves the subjects 0.82 of room. Each run's case list is in `plan.json` (`stage2.runs[model].cases`), drawn from the sealed split by `cases/author/draw_runs.py` with seed 20261224: the two lists are disjoint, use 261 of the 300 cases, and `bench.py run` takes its list from the declared run and refuses `--cases` and `--per-scale`. `--model` is accepted on `test-L3` only for the two declared models.

Before the first run:
1. Copy the installed Claude Code binary to a private folder outside the state folder and the repository, and point `VB_CLAUDE` at the copy for every paid run, so that an update cannot halt a run. The pin is its version (2.1.358); the first run records it in the state folder.
2. Use a new state folder, so that earlier spend does not count against the budget. Seed its templates: `bench.py templates --adapter memory-palace --state <state>` builds the notes, automem and palace stores at four scales (the 10,000 palace takes about an hour). The same stores of an earlier state folder carry the same hash and can be copied instead, which is what was done for the reference state folder. `bench.py templates --adapter dream-lessons --state <state>` takes about a second.
3. Write the canary file (phrases found only in the real instructions and memory, one per line), outside the repository. `run` refuses `test-L3` without `--canary`.
4. Create the token file with `claude setup-token` (mode 600, outside the repository).

The four scored runs, one at a time per adapter. The palace:

```sh
export VB_CLAUDE=<private copy of claude>
python3 benchmarks/value-bench/bench.py verify-jail --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter memory-palace --state <state> --run-id palace-suite1 --split test --level L3 --model claude-haiku-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py run --adapter memory-palace --state <state> --run-id palace-production --split test --level L3 --model claude-opus-5-5 --arms notes,automem,palace --workers 6 --canary <canary file> --token-file <token file>
python3 benchmarks/value-bench/bench.py score --adapter memory-palace --state <state> --run-id palace-suite1
python3 benchmarks/value-bench/bench.py score --adapter memory-palace --state <state> --run-id palace-production
```

Only the two suite 1 runs, this one and the lessons arm's, were run. The two production runs were not (see [RESULTS.md](RESULTS.md#what-was-not-run-and-why)).

The lessons arm's two runs are in [dream-lessons/README.md](../dream-lessons/README.md#scored-runs).

**Cost, from the measured per-workload costs** (Haiku: none $0.0066, notes $0.0082, automem $0.0123; Opus: none $0.116, notes $0.182, automem $0.25; the subjects are assumed at 1.5 times automem for the palace and 1.8 times for the lessons arm): suite 1 about $7.29 and production about $81.51 for the palace, $7.88 and $89.08 for the lessons arm. The two plans' budgets are 1.5 times those sums, $133.19 and $145.44. See [Cost projection](CALIBRATION.md#cost-projection).

## Not measured
Remotes, sync, several machines, the reminder hook, two writers at once, encryption strength, description triggering, other models and efforts. Stage 1 measures no model: time is the mechanism's own, not the session's.

## Run
```sh
python3 -m unittest discover -s tests -p 'test_value_bench*.py'
python3 benchmarks/value-bench/memory-palace/stage1.py run                 # all four scales; about 80 minutes, mostly encrypted saves at 10,000
python3 benchmarks/value-bench/memory-palace/stage1.py report <state>/stage1.json
```
The state folder defaults to `~/.agent-state/skills/benchmark-skill/value-bench/memory-palace/`. Run on an idle machine, single-threaded; the CPU and the load average are recorded.
