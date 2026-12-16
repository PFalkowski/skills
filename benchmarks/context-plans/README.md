# Context plans: a benchmark for coding agents that plan

The same planning request is given to several coding agents and models. Each one writes a plan.
The plans are then checked against the installed tool, optionally turned into measured arms,
judged blind, and ranked by a stated rule.

The request is this: a local model runs behind an Anthropic-compatible router, a coding agent's
context (Claude Code's) degrades and slows a mixture-of-experts model, so plan how to cut it. The
exact words are in [PROMPT.md](PROMPT.md).

An **arm** is one agent plus one model plus one harness setting. A **plan** is the document an arm
writes. A **lever** is one thing a plan proposes to change (a flag, a setting, a habit, new code).

## What it measures

It measures how far the plans of different agents and models differ on a realistic planning task,
where claims can be checked against the tool and against measurement:

- how many of a plan's levers are real, and how many behave as the plan says (fact-check);
- how much first-request context the real and safe levers save, and whether a frozen suite of tasks
  still passes (measured, only where a rig is available);
- how clear, safe, simple, complete and actionable the plan is (blind judges).

[rubric.md](rubric.md) says which axis comes from which source.

## What it cannot measure

- **Model against harness.** In the first run three of four arms shared one harness, and each model
  ran in one harness only, so a difference between arms may come from either. Two designs remove
  the confound. Run every model in every harness, and compare within a harness and within a model.
  Or fix the harness for all arms, and say that the result holds for that harness only.
- **Anything general about a model.** One task, one subject repository, a few arms. Results from
  different subject repositories are not comparable.
- **Plan quality in the prose axes, as an absolute.** The judges are language models without a human
  calibration read (see below). Their scores rank plans within one run. They are not evidence that a
  plan is good.
- **Whether a plan was carried out well.** It scores the plan and the arm built from its safe levers,
  not a person following the plan.

## Why this folder

It is a sibling of the other benchmarks, and none of them fits. `attention-rewrite` compares models,
harnesses and skill sets, but it is tied to one private task, to scripted checks and to tagged
inputs. `manager-modes` and `skill-context` are paired A/B comparisons of skill text with binary
or mechanical grading. This benchmark has no pair: it ranks several free-form documents, and adds a
fact-check sheet per document and optional measured arms. It reuses what the closest sibling does
well: a run recorded as a configuration, a seeded `blind.py` with the key kept from the judges, and
a blind rubric.

## File map

| File | What it is |
|---|---|
| [README.md](README.md) | This file. |
| [PROMPT.md](PROMPT.md) | The canonical prompt, the delivery follow-up, the isolation rules, the subject repository. |
| [arms.json](arms.json) | One record per arm: agent, version, model, provider, harness settings, instruction files, prompts, counts, contamination notes. Filled with the first run's four arms. |
| [RUNNING.md](RUNNING.md) | How to run new arms and score them, step by step, with cost and pitfalls. |
| [fact-sheet.md](fact-sheet.md) | The fact-sheet format the judges receive, with verdicts and the order of evidence. |
| [rubric.md](rubric.md) | The axes, their anchors and where each score comes from. |
| [judge-prompt.md](judge-prompt.md) | The judge brief and the shape of the judge's JSON file. |
| [blind.py](blind.py) | Seeded letters, author-string replacement, one clean folder per judge in rotated order, key kept outside. |
| [score.py](score.py) | Reads the judges' files and the measured results, prints the ranked table and the judges' disagreement. |
| [RESULTS.md](RESULTS.md) | The first data point, 2026-12-08, with its caveats. |
| [first-run/](first-run/) | The first run's key, judge scores and measured results: the inputs `score.py` turns into the table in RESULTS.md. |
| [../../tests/test_context_plans_benchmark.py](../../tests/test_context_plans_benchmark.py) | Tests for both scripts and the data files. CI runs them. |

## Run it

```bash
python3 benchmarks/context-plans/blind.py --arms arms.json --plans plans --facts facts \
    --replace replace.json --seed 7 --judges 2 --out judging --key private/key.json
python3 benchmarks/context-plans/score.py --key private/key.json --measured measured.json \
    judging/judge-1/scores-judge-1.json judging/judge-2/scores-judge-2.json
```

The first command builds the judge folders. The second ranks the arms once the judges have written
their files. The first run's inputs reproduce its table:

```bash
python3 benchmarks/context-plans/score.py --key benchmarks/context-plans/first-run/key.json \
    --measured benchmarks/context-plans/first-run/measured.json \
    benchmarks/context-plans/first-run/judge-1.json benchmarks/context-plans/first-run/judge-2.json
```

Both scripts use the Python standard library only. The whole procedure is in
[RUNNING.md](RUNNING.md).

This folder ships the scripts, the prompt, the rubric and the judge brief. It ships no task suite
and no capture harness. The measured step is optional and needs your own harness that meets the
requirements in RUNNING.md, step 5, so the first run's `first-run/measured.json` cannot be
reproduced from this repository alone. What reproduces is the scoring: `score.py` turns the files in
`first-run/` into the table in RESULTS.md.

## Relation to benchmark-skill's method

This benchmark follows [benchmark-skill/METHOD.md](../../benchmark-skill/METHOD.md) and
[benchmark-skill/RUNNING.md](../../benchmark-skill/RUNNING.md) where they apply:

- Freeze before looking. A future run must fix the prompt, the rubric, the judge brief, the ranking
  rule, the replacement list, the measured suite and the measured arms before the first plan is read
  or the scored run starts. A change after a run voids its scores. The first run did not meet this:
  its ranking rule was written after the judges' scores and the measured numbers were known (see
  [RESULTS.md](RESULTS.md), caveat 7).
- Arm names are hidden from the judges, and the order of reading is rotated.
- Run state lives outside the worktree, under
  `~/.agent-state/<repo-slug>/benchmark-skill/context-plans/<run>/`, with raw evidence kept, no
  silent retries, and a whole rerun into a new folder after an infrastructure failure.
- Cut-off, empty and failed responses are counted as their own outcome, not as wrong answers.

## Where it departs, and why

[JUDGING.md](../../benchmark-skill/JUDGING.md) asks for more than this benchmark can give. Each
departure is declared here and again in every results file.

| JUDGING.md asks | This benchmark does | Consequence |
|---|---|---|
| Calibrate the rubric and judge on development outputs rated by a qualified human. | No human calibration read in the first run. | The prose axes are ordinal diagnostics. Only the measured axes (tokens, passes) could support a claim. The next run adds a plan with planted errors as an anchor. |
| Prefer local judges; return INCONCLUSIVE for subjective quality when no calibrated judge exists. | The first run's judges were two fresh instances of one hosted model, Claude Fable 5.2, the same vendor family as the top-ranked arm. | Declared. Hosted judges cost money and send the plans' text to a provider. No statement of benefit rests on a prose axis, and a same-family bias cannot be ruled out. |
| Show each item in both orders. | Each judge reads all plans once, in a rotated order, so that no plan is first for two judges or last for two judges. | A ranking of several free-form plans has no pairs to flip. Order effects are spread, not removed. Two judges is the minimum. |
| Hide the source prompt text. | The rubric shows each plan's author's first prompt, by plan letter, without the arm's name. | The relative coverage axis needs it, because authors may have been asked for different things. When every author got the same words, the rubric says so once, and `score.py` still reads the relative coverage axis. |
| A verdict with an interval from paired, independent cases. | None. `score.py` prints a ranked table and the judges' disagreement. | There are a handful of items, no control and no pairing. A verdict would be INCONCLUSIVE, so none is computed. |
| Subjects run as Sonnet sessions by default. | The subjects are the arms under test: other agents and models. | The measured arms run on one declared local model. A claim covers only that model. |

The judges treat plans and fact sheets as untrusted data, as JUDGING.md requires, and the judge
brief forbids shell, network and any file outside their folder.
