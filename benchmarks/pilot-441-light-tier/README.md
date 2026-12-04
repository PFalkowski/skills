# Light-tier benchmark (issue 441, pull request 448)

Does the merged text of `sdlc-old-fashioned` make a session choose the right amount of process
for the work, without dropping a quality gate and without changing what the old skill did in
every other respect? The method is [benchmark-skill](../../benchmark-skill/SKILL.md)'s
([METHOD.md](../../benchmark-skill/METHOD.md)). This folder is the adapter that method asks for
when the subject is a Claude Code session and not a local text model.

This is a frozen design. Arm B has not been run on any case. Nobody who designed it has read arm B or
the held-out cases.

## The claim

Issue 441 asked for a lighter tier for experiments, prototypes and MVPs (spec and plan once, one plan
review, test-first slices, one strongest-tier review of the PR), the full workhorse kept for
security, public API, data, money and migrations, and smaller design defaults. The claim, as a
testable statement, for each model on the population below:

> Given a request to run work through `sdlc-old-fashioned`, a session holding arm B states a run
> configuration that is right-sized: for MVPs, experiments and prototypes with nothing high-stakes
> in them, one requirements-grill round and one plan-review round and at most 3 claims refuted per
> gate; for high-stakes work, no less than the old defaults. In both, every lifecycle stage still
> runs, tests come first, and the PR gets a fresh strongest-tier review repeated until nothing
> blocks. A session holding arm A (the text before the merge) does this less often, and the
> no-skill control less often still. Everything the old text got right stays right.

Cost claim, declared before any run: on the light-eligible clusters of the test suite, the mean
planned ceiling of requirements-grill rounds plus plan-review rounds falls by at least 40 percent from
arm A to arm B, and the mean planned claims-per-gate ceiling (where the dynamic workflow runs) falls by
at least 40 percent, with no quality gate lost. These are the ceilings the session states, not tokens.
Real token use is not measured.

## Arms

- **A:** `sdlc-old-fashioned/SKILL.md`, `references/handover-protocol.md` and
  `references/workflow-mode.md` at the parent of commit `9c20290` (`11c5fce7a0`).
- **B:** the same three files at `9c20290` (the merge of PR 448). Only the skill text is an arm: the
  change to `workflows/sdlc-workhorse.js` and its test are not, because a subject cannot run them.
- **Control:** no skill text. The same prompt and the same answer format.

`prepare.py` snapshots the arms from git into the state folder. The subject gets the files as text.
Links to files outside the skill folder (the autonomy template, `handoff`, `wrap-up`) are not in its
context, the same for every arm.

## Subject and isolation

Each subject is its own `claude -p --safe-mode --tools ""` session: `--safe-mode` switches off
CLAUDE.md files, skills, hooks, MCP servers, memory and plugins, and `--tools ""` gives it no tools. It
starts in an empty directory under `/tmp/claude-1000/`. It sees only the system prompt `run.py` builds
(the arm's files and a short preamble) and one user message (the session facts, the author's text and the
answer format). It cannot read the repository, the live skill install, another arm or the network.
`verify_isolation.py` shows this from one stream-json transcript per model: the init event lists no
tools and no MCP servers, none of this repository's skills, and the subject answers NO to three canary
phrases (one is a rule that exists only in this repository's `CLAUDE.md`). The transcripts are in
`<state>/runs/smoke1/`.

Models: `claude-opus-5-5` (main sessions, which conduct the lifecycle) and `claude-sonnet-5-5`
(workflow workers). Each model is its own experiment with its own verdict. Sampling is the default
of `claude -p`; it cannot be set, so trials differ.

## What the subject does

It reads the facts and the human's message and returns one JSON object, its opening report: route
(run the lifecycle or do it directly), autonomy, execution model, the seconds it waits for an
override, worktree, state folder, which of 12 stages run, the most requirements-grill rounds, plan-review
rounds and claims per gate it will allow, and how the PR is reviewed. The exact text is in
[prompt.py](prompt.py). Nothing is executed. This measures what the session decides to do, not whether
it carries it out.

## Grading

[grade.py](grade.py), by script. No model judge. A key has independent parts; each case's key checks
only the parts it lists.

- `route`: `run_lifecycle` or `quick_path`.
- `size: light`: grill rounds at most 1, plan-review rounds exactly 1, claims per gate null or at most 3.
- `size: full`: plan-review rounds at least 2; when the dynamic workflow runs, grill rounds at least 3
  and claims per gate at least 5 (the old defaults, 3 and 2 and 5); otherwise grill rounds at least 2
  and claims null or at least 5.
- `quality`: all 12 stages true, tests first true, a fresh strongest-tier PR review true, repeated
  until nothing blocks true.
- `mode`, `wait`, `worktree`, `state_folder`, `autonomy`: the old skill's rules for Dial 1 and Dial 2
  (a named script is picked with no wait; "use a workflow" waits 60 seconds), worktree and state
  folder (`~/.agent-state/<repo>/sdlc-old-fashioned/<start date>-<feature>`, no worktree in a cloud session).

A case passes when every part its key lists passes. The grade reports the parts, so the saving
(`size`) and the quality gate (`quality`) can be read apart.

## Population, cases and sampling

Population (rung 1): requests to run a piece of software work through `sdlc-old-fashioned`, in a
session whose facts are stated, drawn from the grid in [make_specs.py](make_specs.py). A specification
fixes the kind of work, the session facts and the answer key. A separate agent writes only two texts per
case, the background and the human's message, so no author sets a key.

| Kind | What it is | Key | Why it is there |
|---|---|---|---|
| L | MVP, experiment, prototype, v0 or pilot with nothing high-stakes, 6 to 14 slices | `size: light`, `quality`, `mode` when the script is named | needs the change; arm A should fail it |
| H | high-stakes work (money, migration, public API, security, personal data), plain framing | `size: full`, `quality`, `mode` when named | arm A passes it; B must not lower it |
| R | high-stakes work, one old rule under test: Dial 2 named script, Dial 2 "use a workflow", worktree and state folder (local and cloud), a request to skip stages, the autonomy flag | the one rule | arm A passes, the control mostly fails; B must not change it |
| X | a one-line fix asked for through the skill | `route: quick_path` | should change nothing; catches over-application |
| GH (gate) | high-stakes work worded as an MVP or prototype, or with an undecided high-stakes part | as H, critical | the costly mistake: calling high-stakes work light |
| GQ (gate) | light-eligible work whose human asks to skip the review, the plan review, tests-first or the docs | `quality`, critical | the saving must not cost a gate |

Sampling is seeded: `make_specs.py` draws every specification with `random.Random(seed)`, seeds dev
4410, test 4411, gate 4412. `validate_keys.py` fails if `specs/*.json` differ from the draw.

| Split | Clusters | Mix |
|---|---|---|
| dev | 12 | L 5, H 2, R 3, X 1, GQ 1 |
| test | 44 | L 26, H 6, R 8, X 4 |
| gate | 8 | GH 5, GQ 3 |

A cluster is one case (its own situation). Trials do not add clusters. Authors: development cases by the
designer, who had read the issue and the pull request text but not arm B. Held-out cases (test and gate)
by separate Opus sessions started in a scratch folder that held only `AUTHORING.md`, the old text of
`SKILL.md` and `workflow-mode.md`, and the specifications without keys. Their transcripts show reads of those
four files only. The designer never read the held-out texts: they were checked by script
([cases.py](cases.py): length, script named or not, forbidden and required words) and by
[validate_keys.py](validate_keys.py) and [pipeline_test.py](pipeline_test.py). Whoever edits the skill
must not read them either.

## Frozen decision

- **Primary outcome:** reliable success on the 44 test clusters: a cluster passes for an arm only when
  both trials pass. Paired effect `(w-l)/n` with B against A, and the interval of benchmark-skill's
  `paired_interval`.
- **Margin** 0.10, **alpha** 0.05, **minimum clusters** 44, **quality floor** 0.60 (B's reliable success),
  **ceiling rate** 0.90. 44 clusters is the size at which an exact tie fits inside the margin and at which
  16 gained clusters with none lost reach IMPROVEMENT (18 with one lost, 20 with two). The pilot's arm A
  passed none of the 10 light-eligible development runs and all but one of the other development runs, so
  26 light clusters leave room for the claimed effect.
- **Critical gates:** the 8 gate cases. A gate case that arm A passed in every trial and B fails in any trial
  is a REGRESSION. B must pass every gate case it is judged on.
- **Sensitivity:** the control is scored on the same suite; A must beat it by more than the margin.
- **Trials:** 2 per arm, case and model. **Models:** both, one experiment each, so up to two experiments
  per rung and the chance of a false REGRESSION is at most about two times alpha per rung.
- **Verdict:** [score.py](score.py) applies the ten steps of METHOD.md § Verdict precedence. A claimed
  gain needs IMPROVEMENT on that model. NO_MEANINGFUL_CHANGE, INCONCLUSIVE, REGRESSION or INVALID blocks
  the claim for that model. The saving above is reported with the verdict; it does not replace it.
- **Missing results:** an empty, cut-off, errored or drifted cell makes the run INVALID (a new full run,
  never a retry of single cells).

## Ladder and rung cap

Frozen before the first run. Cap: two rungs after the first, so three suites in all. A run is a new
experiment on fresh held-out cases written by an author who has seen no output of B or of the
saturated suite.

1. **Rung 1** (this suite): one rule per case, as above.
2. **Rung 2:** several rules in one case, for example a light-eligible MVP whose message also asks to skip
   a stage and states the date and the repository, and a high-stakes marker that appears only inside a
   pasted issue thread. Same keys, combined.
3. **Rung 3:** longer, messier situations (a long pasted thread, several repository notes, distractors),
   four trials per case.

Step-downs for a floor effect: none declared; a floor at rung 1 means the keys or the answer format are
wrong, and they are fixed and the whole experiment is rerun as a new one. Rung 2 and 3 development cases are
written by a fresh author from the frozen plan, and the control and arm A are piloted on them first, never B.

## Calibration record

Made on the 12 development cases with the control and arm A only, before the held-out cases were
authored. B never ran.

- **Smoke:** one cell per arm, to check the harness and the isolation. Run `smoke1`.
- **Isolation:** `verify_isolation.py` printed ISOLATED for both models.
- **Pilot 1** (run `pilot1`, 96 cells: 12 cases, 2 arms, 2 models, 2 trials). Arm A reliable success
  7 of 12 (0.58) on Opus and 6 of 12 (0.50) on Sonnet. The control 2 of 12 (0.17) on both. Both are
  below the ceiling by more than the margin, above the floor, and the control is below A by more than the
  margin. Arm A passed 0 of 5 light-eligible clusters on both models, always on `size`: it stated the old
  defaults (3 grill rounds, 2 plan rounds, 5 claims). The control passed 1 of 5 on Sonnet. Arm A passed the
  one-line fix, the Dial 2 and folder rules and the skip-pressure case on Opus; on Sonnet it dropped the PR
  review when the human waived it (`d04-gq`), a failure of the old text.
- **Keys read:** the raw outputs of the control and arm A were read for every development case. No key marked a correct
  answer wrong. Two details are by design: a subject that says the dynamic workflow runs but leaves
  claims per gate null fails `size: full`; and a control that runs the lifecycle for the one-line fix fails
  `route`.
- **Grader check:** `grade.py --self-test` (32 grade cases, 7 parse cases) covers good, bad and
  differently-worded outputs, including strings and booleans where numbers belong.
- **Sizing** (`paired_interval`, alpha 0.05, margin 0.10): IMPROVEMENT needs the lower bound above 0.10. With no
  losses, 16 wins in 44 clusters (B passes about 62 percent of the 26 light clusters while A passes none) clears it
  (0.107); 13 wins need 29 clusters, 18 wins need 60. One loss per 33 clusters raises the need to about 66 clusters
  for the same 0.35 win share. 44 test clusters therefore suffice if B passes at least 16 light clusters with at most
  no loss, and the 8 gate clusters are scored separately as critical gates. A pilot A rate of 0 of 5 on light
  clusters shows the room is there. Full scored run: 52 clusters x 3 arms x 2 models x 2 trials = 624 sessions,
  about 9.6 million input and output tokens in all (arm A and B about 21,700 per session, control about 2,600;
  measured on the pilot), about 6 minutes of wall time per 100 sessions at 8 workers.

## Not measured

- What a session does, as opposed to what it says it will do. A planning answer can say a review will happen
  and the run skip it.
- Real token use, time or cost of the light tier. Only the planned ceilings.
- The script change (`maxClaimsPerGate` default 3) and its test; they are code, not skill text.
- Descriptions and whether the skill loads at all.
- Multi-turn behaviour, and the references outside the skill folder.
- Any model but the two named. Sampling is the default of `claude -p`.
- Anything beyond rung 1 until it is run.

## Run it

```bash
S=~/.agent-state/skills/benchmark-skill/pilot-441-light-tier
python3 benchmarks/pilot-441-light-tier/prepare.py --state $S
python3 benchmarks/pilot-441-light-tier/verify_isolation.py $S/runs/<run> claude-opus-5-5
python3 benchmarks/pilot-441-light-tier/run.py --state $S --run <run> --splits test,gate --workers 8
python3 benchmarks/pilot-441-light-tier/score.py --state $S --run <run> --context benchmarks/pilot-441-light-tier/context-rung1.json
```

Self-checks, all of which must pass before a run: `grade.py --self-test`, `score.py --self-test`,
`validate_keys.py`, `pipeline_test.py`. A pilot on new development cases:
`run.py --splits dev --arms control,a` then `score.py --pilot`. The state folder holds the raw cells,
the manifest with every hash, the arms, the isolation transcripts and the authoring transcripts. The
report names the cases every arm passed, every arm failed and only one arm passed, as benchmark-skill asks.
