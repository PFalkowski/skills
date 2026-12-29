# four-horsemen-of-slopocalypse vs sdlc-old-fashioned vs no skill

A small, descriptive benchmark: on six load-bearing Python changes with a complete written spec
and hidden tests, does a Sonnet session pass more hidden tests when it follows
`four-horsemen-of-slopocalypse` or `sdlc-old-fashioned` than with no skill, and at what cost?
The decision rule was frozen in [plan.json](plan.json) before the test split ran.

## Verdict

**INCONCLUSIVE on all three claims.** The no-skill control passed all six test cases, so the suite
is at its ceiling and neither skill had room to show a gain. What the run does show is cost: on
these tasks both skills cost far more for the same or a worse result.

| arm | cases passed | tests passed | cost, 6 cases | mean wall time | subagents |
|---|---|---|---|---|---|
| control (no skill) | 6/6 | 100% | $0.46 | 28 s | 0 |
| sdlc-old-fashioned | 6/6 | 100% | $6.32 | 7.6 min | 24 |
| four-horsemen-of-slopocalypse | 5/6 | 85% | $11.54 | 16.4 min | 55 |

| claim | B wins | B losses | paired difference | verdict |
|---|---|---|---|---|
| C1 horsemen vs control | 0 | 1 | −0.17 | INCONCLUSIVE (ceiling) |
| C2 sdlc vs control | 0 | 0 | 0 | INCONCLUSIVE (ceiling) |
| C3 horsemen vs sdlc | 0 | 1 | −0.17 | INCONCLUSIVE (underpowered) |

- **Non-discriminating** (every arm passed): t1, t3, t4, t5, t6. **Failed by every arm:** none.
  **Passed by only one arm:** none.
- **The one loss**, horsemen on `t2-token-bucket`, is an orchestration failure, not wrong code. The
  Marshal started its Phase 3 reviewers in the background and ended its turn to wait for them
  ("Both Phase 3 reviewers are running … I'll continue when they report"). In a headless
  `claude -p` session, ending the turn ends the session, so the work stayed unmerged on a worktree
  branch and `main` kept the starter stub. Graded for diagnosis only, that branch head passes all
  24 tests. Under the frozen rule (the finished change must be checked out) it is a fail.
- Pilot (dev split, `d1-money-split`, `d2-safe-join`): all three arms passed both; control $0.14,
  sdlc $1.02, horsemen $3.48 in total.

## Design

- **Arms.** Every session is `claude -p --safe-mode --model claude-sonnet-5-5` with tools Bash,
  Read, Edit, Write, Glob, Grep and Agent, in a fresh git repository holding only the case's starter.
  A skill arm appends its `SKILL.md` to the system prompt and gets a read-only snapshot of this repo
  at `36c316b` (`--add-dir`) so its links resolve; the sdlc arm's snapshot omits
  four-horsemen-of-slopocalypse. The task footer requires `model: "sonnet"` on every Agent call;
  every recorded call complied. `CLAUDE_AUTONOMY=autonomous` for every arm.
- **Cases.** Eight standard-library Python projects ([AUTHORING.md](AUTHORING.md)): money
  allocation, path traversal, semver ranges, a token bucket, a record migration, room booking, a
  CSV line parser, invoice tax. Each README is the full spec; visible tests cover part of it and
  hidden tests (22–32 per case) the rest. Each case was validated before freezing: the starter fails
  the hidden tests, and the reference passes them in each of three runs.
- **Grading** ([grade.py](grade.py)): discard the workspace's tests, restore the visible ones, copy
  in the hidden ones, run `unittest` in a scrubbed temporary copy. Pass means every test ran and
  passed. A transcript that touched the case folder would count as contaminated; none did.
- **Decision** ([score.py](score.py)): paired by case, exact sign test, margin 0.2, ceiling 0.8.
  With six cases only a 6–0 split could be decisive, so the suite was sized as descriptive.

## Reproduce

```bash
python3 benchmarks/four-horsemen-vs-sdlc/run.py --run pilot-1 --cases d1-money-split,d2-safe-join
python3 benchmarks/four-horsemen-vs-sdlc/run.py --run test-1 \
  --cases t1-semver-range,t2-token-bucket,t3-record-migration,t4-room-booking,t5-csv-line,t6-invoice-tax
python3 benchmarks/four-horsemen-vs-sdlc/score.py ~/.agent-state/skills/benchmark-skill/four-horsemen-vs-sdlc/runs/test-1
```

Raw transcripts, grades and the manifest live under
`~/.agent-state/skills/benchmark-skill/four-horsemen-vs-sdlc/`, outside the repository. Two test
cells (`t3` horsemen, `t6` sdlc) were rebuilt with `--finalize` from their saved transcripts after
the runner crashed while parsing a `permission_denied` event; both sessions had finished, and no
session was rerun. The case folder was named `cases/` during the runs and renamed `fixtures/`
afterwards, so the repository's test-coverage check treats the starters' tests as sample projects;
the contamination check at run time matched the old path.

## Not measured, and known weaknesses

- One trial per cell, one rung, six test cases: no repeatability and no power.
- Only tasks with a complete written spec. Independent tests and adversarial review should matter
  most when the spec is incomplete or the change spans files in a real repository; this suite does
  not test that. A harder rung would be built from real fix commits in a repository, per
  `benchmark-skill`'s JUDGING.md.
- Only Sonnet, for the session and every subagent; production runs these skills' adversarial
  phases on a stronger model.
- No Workflow tool, so neither skill's Workflow mode ran.
- Every cell's repository was named `project`, so sessions running in parallel shared one state
  slug under `~/.agent-state/`. Run IDs did not collide here; a rerun should name each repo uniquely.
- The `t2` thread-safety hidden tests do not catch a lock-free implementation (found by its author).
