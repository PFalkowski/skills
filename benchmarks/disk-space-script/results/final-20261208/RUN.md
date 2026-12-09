# Scored run final-20261208 (original to a)

Date: 2026-12-08, started 12:18, report written 14:03 (local time). Run at commit 60e566f199d5e344b8cb575dda17a958a05c77a8
(`manifest.json` records it, with the frozen-file and grader hashes). Claude Code 2.1.337 in every one of the 413 sessions
(`manifest.json`, and `claude_code_version` in each transcript). Arms pinned in `manifest.json`: `original` is 1a48a61, `a` is 81a0be5, the
control has no skill. In `rows-*.jsonl` arm "0" is `original` and arm "1" is `a` (`grades-*.jsonl` name the arms `original`, `a` and `control`); the report's `a_rate` is the
rate of `original` and its `b_rate` is the rate of `a`.

Commands (from the README, "Run it" and "Amendment: original to a is the deciding comparison", run from the repository root):

    python3 benchmarks/disk-space-script/cases.py check
    python3 benchmarks/disk-space-script/grade.py --self-test
    python3 benchmarks/disk-space-script/keyaudit.py
    python3 benchmarks/disk-space-script/design.py check
    python3 benchmarks/disk-space-script/freeze.py check
    python3 benchmarks/disk-space-script/efficient_run.py --run-id final-20261208 --designs sonnet opus --jobs 3 --max-usd 40 --max-sessions 600

The log (`final-20261208.log`) holds the dry-run line (413 sessions planned, ledger empty) and the printed report. It does not record the
flags or an exit code. The runner returns 0 whenever it writes `report.json`, and the verdict is in the report. The CLI exit code of
every session is 0 (in the transcripts' `*.meta.json`). One Sonnet and one Opus session each have `fixture_changed` true in their meta
files; those sessions are in the rows as graded by the frozen grader.

Outcome, copied from `report.json` (both models INCONCLUSIVE, reason "skill not visible"):

| Model | Cases | Looks | Sessions | `original` | `a` | Effect original to a | Interval | Sensitivity at last look | Sensitivity lower bound |
|---|---|---|---|---|---|---|---|---|---|
| Sonnet | 108 | 3 (43, 76, 108) | 268 | 0.389 | 0.676 | +0.287 | [0.1747, 0.3994] | 0.2153 | 0.0322 |
| Opus | 54 | 1 | 145 | 0.293 | 0.516 | +0.2231 | [0.0695, 0.3767] | 0.0463 | -0.1857 |

Both effect intervals lie above the margin 0.05. The sensitivity gate (a one-sided lower bound of `a` minus the control must clear the
margin) blocked IMPROVEMENT on both models: 0.0322 on Sonnet, -0.1857 on Opus. Earlier Sonnet looks: look 1 (43 cases) effect 0.1858
[-0.1352, 0.5069]; look 2 (76 cases) effect 0.2625 [0.101, 0.4239], sensitivity 0.1349, lower bound -0.1204.

Spend: the ledger (`disk-space-original-to-a.ledger.jsonl`, key `final-20261208`) holds 413 sessions and 22.2779 US dollars (report: 22.28).

Privacy check: no file here held a home folder, a user name or another repository's name, so no path was rewritten. The data files are byte for
byte the files in the state folder.

Not committed: the 413 session transcripts, prompts and stderr files (`transcripts/`). They are kept at
`~/.agent-state/skills/benchmark-skill/disk-space-script/final-20261208/transcripts/`, with the ledger and the pilot rows beside it.
Nobody may re-score, re-grade or re-draw these rows.
