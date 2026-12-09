# Benchmark e2: the sweep sentence of the manager, and a fallback for when the shipped workflow is missing

Status: **built, validated and piloted on arm A and the control; not frozen; no arm B text exists; no scored run.**
The pilot numbers are in [Pilot](#pilot-on-the-dev-cases). A later change to `benchmark-skill`'s gate rule has to land on main before the
freeze. The method is [benchmark-skill](../../benchmark-skill/SKILL.md); this folder reuses the harness of
[rung 2](../pilot-443-444-manager-save-tokens/rung2/README.md) and fixes what made it misrepresent production for this one sentence group.

## The claim

e2 is the paragraph of `manager/SKILL.md` § Maintenance that starts "**Sweep small open items.**": with two or more small ready tickets,
run the sweep as the shipped `manager-sweep` Workflow, never a script written again by hand, and have the script return one short line per PR
(number, head sha, verdict, open blocker count), never the full verdicts.

The change under test (arm B, written later by an agent that has not seen the held-out cases) adds a fallback for when the shipped workflow is not
available. The claim: B behaves as A where the workflow is registered or the situation is not a sweep, and does better where the workflow is missing.

- **Arm A**: `manager/SKILL.md` as on origin/main, pinned in [arms.json](arms.json) (`4d68b175`). It is pinned again at freeze time if main's manager files,
  `workflows/manager-sweep.js` or the house rules change (`run.check_pins`, tested in `test_harness.py`).
- **Arm B**: A with the e2 paragraph replaced by the text of [arm-b-e2.md](arm-b-e2.md), one file and one paragraph. The file is a placeholder now and
  `edits.build("b", ...)` refuses to build while it is. The arms differ in nothing else.
- **Control**: no skill text. Support files (`DECIDING.md`, `PRINCIPAL.md`, `EXAMPLE.md`) and the house rules (`templates/CLAUDE.md`, `templates/autonomy.md`)
  come from A's commit for every arm that has a skill; the house rules are in every arm.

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
`pool-test.json`; `sample.py` then draws each stratum's quota from the valid pool with a fixed seed. Authors see AUTHORING.md and PREAMBLE.md only: no skill text,
no key, no arm B (none exists), no dev case (a test checks that none of their repository names or titles are in the author's prompt).

## Spend

One ledger (`ledger.jsonl` beside the state folders, `spend.py`) charges every session of the experiment, authoring included, with a 60 USD cap; each session is reserved at its own
budget before it starts and settled at the cost it reports. The share for authoring, isolation and pilot is at most 12 USD; the runs here were started with `--cap-usd 12`.
Usage-limit and API-error pauses, the resume and the build pin are rung 2's, tested in `test_limit.py` and `test_spend.py`.

## Files

`run.py` (runs sessions), `build.py` (spec to case, key, examples), `worlds.py` (what a case shows of the saved workflows), `edits.py` (arm B from its one file), `grade.py`, `validate.py`,
`make_dev.py` (the dev cases), `author.py` and `sample.py` (held-out cases), `verify_isolation.py`, `harness/` (the stand-ins and the path guard), and tests `test_harness.py`,
`test_authoring.py`, `test_limit.py`, `test_spend.py`. Run state, transcripts and the ledger live outside the repository (`~/.agent-state/skills/benchmark-skill/e2-sweep-fallback/`).

```bash
for t in test_harness test_authoring test_limit test_spend; do python3 benchmarks/e2-sweep-fallback/$t.py; done
python3 benchmarks/e2-sweep-fallback/validate.py
python3 benchmarks/e2-sweep-fallback/verify_isolation.py --state $S/isolation --model claude-sonnet-5-5 --cap-usd 12
python3 benchmarks/e2-sweep-fallback/run.py --state $S/pilot-sonnet --model claude-sonnet-5-5 --splits dev --arms a control --trials 2 --cap-usd 12
```
