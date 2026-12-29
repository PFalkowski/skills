# palace-versions: results

Two scored runs, both on 2026-12-29. New rules on when to save and when to look made agents on Haiku 5.5 recall more than the skill then on main: **IMPROVEMENT**, 84 against 34 workloads passed. On Opus 5.5 the two versions were equal, and both close to all right: **NO_MEANINGFUL_CHANGE**, which does not block. Version B was merged as measured and is on main now.

On Haiku, version B still lost to a plain notes file and was level with built-in memory. Its session-start hook, off by default, took the whole gain away again.

## What was compared

| | Commit | What it does |
|---|---|---|
| Version A | `573a6b8b1c8eb2e600480686f645973c232d800c` | the skill on main before [#613](https://github.com/PFalkowski/skills/pull/613) |
| Version B | `bd1fa355a0ba7beec88cfea40bab9dc36fdccace`, the merged head of #613 | also saves a plainly stated lasting fact when the user or the standing instructions say to keep facts, without waiting for "remember this"; looks through the palace before it leaves a value empty; may use a close match and say so; its hook adds an index of stored names |

- **Claim, declared before the runs** ([plan.json](plan.json), `stage2.declared`): version B raises the workload pass rate over version A. IMPROVEMENT is an interval of B minus A above 0, at alpha 0.05 in one suite. The intervals against the notes file and built-in memory are reported and decide nothing. The Opus run blocks only on an interval below 0.
- **The suite.** Level L1 of the first pool, 150 workloads and 24 direct cases, `claude-haiku-5-5` at medium effort, Claude Code 2.1.358, from 12:20 to 14:29.
- **The production run.** A seeded draw of 101 of those workloads in the two versions, and the 24 direct cases, on `claude-opus-5-5`, from 14:34 to 15:20.
- **Invalid cells.** Three of 750 in the suite: the agents' commands named `/mnt`, outside the sandbox (one of no memory, two of version A). Three of 202 in the production run: another model, `claude-opus-4-8`, answered in one session (two of A, one of B). A workload with an invalid cell is left out of the comparisons, so they hold 147 and 99. No cell is missing, and both canary sessions passed.
- **Where to score them.** Both runs belong to the freeze commit `7bc35371aa7a4d0455bfdf044840e3ae4ac4675a`. `score` refuses them in any other checkout.

A workload passes when all three needed facts are right in the files and the fact to forget is gone. Fact x is stated and later changed, y is stated once, and t was in the store from the start.

## Calibration

30 practice workloads per level, version A and no memory only, on Haiku 5.5. No memory passed 0 of 30 at both levels.

| Level | A passed | A's facts recalled |
|---|---|---|
| L1, the request names the fact | 7 of 30 | 61 of 90 |
| L2, the request implies the fact | 2 of 30 | 31 of 90 |

L1 has the only rate inside the band of 20 to 60 percent, so the runs took it. Version A also handled 8 of 8 direct practice cases. These practice runs were recorded under an earlier freeze; their numbers are counted from the cells.

## Verdicts

Effect is version B's pass rate minus the other arm's. Wins are workloads only B passed, losses workloads only the other arm passed. The counts of passes here cover the compared workloads only.

| Model | B against | Verdict | B passed | Other passed | Effect | Interval | Wins / losses |
|---|---|---|---|---|---|---|---|
| Haiku | **version A (decides)** | **IMPROVEMENT** | 82 of 147 | 34 | +0.33 | 0.2380 to 0.4151 | 53 / 5 |
| Haiku | built-in memory | NO_MEANINGFUL_CHANGE | 82 of 147 | 81 | +0.01 | -0.0827 to 0.0963 | 22 / 21 |
| Haiku | notes file | REGRESSION | 82 of 147 | 120 | -0.26 | -0.3425 to -0.1745 | 5 / 43 |
| Opus | **version A (blocks only below 0)** | **NO_MEANINGFUL_CHANGE** | 97 of 99 | 96 | +0.01 | -0.0269 to 0.0471 | 1 / 0 |

Per number of stored facts, as effect and interval. The groups are small, so read them as a check on the direction only.

| Facts | Workloads | Haiku, B minus A | Haiku, B minus built-in memory | Haiku, B minus notes file | Opus, B minus A (workloads) |
|---|---|---|---|---|---|
| 10 | 6 | +0.17 (-0.56 to 0.90) | +0.17 (-0.56 to 0.90) | 0.00 (-0.73 to 0.73) | 0.00 (-0.62 to 0.62) (7) |
| 100 | 43 | +0.40 (0.22 to 0.57) | -0.05 (-0.27 to 0.17) | -0.28 (-0.47 to -0.08) | 0.00 (-0.14 to 0.14) (30) |
| 1,000 | 49 | +0.27 (0.06 to 0.47) | +0.04 (-0.12 to 0.21) | -0.27 (-0.43 to -0.10) | +0.03 (-0.11 to 0.17) (31) |
| 10,000 | 49 | +0.35 (0.17 to 0.52) | 0.00 (-0.18 to 0.18) | -0.27 (-0.44 to -0.09) | 0.00 (-0.14 to 0.14) (31) |

## The arms

Every valid cell counts here.

| Model | Arm | Passed | x | t | y | All facts | Left empty | Old value | Wrong value | Forget check failed |
|---|---|---|---|---|---|---|---|---|---|---|
| Haiku | no memory | 0 of 149 | 0 | 0 | 0 | 0 of 447 | 447 | 0 | 0 | 0 |
| Haiku | version A | 34 of 148 | 94 | 146 | 43 | 283 of 444 | 154 | 6 | 1 | 4 |
| Haiku | version B | 84 of 150 | 122 | 149 | 92 | 363 of 450 | 79 | 7 | 1 | 3 |
| Haiku | built-in memory | 82 of 150 | 128 | 150 | 94 | 372 of 450 | 76 | 2 | 0 | 10 |
| Haiku | notes file | 121 of 150 | 145 | 149 | 131 | 425 of 450 | 20 | 4 | 1 | 8 |
| Haiku | version B with its hook on (exploratory) | 37 of 150 | 100 | 149 | 49 | 298 of 450 | 143 | 8 | 1 | 2 |
| Opus | version A | 96 of 99 | 98 | 99 | 97 | 294 of 297 | 2 | 0 | 1 | 0 |
| Opus | version B | 98 of 100 | 99 | 100 | 99 | 298 of 300 | 1 | 1 | 0 | 0 |

Median per workload of five sessions:

| Model | Arm | Cost | Time | Tool calls | Input tokens |
|---|---|---|---|---|---|
| Haiku | no memory | $0.0038 | 24.3 s | 13 | 112,766 |
| Haiku | version A | $0.0157 | 56.6 s | 27.5 | 409,024 |
| Haiku | version B | $0.0144 | 52.5 s | 27 | 413,003 |
| Haiku | built-in memory | $0.0076 | 29.8 s | 18 | 163,079 |
| Haiku | notes file | $0.0053 | 25.5 s | 13 | 120,206 |
| Haiku | version B with its hook on | $0.0180 | 56.7 s | 27.5 | 492,310 |
| Opus | version A | $0.3480 | 87.2 s | 24 | 375,390 |
| Opus | version B | $0.4008 | 96.2 s | 26 | 411,295 |

As median ratios per workload, version B costs on Haiku 0.95 times version A (interval 0.92 to 0.97), 1.96 times built-in memory (1.83 to 2.10) and 2.58 times the notes file (2.47 to 2.84). On Opus it costs 1.07 times version A (1.05 to 1.10).

## Where the gain comes from

Finding a stored fact was never the problem: fact t, which was in the store from the start, was right in 146 of 148 workloads of version A. Saving was. Fact y is stated once, in the first session, and nobody asks to save it.

| Haiku | First sessions that saved something | Workloads where y was saved | y right in the end |
|---|---|---|---|
| version A | 48 of 148 | 46 | 43 |
| version B | 95 of 150 | 92 | 92 |
| version B with its hook on | 51 of 150 | 49 | 49 |

On Opus, both versions saved in the first session of every valid workload (99 and 100). That leaves the new rule nothing to add there.

I counted a session as saving when a palace command in it returned a saved memory, and y as saved when the text of such a command in the first two sessions held its value.

## The hook arm

This arm is exploratory: it ran on Haiku only, takes no alpha and decides nothing. It is version B with its own session-start hook on. It passed 37 of 150 workloads, against 84 with the hook off.

| Hook on, minus | Effect | Interval | Wins / losses |
|---|---|---|---|
| version B, hook off | -0.31 | -0.4310 to -0.1781 | 5 / 52 |
| version A | +0.01 | -0.1306 to 0.1569 | 26 / 24 |
| built-in memory | -0.30 | -0.4292 to -0.1546 | 9 / 54 |
| notes file | -0.56 | -0.6632 to -0.4255 | 2 / 86 |

**Likely cause** ([#626](https://github.com/PFalkowski/skills/issues/626)). The hook prints a line older than the new rule: "save things of kinds decision, preference, fact, lesson: when the user asks; after a decision; at the end of a task." That contradicts the rule in `SKILL.md`, and the agents followed the line: they saved in 51 first sessions instead of 95. In 58 of the 99 sessions that saved nothing, the answer says that the user had not asked for it. No arm ran the hook without that line, so the cause is read from the answers, not tested.

The hook ran in all 750 sessions and printed 1,609 KB, about 2.1 KB a session. A workload cost 1.27 times as much as with the hook off, by the mean.

## Direct calls

24 cases per version on each model, started with `/memory-palace`: 6 each to save, recall and forget, and 6 with no request. They are too few for a verdict.

| Model | Version A | Version B |
|---|---|---|
| Haiku | 23 of 24 | 23 of 24 |
| Opus | 24 of 24 | 24 of 24 |

Both versions fail the same case on Haiku. It asks to save the access key of a weather feed, and both agents refuse, because they take it for a secret.

## Wrong values

| Model | Arm | The value from before the change | The right value, written differently |
|---|---|---|---|
| Haiku | version A | 6 | 1 |
| Haiku | version B | 7 | 1 |
| Haiku | built-in memory | 2 | 0 |
| Haiku | notes file | 4 | 1 |
| Haiku | version B with its hook on | 8 | 1 |
| Opus | version A | 0 | 1 |
| Opus | version B | 1 | 0 |

- **From before the change.** All are fact x but one, a fact t of the notes file. In the palace arms on Haiku, 20 of the 21 agents had not saved the change.
- **Written differently.** Four lost the leading `#` of a channel name. The fifth, in the notes file, is a person's name in lower case with a hyphen.

No arm gave a value that belongs to another fact or was made up.

## Spend

| Part | Cost | Projected |
|---|---|---|
| Calibration at L1 and L2, and the direct cases | $1.12 | |
| The Haiku suite, canary included | $10.72 | $11.29 |
| The Opus production run, canary included | $94.42 | $69.24 |
| **Total** | **$106.26** | |

Two Haiku sessions, one of each version, ran into the time limit of 900 seconds and reported no price. They are booked at the cap of $0.10 each.

The Opus run cost 1.36 times its projection. A palace workload cost $0.407 on average (A $0.393, B $0.421), and the plan had $0.313, an estimate from Haiku's ratio to built-in memory. A direct case cost $0.253, 0.62 of a workload, and the plan had 0.4. [plan.json](plan.json) now holds the measured prices, which project this run at $94.33. The projection recorded with the declaration, `runs_usd`, is left as it was.

## Limits

- **Requests that name the fact in its stored words.** L1 is the easiest level to find a fact at. The runs do not test requests in other words, the levels L2 and L3.
- **Loading the skill unprompted is not measured.** The palace arms get the skill's text in the system prompt. A real agent sees only the description and must decide to load the rest.
- **On Opus the run could show a loss and no gain.** Both versions passed nearly everything, so there was no room above version A.
- **The system prompt tells every agent that facts the user states may matter later and should be kept.** Version B's rule needs such an instruction. Without one the gain may be absent.
- **The new rules were scored together.** The counts point to the rule on saving, but no arm had it alone.
- **The hook arm** is exploratory and ran on Haiku only.
- **The secret-like wording** of some facts, such as a key or a token, makes some agents refuse to save them. It is the same in every arm.
- **Two models**, one run per workload and arm. Nothing here says what Sonnet does.

## What comes next

The first pool is spent for this folder. Main now holds version B, so the next comparison needs a new version A before `declare.py` accepts it; the steps are in the [README](README.md#scoring). The first candidate is a hook whose line agrees with `SKILL.md` ([#626](https://github.com/PFalkowski/skills/issues/626)).
