# Benchmark: compact workspace-map index

Claim: the compact root index (no component lines, purposes cut to 80 characters, no "no purpose found" text, one purpose per duplicate group) plus `MAP.md` answers routing questions as accurately as the full index plus `MAP.md`, at fewer tokens per turn.

Arm A is the index from `build.py` at commit 490c2f4, the tip of `main` when this PR was opened. Arm B is the index from `build.py` at commit 1529d00, the first compact format. Arm B2 (see Revision B2) is the index from `build.py` at commit 7dfe514, which is also this branch's output on the fixture. Arm C (development control, feeds the sensitivity gate only) has no index. `MAP.md` is the same file in every arm. `FIXTURE-README.md` describes the invented fixture (50 repos), `cases.jsonl` the 60 frozen cases (10 pilot, 50 scored), `grade.py` the scripted grader. The fixture, cases, keys and grader were written by another agent and are copied unchanged.

## Frozen before the scored run

- Subject: `claude -p --model sonnet`, one run per case and arm, from the fixture root, tools Read, Grep and Glob only.
- Primary endpoint: pass rate over the 50 scored cases, one cluster per case, strata by category. Design: `experiment.json`, scored by `benchmark-skill/scripts/efficient.py analyze` with a single look.
- Margin 0.10, alpha 0.05, ceiling rate 0.90, quality floor 0.8, `min_clusters` 50, rung cap 2 runs of this suite (the second only after a format revision made once, on the same cases).
- Declared saving: arm B's index is at least 25 percent smaller in bytes on the fixture and at least 25 percent fewer tokens per turn on a real workspace.
- Population: routing questions over this one invented fixture, in the category mix of `cases.jsonl`. Nothing here speaks for other workspaces.

## Run

```bash
S=$(mktemp -d); FX="$S/fx"; AR="$S/arms"; mkdir -p "$FX/root" "$AR"
bash benchmarks/workspace-map-index/fixture.sh "$FX/root"
git fetch origin refs/pull/556/head   # commits 1529d00 and 7dfe514 exist only on this PR
git show 490c2f4:workspace-map/scripts/build.py > "$S/build_A.py"
git show 1529d00:workspace-map/scripts/build.py > "$S/build_B.py"
git show 7dfe514:workspace-map/scripts/build.py > "$S/build_B2.py"
for arm in A B B2; do
  python3 -I "$S/build_$arm.py" --root "$FX/root" --out "$FX/root-out" --write-root
  cp "$FX/root/AGENTS.md" "$AR/index_$arm.md"
  rm "${FX:?}/root/AGENTS.md" "${FX:?}/root/CLAUDE.md"
done
python3 benchmarks/workspace-map-index/run.py --run-dir "$FX" --arms-dir "$AR" --arms A,B,B2,C --scored --workers 2 --out "$S/scored.jsonl"
python3 -I benchmarks/workspace-map-index/grade.py benchmarks/workspace-map-index/cases.jsonl "$S/scored.jsonl"
python3 benchmarks/workspace-map-index/rows.py benchmarks/workspace-map-index/cases.jsonl "$S/scored.jsonl" B > "$S/rows.jsonl"   # B2 against A: pass B2 as the last argument
python3 benchmark-skill/scripts/efficient.py analyze benchmarks/workspace-map-index/experiment.json "$S/rows.jsonl"
```

`run.py` runs each subject as `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude -p "<question>" --model sonnet --output-format json --append-system-prompt-file <arm index> --strict-mcp-config --mcp-config '{"mcpServers":{}}' --disable-slash-commands --allowedTools Read,Grep,Glob`, with at most two running at once. Tokens are input plus cache-creation plus cache-read tokens of the whole run.

## Revision B2 (declared before its run)

The first run of arm B gave INCONCLUSIVE (see Results). Arm B cost an extra turn on component questions, which the compact index cannot answer by itself. The one allowed revision, B2, adds a short component hint to each repo line: the last path segment of up to three main components (not tests, docs or unknown), such as `(Drift.Api, web)`, none for a repo that is one component at its root. Arm B2 is run on the same 50 frozen scored cases, one run each, against the arm A and control runs of the first run (arm A's text and the cases are unchanged, so those scores stand). The cases, keys and grader are untouched.

After the results, a review found two defects in the index code (a duplicate's purpose hidden when it differs from its twin's, and a text of exactly 80 characters cut short). Both are fixed on this branch with tests. The fixed `build.py` writes the same fixture index as 7dfe514 byte for byte (checked by diff), so the B2 scores stand.

## Results

Sonnet subjects, 50 scored cases, one run each, verdicts by `efficient.py analyze` (single look, margin 0.10, alpha 0.05).

| Arm | Passes | Mean tokens per answer | Mean turns |
|---|---|---|---|
| A, full index | 48/50 | 43,556 | 1.52 |
| B, compact index | 49/50 | 48,402 | 1.74 |
| B2, compact index with component hints | 47/50 | 46,011 | 1.64 |
| C, no index | 47/50 | 118,162 | 4.66 |

- B against A: only B passed 1 case (c32), only A passed none, both failed 1. Effect +0.02, interval [-0.053, +0.093]. Verdict INCONCLUSIVE, reason "skill not visible".
- B2 against A (the one allowed revision): only A passed 2 cases (c39, c41), only B2 passed 1 (c36), both failed 1. Effect -0.02, interval [-0.103, +0.063]. Verdict INCONCLUSIVE, reason "skill not visible".
- The sensitivity gate (METHOD.md step 7) fails in both runs: arm A passes 0.96 and the no-index control 0.94, a gap of 0.02 against a margin of 0.10. The control can grep the fixture, so these routing questions do not need an index to be answered. A's rate is also above the 0.90 ceiling rate. This suite cannot show that the index helps accuracy, so it cannot certify that shrinking it keeps that help. The rung cap (2 runs) is used up.
- Cost: on the fixture the compact index spares tokens on duplicate and absent questions and costs an extra turn on component and system questions. Mean tokens per answer are 5.6 percent higher for B2 than for A. Index size on the fixture: A 6,921 bytes, B 4,718, B2 5,255 (24.1 percent smaller, short of the declared 25 percent).
- Real workspace (73 repos): the root index went from 16,595 to 9,513 bytes before the duplicate-purpose fix; the fix prints purposes that were hidden and adds 142 bytes (INDEX.md 8,949 to 9,091 on the same workspace), so 9,655 bytes now. A `claude -p "reply with exactly: ok"` run, measured twice, reads 33,196 tokens with the old index and 30,310 with the new one, so 2,886 fewer input tokens per turn (8.7 percent of a run's input); the two runs of each index matched exactly. The token figures were measured before the fix and not re-measured; the saving is a little smaller now.

Not measured: Opus subjects (the owner limited this run to Sonnet), Haiku, other workspaces, trial-to-trial variance (one run per case and arm), and any suite on which the no-index control fails.
