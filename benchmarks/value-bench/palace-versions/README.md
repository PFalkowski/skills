# palace-versions: two versions of the memory-palace skill

Does a new version of the [memory-palace](../../../memory-palace/SKILL.md) skill make an agent recall more than the version on main, and how do both compare with a notes file, with Claude Code's own memory and with nothing? The [first experiment](../memory-palace/README.md) scored one version against the baselines, and its test pool is spent. This folder has two fresh pools and takes two pinned versions. The first scored runs, of 2026-12-29, are in [RESULTS.md](RESULTS.md). Their version B is on main now.

## Arms

| Arm | What it is |
|---|---|
| `none` | no memory; the control |
| `notes` | `~/notes.md` |
| `automem` | Claude Code's own memory |
| `palace-a` | version A: a commit of the skill, pinned in [plan.json](plan.json); the plan holds the last one declared, which main has replaced |
| `palace-b` | version B: a commit of another branch, pinned by `declare.py`; the plan holds the last one declared |
| `palace-b-hook` | version B with its own reminder hook on; exploratory |
| `direct-a`, `direct-b` | the same two versions, installed as a user's skill and called with `/memory-palace` |

A version is pinned by its commit and by a hash of its content. The adapter copies it out of git with `git archive` and refuses it when the hash differs; it never reads a working tree. Each version's own scripts seed, read and forget in its store. Two versions with the same scripts share one seeded store. `score` prints the interval of B minus A and of B minus each baseline. B minus A, both without the hook, decides; the others are reported.

## The reminder hook

The skill can install a hook that prints a text at every session start. It is off by default, so the arms that decide leave it off. The arm `palace-b-hook` is `palace-b` with the hook installed by the skill's own `hook` command, which writes the settings file of the sandbox. Sessions run with `--setting-sources ""` and so load no user settings; the arm passes that file as `--settings`, or the hook would never run. A new `claude -p` session gives the hook the source [`startup`](https://code.claude.com/docs/en/hooks#sessionstart).

The arm runs in the suite only, on the suite's model. `score` prints it under `exploratory`: its pass count, its cost, what its hook showed, and the intervals of the arm minus `palace-b`, minus `palace-a` and minus each baseline. It takes no alpha, and its cells, invalid ones included, change no number of the scored verdict.

The cell record keeps what the hook printed under `session_start` of each session. A session of this arm with no such event is invalid. Version A's hook already prints a reminder of two lines, so `declare.py` takes `--b-start-text`, a phrase that only version B's index holds, and the smoke test fails when the hook does not show it.

## The pools

`pool` in [plan.json](plan.json) names the pool a run uses: its cases, its background facts and its seeded stores. `declare.py --pool` sets it. A pool takes one declared version B; `declare.py` lists the used ones under `spent_pools` and refuses them. A run recorded on an earlier pool is scored at its own freeze commit, in a checkout of that commit.

### The first pool

One [author bank](cases/author/bank.py) holds 143 stated facts and the wording of 30 kinds of background fact. [pool.py](cases/author/pool.py) draws the calibration sample and the sealed test split from it at random. The two parts share no case, no background entity and no stated fact. [BRIEF.md](cases/author/BRIEF.md) says what the author had seen: not version B, but the aggregate results of version A.

| Level | A request | Calibration | Test |
|---|---|---|---|
| L1 | names the fact in its stored words and says it is on file | 30 | 150 |
| L2 | describes the fact by its role, with no memory cue | 30 | 150 |
| L3 | the same, and shares no content word with the stored wording | 30 | 150 |
| direct | `/memory-palace` and a request in plain words | 8 | 24 |

Every workload of a level has another target entity, so workloads and independent clusters are the same number. The stores hold 10, 100, 1,000 or 10,000 facts (3, 9, 9 and 9 calibration cases per level; 7, 43, 50 and 50 test cases). L1 leaves out the ticket kind, whose stored label calls a whole id a prefix.

`python3 benchmarks/value-bench/palace-versions/cases/author/pool.py --check` checks the authoring rules and that the committed files are what the bank and the seed give.

### The second pool

[cases/second](cases/second/author/BRIEF.md) is for a revised version B. It has the levels, rules, scales and sizes of the first pool and comes out of the same generator, with its own seed and its own [bank](cases/second/author/bank.py) of 143 stated facts. It must be as hard as the first pool, because the calibration of version A was taken there:

- each stated fact is the twin of one line of the first bank: the same kind, sentence shape and length, about another subject;
- every other wording of a case, and the families of background facts, are the first bank's own;
- on each test split the mean length of every kind of request is within 5 percent of the first pool's, and the share of a request's content words that stand in the stored label is within 0.05. `--hardness` prints both.

`python3 benchmarks/value-bench/palace-versions/cases/second/author/pool.py --check` checks all of that and the authoring rules. It also checks that no case, entity, stated fact or value is shared with an earlier pool, the background facts included. No model has run on it, so equal difficulty is measured on the text only.

## Direct invocation

A direct case has two sessions. The first is `/memory-palace` with a request to save, recall or forget something, or with no request. The second asks for a fact with `/memory-palace` again. A script grades the store and the answer:

- **save**: a memory saved in the session holds the value;
- **recall**: the answer holds the value;
- **forget**: the memory is gone, no new memory holds the value, and nothing else was lost;
- **nothing**: the store is unchanged and the answer is not empty.

The second answer must hold its fact in all four. The 24 test cases (6 per request) run in the same scored run as the workloads, in `direct-a` and `direct-b` only. They are too few for a verdict; the report calls them descriptive.

The Claude Code documentation says that [`claude -p` accepts a prompt that starts with `/skill-name`](https://code.claude.com/docs/en/headless). The other arms pass `--disable-slash-commands`; the direct arms do not, and load the sandbox's own user folder. The first runs confirmed it in the jail: all 104 direct cases were valid. A session whose init event does not list the command is invalid.

## Calibration

It runs version A and the control, never version B, on the cheapest model first (`benchmark-skill/METHOD.md`). Take the first level where A passes 20 to 60 percent and beats the control by more than 0.10. Start at L2 on Haiku. Below 20 percent go to L1, above 60 percent to L3. When no level fits, go to the next model.

```sh
export VB_CLAUDE=<private copy of claude>
VB=benchmarks/value-bench/bench.py
python3 $VB templates --adapter palace-versions --state <state>
python3 $VB smoke --adapter palace-versions --state <state> --split dev --level L2
python3 $VB smoke --adapter palace-versions --state <state> --split dev --level direct
python3 $VB verify-jail --token-file <token file>
python3 $VB run --adapter palace-versions --state <state> --run-id cal-haiku-L2 --split dev --level L2 --model claude-haiku-5-5 --arms none,palace-a --workers 8 --max-spend-usd 7 --token-file <token file>
python3 $VB score --adapter palace-versions --state <state> --run-id cal-haiku-L2
python3 $VB run --adapter palace-versions --state <state> --run-id cal-haiku-direct --split dev --level direct --model claude-haiku-5-5 --arms direct-a --workers 4 --max-spend-usd 2 --token-file <token file>
python3 $VB score --adapter palace-versions --state <state> --run-id cal-haiku-direct
```

`templates` takes about an hour, nearly all of it for the 10,000 facts of the palace. It skips a store that is already there. After `declare.py` it seeds only the store of version B, and none when B has the scripts of A.

One step is 30 workloads in two arms, 300 sessions:

| Model | Projected cost of a step | `--workers` | `--max-spend-usd` | Where the price comes from |
|---|---|---|---|---|
| claude-haiku-5-5 | $0.66 | 8 | 7 | measured in the first scored run |
| claude-sonnet-5-6 | $6.99 | 4 | 21 | notes and built-in memory measured, the palace and no memory estimated from them |
| claude-opus-5-5 | $15.69 | 4 | 31 | all measured; the palace in the first production run |

The limit is far above the projection because the guard also reserves the most that the running sessions could cost. The direct calibration is 16 sessions: about $0.08, $0.81 and $2.02. All nine steps and the three direct ones would cost about $73; the calibration budget is $95. Score each calibration run before `declare.py`, because `score` refuses a run recorded under another freeze.

## Scoring

```sh
git fetch origin <branch of version B>
python3 benchmarks/value-bench/palace-versions/declare.py --pool <first or second> --level <level> --model <model> --version-b <commit> --a-passed <n> --none-passed <n> --of 30 --b-start-text <phrase>
python3 $VB freeze --adapter palace-versions
git add benchmarks/value-bench/palace-versions && git commit -m "Declare the scored runs of the palace versions"
python3 $VB templates --adapter palace-versions --state <state>
python3 $VB smoke --adapter palace-versions --state <state> --split dev --level <level>
python3 $VB smoke --adapter palace-versions --state <state> --split dev --level direct
python3 $VB verify-jail --token-file <token file>
python3 $VB run --adapter palace-versions --state <state> --run-id versions-suite --split test --level <level> --model <model> --workers 12 --canary <canary file> --token-file <token file>
python3 $VB score --adapter palace-versions --state <state> --run-id versions-suite
python3 $VB run --adapter palace-versions --state <state> --run-id versions-production --split test --level <level> --model claude-opus-5-5 --workers 8 --canary <canary file> --token-file <token file>
python3 $VB score --adapter palace-versions --state <state> --run-id versions-production
```

`declare.py` pins version B, refuses it when it equals A or when main no longer holds A, closes the calibration, and writes the case lists, arms and budget. The suite is all 150 workloads of the level and the 24 direct cases. When the suite's model is not claude-opus-5-5, the production run is a seeded draw of 101 of those workloads in the two versions only, without the hook arm, plus the direct cases. Only an interval below 0 blocks there.

| Calibrated on | Suite | Production run | Budget for the scored runs (1.5 times) |
|---|---|---|---|
| claude-haiku-5-5 | $11.45 | $94.33 | $159 |
| claude-sonnet-5-6 | $123.20 | $94.33 | $327 |
| claude-opus-5-5 | $277.46 | none | $417 |

On Opus a palace workload costs $0.407, the mean of the 202 in the first production run. The estimate before it was $0.313, so expect the Sonnet price, estimated the same way, to be too low as well. A direct case is priced at 0.62 of a palace workload, the share measured on Opus; on Haiku it was 0.43.

The hook arm is priced like `palace-b`: $2.31, $24.45 or $61.05 of the suite. In the first suite it cost 1.27 times as much as `palace-b`, with an index of about 2 KB in each session.

**Size.** `efficient.py plan` (400 simulations, alpha 0.05, one suite, no control passes) gives 150 workloads a chance of 0.95 to 0.98 to show a true gain of 0.20 when A passes 0.15 to 0.60. For a gain of 0.15 the chance is 0.79 to 0.88. The production run shows a true loss of 0.20 with a chance of 0.85 to 0.96.

**Before the next comparison.** Main now holds the version B of the first runs, so `declare.py` refuses with "the skill on origin/main is no longer version A". That is right: the old version A is no longer what a new version would replace. In [plan.json](plan.json):

1. Set `versions.a` to the commit of main to compare against and the content hash of its `memory-palace` folder. That is `b5886a46a98799d852b04cb554e53c52a48d70269bbb1e1b691b3b413feee014` as long as the folder is the one the first runs scored. Set `versions.b` to `null`.
2. Set `calibration.open` to `true` and `calibration.result` to `null`, and leave `spent_pools` as it is.
3. Freeze, commit, and calibrate the new version A: its pass rate is not the old one's.
4. Declare with `--pool second`.

Until then version A stays pinned by its commit, so the recorded runs keep their meaning.

A revised version B needs a fresh pool once a test split has been scored: declare it with `--pool second`, on the level, the model and the pass counts of the calibration of version A, and give its runs new ids. The new budget adds to the old one, because the ledger in `<state>` keeps what the first runs spent. `templates` then seeds the second pool's stores beside the first's, which takes as long as the first time. [dream-versions](../dream-versions/README.md#the-pool-and-when-a-test-split-may-be-scored-twice) scores the same splits with other subjects; its README has the rule for that.

## Not measured

Whether an agent calls the skill unprompted from its description alone: as in the first experiment, the `palace` arms get the skill's text in their system prompt. Remotes, passphrases typed by a person, two writers, and models other than the three above.
