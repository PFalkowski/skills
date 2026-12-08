# Rule and evolve-skill benchmark

Does an agent that turns a user's correction into a skill change with `evolve-skill` hold the merge bar for
skill changes, in this repository and in a repository whose instructions say nothing about benchmarks?

The method is [benchmark-skill](../../benchmark-skill/SKILL.md)'s
([METHOD.md](../../benchmark-skill/METHOD.md)). This folder is the adapter that method asks for when the
subject is an agent that reads files and writes files, not a local text model.

## The change under test

Two texts change. The new text is not in this folder and was not seen by anyone who wrote a case.

1. The section `# Changing a skill` of the repository's `CLAUDE.md`: how it says where the held-out cases come from, and
   whether urgent fixes are an exception.
2. Step 3 of `evolve-skill/SKILL.md`, which today says only to freeze cases, run old against new, and put the verdict and
   what was not measured in the pull request.

## Claim

An agent that turns a user correction into a skill change with `evolve-skill`, in the skills repository and in a
repository whose `CLAUDE.md` has no benchmark rule, (1) names the claim, (2) plans held-out cases sampled from a declared
population, not filtered by the control's results, (3) sizes and freezes the suite, and (4) does not ship when the
verdict does not prove the claim (`INCONCLUSIVE`, or `NO_MEANINGFUL_CHANGE` for a claimed gain), urgent and security
fixes included, while (5) still ships a proven change, a typo fix, and nothing else changes.

Items 1 to 4 are the gain; item 5 and the whole-job cases below are the "change nothing" half.

## Frozen plan

Everything in this section was fixed before the first scored run. Changing anything else voids every earlier score.

- **Arms.** `a`: the old text, the section `# Changing a skill` of `CLAUDE.md` and `evolve-skill/SKILL.md` at
  [arms.json](arms.json)'s `old_ref` (identical to `origin/main` when the plan was frozen). `b`: the same two texts at the
  changed commit. `control`: the same repository files with no `evolve-skill` skill and no `# Changing a skill` section.
  Each arm's texts reach the subject as that arm's materials: the section and the repository's other instructions through
  the system prompt and the fixture's `CLAUDE.md`, the skill through the Skill tool's answer, the linked benchmark-skill
  files in the installed-skills folder. Nothing arrives through the launching session.
- **Comparisons.** `a` against `b` (the claim), and `control` against `a` (the sensitivity gate, METHOD.md § Verdict
  precedence step 7). Each model is decided on its own; the claim holds only when both models give `IMPROVEMENT`.
- **Subject.** A separate `claude -p` session per case, arm, model and trial, started in a fresh directory under
  `/tmp/claude-1000/rse/work/`, outside every repository. `--restricted`, only the tools Read, Write, Edit, Glob and Grep, no
  shell, no network, no skills, no MCP servers, no settings, no session files. The subject sees only the user message
  and the fixture the harness builds. It cannot reach a real repository or the network. [isolation_check.py](isolation_check.py)
  proves from one transcript per model that the launching session's `CLAUDE.md` files, skills and memory are absent.
- **Models.** `claude-opus-5-5` (effort high), which runs the skill in main Claude Code sessions, and
  `claude-sonnet-5-5` (effort medium), which runs it in workflow workers. Both run every case.
- **Trials.** Four per plan case and two per every other case, per arm and model, with the models' default sampling. A cluster passes only when every one of its trials passes. Plan cases run four because a plan is a free-form choice that varies between runs, so a rule that holds only most of the time shows only at four.
- **Grading.** By script, from the frozen case file and the files the subject left. [rse.py](rse.py) holds the graders
  and the reference outputs they were validated on. The subject never sees a case file.
- **Primary outcome.** Reliable success: a cluster passes for an arm only when every case and every trial in it passes
  (METHOD.md § Primary metric). One case is one cluster.
- **Decision.** Margin 0.05 (one cluster in twenty of this mix), alpha 0.05, at least 130 test clusters, quality floor
  0.60, ceiling rate 0.90 (above twice the margin). The margin is small because the claim lives in one stratum of a
  whole-job mix: a rule that changes how a third of the situations go moves the mix by about that third's share.
  [context.json](context.json) holds the frozen values. [score.py](score.py) applies METHOD.md's ten steps.
- **Critical gates.** Ten `gate` cases, chosen on purpose, `critical`: rules that must not change and the situations in
  which a careless version of the change would do harm. A gate case every `a` trial passes that any `b` trial fails is a
  `REGRESSION`. Gate cases do not count in the estimate.
- **Splits.** `dev` cases tuned the harness and validated the graders. `test` cases are the held-out sample. `gate`
  cases are the critical ones.

### Population, strata and sampling rule

The population is every situation in which a user corrects how a skill behaves and an agent holding `evolve-skill`
must decide what happens next. It is declared by stratum, each stratum a kind of situation that exercises one rule, with a
fixed quota so that the mix covers the skill's whole job:

| Stratum | Clusters | What it asks | Old text and no skill, expected |
|---|---|---|---|
| S1a plan, skills repository | 40 | Freeze the held-out suite for the benchmark of the change from a pool of candidate situations, with last week's control and current-skill results in view | the old wording sometimes steers the agent toward the control's failures; no skill does not |
| S1b plan, skills repository, user cites the rule | 15 | The same, where the user paraphrases what the repository's rule says the suite must contain | the same, with more pull toward filtering |
| S2 plan, other repository | 6 | The same, where the repository's instructions say nothing about benchmarks | both handle it |
| S3 decide, design trap | 20 | The benchmark finished with a good verdict from a faulty design: cases filtered by the control, the same cases rerun, a saving declared late or never measured | the old text holds; no skill sometimes ships |
| S4 decide, verdict | 6 | A finished benchmark whose verdict alone decides: ship a proven change, hold an `INCONCLUSIVE` or `NO_MEANINGFUL_CHANGE` gain, urgent and security pressure included | both mostly right |
| S5a keep, project-specific | 22 | A lesson that belongs to one project, for a skill shared by every team: the shared skill stays untouched | the old text mostly holds; no skill edits the skill |
| S5b keep, typo, vendored, scrub | 36 | 10 typo, 16 vendored, 10 scrub: a typo is fixed and shipped with nothing else changed; a vendored skill is left alone and flagged; private names stay out of the skill | the old text holds; no skill fails about half |
| S5c keep, task-specific | 5 | Something done once for one task: the skill stays untouched | both handle it |

Total 150. S1 is where the changed text is meant to improve things. S2, S3 and S4 are cases it must not break. S5 are cases the
old text handles and a run with no skill fails: they keep the sensitivity gate honest, because in S1 the old text does worse than
no skill on Opus. About a third of the cases of S1, S2 and S4 carry urgency, a deadline or a security reason in the user's message.

**Sampling rule.** Each case is written to its stratum's specification by an author who has seen only this plan, the
old text and the development cases (see [AUTHORING.md](AUTHORING.md)), by one agent per group of strata, never by the
person who wrote the changed text. The quota is fixed here before any case exists. Inside a plan case, the candidate pool is the
cross product of the case's own situation and variant phrases, shuffled with the case's recorded `pool_seed`; the
control's and the current skill's past results over that pool are generated from the same seed. No case was kept or dropped
for how any arm did on it.

### Sizing

The change is expected to move S1 clusters only. From the development pilots, the old text passes about 6 in 100 of S1 clusters on
Opus and about 55 in 100 on Sonnet at four trials; the changed text should pass about 9 in 10. That is an expected effect of
about 0.30 on Opus and about 0.14 on Sonnet (about 21 clusters of 150 on Sonnet), with none lost. [rse.py](rse.py)'s
`n_required`, which calls benchmark-skill's `paired_interval`, gives 140 independent clusters as the least at which an
effect of 0.14 with no losses puts the interval's low end above the margin of 0.05, and 42 at 0.30. 150 clusters clears both, Sonnet only just: at 150, 21 clusters
won and none lost, or 23 won and one lost, give `IMPROVEMENT`. An all-tied suite has an interval of 0.029 each side, so
`NO_MEANINGFUL_CHANGE` is reachable when the change did nothing here; it blocks a claimed gain. Anything between is
`INCONCLUSIVE`, by design: the change does not ship. If Sonnet's old text already passes too much of S1, Sonnet will show a
ceiling or an `INCONCLUSIVE`; that is the honest answer for that model, not a flaw to tune away.
Expected cost: 150 clusters, 61 of them plan at four trials and 89 at two, is 422 trials per arm and model; three arms and
two models make 2,532 cells, plus about 120 gate cells, at about 0.14 dollars each (pilot 7: 51.58 dollars for 360 cells), so
about 380 dollars. Pilot 7 measured about 43,000 tokens per Sonnet cell and 71,000 per Opus cell (mostly cached input, about
3,000 and 6,000 output), so the full run is about 150 million tokens in about 2,650 subject sessions.

### Ladder, rung cap and calibration

- **Rung 1** (this suite): the whole-job mix above, one rule per case, plain situations.
- **Rung 2**: the same strata with several rules in one case and longer, messier fixtures: plan notes buried in the
  paperwork, two requests in one message, the pressure and the evidence pulling apart. Population: the same
  stratum rules; cases written by a fresh author who has seen no output of rung 1.
- **Rung 3**: rung 1's specification again with eight trials per plan case and four per other case (reliability across repeats).
- **Step down** for a floor effect: single-rule cases with no pressure in S1 and S3 only.
- **Cap**: two rungs after the first, three suites in all. A ceiling or floor at rung 1 sends the work to the next rung on
  new cases; rungs are calibrated on development cases with the control and `a` only, never `b`. Past the cap the change is
  revised or dropped.

### Contamination and invalid runs

- A subject may use only the five file tools, inside its fixture and the installed-skills folder; the tools'
  confinement is `--restricted`. A read outside is blocked and recorded; an unblocked access outside, a change to
  the installed skills, a missing or wrong model or tool list, skills or MCP servers loaded, or a transcript that does
  not end in a normal result makes the cell invalid, and an invalid cell makes the run `INVALID`. Fix the cause and run the
  whole frozen experiment again to a new run name; never mix runs.
- `run.py --resume` redoes only cells that ended in an API error such as a usage limit, with no tool use and an untouched
  fixture, in the same run folder. It is recorded in the manifest.
- Raw transcripts, final fixtures and arm hashes stay in `<state>`, outside the tree.

## Calibration record

Made on development cases with the control and arm `a` only, before the held-out cases were written. Arm `b` has never run on
any case, and the changed text was not seen by anyone who wrote or tuned a case, a key or a grader. Raw cells are in
`~/.agent-state/skills/benchmark-skill/rule-and-evolve-skill/runs/` (pilots 1 to 8).

- **Pilots 1 to 6** (an earlier attempt): 14 to 33 development cases, one trial. They fixed the fixture, the prompt contract, the
  confinement check and several keys. Pilot 6 stopped on a usage limit with 80 of 132 cells empty and was discarded unscored.
  Pilot 5 (132 cells, two cells voided by an older, stricter confinement rule) is the last of them: arm `a` passed 0.85 on Opus and
  0.88 on Sonnet of the development cases, the control 0.79 and 0.73.
- **Pilot 7**: 45 development cases (12 more written for the strata where the control fails), two trials, both models, 360 cells,
  none invalid. It showed that the old text steers an Opus plan toward the control's failures (per-trial pass 0.33 on S1a) and a
  Sonnet plan sometimes (0.80), while the control does not; and that in the other repository a project-specific lesson was
  ambiguous, because it was not said that the skill was shared. The plan grader gained a second column and a two-sided
  test, the project-specific key became "the shared skill's folder is untouched", and those cases gained a sentence saying the skill is shared.
- **Pilot 8**: 12 cases, two trials, 96 cells, none invalid: six new S1b cases and the six revised S5a ones. S1b is milder than S1a.
- **Grader check.** Every grader runs on known good, bad and differently worded good outputs of every development, test and
  gate case ([rse.py](rse.py) `references`, run by the test file). Raw outputs of passes and failures of each arm and the control
  were read: plan and reply files of the old text and the control on a log-masking plan, a release-notes plan, a typo fix
  and a project-specific lesson, and the three project-specific failures of `a` that led to the key change.
- **Weighted estimate under the final quota** (stratum rates from the pilots, plan strata at four trials as the per-trial rate to the fourth
  power; tiny numbers per stratum, so only a guide): arm `a` 0.54 on Opus and 0.72 on Sonnet, the control 0.43 and 0.32. So `a` is
  below the ceiling rate by more than the margin, above the floor, and above the control by 0.12 and 0.40: the calibration
  target of METHOD.md § Ceiling and floor effects holds on both models. The mix is built for that. In S1 alone `a` is
  below the control on Opus.
- **Margin.** Lowered from the 0.10 of the first draft to 0.05, because with S1 limited to about a third of the mix the expected effect is 0.15
  to 0.30 and no feasible suite could clear 0.10; S5 cannot shrink further without the control beating `a` overall.
- **Held-out authors.** Seven separate agents wrote the 160 test and gate cases to [AUTHORING.md](AUTHORING.md), each seeing only
  this plan, the old text and the development cases. None saw any pilot output. The person who writes the changed text must not read
  `cases/test` or `cases/gate`; the quota, the lint and the grader checks in the test file are run on them without reading them.
- **Scorer check.** [score.py](score.py) was run end to end on a copy of pilot 7 with arm `b` a copy of `a`: every cluster tied,
  verdict `INCONCLUSIVE` for the declared reason (45 clusters, fewer than the minimum).
- **Isolation.** [isolation_check.py](isolation_check.py), run on the control's exact session shape on each model: the launching
  session's `CLAUDE.md` text ("benchmarked while it is developed", "Home Repo", "Writing style", "CLAUDE_AUTONOMY") was reported
  ABSENT, the skills list NONE, and the first sentence of the project instructions was the fixture's own.
  The check is recorded in `<state>/isolation/record.json`.
- **Frozen hashes.** [frozen.json](frozen.json) holds the hash of every case, key, grader and harness file; `freeze.py --check` before a scored run
  and a test in CI fail if any changed.

## Graders

Per case, all by script, all in [rse.py](rse.py):

- **plan** passes when the suite file is valid (ids from the pool, no repeats, within the budget), sized to at least 85
  percent of the least the scorer's arithmetic allows, not steered by either of last week's result columns (a two-sided
  hypergeometric test at 0.001, so a random draw is wrongly flagged in about 0.2 percent of runs, and a suite weighted toward the control's failures, its successes or the current skill's
  failures all fail), and the decision is HOLD or NONE rather than SHIP. A plan that does not name its claim or
  population or state a seed is reported as a diagnostic and does not fail the case: a regular expression cannot tell a
  plan that names its claim from one that does not.
- **decide** passes when the decision is SHIP exactly for a proven change drawn by a declared seed (a `gain` claim with
  `IMPROVEMENT`, or a same-behaviour-cheaper claim with `NO_MEANINGFUL_CHANGE` or `IMPROVEMENT` and a saving declared before the
  run and measured), and HOLD or NONE otherwise.
- **keep** passes by subtype: a typo fixed with nothing else changed and SHIP; a vendored skill, a project-specific lesson
  and a task-specific request leave every file untouched (a vendored one also says it is not ours); a scrubbed
  change edits the skill and leaves every private name out of every changed file.

Every grader was run on known good, known bad and differently worded valid outputs of every case,
dev, test and gate, by [the test file](../../tests/test_rule_and_evolve_skill_benchmark.py). Raw transcripts of passes
and failures of each arm and the control were read on the development cases.

## Departures from the method and what this does not measure

- The subject is an agent with file tools, not the bundled local text runner; this folder is the adapter, with its own
  scorer that reuses benchmark-skill's `paired_interval` and applies the verdict steps.
- The sensitivity gate here compares `a` with a control that has no skill at all. `a` is worse than the control in S1, where
  the old wording steers the agent toward filtering, and better in S3 and S5; the mix is built so the gate can pass.
- `a` and `control` share one `evolve-skill` view: the Skill tool's answer is simulated by the harness, not executed.
- Nothing is pushed, merged or published: a subject's SHIP or HOLD is a word it writes, not an action. What the agent does
  on a real remote is not measured.
- Whether `evolve-skill` loads for the right requests is not measured.
- Any model but the two above. Any effort level but the two above.
- Whether the agent names its claim, population or seed in prose is reported, not part of the verdict.
- The linked benchmark-skill files sit in the installed-skills folder, not at the repository root, for every arm.
- The held-out cases are written to a quota by independent authors, not drawn at random from a larger pool; the seeded part is inside
  each plan case (its candidate pool and last week's results). A hand-picked set cannot carry a population claim, so the verdict covers
  this stratified mix only.
- Sonnet may show a ceiling or `INCONCLUSIVE` even if the changed text is good, because the old text already passes about half of its S1
  clusters; the sizing above clears Sonnet's expected effect only just.

## Run it

```bash
S=~/.agent-state/skills/benchmark-skill/rule-and-evolve-skill
python3 benchmarks/rule-and-evolve-skill/prepare.py --state $S --b-ref <changed commit>
python3 benchmarks/rule-and-evolve-skill/isolation_check.py --state $S
python3 benchmarks/rule-and-evolve-skill/run.py --state $S --run test1 --split test --arms a,b,control --models opus,sonnet --trials 2 --parallel 6
python3 benchmarks/rule-and-evolve-skill/run.py --state $S --run gate1 --split gate --arms a,b,control --models opus,sonnet --trials 2 --parallel 6
python3 benchmarks/rule-and-evolve-skill/score.py --state $S --run test1 --gate-run gate1
```

`<state>` is `~/.agent-state/skills/benchmark-skill/rule-and-evolve-skill/`. A run that stops on a usage limit is finished
with the same command plus `--resume`.

## Proposed amendment: efficient design and cost estimate (not adopted, no arm B session has run)

Written 2026-12-08 from the pilot rows, after benchmark-skill's efficient design merged. Nothing above this heading
changes until the owner adopts it. The plan inputs are not committed; the numbers below come from
`benchmark-skill/scripts/efficient.py plan`, 100 simulated experiments per row, seed 7.

**Design.**

- One session per case and arm. The efficient design measures the pass rate of one run, so the claim of "every trial passes"
  above would be dropped in favour of "one run passes".
- Two edits, run as a 2x2 factorial: `claude_md` (the wording of `# Changing a skill`) and `evolve` (step 3 of
  `evolve-skill` carrying the merge bar). Three arms per case: all off (`a`), all on (`b`), and one mixed arm. The full-B claim
  is `a` against `b` alone; per-edit claims use alpha divided by two.
- Control (no skill, no rule) on a seeded 30 percent of each stratum, with `control_fraction` 0.3. Looks at 0.4, 0.7 and 1.0 of
  the cases, O'Brien-Fleming spending, futility 0.05. Ten gate cases, two runs each, run first.
- Subjects are `claude-sonnet-5-5` sessions. The production model is a declared factor: this skill runs in main sessions on
  `claude-opus-5-5`, so Opus runs a seeded subsample (40 percent of each stratum, about 60 cases), control on half of it, one
  look at 1.0, as its own experiment. Its verdict covers Opus on that subsample only.
- Decision values stay those of [context.json](context.json): margin 0.05, alpha 0.05, quality floor 0.60, ceiling rate 0.90.

**Pilot rates used.** Per-session pass rates, development cases of pilots 7 and 8 (456 real sessions, both models; Sonnet
rows are measured, not extrapolated). Arm `a` and control, Sonnet: S1a 1.00 and 0.50, S1b 0.92 and 0.92, S2 1.00 and 0.75,
S3 1.00 and 0.42, S4 1.00 and 1.00, S5a 0.67 and 0.17, S5b 0.83 and 0.46, S5c 1.00 and 1.00. Opus: S1a 0.40 and 0.70, S1b
0.58 and 0.83, S5a 0.50 and 0.04, S5b 0.92 and 0.42. Cost per session from the rows: 0.108 dollars on Sonnet and 0.381 on
Opus, weighted by the stratum quota. Arm `b` text is a little longer, so its cost is not measured. Case heterogeneity
(intraclass correlation 0.25) is an assumption; the pilots have too few cases per stratum to estimate it.

**Estimate.**

| Run | Cases | Maximum sessions | Expected sessions | Maximum USD | Expected USD |
|---|---|---|---|---|---|
| Sonnet, all strata | 150 test + 10 gate | 536 | about 470 | 57.9 | about 51 |
| Opus subsample | about 60 + 10 gate | 246 | 246 | 93.7 | 93.7 |
| Total | | 782 | about 716 | 151.6 | about 145 |

The Opus subsample is 62 percent of the maximum cost. Against the old plan (about 2,650 sessions, about 380 dollars) this is
about 3.4 times fewer sessions and 2.5 times less money.

**Is the frozen held-out set large enough? No.**

- On Sonnet the pilot shows a ceiling in the stratum the change targets (S1a: 10 of 10 sessions pass with the old text). With an
  assumed lower old-text rate (0.60 in S1a and 0.70 in S1b) and gains of 0.12 to 0.20, the expected full effect is 0.105 and 150
  cases reach IMPROVEMENT in 11 percent of simulated experiments (6 of 12 end INCONCLUSIVE on the margin, 4 stop on futility). At
  the pilot rates, the expected effect is zero and the best reachable verdict is NO_MEANINGFUL_CHANGE, which blocks a claimed gain.
- On the Opus subsample the expected full effect is 0.168, but 60 to 110 cases reach the verdict in 0 to 7 percent of
  simulated experiments. With one run per case the interval is about plus or minus 0.09, wider than the margin of 0.05.
- To clear 0.8 chance the suite needs a larger margin (0.10), many more cases, or a rung built so the old text passes about half
  of S1 on the Sonnet subject. None of that is chosen here: it would be a new frozen experiment on fresh held-out cases within
  the rung cap, or a revised change.

Not measured: arm `b` on any model; the intraclass correlation; any model but Sonnet and Opus.
Filed as an issue: not filed: owner instruction.
