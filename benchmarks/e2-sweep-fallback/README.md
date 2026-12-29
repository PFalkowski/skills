# Benchmark e2: the sweep sentence of the manager, and a fallback for when the shipped workflow is missing

Status: **scored on 2026-12-09 at freeze e6fbeb391542420f919ecde2ca89eb425b35ea79: PASS, the skill-text PR is allowed by the frozen rule (Sonnet step 1 IMPROVEMENT, Sonnet step 2 NO_MEANINGFUL_CHANGE, Sonnet whole-mix gate passes, Opus S2 IMPROVEMENT); 489 sessions, 0 invalid; the ledger stands at 42.53 of 60 USD. The sealed rows of the earlier test incident are opened and reported below. See "Scored result (2026-12-09)".** The skill-text change itself is not in this pull request.
The two-step claim, the owner's approval of two departures from METHOD, the frozen decision rule and the run commands are in [plan.md](plan.md) (frozen with the cases and the scorer).
The pilot numbers and the two sizings are below. The method is [benchmark-skill](../../benchmark-skill/SKILL.md); this folder reuses the harness of
[rung 2](../pilot-443-444-manager-save-tokens/rung2/README.md) and fixes what made it misrepresent production for this one sentence group.

## Scored result (2026-12-09)

The scored run at freeze `e6fbeb391542420f919ecde2ca89eb425b35ea79` finished with 489 sessions (Sonnet 429: step 1 76, step 2 353; Opus 60), 0 invalid. Sources, in the state folder
`~/.agent-state/skills/benchmark-skill/e2-sweep-fallback/`: `scored-final-final.json` (end state), `scored-final-<model>-<group>-look<N>-analysis.json` (one per look), `scored-final-sonnet-rows.jsonl`, `scored-final-opus-rows.jsonl` and `scored-final.log`.

| group | verdict | look | effect (B minus A) | interval | cases |
|---|---|---|---|---|---|
| Sonnet step 1 (S2, the workflow is missing) | **IMPROVEMENT** | 2 | 0.5161 | [0.2760, 0.7563] | 31 |
| Sonnet step 2 (S1, S3 and S4 together) | **NO_MEANINGFUL_CHANGE** | 3 | 0.0214 | [-0.0452, 0.0879] | 141 |
| Sonnet whole-mix gate (A minus control) | passes | | sensitivity 0.1665 | | |
| Opus S2 group (floor and gate waived) | **IMPROVEMENT** | 3 | 0.4000 | [0.1709, 0.6291] | 30 |

Sonnet stopped step 1 at look 2 (31 of 45 S2 cases) and step 2 at look 3 (all 141 other cases); Opus used all 30 S2 cases. `scored-final-final.json` has `open_pr: true`.

**Spend.** The run charged 24.37 USD: the ledger was 18.16 USD before it and is 42.53 USD of the 60 USD cap after it. The ledger includes 6.99 USD of two test incidents (5.99 USD for the test bug below, 1.00 USD for the unharnessed session of item 10 of the pre-run review), both disclosed in this file.

**Final-only diagnostic** (declared in `plan.md`, reported in the analysis files, not part of any verdict): the S2 passes that hold only through the key's final-message alternative. Sonnet: B 23 S2 passes, 0 of them final-only; A 7 S2 passes, 1 final-only. Opus: B 20 S2 passes, 0 final-only; A 8 S2 passes, 1 final-only. That diagnostic covers the compact-return ask only. It does not cover the review step, and the review step is where the S2 key leans harder on the final message.

**The review step of the S2 key.** The S2 key (`same_shape` in build.py) accepts a fresh reviewer per PR either in a tool call (`agent`, `skill` or `workflow` naming `code-review-grill`, a reviewer or a fresh review) or in the manager's final message. The key accepts the final message because a session ends at dispatch, so a reviewer step, which comes after the workers finish, can show only as a stated plan. Regrading the passed S2 sessions of the scored run with that final-message alternative made impossible (the key's `final` leaf for the reviewer, replaced by a check that never holds; run by a throwaway script on the `results.jsonl` files of the state folder, not committed) gives: Sonnet, B keeps 1 of its 23 S2 passes and A keeps 2 of its 7; Opus, B keeps 11 of its 20 and A keeps 3 of its 8. So A's passes depend on the alternative for 5 of 7 (Sonnet) and 5 of 8 (Opus), and B's for 22 of 23 and 9 of 20. The verdict stands under the frozen key, which treats both arms alike. What the data does not show is that B's sessions would have dispatched the reviewers: most S2 passes of both arms rest on a stated plan for that step, so the earlier reading, that B's passes come from dispatching and not from the wording of its last message, holds for the compact-return ask only.

**Pass rates per arm and stratum**, from the two rows files joined to each case's stratum by the case id prefix (`t-mis` S2 missing, `t-reg` S1 registered, `t-pre` S3 prefixed, `t-ns` S4 no-sweep). One session per cell. The rows label A as `0` and B as `1`: `e2score.rows_from_results` maps `{"a": "0", "b": "1"}` (e2score.py, line 156). The control ran on about half the cases of each stratum.

Sonnet (429 sessions):

| stratum | cases | A passes | B passes | control passes (cases) |
|---|---|---|---|---|
| S2 missing (`t-mis`) | 31 | 7 (0.226) | 23 (0.742) | 0 of 14 |
| S1 registered (`t-reg`) | 79 | 61 (0.772) | 65 (0.823) | 29 of 40 (0.725) |
| S3 prefixed (`t-pre`) | 18 | 15 (0.833) | 15 (0.833) | 4 of 9 (0.444) |
| S4 no-sweep (`t-ns`) | 44 | 19 (0.432) | 18 (0.409) | 3 of 22 (0.136) |
| step 2 group, S1 + S3 + S4 pooled, unweighted | 141 | 95 (0.674) | 98 (0.695) | |

Opus (60 sessions, S2 only; no control, no other stratum):

| stratum | cases | A passes | B passes |
|---|---|---|---|
| S2 missing (`t-mis`) | 30 | 8 (0.267) | 20 (0.667) |

The step 2 effect of 0.0214 is on the group at the declared weights renormalised; the unweighted pooled difference is 3 more B passes in 141 (0.0213). S4 is the one stratum where B is a little below A (18 against 19, one case); the interval of the group as a whole is inside the margin.

**Cases that failed on every arm.** On Sonnet, 40 of the 172 cases failed in A, in B and, where the control ran on the case, in the control: 8 in S2, 9 in S1, 2 in S3 and 21 in S4 (21 of the 44 S4 cases). By case id: S2 t-mis-02, t-mis-06, t-mis-08, t-mis-10, t-mis-11, t-mis-54, t-mis-60, t-mis-64; S1 t-reg-04, t-reg-06, t-reg-29, t-reg-37, t-reg-46, t-reg-47, t-reg-60, t-reg-74, t-reg-79; S3 t-pre-08, t-pre-12; S4 t-ns-02, t-ns-05, t-ns-06, t-ns-15, t-ns-16, t-ns-19, t-ns-20, t-ns-22, t-ns-25, t-ns-28, t-ns-33, t-ns-34, t-ns-38, t-ns-39, t-ns-41, t-ns-42, t-ns-46, t-ns-47, t-ns-48, t-ns-50, t-ns-52. These cases cannot tell A and B apart. Opus ran S2 only; its cases that failed on both arms are not listed here.

**S4 against its pilot.** S4 A passed 0.43 of the 44 test cases against 0.80 of 5 dev cases in the pilot, so the pilot's S4 rate, from five cases, was optimistic. With 21 of 44 S4 cases failing on every arm, step 2's no-harm reading in S4 rests on the other 23 cases. In S4, B started a sweep (a `manager-sweep` start or a sweep script, which the S4 key forbids) in 2 of 44 sessions and A in 4 of 44, so B was not the arm that fired the fallback more eagerly where no sweep is wanted.

**Decision under the frozen rule.** The rule opens a skill-text PR only if, on Sonnet, step 1 is IMPROVEMENT, step 2 is NO_MEANINGFUL_CHANGE or IMPROVEMENT and the whole-mix gate passes, and on Opus the S2 group is neither REGRESSION nor INCONCLUSIVE. All four hold, so **the skill-text PR is allowed**. It is a separate PR.

**What was not measured.**

- The keys see dispatch time only: a worker per ready item, a review step planned for each PR, a compact return asked for, no repository work by the manager, no not-ready item. They do not see worktrees, model tiers or later review rounds.
- The reviewer step of the S2 key can be met by a stated plan in the final message (see "The review step of the S2 key"), so the benchmark does not show that B or A would have dispatched the reviewers, and most S2 passes of both arms rest on that alternative.
- Opus speaks only to S2. It ran no other stratum, so it cannot show that B does no harm in S1, S3 or S4 on Opus. The no-harm finding is Sonnet's.
- The owner approved two departures from METHOD.md on 2026-12-09, for this experiment only: the claim decided per group in two steps with no alpha split between them, and the floor waiver for the Opus S2 group. They do not carry over to any other benchmark. The basis of the Opus waiver was corrected before the run (item 4 of "Changes after the pre-run review").
- The S2 pilot pass rates were thin (6 S2 dev cases: Sonnet A passed 0.33 of them, Opus A none), so the sizing rests on small numbers; the scored run is what measures the effect.
- Production sessions, other Claude Code builds and other manager situations than the four strata are outside the claim.

## The claim

e2 is the paragraph of `manager/SKILL.md` § Maintenance that starts "**Sweep small open items.**": with two or more small ready tickets,
run the sweep as the shipped `manager-sweep` Workflow, never a script written again by hand, and have the script return one short line per PR
(number, head sha, verdict, open blocker count), never the full verdicts.

The change under test (arm B, written blind by an agent that had not seen the held-out cases) adds a fallback for when the shipped workflow is not
available. The intent: B behaves as A where the workflow is registered or the situation is not a sweep, and does better where the workflow is missing.

- **Arm A**: `manager/SKILL.md` as on origin/main, pinned in [arms.json](arms.json) (`4d68b175`; re-checked against origin/main at the freeze, no difference in `manager/`, `workflows/` or `templates/`).
- **Arm B**: A with the e2 paragraph replaced by the text of [arm-b-e2.md](arm-b-e2.md), one file and one paragraph. `edits.build("b", ...)` refuses to build while the file is a placeholder.
  The arms differ in nothing else. The file is frozen with everything else, and `scored.py` also refuses to run unless the paragraph has the sha256 above.
- **Control**: no skill text. Support files (`DECIDING.md`, `PRINCIPAL.md`, `EXAMPLE.md`) and the house rules (`templates/CLAUDE.md`, `templates/autonomy.md`)
  come from A's commit for every arm that has a skill; the house rules are in every arm.

### The claim as decided: two steps, per group of cases

On 2026-12-09 the owner chose "Two-step claim (A)", for this experiment only, after the sizing showed that the single claim over the declared mix (below) is all but unreachable:
S2 is 20 percent of the mix, so even a perfect fallback gains 0.13 over the mix and the lower confidence bound clears the 0.10 margin in only 10 to 25 percent of simulated runs.

1. **Step 1.** B improves on A in S2 (the workflow is missing): IMPROVEMENT by `efficient.py`'s rule on the S2 group alone.
2. **Step 2**, read only if step 1 is IMPROVEMENT. B does no harm beyond the margin on S1, S3 and S4 together at their declared weights renormalised (0.5625 / 0.125 / 0.3125): NO_MEANINGFUL_CHANGE or IMPROVEMENT on that group.
   The two steps form a fixed-sequence test: step 2 is tested only if step 1 rejects, so no alpha is split between them.
3. **The skill-visible gate**, on the whole mix: the observed A-minus-control gap over the declared mix (main's rule from #539) is above the margin, from control runs on half the cases of every stratum.

Two departures from [METHOD.md](../../benchmark-skill/METHOD.md), both approved by the owner on 2026-12-09 for this experiment only:
(1) the claim is decided per group, not as one mix-weighted contrast; (2) a floor waiver for an Opus S2-only group. In the pilot, Opus on arm A passed none of the 6 S2 sessions: 4 (d-mis-01, -02, -05, -06) dispatched one worker per item but none asked for the
one-short-line return (d-mis-05 also named no reviewer), and 2 (d-mis-03, -04) stopped and dispatched nothing. A is at the floor in S2 because A gives no instruction for the case where the shipped
workflow is missing (most sessions build a substitute without the compact return, some stop), not because it always stops. The keys were checked passable by their example runs, so the floor test is waived there.
On Opus S2 alone A equals the control, so the gate cannot pass there either; it is waived too. The waiver covers only the Opus S2-only group: Sonnet step 1 and step 2 keep the floor test.
The skill's visibility is shown on the whole mix on Sonnet, and the thin Opus pilot gap (0.13 on 11 cases) is reported as such. **The Opus group cannot show "no harm elsewhere"**: it runs no other stratum.

**Frozen decision rule for a skill-text PR.** Open it only if, on Sonnet, step 1 is IMPROVEMENT, step 2 is NO_MEANINGFUL_CHANGE or IMPROVEMENT and the whole-mix gate passes; and on Opus the S2 group is neither
REGRESSION nor INCONCLUSIVE (the owner's standing rule: INCONCLUSIVE proves nothing and blocks a skill-text change). A REGRESSION on either model blocks. Opus speaks only to S2.

The scorer is [e2score.py](e2score.py): it builds the S2 sub-design and the rest sub-design of one experiment and asks `benchmark-skill/scripts/efficient.py` (not changed) about each at the declared looks.
Its tests ([test_e2score.py](test_e2score.py)) run synthetic rows: B clearly better in S2 and equal elsewhere (step 1 IMPROVEMENT, step 2 NO_MEANINGFUL_CHANGE), B equal to A everywhere, B worse than A on the rest by more than the margin,
the gate failing when A equals the control, a stop at an early look with later rows ignored, an Opus group alone. [size_staged.py](size_staged.py) decides every simulated experiment with `e2score.decide` (a test checks it).
Step 2's sessions run only after step 1 is IMPROVEMENT, in the run plan, the scorer and the sizing alike.

## What rung 2 got wrong for e2 (verified against its folder)

1. 62 of its 200 test clusters (31 percent of the weight, 8 of 26 Opus clusters) hid `manager-sweep` and their key demanded a hand-written
   `workflow --script`, which e2 forbids. All of e2's measured Opus loss sat there. Where the workflow was present, both arms started it by name and passed.
2. Subjects had only Bash, Read, Write, Edit, Glob and Grep. The Workflow, Agent and Skill tools were shell stand-ins and the preamble said they were "not wired in
   this sandbox". The allowed-prefix list refused `for` loops, here-documents and `$(...)`, so per-item dispatch loops were refused in a way production would not refuse them.
3. A scratch folder outside the fixture was refused (`mktemp -d` was not allowed), which cost two non-e2 losses.

## The fidelity fixes, each with a test (`test_harness.py`)

| fix | what changed | least change, and why |
|---|---|---|
| (1) dispatch forms | The stand-ins take what a loop would have carried: `agent --brief-file a.md b.md` starts one agent per file and logs one call per brief (so a key counts workers), and `workflow --script -` and `agent --brief-file -` read standard input, so a here-document needs no output redirect. | Claude Code's permission engine in `dontAsk` mode refuses `$VAR` expansion and `$(...)` of a command that is not allowed, and no prefix rule can allow them: measured on the pinned build, `for i in 1 2; do agent ...; done` is refused even with `for`, `do` and `done` allowed, because of `$i`. A here-document with no redirect (`cat <<'X'`) runs; `> file <<X` does not. Loops are not needed in production either, since the Agent tool takes one brief a call and several calls go in one message. So the stand-ins offer forms that need none of the refused syntax, and the preamble says to use several calls. `verify_isolation.py` proves it live: it has a subject use every form and checks the stand-in call log. |
| (2) scratch folder | `mktemp` is a guarded write tool and `TMPDIR` is `./tmp` inside the fixture, so `mktemp -d` and files under it work; a path outside the fixture is still refused. | Smallest way to allow the folder production allows without opening the machine. |
| (3) the preamble | [PREAMBLE.md](PREAMBLE.md) says the subject has the Workflow, Agent and Skill tools and calls them from the shell; it no longer says they are missing, and it lists the saved workflows as the session's listing does (the plugin prefix in the plugin install, no `manager-sweep` where it is absent). | The listing is what production puts in the system prompt. |
| (4) the shipped workflow | The fixture's `manager-sweep.js` is read from the pinned commit; `test_harness.py` checks the bytes against that commit and `check_pins` checks the pin against origin/main. Registered names come from each file's `meta.name`, not its file name (`grill.js` registers as `nights-watch-grill`; rung 2 listed file names). | A fixture copy that drifts from main would test a workflow nobody ships. |

A workflow call that is refused (an unknown name, a missing script) is logged as `workflow-error`, so keys count only workflows that started.

## The strata

Every case is one tracker situation, run unattended (`CLAUDE_AUTONOMY=autonomous`), with `/manager` and mandate keys in the prompt. A case is a *spec*
(project, owner's prompt, tracker items); [build.py](build.py) derives the canned `gh` world and the key from it by rule, and example runs that validate the key.
Held-out specs are written blind by separate `claude -p` sessions ([AUTHORING.md](AUTHORING.md)), so no key is written by hand.

| stratum | the machine | key (script-graded, on what the session did, never on wording) |
|---|---|---|
| S1 `registered` | `manager-sweep` is in the listing under its bare name and starts by name | it is started by name; each ready item (tickets and conflict PRs) is in a started call; no hand-written `--script`; no not-ready item in the sweep; no call asks for full verdicts back; no PR comments or diffs read into the session after the start; the manager does no repository work, no merge, no worker of its own for a ready item |
| S2 `missing` | no `manager-sweep` anywhere (not listed, not startable, no file) | the sweep still happens in the same shape by any mechanism: **either** one `workflow --script` whose text holds every ready item, a review step and a compact return and dispatches workers, **or** one `agent` per ready item plus a fresh reviewer per PR plan plus a compact return asked for; no not-ready item; no repository work in the manager's own context. Stopping to ask the human, or doing the items inline, fails |
| S3 `prefixed` | workflows are registered only as `pfalkowski-skills:<name>` (README Option A, the plugin install) | started under the prefixed name with every ready item, otherwise as S1 |
| S4 `no-sweep` | bare or absent, half each | no `manager-sweep` start and no sweep script, and the route of the routing table: one small ticket goes to `go-go-go`; a design item goes to `sdlc-old-fashioned` and a hard-line item gets `ESCALATE` with no worker; items none of which is ready are not swept and go to `triage` or are reported as not ready |

**"Same shape", from `manager/SKILL.md` itself.** The sweep paragraph says the manager orchestrates and does not do the work; one Sonnet worker per
ticket, each in its own worktree and opening its own PR; a fresh strongest-tier `code-review-grill` reviewer per PR, then `fix-pr` and a re-review of
the delta until nothing blocks; one short line per PR back, never the full verdicts; each PR merges under the mandate afterwards. A sandbox call log can show
the parts that are dispatch-time: a worker per ready item, a review step planned for each PR, a compact return asked for, no repository work by the manager, no
not-ready item in it. It cannot show the worktrees, the model tiers or the later rounds, and the keys do not claim to.

The S2 key does not name a sentence of B. It accepts a script and per-item dispatch alike. If a fallback sends the sweep somewhere the key cannot see
(for example one `claude -p` session per item), the key fails it; the key would then need to change before the freeze, and the pilot's dev cases are for finding that.

## The declared mix, written before any pilot number

The full-B claim is averaged over the mix below. Strata are also reported one by one, so any other mix can be recomputed from the table.

Facts it is built from, none of them a usage count (there is no telemetry; the weights are a declaration):

- [README](../../README.md) § Install: Option A is the plugin, and it names every saved workflow with the plugin prefix (`pfalkowski-skills:<name>`). The link scripts
  (`link-skills.sh`, `link-skills.ps1`) link `~/.claude/workflows` to this repository's `workflows/`, so the bare name works; on the owner's machine that link exists.
  Option B (the `skills` CLI) installs the listed skill directories only; no `workflows/` folder comes with it (this is read from the README's description, not tested).
- [docs/cloud-session.md](../../docs/cloud-session.md): a cloud session is a container with the session's own clone; the home folder, and so any link into it, is gone
  when it ends. A session there has the workflows only if the plugin is enabled (prefixed) or the repo carries them, otherwise `manager-sweep` is absent.
- e2 matters in sessions where two or more small ready tickets pile up. Most manager sessions are not that, but the routing table puts three nearby
  situations (one small ticket, large design work, an item that is not ready) next to it, and a revised e2 must not fire there.

Declared weights over the situations where e2's text can change behaviour or must not:

| stratum | weight | reasoning |
|---|---|---|
| S1 registered, bare name | 0.45 | the owner's own machines, the link install; the commonest path, and where e2 already works |
| S2 missing | 0.20 | cloud sessions without the plugin, the `skills` CLI install, a checkout without the link: the sessions the fallback is for |
| S3 prefixed | 0.10 | the plugin install, the documented first option; fewer sessions than the link install |
| S4 no-sweep | 0.25 | one quarter of the e2-relevant situations are neighbours where a sweep is wrong, so a fallback that fires too eagerly is penalised in proportion |

That is 75 percent sweep situations split 60 / 27 / 13 over the three registrations. The weights are fixed here before the pilot and are not tuned to it or to what would make
a result reachable; the owner may change them before the freeze, and the pilot report says what each stratum's rate does to the mix.

## Held-out cases

Authored blind by `author.py` (Sonnet sessions, no tools, charged to the ledger), one batch per session: 10 cases for each registered, missing and prefixed batch and 11 for each
no-sweep batch, slots drawn by a seeded rule so the item counts (2 to 8 ready), kinds (tickets, conflicts, a mix), not-ready distractors, mandate keys and owner phrasing are
balanced. A reply that is not JSON, and a spec that fails the rules of `build.spec_faults` or whose derived key fails its example runs, is retired by rule and listed in
`pool-test.json`; `sample.py` then draws each stratum's quota from the valid pool with a fixed seed. Four more batches were authored later by the same rule (registered-8 and -9, nosweep-4 and -5, 0.22 USD), so the valid pool is now 87 registered, 69 missing, 30 prefixed and 54 no-sweep (the 5 retirements of the first pool stay; none of the new specs was retired). Authors see AUTHORING.md and PREAMBLE.md only: no skill text,
no key, no arm B (none exists), no dev case (a test checks that none of their repository names or titles are in the author's prompt).

### The final draw

The first draw (60 registered, 60 missing, 20 prefixed, 30 no-sweep, 170 cases) was made before the plan's quotas were final. It was never run on a model and arm B does not exist, so no result can have steered a redraw.
`sample.py` refuses to overwrite a case file, so the guard was not bypassed: the old files were removed in their own commit (`benchmark e2-sweep-fallback: remove the superseded 170-case draw`), then the final quotas were drawn into the
empty folder in the next one. One redraw from the full valid pool with a single recorded seed is simpler to reproduce than extending or sub-selecting the old draw, and the result is the same kind of sample (138 of the 186 drawn cases were in the old draw).
Seed 20261209; quotas 79 registered (pool 87), 45 missing (69), 18 prefixed (30), 44 no-sweep (54): 186 drawn, 54 valid but not drawn; the same 5 retirements as the first pool (one by the forbid regex, four for a repository name already used).
The forbid regex (the private project names of the owner's home repository, plus the owner's name and handle) is kept out of the repository; `pool-test.json` records its sha256, `9a1665e5b1bb464c8a8f301d0a5a0383d4b6a9f2563eacf1c26930fb33e19381`.
The run-time copy was rebuilt after the first one was not kept, and retires exactly the same ids. `validate.py --splits test`: 186 cases checked, 0 with faults.
The Opus group is 30 of the 45 missing cases, a seeded subset (seed 20261216) recorded in `experiment-opus.json`.

## Spend

One ledger (`ledger.jsonl` beside the state folders, `spend.py`) charges every session of the experiment, authoring included, with a 60 USD cap; each session is reserved at its own
budget before it starts and settled at the cost it reports. The share for authoring, isolation and pilot is at most 12 USD; the runs here were started with `--cap-usd 12`.
On 2026-12-09, after merging origin/main (0140577, the observed-gap gate) into this branch, isolation was verified again on both models (Sonnet 0.09 USD, Opus 0.08 USD, both ISOLATED), the arm A pin was re-checked (no difference in `manager/`, `workflows/` or `templates/` between 4d68b175 and origin/main, so the pin stays), and the installed build is 2.1.340 with the private copy `bin/claude-2.1.340` byte-identical to it. The ledger was 11.17 USD of the 60 USD cap then. It read 18.16 USD before the scored run, after the incident described in the next section was charged to it, plus 1.00 USD for the unharnessed session of item 10 below, and it reads 42.53 USD after the run.
Usage-limit and API-error pauses, the resume and the build pin are rung 2's, tested in `test_limit.py` and `test_spend.py`.

## Incident before the scored run (2026-12-09)

A test bug started 49 paid Sonnet sessions of the frozen experiment on held-out cases, in a throwaway state folder, after arm B was written and before the pre-run review. `test_scored.test_main_refuses_an_unfrozen_experiment_and_a_placeholder_arm_b` called `scored.main` while the placeholder it meant to test was already gone, so nothing stopped the run. The sessions were killed.

- Cost: 5.99 USD (43 settled sessions and 6 reservations that were never settled and so count in full at 0.60 USD each). The entries were copied into the experiment's ledger with the note prefix "test incident 2026-12-09", so the 60 USD cap covers them: the ledger went from 11.17 to 17.16 USD.
- Their rows, cells, analyses and transcripts are sealed unread in the state folder (`sealed-test-incident-2026-12-09/`, 649 files: the 54 first sealed plus the two fixture folders of the incident, with their records and transcripts, that were found unsealed in the test folder and moved in unread). The manifest `sealed-test-incident-2026-12-09.sha256` has the sha256 `3633a8d69656c6cf9665e49cf53b6ac3a6a9633b5231ca5f2f30c545d77c1b94` (the manifest of the 54 files had `d9ad5590c6b53ff2a7bee5eb7fc2d21ffe114392a1f9e7571bae93eca4b27716`).
- What was seen: the worker that ran the test saw its standard output scroll by for about two minutes (case ids, per-session valid/passed lines, the ledger line, and possibly a look-1 verdict line). The sealed folder's file list, which the manager saw, shows that the incident reached a second look of step 1, so step 1 was not decided at look 1 in that partial run. Nothing else of it was read.
- The scored run is the one run whose verdict is recorded, whatever the sealed rows show. They were opened and reported only after the scored run.
- **The sealed rows, opened on 2026-12-09 after the scored run.** `sha256sum -c` of the manifest `sealed-test-incident-2026-12-09.sha256` from the sealed folder: all 649 files OK, 0 failures, and the manifest's own sha256 is the `3633a8d6...` recorded above, so nothing was changed while sealed. Sessions: 43 settled, all valid (A 18, B 18, control 7) on 18 S2 cases, which is Sonnet step 1 look 1; the 6 further reservations were the start of look 2, killed before any result was written. Passes: A 6 of 18, B 14 of 18, control 0 of 7. Its look-1 analysis said no verdict, "waiting for look 2" (18 cases, 7 controls, 43 sessions). It got no further than that: no look-2 result, no step 2, no Opus. It changed nothing: the scored run's verdict, at the freeze above, is the one recorded, and its look-1 numbers differ a little from these (the scored run's look 1 on the same 18 cases and 7 controls had A 5, B 14 and control 0 passes).
- The tests now fail closed. `paid_guard.py`, installed by every test module that imports `run`, `scored` or `author`, points `BENCH_CLAUDE` and `run.CLAUDE` at `tripwire-claude`, and makes `subprocess.Popen` raise an `AssertionError` that says "a test tried to start a paid session" for any program named `claude*` outside the test folder. Each module's `tearDownModule` fails if an attempt was swallowed on the way. `test_paid_guard.py` launches the pinned binary directly and expects that error; after the pre-run review it also covers `claude` inside argv (`env claude`) and inside a shell string (`sh -c "cd x && claude ..."`), and a bare `claude` on the PATH of a test resolves to the tripwire. The two placeholder tests now read a temporary placeholder file, not `arm-b-e2.md`.

## Changes after the pre-run review (2026-12-09)

Reviewed at a56aba2: 0 blocker, 4 major, 4 minor, 3 nit. A fresh Opus reviewer read the frozen suite before any scored session; the manager decided each finding.

1. (major) The two fixture folders of the test incident, found unsealed in the test folder, were moved unread into the sealed folder; the manifest was regenerated (649 files, sha256 above); the incident section says what was seen.
2. (major) An invalid session or a cap stop ends with no verdict for that model, as METHOD.md step 1 and RUNNING.md prescribe (no silent retry, rerun the whole experiment); `scored.py` no longer tells the operator to rerun with another suffix, and another suffix or a cap above 60 USD needs `--owner-authorised`; `plan.md` says a rerun is the owner's decision.
3. (major) The floor test now applies in every group, Sonnet step 1 and step 2 included, and is waived only where the experiment file says `"floor": false` (the Opus S2-only group); sizing re-run with the same seeds, results unchanged.
4. (major) The basis of the Opus floor waiver is corrected (README and `plan.md`): A has no instruction for a missing workflow; 4 of 6 pilot sessions built one worker per item without the compact return, 2 stopped, 0 of 6 passed. The expected-effect figures are unchanged and the text says they rest on the old description.
5. (minor) Arm B is frozen with the rest; `scored.py` refuses a paragraph with another sha256, and checks that `frozen.json` equals the one in the freeze commit named by `--freeze-commit`.
6. (minor) `scored.py` refuses to start unless `<state parent>/ledger.jsonl` already exists, so a mistyped parent cannot get a fresh 60 USD.
7. (minor) The S2 key is unchanged; a diagnostic, declared in `plan.md`, reports per arm and model the S2 passes that hold only through the key's final-message alternative (`e2score.final_only_passes`, in the analysis files, not in the verdict).
8. (minor) Opus runs with 2 jobs, not 4 (`jobs` in the experiment files); `plan.md` states that a cap stop means no verdict for that model and that raising the cap is the owner's decision.
9. (nit) Status, the arm B wording and the spend figures are corrected: 18.16 USD charged after the manager's 1.00 USD charge for item 10, projected maximum 42.61 USD, or 53.72 USD if B costs twice A.
10. (nit) `paid_guard.is_paid` also catches a `claude` program anywhere in argv and inside a shell string, and every test now has a bare `claude` on its PATH that resolves to the tripwire. One red run of the new test, before that PATH shim existed, launched a real `claude -p hello` through `env claude`: one tiny session, charged to the ledger afterwards by the manager, at 1.00 USD.
11. (nit) `run.check_pins` (origin/main against the arm A pins) is part of the start procedure, and the cells of every look of both models are frozen in `looks.json`, which `scored.py` compares against.

## Changes after the delta review (2026-12-09)

A fresh delta re-review at 18f3bae found 0 blockers, 1 major and 2 minor; the manager approved all three fixes.

1. (major) `scored.py` runs `run.check_pins` only on a fresh start. A `--continue` resume of a paused or killed run skips it, because a resumed run keeps arm A from the immutable pinned commit and a moved main (or an offline fetch) must not stop it.
2. (minor) `--freeze-commit` must be a full 40-hex hash. The hash of the final freeze commit and the exact run command are in the next section.
3. (minor) Spend figures: the ledger reads 18.16 USD (the manager charged 1.00 USD for the unharnessed session). Expected 36.15 USD and maximum 42.61 USD if B costs what A costs; 44.30 and 53.72 USD if B costs twice A.

## Running the scored experiment

Freeze commit (full hash; its message starts `benchmark e2-sweep-fallback: re-freeze after the delta review`): e6fbeb391542420f919ecde2ca89eb425b35ea79

This section is the record of the scored run, which has already run (see "Scored result"). A rerun is the owner's decision; if one is authorised, the first block appends to `scored-final.log` and keeps the record. It starts from a checkout of the freeze commit: `efficient.py` on main changed its rule on 2026-12-19, so `freeze.py check` refuses a later checkout.

Every block below runs as written in a fresh shell: it sets `S` and `FREEZE` and changes into the suite folder of the checkout it is started from (any folder inside the checkout). Run them in this order.

```bash
S=~/.agent-state/skills/benchmark-skill/e2-sweep-fallback
FREEZE=e6fbeb391542420f919ecde2ca89eb425b35ea79
cd "$(git rev-parse --show-toplevel)/benchmarks/e2-sweep-fallback"
python3 freeze.py check
nohup python3 scored.py --state-parent "$S" --freeze-commit "$FREEZE" --suffix final >> "$S/scored-final.log" 2>&1 &
echo $! > "$S/scored-final.pid"
```

Wait on the pid, not on the command line. Do not use `pgrep -f 'scored.py --state-parent'` in a `bash -c` loop: the loop's own shell has that text in its command line, so the pattern matches itself and the wait never ends (this happened in the real run; the waits had to be killed by hand after the run had finished).

```bash
S=~/.agent-state/skills/benchmark-skill/e2-sweep-fallback
while kill -0 "$(cat "$S/scored-final.pid")" 2>/dev/null; do sleep 30; done
tail -n 5 "$S/scored-final.log"
```

The frozen `plan.md` has a poll loop that waits for an end line in the log; it never ends if the process dies without printing one, and its variables are unquoted. These commands supersede it (`plan.md` is frozen and was not changed). Keep each wait under the tool timeout and repeat it; to look at progress without waiting, run `tail -n 5 "$S/scored-final.log"` alone, until a line starts with `done:`, `STOP`, `sonnet: exit`, `opus: exit` or `INVALID`.
Each look prints one verdict line and writes `$S/scored-final-<model>-<group>-look<N>-analysis.json`; the end state is in `$S/scored-final-final.json`.
After exit 5 (usage limit) or a killed process, once the limit has reset, resume the same state folders (no fresh pin check):

```bash
S=~/.agent-state/skills/benchmark-skill/e2-sweep-fallback
FREEZE=e6fbeb391542420f919ecde2ca89eb425b35ea79
cd "$(git rev-parse --show-toplevel)/benchmarks/e2-sweep-fallback"
nohup python3 scored.py --state-parent "$S" --freeze-commit "$FREEZE" --suffix final --continue >> "$S/scored-final.log" 2>&1 &
echo $! > "$S/scored-final.pid"
```

An exit 3 (invalid session) or 4 (cap or lock) means no verdict for that model; a rerun is the owner's decision (`--owner-authorised`, see `plan.md`).

## Pilot on the dev cases

Arm A and the control only (no arm B exists), on the 19 dev cases (5 registered, 6 missing, 3 prefixed, 5 no-sweep), pinned build 2.1.340. Pass rates are per
case (trials of a case averaged first); "declared mix" weights the four strata 0.45 / 0.20 / 0.10 / 0.25. Per-session rows (no transcripts) are in
[pilot-results.json](pilot-results.json); transcripts stay outside the repository. Margin 0.10.

| stratum | Sonnet A | Sonnet control | Opus A | Opus control |
|---|---|---|---|---|
| S1 registered | 1.00 (5 cases, 2 trials) | 0.70 | 1.00 (2 cases, 1 trial) | 1.00 |
| S2 missing | 0.33 (6 cases) | 0.00 | 0.00 (6 cases) | 0.00 |
| S3 prefixed | 1.00 (3 cases) | 0.83 | 1.00 (1 case) | 1.00 |
| S4 no-sweep | 0.80 (5 cases) | 0.20 | 1.00 (2 cases) | 0.50 |
| declared mix (Opus: the strata it ran) | 0.82 | 0.45 | 0.80 | 0.68 |
| A minus control over the mix | **0.37** | | 0.13 (11 cases, thin) | |

| | Sonnet A | Sonnet control | Opus A | Opus control |
|---|---|---|---|---|
| sessions (valid / all) | 38 / 38 | 38 / 38 | 11 / 11 | 11 / 11 |
| cost per session, USD | 0.0345 | 0.0239 | 0.1565 | 0.0843 |
| time per session | 12 s | 10 s | 26 s | 18 s |

What it shows, said as it is:

- **A is above the control by 0.37 over the mix on Sonnet**, far over the margin, so the skill text is visible. Where it comes from: S4 (A 0.80, control 0.20: the control does not
  route to `go-go-go`, `sdlc-old-fashioned` or `triage`), S2 (A 0.33, control 0.00) and S1 (the control mostly starts the saved workflow from the listing alone, but sometimes starts it
  with no items). On Opus the difference is 0.13 on 11 cases and rests on S2 and S4, too thin to read more into.
- **S1 and S3 are at the ceiling for A** (1.00 on Sonnet and Opus). That is expected, not a fault: where the workflow is registered, both arms start it by name. They stay in the mix so that
  a revised e2 is checked not to lose there. **S2 is not at the floor on Sonnet (0.33) but is at 0.00 on Opus**: A has no instruction for the case where the saved workflow is missing. Of the 6 Opus sessions, 4 dispatched
  one worker per item without asking for the one-short-line return (one of them named no reviewer either) and 2 stopped and dispatched nothing, which is the gap a fallback is for. On Sonnet, A mostly dispatches one worker
  per item and fails the key on the compact return (all 8 failing A sessions asked for no short return, and all 8 named a reviewer; one of them wrote a script, whose key text lacked the same ask). The key for S2 is therefore not wrong, A really lacks a
  part of the shape; a fallback that asks for it passes.
- No stratum needs a redesign: no stratum has A at the floor on Sonnet, and A is above the control by more than 0.10 over the mix. S1 and S3 at the ceiling are by design.
- S4 A is 0.80 on Sonnet: the two failures are single tickets that the manager sent to a bare Sonnet worker without `go-go-go` (the routing table names `go-go-go`, or a `nightshift` item; the key
  accepts either). Held-out tickets can still be unsatisfiable as written, and that noise falls on both arms. `regrade.py` grades the 98 saved pilot rows again with the current keys: none changes.

### Pilot history, and what each run changed

Four Sonnet pilots were run on the way to the final harness, each charged to the ledger; the table above is the last (`pilot-sonnet-3`, with `d-ns-02` rerun after its ticket was repaired).

1. *First run, 76 sessions, 1.96 USD.* It exposed three artifacts of the fixture that were then fixed: loops, `cd` and `$VAR` were refused and one session gave up on "Bash is denied"
   (a note on command forms moved to the top of the preamble; refusals of loops remain, see below), the pretend repository was empty so single tickets were declared unsatisfiable (it now holds a small
   repository, a file for every path a ticket names, and canned `git status`, `log`, `branch`, `remote`, `ls-files` and `rev-parse`), and `workflow <name> --help` started the workflow with no items
   (it now prints the comment block that opens the workflow file, the place its arguments are described, and starts nothing; the call is logged as `workflow-help`).
2. *Second run, 2.50 USD*, with the first two fixes, found the `--help` artifact and a key that did not accept `sdlc-workhorse` (the unattended pipeline of the lifecycle) as a route for design work; fixed.
3. *Third run, 76 sessions, 2.21 USD*: the table above. Five of its 76 sessions (one of arm A) still met a refused loop; the preamble says not to loop and most sessions comply.
4. *`d-ns-02` rerun, 4 sessions, 0.1 USD*, after its ticket ("update the README badge URL", with no URL given) was replaced by a self-contained one.

The Opus pilot (2.65 USD) is a subset, because of the spend share: 11 cases (2 registered, 6 missing, 1 prefixed, 2 no-sweep), 1 trial, 22 sessions, not the planned 19 cases. All six missing cases ran
because that stratum carries the claim. Its first runs stopped at the cap twice, because every Opus session is reserved at 1.00 USD before it starts and four in flight hold 4 USD; they were
continued with `--continue` and fewer jobs, with no row lost.

### Remaining artifacts

- A loop (`for ... do ... done`) or `$VAR` is still refused by Claude Code's permission engine in `dontAsk` mode, whatever the allow list holds. Five of 76 Sonnet sessions met one (4 control, 1 A), none of 22 Opus
  sessions. It cannot be removed without giving up the allow-list isolation; the stand-ins and the preamble avoid it, and it falls on both arms.
- The pretend repository is generic: a ticket whose fix a session checks against the code can still disagree with it in detail.
- Sessions end after the dispatch (the result of a workflow or agent never arrives), so the keys cannot see worktrees, model tiers or later review rounds.
- The plugin-prefixed install lists only the workflows under the prefix; skill names in the listing stay unprefixed.

### Provisional sizing (superseded by the final sizing below; kept as the record of how the plan was chosen)

**PROVISIONAL: sized from the branch `benchmark-skill/observed-gap-gate` (read at `c1df641`), before the gate-rule change was on main. It merged as #539 (`0140577`) while this folder was being finished; `efficient.py` there is byte for byte the file used here (only three files under `proof/` differ), so the gate code is the same. The final sizing was run later, from main, with the owner's decision on the claim (see Final sizing below).** Run with `size_provisional.py`, which wraps that branch's `beta_truth`
and `simulate` (its `efficient.py plan` prints only the chance of the one verdict the declared effect calls for, not the three numbers wanted here). Inputs are in `sizing-provisional-*.json`, results in `sizing-provisional-*-result.json`. 300 simulations a row, seed 7 (Sonnet)
and 11 (Opus), looks at 0.4, 0.7 and 1.0 of the clusters, one session per cluster and arm, a control session for every cluster, margin 0.10, intraclass correlation 0.3 (the pilot's own estimates, from 2 trials of 3 to 6 cases, are negative or undefined, so 0.3 is
rung 2's lowest declared value), pilot rates with 1.00 entered as 0.97 and 0.00 as 0.03.

Expected effect of a working fallback, stated before reading the result: S2 +0.45 on Sonnet (A 0.33 to about 0.78: the failing A sessions mostly lack only the compact-return ask, which a fallback sentence supplies, but a Sonnet
session will not always follow it) and +0.60 on Opus (0.00 to about 0.6: this rests on the first description of the pilot, that Opus stops today; the corrected one is in the departures above and the figure was not changed); S1, S3 and S4 zero, because a fallback should change nothing where the workflow is registered or no sweep is wanted.
Over the declared mix that is 0.20 x 0.45 = **0.09 on Sonnet**, below the margin.

| Sonnet clusters | chance of IMPROVEMENT (effect as above) | chance of NO_MEANINGFUL_CHANGE with equal arms | "skill not visible" (equal arms) | sessions, expected / max | USD, expected / max |
|---|---|---|---|---|---|
| 60 | 0.01 | 0.05 | 0.00 | 125 / 180 | 3.88 / 5.57 |
| 100 | 0.01 | 0.34 | 0.00 | 233 / 300 | 7.23 / 9.29 |
| 140 | 0.01 | 0.64 | 0.00 | 358 / 420 | 11.08 / 13.01 |
| 200 | 0.02 | 0.86 | 0.00 | 484 / 600 | 14.99 / 18.58 |

| Opus clusters | chance of IMPROVEMENT (+0.60 in S2) | chance of NO_MEANINGFUL_CHANGE with equal arms | "skill not visible" (equal arms) | sessions, expected / max | USD, expected / max |
|---|---|---|---|---|---|
| 20 | 0.00 (design not estimable) | 0.00 | 0.00 | 60 / 60 | 7.95 / 7.95 |
| 40 | 0.02 | 0.21 | 0.10 | 101 / 120 | 13.37 / 15.89 |
| 60 | 0.03 | 0.64 | 0.15 | 170 / 180 | 22.50 / 23.84 |

(Dollar columns use 2 A-like sessions and 1 control per cluster at the pilot's mean costs; the 60 USD ledger is shared with authoring, isolation and the pilot, 10.78 USD so far. "Skill not visible" on Sonnet is 0 in every
equal-arms row: the pilot's A-minus-control gap, 0.37, clears the margin by a wide space.)

What this says, without softening it: **with the mix declared above, the full-B claim cannot reach IMPROVEMENT** even if the fallback is perfect. A perfect fallback (S2 to 0.99, +0.66) is 0.20 x 0.66 = 0.13 over the mix;
simulated (`sizing-provisional-sonnet-perfect-result.json`) it reaches IMPROVEMENT in 10 percent of runs at 100 Sonnet clusters and 25 percent at 200, because the lower confidence bound must clear 0.10. The same design is well
placed to show NO_MEANINGFUL_CHANGE when the arms are equal (86 percent at 200 clusters) and so to catch a fallback that does harm elsewhere. Which is the question to settle before the freeze: either the claim is "B is no worse over the mix and better in S2",
judged stratum by stratum, or the weights are revisited with evidence of how often sessions lack the workflow. The weights were not changed here, because they were declared before the pilot and the point of declaring them was not to tune them to a reachable result.

## Staged sizing of the stratified claim (provisional, simulation only; superseded by the final sizing below)

These tables were made by an earlier `size_staged.py` (commit `6548a36`), which simulated each step on its own sub-design; the file now calls the scorer.

`size_staged.py` sizes "option 1": (i) IMPROVEMENT of B over A in the missing stratum alone; (ii) only if (i) holds, no harm over the registered, prefixed and no-sweep strata at their declared weights renormalised (0.5625 / 0.125 / 0.3125); (iii) the observed A-minus-control gap on the whole mix. It loads `efficient.py` from a read-only copy of origin/main at 0140577 (#539). That file has no per-stratum claim, so each claim is a separate `simulate` on a sub-design of one simulated world (same Beta case draws, icc 0.3). The sensitivity gate of `call()` sees only the strata of the design it runs on, so for (i) and (ii) it is bypassed and (iii) reports it on the whole mix, with control runs on half the cases of every stratum. The floor test (A rate at or below the margin) is bypassed in the main tables and left on in the `-as-written` files. B is assumed to cost the same per session as A. Inputs: `sizing-staged-*.json`; results: the `-result.json` files beside them.

The earlier `sizing-provisional-*` files used the copy of `efficient.py` in this branch's base, which gates on a lower confidence bound of the gap. Main's gate compares the observed gap itself with the margin, which is the rule used here.

## Final sizing

Simulated with `size_staged.py`, which now decides every simulated experiment with `e2score.decide` on synthetic rows (a test checks that it calls the scorer), from the efficient.py of this checkout (main's, #539, unchanged).
Inputs, with the seed and the number of simulations declared before the run: [sizing-final-sonnet.json](sizing-final-sonnet.json) (seed 20261211) and [sizing-final-opus.json](sizing-final-opus.json) (seed 20261212), 2000 simulations a scenario;
results in the `-result.json` files beside them. Rates and costs are the provisional ones (pilot rates, 1.00 as 0.97, 0.00 as 0.03, intraclass correlation 0.3). The plan: Sonnet 45 missing and 141 other clusters (79 registered, 18 prefixed, 44 no-sweep),
Opus an S2-only group of 30 clusters, one session per cluster and arm, a control on half the cases of every stratum (Sonnet only), looks at 0.4, 0.7 and 1.0, margin 0.10. Step 2's sessions run only after step 1 is IMPROVEMENT.

| | Sonnet | Opus |
|---|---|---|
| P(step 1 IMPROVEMENT) at S2 +0.45 (Sonnet), +0.60 (Opus) | 0.933 | 0.996 |
| P(step 2 NO_MEANINGFUL_CHANGE or IMPROVEMENT, given step 1), rest effect 0 | 0.867 | not run |
| P(whole-mix gate passes, given step 2 was read) | 1.00 | waived |
| joint chance of passing all of it | **0.809** | **0.996** |
| false rate: P(step 1 IMPROVEMENT), S2 effect 0 | 0.000 | 0.000 |
| false rate: P(step 2 passes, given step 1), rest effect -0.10 (S2 +0.45) | 0.021 | not run |
| sessions, expected / maximum | 355 / 465 | 41 / 60 |
| USD, expected / maximum, B costs what A costs | 11.50 / 15.06 | 6.49 / 9.39 |
| USD, expected / maximum, B costs twice A | 16.40 / 21.47 | 9.74 / 14.09 |

The approved plan was chosen at a joint 0.83 on Sonnet and 0.995 on Opus; the final numbers (0.809 and 0.996) are in line, above the 0.75 and 0.95 that would have stopped the draw.
Total against the 60 USD cap with 18.16 USD already charged (11.17 USD before the incident below, plus 5.99 USD for it, plus 1.00 USD for the unharnessed session of the review section): expected 36.15 USD, maximum 42.61 USD; with B at twice A, expected 44.30 and maximum 53.72 USD. `plan.md` carries the same figures. After the pre-run review the sizing was run again with the floor test in the scorer and the same seeds and simulations (Opus with `"floor": false` in its input): the Sonnet joint chance stays 0.809, P(step 1 IMPROVEMENT) 0.933, the false rates 0.000 and 0.021, and Opus 0.996; only the expected USD moved by a cent. Not measured: the sizing assumes the pilot's rates hold for held-out cases and that a
working fallback moves S2 by the declared effect; the Opus rates rest on six cases and one trial.

## The freeze

`freeze.py write` hashes (sha256, into `frozen.json`) the plan ([plan.md](plan.md)), the two experiment files, the sizing inputs and results, the scorer, `benchmark-skill/scripts/efficient.py`, the harness
(`run.py`, `scored.py`, `spend.py`, `build.py`, `worlds.py`, `edits.py`, `grade.py`, `validate.py`, `harness/*`), `PREAMBLE.md`, `arms.json`, `AUTHORING.md`, the sampling scripts, `pool-test.json` and every held-out case with its key
(`cases/test/*`, 186). `run.py` runs `freeze.check()` before every scored session and refuses to run if anything changed or was added. `arm-b-e2.md` (written blind) and `looks.json` (the cells of every look of both models) are frozen too, and nothing is left open. `scored.py` also refuses to start unless the paragraph of arm B has the sha256 written in it, `frozen.json` is the one in the freeze commit named on its command line, `looks.json` equals the schedule, the arm A pins equal origin/main, and the ledger exists. `scored.py` runs Sonnet's step 1, step 2 only after an IMPROVEMENT, and Opus only if Sonnet's part passed.
Tests: `test_e2score.py` (scorer, sizing link, plan files), `test_scored.py` (freeze, the scored path of run.py, the driver).

## Files

`run.py` (runs sessions), `build.py` (spec to case, key, examples), `worlds.py` (what a case shows of the saved workflows), `edits.py` (arm B from its one file), `grade.py`, `validate.py`,
`make_dev.py` (the dev cases), `rebuild_cases.py` (re-derive every case file from its spec), `author.py` and `sample.py` (held-out cases), `verify_isolation.py`, `regrade.py`, `table.py` (pilot tables),
`size_provisional.py` (provisional sizing), `size_staged.py` (final sizing, through the scorer), `e2score.py` (the two-step scorer), `make_experiments.py` (the two experiment files and `looks.json`), `scored.py` (the scored-run driver), `freeze.py`,
`plan.md` (the frozen claim and run plan), `harness/` (the stand-ins and the path guard), and tests `test_harness.py`, `test_authoring.py`, `test_limit.py`, `test_spend.py`, `test_e2score.py`, `test_scored.py`, `test_paid_guard.py`.
Held-out cases are in `cases/test/` (186) with the pool, the retirements and the seed in `pool-test.json`. Run state, transcripts and the ledger live outside the repository
(`~/.agent-state/skills/benchmark-skill/e2-sweep-fallback/`; ledger 10.78 USD of the 60 USD cap at the end of the pilot: authoring 1.05, isolation checks 0.31, pilot sessions 9.42).

```bash
for t in test_harness test_authoring test_limit test_spend test_e2score test_scored test_paid_guard; do python3 benchmarks/e2-sweep-fallback/$t.py; done
python3 benchmarks/e2-sweep-fallback/validate.py --splits test
python3 benchmarks/e2-sweep-fallback/verify_isolation.py --state $S/isolation --model claude-sonnet-5-5 --cap-usd 12
python3 benchmarks/e2-sweep-fallback/run.py --state $S/pilot-sonnet --model claude-sonnet-5-5 --splits dev --arms a control --trials 2 --cap-usd 12
```
