# Local execution and evidence contract

Python 3.10+ standard library only. Ollama and the selected model must already be
installed. The runner accepts loopback HTTP endpoints, disables proxies/redirects,
and never calls a hosted service. It does not install models or change server settings.

## Prepare and run

Create a JSON experiment beside your input files. Paths resolve relative to that JSON,
not the current directory. Each arm takes an ordered list of UTF-8 files: a standalone
prompt, a `SKILL.md`, or an entrypoint plus explicitly relevant references. Snapshot
Git versions into files beforehand if desired; the runner itself is Git-independent.
The contents are system instructions; each case's `input` is the user message.
There is no implicit variable interpolation, reference traversal or tool loop.

The [smoke experiment](examples/smoke/experiment.json) is runnable and intentionally
contains a bad A prompt and better B prompt. It demonstrates grader sensitivity, not
representative sampling; its honest statistical verdict is INCONCLUSIVE.

```powershell
python <skill-dir>/scripts/run.py --config experiment.json --validate-only
python <skill-dir>/scripts/run.py --config experiment.json --output <state>/run.jsonl
python <skill-dir>/scripts/score.py <state>/run.jsonl <state>/report.json --context <state>/context.json
```

Before the full run, copy two development cases into a scratch experiment with the
same model, options and arms, run it, and read the raw outputs. A thinking model can
spend the whole output budget on reasoning and return a cut or empty answer; fix the
budget, model or parsing for both arms before freezing. The smoke run is not evidence.
The scorer marks an output invalid when the output budget or context cut it off, when
it is empty or only whitespace, or when the model stopped for any reason but a normal
stop. The runner records such outputs; only the scorer rejects the run. An external
harness must record cut-off, empty and blocked outputs as their own outcomes, apart
from wrong ones.

### Gate evidence

`--context` is optional. Every field is optional too; the report lists each gate it
could not check in `unchecked_gates`. The file is part of the experiment record: write
it before the run for the frozen values, and add the control's cases afterwards.

| Field | Meaning |
|---|---|
| `ceiling_rate` | The frozen ceiling rate, above twice the margin; otherwise the run is INVALID, as it is with the default when the margin is one third or more. The default is the lower of 0.90 and one minus the margin. |
| `min_clusters` | The fewest planned cases a verdict may rest on; fewer is INCONCLUSIVE (step 3). Default 1. |
| `last_allowed_suite` | `true` when the rung cap is reached or no remaining declared rung meets its calibration target; `false` when the ladder goes on. Absent counts as `true`, and the report lists "ladder position" as unchecked. |
| `earlier_suite_effects` | The observed paired effect (B's rate minus A's) of each earlier suite, as numbers. Use `[]` for the first suite. |
| `control_passed_case_ids` | The cases the no-skill control passed in every trial on this frozen suite. Run the control as its own experiment with the control prompt as arm `a`, and list the cases whose trials all passed. Use `[]` when it passed none, and leave the field out for a new skill, whose arm `a` is no skill. A `non_inferior` claim needs it: its margin comes from it, and without it the verdict is INCONCLUSIVE, `control not run`. |

The report adds `reason` (`ceiling`, `floor effect`, `earlier loss`, `skill not
visible`, `control not run` or `small gain`), `next_step` ("run the next rung" before the last allowed suite), `gates`
(with `m1` and `m2`, the derived margin of a `non_inferior` claim) and `case_lists`: the test cases every arm passed, every arm failed, and only one
arm passed, the control included.

`<state>` is `~/.agent-state/<repo-slug>/benchmark-skill/` or another explicit directory
outside the worktree. Use a fresh run and report filename. The inference run makes
no silent retries. After an infrastructure failure, investigate and rerun the entire
frozen experiment to a new file; do not select successful arms from different runs.

## Experiment fields

| Field | Meaning |
|---|---|
| `version` | `1` |
| `arms` | Exactly `a` and `b`, each with a nonempty `files` list |
| `model`, `host` | Exact installed model tag and local Ollama endpoint |
| `options` | Same decoding/context/output settings for both arms |
| `repeats` | Same number of trials per arm/case; default 2 |
| `order_seed` | Fixed counterbalanced A/B order; default 123 |
| `response_format` | Optional same output format for both arms; omit for free text |
| `cases` | Frozen task and grader records below |
| `decision` | Required predeclared settings below |

Defaults: temperature 0, seed 0, top-k 1, top-p 1, repeat penalty 1, context 32,768,
output budget 256. Choose budgets that fit the model and real task. Greedy decoding
is a controlled condition, not proof of universal repeatability. For a stochastic
deployment, specify its real sampling settings and adequate repeated trials; record
the fixed seed policy and scope conclusions to that policy.

Each case has `id`, `cluster`, `split`, `critical`, `input` and `grader`. IDs are unique;
`split` is `dev`, `test` or `gate`. A cluster cannot cross splits. `test` is the held-out
population sample; `gate` contains purposively constructed critical cases and requires
`critical: true`. Gate cases cannot inflate the sample size of the primary estimate.

Decision fields: `margin` (strictly positive practical difference), `alpha` (between
0 and 1; already divided by the number of declared suites), `min_clusters`, `quality_floor` (0–1), `sampling` (`representative` or
`curated`), `holdout_frozen` and `grader_validated` (booleans). The last fields are
auditable design attestations, not automatic facts established by setting a flag.
Read [METHOD.md](METHOD.md) before choosing them. The optional boolean `non_inferior`
declares a claim of the same behaviour at lower cost: it then passes as NON_INFERIOR and
never gets NO_MEANINGFUL_CHANGE. Its margin is `(1 - preserved_share)` times the lower end of
A's effect over the control; the optional `preserved_share` is the share of that effect B must
keep, from 0 to 0.5, default 0.5, and is frozen with the rest. A larger share is INVALID: the proof
shows the level only up to 0.5 ([METHOD.md](METHOD.md) § Same behaviour at lower cost).

## Graders

The target model never receives the grader or expected answer.

- `{"type":"exact","expected":"text"}` compares after stripping outer whitespace.
  Use only when that normalization is part of the task contract.
- `{"type":"json_equal","expected":{"value":"Beta"}}` compares parsed JSON values,
  ignoring object key order/whitespace, while distinguishing boolean and numeric types.
  Numeric representations are strict (`1` and `1.0` differ); use a Python grader when
  numeric tolerance or coercion is part of the task contract.
  Non-JSON model output fails the task; it is not a transport failure.
- `{"type":"python","path":"check_output.py"}` executes a **trusted, reviewed** grader
  with `--allow-python-graders`. It receives JSON `{"input":...,"output":...}` on stdin
  and must emit `{"passed":true}` or `{"passed":false}` on stdout. Other output,
  nonzero exit, changed script bytes or timeout invalidates the run. Default timeout:
  30 seconds. The grader runs without a shell in a fresh temporary working directory.

Python graders are arbitrary code, **not a sandbox**. Audit them before enabling; never
use model-generated output as a command or an unreviewed grader. A grader that runs
generated programs must use a separate real sandbox. Hash/pin its dependencies and
fixtures as part of the experiment; the runner pins the grader entrypoint, not its
transitive imports. Functional checks should admit all valid solutions rather than
requiring incidental wording or one implementation strategy.

## Evidence and external harnesses

The JSONL starts with a `manifest` containing the frozen config, source snapshots and
hashes, model digest, engine/template settings, runner/grader hashes and hardware.
Each `request` is persisted before execution, then a `result` records output, grade,
validity, trial and arm. Only a complete matrix receives a `complete` footer. Errors
remain in the file. Preserve all raw evidence; do not overwrite files to “repair” a run.

An existing harness (for example Promptfoo or a sandboxed agent harness) should use
its own validated outcome collection and apply the decision principles in METHOD.md.
The bundled scorer validates the local Ollama text-run contract; it is not a generic
score-CSV importer. Integrating another producer requires a separately tested adapter
and evidence validation appropriate to its tools and artifacts. Do not impersonate
an Ollama text run to bypass these checks. Local result coordinates are
`case_id`, `arm` (`a`/`b`), and zero-based `trial`; `passed`/`valid` must be booleans,
and `output` the actual response/transcript. Preceding request records carry the same
coordinates, exact payload and `request_hash` of canonical UTF-8 JSON (sorted keys,
no extra separators, non-ASCII preserved). Results carry that request hash too.
Any future adapter must enforce environment pins, reset state, provide artifact/trace
evidence, and terminate on infrastructure errors just as the local runner does.

The offline scorer validates completeness, execution pins, frozen-request linkage and
the built-in grades against recorded outputs. It cannot prove that
a hand-authored manifest is honest or a declared grader is adequate. Audit the producer.
Exit codes: 0 improvement, non-inferiority or practical equivalence, 1 regression, 2 inconclusive, 3 invalid.

## Agent sessions and the efficient design

Run each subject as a `claude -p --model <model that calibration chose>` session from a neutral empty folder, with a
restricted tool list (for example `--tools "" --safe-mode --no-session-persistence`, as
`benchmarks/pilot-441-light-tier/run.py` does). Never run a subject through the Skill tool or an installed
skill folder: the installed skills are main's text, so in an after-the-fact run arm B would leak into arm A.
Each arm's text is that session's system prompt. Before the scored run, read one transcript per arm and
confirm its init event lists no skills, no tools beyond the list, and that the subject cannot see the
repository's CLAUDE.md.

```bash
python3 <skill-dir>/scripts/efficient.py plan plan.json              # sessions and cost by simulation
python3 <skill-dir>/scripts/efficient.py schedule experiment.json    # order, arms, control cases, looks
python3 <skill-dir>/scripts/efficient.py analyze experiment.json rows.jsonl
```

`experiment.json` fields: `edits` (names), `generators` (optional), `cases` (`id`, `stratum`), `gate_cases`,
`gate_trials`, `mix`, `seed`, `looks`, `control_fraction`, `arms_per_case`, `subsample`, and `decision` (`margin`,
`alpha`, `min_clusters`, `quality_floor`, `ceiling_rate`, `futility`, `last_allowed_suite`, `earlier_suite_effects`,
`sampling`, `holdout_frozen`, `grader_validated`, `a_is_control` for a new skill, `suites`: how many suites the
ladder declares, default 1, which splits `alpha`, and `production`: true for the run on the production model, with
one look and no control, `non_inferior`: true for a claim of the same behaviour at lower cost, and
`preserved_share`, from 0 to 0.5, default 0.5). Each claim of a `non_inferior` experiment reports `m1` and `m2`.
For every claim an interval below 0 is a REGRESSION.
`rows.jsonl` has one object per run:
`{"case": "u01", "arm": "1", "pass": true}`. The arm is the edit bits in `edits` order (`"0"`, `"1"` for one
edit; `"10"` has the first of two edits on) or `"control"`. Gate rows add `"trial"`. A case counts at a look
only when all its scheduled runs are in. `analyze` prints each claim's verdict, effect and interval, the look
that decided it, or `waiting`; its exit code is 0 for IMPROVEMENT, NON_INFERIOR or NO_MEANINGFUL_CHANGE, 1 for REGRESSION,
2 otherwise, 3 for INVALID. Plan fields are in `plan()`'s source: `strata` (`cases`, `a`, `control`, `icc`),
`effects`, `mix`, `case_counts`, `models` (USD per session), `sims`, `target`, and `calibration`: one object per
model and level tried, cheapest model first, with `model`, `level`, `n`, `a` and (for a change) `control`, the last
two as passes. `calibrated` in the output is the first that meets the target, or null; `no_size` says why no case
count reached the target.
