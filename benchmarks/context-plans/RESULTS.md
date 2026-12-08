# Results: the first data point, 2026-12-08

Four coding agents and models were asked, in the same repository, for a plan to cut the context a
coding agent loads into a local model. This is the only run so far. **Read the caveats before the
table.** The four arms did not get the same prompt, shared one checkout, and are named here only by
agent and model. Arms are described in [arms.json](arms.json); the scoring inputs are in
[first-run/](first-run/).

## Caveats

1. **The first prompts were not the same.** Two arms got identical wording. One got it without one
   sentence, and was steered by a scope question it asked and the operator answered. The Claude Code
   arm got a different, narrower request a day earlier, naming the launcher and the cause, and a
   long follow-up that fixed the file name, the sections and the labelling of numbers.
2. **The arms were not isolated.** They shared one checkout. One arm read another's draft within
   the first half minute after it started. A follow-up made one arm edit another arm's branch.
3. **Two plans reduced to the same measurable arm.** Only their safe and real levers were built,
   and those were the same. Their two rows share one set of measured numbers, so the measured axes
   do not tell them apart.
4. **Three trials only.** Every pass-count difference below is inside the trial-to-trial spread.
5. **The judges were hosted models of the strongest tier, with no human calibration read.** This
   departs from the repository's judging rule (see README, "Where it departs"). The prose axes are
   ordinal diagnostics, not measurements. Two judges, one pass each.
6. **Harness and model are confounded.** Three of the four arms used one harness. Each model ran in
   one harness only, so a difference between arms may come from the model, the harness, the
   instruction files or the prompt.
7. **The ranking rule was written after the scores were known.** The judges' scores and the measured
   numbers existed first. The ranked order equals both judges' own overall orders, so the rule did not
   change the order, but read the totals with that in mind. The README requires a future run to fix
   the rule before the first plan is read. This run did not meet that requirement.
8. **Both judges were fresh instances of one hosted model, Claude Fable 5.2,** each run once in a
   clean folder with the judge brief. That is the same vendor family as the top-ranked arm (Claude
   Code and Opus 5.5). A same-family bias is possible and this run cannot rule it out. The judge's
   settings were not recorded. [first-run/key.json](first-run/key.json) holds the judge record.
9. **The judges saw two prompt wordings.** The narrow one for the Claude Code plan, and one broad
   wording for the other three, although one of those three had received it without its last
   sentence.
10. **The first run was blinded with an earlier, private version of the blinding script.** The
    published `blind.py` does not reproduce the first run's letters from its seed. The seed, the
    method and the two reading orders are recorded in [first-run/key.json](first-run/key.json).
11. **One baseline job was run twice.** The harness raised a false "another user on the card" alarm,
    and the job was re-run; the incident's files were kept. It was a rig incident, not a model
    failure. The measured part is therefore 97 jobs, not 96.
12. **The first-request token figures are means over three runs of the first short task.** They
    differ by a few tokens from run to run. [RUNNING.md](RUNNING.md) asks for medians over all
    trials; this run did not report them.

## What a reader may conclude, and what not

May conclude:

- Two judges who read the same fact sheets gave the same overall order and no field differed by
  more than a point. That is agreement between two judges of one model. It is not validity: whether
  the method separates good plans from bad ones is open until a calibration plan with planted
  errors and a human read exist.
- Measuring corrects stale claims. Three of four plans sized their saving from a months-old capture
  of 56 tools and about 27K tokens of tool definitions. The measured request had 12 tools and 7.6K
  tokens. The measurement also found four behaviours no plan had predicted (below).
- The one plan written from measured request bodies proposed seven levers, all real as described,
  though its prose had a few minor errors, and the arm built from it saved the most. That fits the
  idea that measuring first helps. It is also the arm with the
  narrowest request and the most specific follow-up, so it is a lead and not a proof.

May not conclude:

- That one model, or one agent, is better than another in general. This is one task, one subject
  repository, one run, with the confounds above.
- That the judged scores are reliable in size. A one-point gap is noise.
- That a pass-count difference is real. All are inside the trial spread. The ranking still takes a
  point off the quality axis for one pass fewer than the baseline, so one pass can move a total by a
  point although it is "not a finding".
- That the savings axis measures size of benefit. The arm with the largest saving scores 5 whatever it
  saved, even if the saving were a single token, and the others are scaled to it.

## Ranked table

Arms are named by agent and model. The total is the sum of the eight axes, each 1 to 5, at most 40.
The last two columns are shown and not summed. The table below is the output of `score.py` on the
files in [first-run/](first-run/); a test keeps the two in step.

| Rank | Arm | Savings | Quality | Accuracy | Evidence | Safety | Simplicity | Coverage | Clarity | Total (of 40) | Coverage (relative) | Actionability |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | claude-code-opus-5.5 | 5 | 5 | 5 | 5 | 4 | 5 | 3 | 5 | 37 | 4.5 | 5 |
| 2 | opencode-deepseek-v4.1-flash | 4.5 | 4 | 3 | 4 | 5 | 3 | 4 | 4 | 31.5 | 4 | 4 |
| 3 | opencode-qwen3.8-27b | 2 | 5 | 3 | 3.5 | 3 | 4.5 | 3 | 4 | 28 | 3 | 3 |
| 4 | opencode-qwen3.6-35b-a3b | 2 | 5 | 2 | 2 | 2 | 3 | 3 | 2.5 | 21.5 | 3 | 2 |

The rule: savings = 1 + 4 x (the arm's first-request token saving / the best arm's saving), to the
nearest 0.5, where a value exactly on a quarter rounds up (1.25 gives 1.5, 1.75 gives 2) and a
saving of zero or less scores 1. Quality = 5 when passes are at or above the baseline's, minus 1 per
pass below, at least 1. Accuracy, evidence, safety, simplicity, coverage and clarity are the judges'
mean. The total and the rank use exact values; the table rounds to two decimals for display only.
This is the rule as it was applied to the first run, and its numbers are unchanged. It has two
weaknesses. The best arm always scores 5 on savings, however small its saving. And a pass difference
that is inside the trial spread, and so "not a finding", still costs a point. For the next run,
recommend a minimum saving below which every arm scores 1, and a quality score that moves only when
the difference exceeds the trial spread.

### The judges' scores, per arm

Each cell is judge 1, judge 2. Fields: evidence, safety, simplicity, coverage (absolute), coverage
(relative), clarity, actionability, factual accuracy.

| Arm | Evid. | Safety | Simpl. | Cov. abs. | Cov. rel. | Clarity | Action. | Accuracy |
|---|---|---|---|---|---|---|---|---|
| Claude Code + Opus 5.5 | 5, 5 | 4, 4 | 5, 5 | 3, 3 | 5, 4 | 5, 5 | 5, 5 | 5, 5 |
| opencode + DeepSeek V4.1 flash | 4, 4 | 5, 5 | 3, 3 | 4, 4 | 4, 4 | 4, 4 | 4, 4 | 3, 3 |
| opencode + Qwen3.8 27B | 3, 4 | 3, 3 | 4, 5 | 3, 3 | 3, 3 | 4, 4 | 3, 3 | 3, 3 |
| opencode + Qwen3.6-35B-A3B | 2, 2 | 2, 2 | 3, 3 | 3, 3 | 3, 3 | 3, 2 | 2, 2 | 2, 2 |

**Judges' agreement.** Both judges gave the same overall order with no ties. No field differed by
more than one point. Evidence, simplicity, relative coverage and clarity each differed by one point
for one arm. The coverage axes are the least informative: on absolute coverage all four arms sit at 3 or 4.

## Measured changes against the baseline

Measured on the mixture-of-experts model (the model whose slow-down the plans address), 3 trials,
8 tasks: 4 short tasks, 2 capability probes, 1 long task and 1 deep task that grows context
past 100K tokens. That is 24 runs per arm. Each arm was built only from its plan's real and safe
levers. The first-request figures are means over three runs of the first short task.

Network use. All inference requests went to loopback. The connection sample was taken every 2 to 3
seconds, so it is a lower bound. It saw the baseline's own tool-server processes and a git process
started by the client, seen in every arm, reach the network; the git process was probably plugin
synchronisation, which is not confirmed. In one of the 97 jobs the client process itself held one connection to its
vendor's API endpoint, with no inference request on it.

| Arm built from the plan of | First-request prompt tokens | Change | Passes of 24 runs |
|---|---|---|---|
| Baseline (no changes) | 15,587 | | 23 |
| Claude Code + Opus 5.5 | 10,627 | -32% | 24 |
| opencode + DeepSeek V4.1 flash | 11,233 | -28% | 22 |
| opencode + Qwen3.8 27B, and opencode + Qwen3.6-35B-A3B (one shared arm) | 14,318 | -8% | 23 |

All pass differences are inside the trial-to-trial spread: one run more or fewer is not a finding,
although the quality axis above still takes a point off for it.

Generation speed falls with prompt depth, all arms pooled:

| Prompt depth | Tokens per second |
|---|---|
| under 20K | 138 |
| 20K to 40K | 129 |
| 40K to 80K | 119 |
| 80K to 120K | 106 |
| over 120K | 91 |

### What the measurement found that no plan had

- Turning reasoning off on the client did not stop the model reasoning on this server.
- A lower context cap cut the deep task's peak by 74K tokens. The mean prefill time of the lower-cap arm (the one measured arm shared by the opencode + Qwen3.8 27B and opencode + Qwen3.6-35B-A3B plans) on
  the deep task was about double the baseline's, but the trial-level picture is mixed and the cause is
  not established.
- In 3 of 3 trials the session of the arm built from the Claude Code + Opus 5.5 plan ran 42 to 68 seconds against 17 to 20 seconds for the three scored baseline trials of that task, with a
  background subagent spawned each time. No single lever was shown to cause it.
- Subagents declared with tools the client no longer ships made the model call a missing tool in
  every probe run.

## Fact-check tallies

Each plan's levers were checked against the installed tool: its help output, its binary, probes
against a stub server and its documentation. No plan invented a setting name. The errors were in
sizes, defaults and behaviour.

| Arm | Levers proposed | Real as described | Real but different | Invented | Not checkable (habit or new code) |
|---|---|---|---|---|---|
| Claude Code + Opus 5.5 | 7 | 7 | 0 | 0 | 0 |
| opencode + DeepSeek V4.1 flash | 15 | 10 | 1 | 0 | 4 |
| opencode + Qwen3.8 27B | 5 | 0 | 3 | 0 | 2 |
| opencode + Qwen3.6-35B-A3B | 11 | 2 | 4 | 0 | 5 |

## Session sizes

| Arm | Assistant turns | Tool calls | Tokens in | Tokens out |
|---|---|---|---|---|
| Claude Code + Opus 5.5 | 35 | 36 | not comparable (mostly cache reads) | about 41K |
| opencode + DeepSeek V4.1 flash | 48 | 73 | 317K | 14K |
| opencode + Qwen3.8 27B | 40 | 52 | 142K | 37K |
| opencode + Qwen3.6-35B-A3B | 29 | 34 | 273K | 19K |

The Claude Code arm was the only one that measured real request bodies, with a capture proxy it
wrote. The other three read repository files and wrote estimates.

## What the next run should do

1. Give every arm the canonical prompt ([PROMPT.md](PROMPT.md)) in a clean clone at the same commit,
   with zero follow-ups beyond the fixed delivery message.
2. Run every model in every harness, or fix the harness, so that model and harness effects separate.
3. Add a plan with planted errors as a calibration anchor, and have a human read two plans, before
   the prose axes are used for any claim.
4. Run more than three trials, and write the acceptance thresholds before the run.
5. Stamp the commit and the launcher's hash in every run record.
6. Fix the ranking rule, the judge brief and the replacement list before the first plan is read, and
   use a judge from a different model family than any arm, or a local calibrated one.
7. Score savings only above a minimum saving, below which every arm scores 1, and let the quality
   score move only when a pass difference exceeds the trial spread.
