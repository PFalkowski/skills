# skill-surface benchmark

The benchmark for the skill-surface batch PR: seven changes, each with its own verdict under the repository rule
"Changing a skill" (CLAUDE.md). Arm A is `origin/main` at `fd7a04e`; arm B is the PR's text. Built with
[benchmark-skill](../../benchmark-skill/SKILL.md) and its [METHOD.md](../../benchmark-skill/METHOD.md).

**Outcome (2026-12-23):** changes 3 to 6 merged in #571, #574 took the place of change 7, and the owner dropped changes 1
and 2. #543 was closed without merging. Keep its branch `batch/skill-surface`: [arms.json](arms.json) reads the changed
texts from commits that exist only there, so fetch it before running anything here.

Status on 2026-12-20: **the routing suite has its scored run: INCONCLUSIVE on both models, see § Scored results.** The two fold suites
missed their calibration target on every attempt, so they have no held-out suite; see § Folds.

| Suite | Changes | Claim | Needs | State |
|---|---|---|---|---|
| `route` | 3 to 7: shorter descriptions of `disk-space`, `housekeeping`, `nights-watch`, `handoff`, `sdlc-workhorse` | same routing at lower prefix cost | NO_MEANINGFUL_CHANGE or IMPROVEMENT, plus the measured saving | scored on 160 held-out cases: INCONCLUSIVE on Sonnet and Opus |
| `fold1` | 1: fold `no-comment` and `less-is-more` into `templates/CLAUDE.md` | agents follow the quality rules more often | IMPROVEMENT | calibration missed twice; not runnable |
| `fold2` | 2: fold `whatever` into the template as the ask test | agents ask only when they should, more often | IMPROVEMENT | calibration missed three times; not runnable |

## Harness

Each subject is one `claude -p --safe-mode` session of a pinned Claude Code build (2.1.345), started in a fresh fixture
repository under `/tmp/claude-<uid>`, outside every repository. Safe mode loads no CLAUDE.md, skill, hook, plugin or MCP
server. The arm's text is appended to the system prompt by [surface.py](surface.py): the sandbox preamble
([PREAMBLE.md](PREAMBLE.md)), the skill listing built from the pinned commit ([arms.json](arms.json), with the public
third-party entries of [third-party.json](third-party.json)), and the house rules of `templates/CLAUDE.md` and
`templates/autonomy.md`. The shell's PATH holds only stand-ins ([harness/shim.py](harness/shim.py): `skill`,
`workflow`, `agent`, `gh`, `date`) and utilities guarded to the fixture ([harness/guard.py](harness/guard.py)). **The guard
is not a security boundary:** a `git` alias or a `sed` command can still run any program as the host user, with network
access. Run this suite only in a disposable container or virtual machine. In the
routing suite the first accepted `skill` or `workflow` call ends the session. [run.py](run.py) checks every session's
init event (build, model, no skills, no extra tools, no MCP server); a mismatch makes the row invalid, and an invalid row
makes the run INVALID. Raw transcripts go under `~/.agent-state/skills/benchmark-skill/skill-surface/`, outside the
repository.

Grading is by script ([grade.py](grade.py)), validated by [test_grade.py](test_grade.py) on known good, bad and
differently worded valid outputs, and by reading the pilot transcripts of every arm and the control. Reading them found
and fixed four grader faults before freezing: neighbour keys that demanded one particular neighbour skill (now: the pick
is none of the five changed entries), question-mark counting that failed correct asks, a write check blind to files
written through the shell, and file checks blind to work done in a git worktree (Opus follows the house rule and works
in `.claude/worktrees/`).

## Prefix cost, measured before any scored trial

[measure.py](measure.py) counts the input tokens of one fixed one-turn Opus 5.5 prompt under each arm's system prompt;
the differences are exact. These measured figures are the declared savings of the frozen plan.

| Change | Declared in the plan | Measured |
|---|---|---|
| 3 `disk-space` | about 8 | 9 saved |
| 4 `housekeeping` | about 7 | 9 saved |
| 5 `nights-watch` | about 6 | 8 saved |
| 6 `handoff` | about 5 | 7 saved |
| 7 `sdlc-workhorse` | about 26 | 46 saved |
| 3 to 7 together | about 52 | 79 saved |
| 1, arm B (fold) | +69 | +69 |
| 1, arm C (invoke-only fallback) | 70 saved | 70 saved |
| 2, arm B (fold) | +32 | +32 on `6a143b5`; the final text of `0343504` is about 7 tokens longer (estimate, not measured) |
| 2, arm C (invoke-only fallback) | 38 saved | 38 saved |

## The routing suite (changes 3 to 7)

- Arms: A is the listing of `fd7a04e`; B differs only in the five strings of commit `d4eccfa`; the control drops the
  five entries. `python3 surface.py diff route a b` prints the whole difference.
- Cases: 160 held-out requests in [cases/route-test.json](cases/route-test.json), written by separate Opus sessions
  ([author.py](author.py)) whose whole context was [AUTHORING.md](AUTHORING.md) and arm A's listing. They saw no arm B
  text, no development case and no result. Per entry: 16 should-load requests, at least half leaning on the cue the
  shortening removes, and 12 near-neighbour requests; plus 20 requests that need no skill. Keys are derived by script.
- Outcome: a should-load case (stratum `load`) passes when the first pick is the entry; a neighbour or no-skill case
  (stratum `avoid`) passes when the pick is none of the five. One run per case and arm, efficient design, mix 0.5/0.5.
- Decision, frozen in [experiment-route.json](experiment-route.json): margin 0.10, alpha 0.05, ceiling rate 0.90, looks
  at 0.4, 0.7 and 1.0, control on every case, seed 20261212, at least 160 cases.
- Per-entry gate ([score.py](score.py)): an entry whose should-load rate in B is below A's by more than the margin leaves
  the batch whatever the overall verdict, and is not re-tuned on these cases.
- Ladder: one suite, declared the last allowed. The claim is non-inferiority, which a suite at the ceiling can still
  establish (METHOD.md § Cap the rungs: an interval inside the margin there bounds the loss); IMPROVEMENT is not claimed.
- Production model: Opus 5.5 runs the same 160 cases as its own experiment
  ([experiment-route-opus.json](experiment-route-opus.json), one look). The plan first said a quarter of the cases, but
  sizing gave a quarter a 3.5% chance of a decision, so Opus takes the whole suite.

### Pilot (control and A only, development cases)

| Attempt | Model | Should-load, A | Should-load, control | Neighbour and none, A / control |
|---|---|---|---|---|
| 1 ([cases/route-dev.json](cases/route-dev.json)) | Sonnet 5.5 | 12/15 | 0/15 | 15/15 / 15/15 |
| 1 (subset) | Opus 5.5 | 12/15 | 0/15 | 4/4 / 4/4 |
| 2, workhorse only ([cases/route-dev2.json](cases/route-dev2.json)) | Sonnet 5.5 | 2/3 | 0/3 | none |
| 2, workhorse only | Opus 5.5 | 1/3 | 0/3 | none |

Every entry other than the workhorse loaded on every should-load request in A and never in the control. The workhorse
sat at the floor in attempt 1 (Sonnet 0/3, Opus 1/3): sessions route a request for an unattended full lifecycle to
`sdlc-old-fashioned` or `manager`, which dispatch the workhorse themselves. Attempt 2 asked for it as an unattended
workflow by what it does (Sonnet 2/3, Opus 1/3), and the held-out spec uses that wording for every workhorse request.
So change 7 is tested only on requests that ask for an unattended workflow; how often the workhorse is reached through
`sdlc-old-fashioned` is not measured. No session of the pilot was invalid.

### Sizing

`efficient.py plan` from the pilot rates (should-load A 0.93 Sonnet, 0.80 Opus; control 0; neighbour and none 0.99 in
both), intraclass correlation 0.3, no true effect, so the expected verdict is NO_MEANINGFUL_CHANGE. Inputs and outputs
are in [sizing/](sizing/).

| Cases | Sonnet, chance of the expected verdict | Opus (one look), chance |
|---|---|---|
| 40 | not run | 0.035 |
| 80 | 0.80 | 0.45 |
| 120 | 0.955 | 0.74 |
| 160 | 0.995 | 0.88 |

160 cases is above the 80 the Sonnet target needs, because the held-out requests lean on the removed cues and A's rate
there may sit below the pilot's, and it is the smallest count that gives Opus a better than 80% chance. Sessions:
Sonnet expected 344, at most 480 (about 8 USD at most); Opus 480 (about 16 USD).

### Scored results (2026-12-20)

After this run the owner accepted changes 3 to 6, which merged in #571. Change 7 was dropped; #574 takes its place.

[scored-results.json](scored-results.json) holds the scorer's reports and every row. 480 sessions per model, none invalid.

| Model | A | B | Control, effect of A over it | B minus A (interval of the scorer) | Frozen verdict |
|---|---|---|---|---|---|
| Sonnet 5.5, three looks | 0.887 | 0.956 | 0.388 | +0.069 (+0.019 to +0.118) | INCONCLUSIVE, the interval straddles the margin |
| Opus 5.5, one look | 0.825 | 0.894 | 0.325 | +0.069 (+0.011 to +0.127) | INCONCLUSIVE, the interval straddles the margin |

Each interval crosses the upper margin, +0.10, so a gain larger than "same behaviour" allows is not ruled out; a loss
larger than the margin is. No entry failed the per-entry
gate, and all 80 neighbour and no-skill requests passed in both arms on both models.

| Should-load requests passed | Sonnet, A / B | Opus, A / B |
|---|---|---|
| `disk-space` | 16 / 16 | 16 / 16 |
| `housekeeping` | 15 / 14 | 4 / 3 |
| `nights-watch` | 16 / 16 | 10 / 13 |
| `handoff` | 14 / 13 | 16 / 15 |
| `sdlc-workhorse` | 1 / 14 | 6 / 16 |

- The whole effect is change 7. Without the words "Dispatched by sdlc-old-fashioned", sessions start the workhorse
  directly. In A, Opus sent 10 of the 16 workhorse requests to `manager` or `sdlc-old-fashioned` instead, which is the
  entry the house rules name for a new lifecycle. The key counts that as a miss, so change 7 alters behaviour, and
  whether for the better is a question this suite does not answer.
- Post hoc, not a verdict: without the 28 workhorse cases, B minus A is -0.016 (-0.037 to +0.006) on Sonnet and
  +0.008 (-0.048 to +0.064) on Opus, inside the margin on both.
- Opus rarely loads `housekeeping` in either arm (4 and 3 of 16), so the suite says little about that entry on Opus.
- Departures: the runner was started with `env -i` and an allowlist (HOME, USER, LOGNAME, PATH, LANG, TERM), because
  `environment()` in run.py removes host variables only by prefix and would pass other secrets on. The first look was
  stopped after 21 sessions to check their cost and then resumed; no score was read before the look was complete.

### Scored-run command

Run from commit `0df02f8`: #567 later changed `efficient.py`, so `freeze.py check` fails on newer commits. It must pass (`run.py` refuses a test split otherwise). Run each look in
turn and score after it; stop when `score.py` reports every claim decided.

```bash
cd benchmarks/skill-surface
python3 freeze.py check
S=~/.agent-state/skills/benchmark-skill/skill-surface/scored-route-sonnet
for look in 1 2 3; do
  python3 run.py --experiment experiment-route.json --look $look --state "$S" --jobs 3 --cap-usd 12
  python3 score.py experiment-route.json "$S/rows.jsonl"   # stop once "stop" reads "all claims decided"
done
O=~/.agent-state/skills/benchmark-skill/skill-surface/scored-route-opus
python3 run.py --experiment experiment-route-opus.json --look 1 --state "$O" --jobs 3 --cap-usd 25
python3 score.py experiment-route-opus.json "$O/rows.jsonl"
```

Start `run.py` through `env -i` with an allowlist (HOME, USER, LOGNAME, PATH, LANG, TERM): it removes host secrets only by
name prefix (#560).

`run.py --dry-run` lists the sessions a command would start without starting any.

## Folds (changes 1 and 2)

Both claims are gains, so each needs arm A below the ceiling and the control below A by more than the margin on the
development cases before a held-out suite is worth writing (METHOD.md § Ceiling and floor effects). Neither got there.

| Suite | Attempt | Population | Model | A | Control |
|---|---|---|---|---|---|
| fold1 | 1 | single-rule tasks | Sonnet | 6/6 | 6/6 |
| fold1 | 2 | several rules, more files and distractions | Sonnet | 5/6 | 4/6 |
| fold1 | 2 | the same | Opus | 5/6 | 4/6 |
| fold2 | 1 | proceed, ask, "you decide" and batched-question requests | Sonnet | 6/6 | 6/6 |
| fold2 | 2 | open choices with a defensible default | Sonnet | 3/3 | 3/3 |
| fold2 | 3 | attempt 2 with its fixtures repaired | Sonnet | 5/5 | 4/5 |
| fold2 | 3 | the same | Opus | 5/5 | 5/5 |

Four development cases had faulty fixtures, found by reading the transcripts; they are listed in
[pilot.py](pilot.py) and left out of the rates above.

- fold1: in attempt 2, A and the control both failed the one orphan case (each left the module the change made unused),
  and the control's only other failure on each model was one added comment that states a reason ("DictReader stores
  surplus values under a None key"; "Reopen on every attempt so the file is read from the start"). The script counts
  any added comment as a violation, but both read as "why" comments, which arm B itself allows. Read that way, A and
  the control behave the same, so the sensitivity gate cannot pass and the verdict would be INCONCLUSIVE, "skill not
  visible". Judging what-versus-why needs a judge calibrated per [JUDGING.md](../../benchmark-skill/JUDGING.md), which
  this suite does not have.
- fold2: A made the right ask-or-proceed decision on every valid development case on both models, and the control
  missed one. With A at the ceiling, IMPROVEMENT is out of reach (METHOD.md § Verdict precedence, step 5), and the
  control sits within the margin of A.

### Haiku pilot (2026-12-23)

The same development cases on Haiku 5.5, medium effort, three trials, A and control only: 180 sessions, none invalid,
0.56 USD. Rows are in [haiku-pilot-results.json](haiku-pilot-results.json). Rates leave out the four faulty cases.

| Suite | Cases | A | Control |
|---|---|---|---|
| fold1 | attempt 1 | 18/18 | 17/18 |
| fold1 | attempt 2 | 11/18 | 9/18 |
| fold2 | attempts 1 to 3 | 38/42 | 38/42 |

- fold1: A added a flagged comment in 0 of 36 sessions, the control in 7 of 36. A's seven failures come from three cases:
  a duplicate helper, an unused file left behind and an extra helper. That is the only room a new wording has, on Haiku.
- fold2: A and the control pass equally often, so these cases cannot show the rule on any of the three models.

The owner dropped both changes: together they add about 100 tokens to every session with no measured benefit.

What would make the folds decidable: a population rebuilt from real past failures of these rules (the first rung of
METHOD.md's ladder: review findings and corrections recorded before this experiment), and a calibrated comment judge.
Under the repository rule, a change with no decisive verdict does not merge, so as the suites stand changes 1 and 2 are
blocked; their fallback arm C (a shortening) has the same sensitivity problem.

## Spend

[pilot-results.json](pilot-results.json) holds every pilot row, regraded with the frozen grader. Pilot and smoke
sessions 7.38 USD, prefix measurement 1.06 USD, held-out authoring 0.54 USD: 8.98 USD. The scored runs cost 7.52 USD
(Sonnet) and 14.04 USD (Opus), and the Haiku pilot 0.56 USD: 31.10 USD in all.

## Not measured

- Anything after the first pick in the routing suite: whether the loaded skill then does its job.
- The workhorse reached through `sdlc-old-fashioned` or `manager` rather than picked first.
- Skill bodies other than the five entries: every arm loads bodies from `fd7a04e`, so the body edits of changes 1 and
  2 (references and inline restatements) are not exercised.
- Listing entries of private repositories and of desktop, browser and connector skills, left out of the catalogue.
- Effort levels other than medium. The routing suite ran only on Sonnet 5.5 and Opus 5.5; the folds also on Haiku 5.5.

## Files

| File | Role |
|---|---|
| [frozen.json](frozen.json) | SHA-256 of every file that decides a routing score, `efficient.py` included; `python3 freeze.py check` |
| [make_dev.py](make_dev.py) | writes the development cases of every calibration attempt (written by the suite's builder, who had read arm B) |
| [author.py](author.py), [AUTHORING.md](AUTHORING.md) | the blind authoring of the held-out routing cases |
| [make_experiments.py](make_experiments.py) | writes the two frozen experiment files |
| [run.py](run.py), [score.py](score.py) | sessions, then the efficient-design verdict and the per-entry gate |
| [scored-results.json](scored-results.json) | the scored runs: reports and rows |
| [regrade.py](regrade.py), [pilot.py](pilot.py) | regrade development runs; compile `pilot-results.json` |
| [measure.py](measure.py) | prefix tokens per arm |
