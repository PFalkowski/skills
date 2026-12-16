# Benchmark for ticket 550: compact workspace-map index

Question: do routing questions get answered as accurately with a compact `AGENTS.md` index plus `MAP.md` as with the full index? Everything here is invented: 50 fake repos, 6 systems (three GitHub owners, one Azure DevOps project, one GitLab-style group, one Bitbucket workspace), 5 duplicate groups, one do-not-edit repo, 6 repos with no README.

Files: `fixture.sh` (builds the workspace), `cases.jsonl` (60 cases, the first 10 are `pilot:true`, 50 scored), `grade.py` (grader).

## Build the fixture and the index

```bash
BENCH=/tmp/claude-1000/s/700249411513/scratchpad/bench-550
ROOT=$(mktemp -d)
bash "$BENCH/fixture.sh" "$ROOT"
python3 -I <skill-dir>/workspace-map/scripts/build.py --root "$ROOT" --out "$ROOT-out" --write-root
```

`--out` keeps `MAP.md`, `INDEX.md` and `map.json` beside the root, so the build writes only inside `$ROOT` and `$ROOT-out`. `--write-root` adds the root `AGENTS.md` and `CLAUDE.md`. Arm A is the current build.py output; arm B is the new build.py run the same way. The fixture is deterministic: fixed commit dates, no network, global git config ignored. The generated files contain the absolute `$ROOT` path, so ask the subject to read `$ROOT/AGENTS.md` and `MAP.md` from that same path in both arms.

Facts the keys depend on (checked against the generated `MAP.md`): system sizes are northwind-labs 14, zephyr-works 9, orbit-team 9, harbor (Azure DevOps) 6, mossbank-dev 6, driftwood-co 4, local-only 2; pixel-forge has 3 checkouts, the other duplicate groups 2 (tallybook, harbor-api, telemetry-sink, shared-templates); only `shared-templates-live` is marked do not edit.

## Cases

Each line: `{id, pilot, category, question, expect, forbid}`. Categories: purpose, component, system, duplicate (which checkout to edit, counts, do not edit), absent (the answer is `NONE`). The answer format is fixed in each question (repo folder name, a number, or the system string). Scored: purpose 12, component 12, system 10, duplicate 10, absent 6. Some cases (newer commit date of a duplicate, no-README repos found by component) need `MAP.md`; the rest are answerable from the full index alone.

## Grade

Write one row per run: `{"id", "arm", "answer", "tokens", "turns"}` in `results.jsonl`. Several rows for one `(id, arm)` are trials, paired by order across the two arms.

```bash
python3 -I "$BENCH/grade.py" "$BENCH/cases.jsonl" results.jsonl            # the 50 scored cases
python3 -I "$BENCH/grade.py" "$BENCH/cases.jsonl" results.jsonl --pilot    # the 10 pilot cases
python3 -I "$BENCH/grade.py" "$BENCH/cases.jsonl" --selftest               # checks the keys against themselves
```

A case passes when one `expect` token appears in the answer and no `forbid` token does. Tokens match case-insensitively as whole tokens (a letter, digit, underscore or hyphen touching the match disqualifies it, so `shared-templates` does not match `shared-templates-live`); `NONE` matches only in upper case. The output gives per-arm passes by category, mean tokens and turns, and the paired counts (both pass, both fail, only A, only B) with the case ids that differ.
