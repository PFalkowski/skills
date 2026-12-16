# Benchmark: compact workspace-map index

Claim: the compact root index (no component lines, purposes cut to 80 characters, no "no purpose found" text, one purpose per duplicate group) plus `MAP.md` answers routing questions as accurately as the full index plus `MAP.md`, at fewer tokens per turn.

Arm A is the index from `origin/main`'s `build.py` (commit 490c2f4). Arm B is the index from this branch's `build.py`. Arm C (development control, feeds the sensitivity gate only) has no index. `MAP.md` is the same file in every arm. `FIXTURE-README.md` describes the invented fixture (50 repos), `cases.jsonl` the 60 frozen cases (10 pilot, 50 scored), `grade.py` the scripted grader. The fixture, cases, keys and grader were written by another agent and are copied unchanged.

## Frozen before the scored run

- Subject: `claude -p --model sonnet`, one run per case and arm, from the fixture root, tools Read, Grep and Glob only.
- Primary endpoint: pass rate over the 50 scored cases, one cluster per case, strata by category. Design: `experiment.json`, scored by `benchmark-skill/scripts/efficient.py analyze` with a single look.
- Margin 0.10, alpha 0.05, ceiling rate 0.90, quality floor 0.8, `min_clusters` 50, rung cap 2 runs of this suite (the second only after a format revision made once, on the same cases).
- Declared saving: arm B's index is at least 25 percent smaller in bytes on the fixture and at least 25 percent fewer tokens per turn on a real workspace.
- Population: routing questions over this one invented fixture, in the category mix of `cases.jsonl`. Nothing here speaks for other workspaces.

## Run

```bash
S=<scratch dir>; FX=$S/fx; AR=$S/arms; mkdir -p $FX/root $AR
bash benchmarks/workspace-map-index/fixture.sh $FX/root
git show origin/main:workspace-map/scripts/build.py > $S/build_main.py
for arm in A B; do
  f=$S/build_main.py; [ $arm = B ] && f=workspace-map/scripts/build.py
  python3 -I $f --root $FX/root --out $FX/root-out --write-root
  cp $FX/root/AGENTS.md $AR/index_$arm.md; rm $FX/root/AGENTS.md $FX/root/CLAUDE.md
done
python3 benchmarks/workspace-map-index/run.py --run-dir $FX --arms-dir $AR --arms A,B,C --scored --workers 2 --out $S/scored.jsonl
python3 -I benchmarks/workspace-map-index/grade.py benchmarks/workspace-map-index/cases.jsonl $S/scored.jsonl
python3 benchmarks/workspace-map-index/rows.py benchmarks/workspace-map-index/cases.jsonl $S/scored.jsonl > $S/rows.jsonl
python3 benchmark-skill/scripts/efficient.py analyze benchmarks/workspace-map-index/experiment.json $S/rows.jsonl
```

`run.py` runs each subject as `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 claude -p "<question>" --model sonnet --output-format json --append-system-prompt-file <arm index> --strict-mcp-config --mcp-config '{"mcpServers":{}}' --disable-slash-commands --allowedTools Read,Grep,Glob`, with at most two running at once. Tokens are input plus cache-creation plus cache-read tokens of the whole run.

## Revision B2 (declared before its run)

The first run of arm B gave INCONCLUSIVE (see Results). Arm B cost an extra turn on component questions, which the compact index cannot answer by itself. The one allowed revision, B2, adds a short component hint to each repo line: the last path segment of up to three main components (not tests, docs or unknown), such as `(Drift.Api, web)`, none for a repo that is one component at its root. Arm B2 is run on the same 50 frozen scored cases, one run each, against the arm A and control runs of the first run (arm A's text and the cases are unchanged, so those scores stand). The cases, keys and grader are untouched.
