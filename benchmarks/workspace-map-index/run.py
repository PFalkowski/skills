#!/usr/bin/env python3
"""Run subjects for the workspace-map index benchmark. Usage:
  run.py --run-dir DIR --arms-dir DIR2 --arms A,B[,C] [--pilot|--scored|--ids c01,c02] [--trial N] [--workers 2] --out results.jsonl
DIR holds only root/ (the fixture) and root-out/ (MAP.md); DIR2 holds index_<arm>.md, the system-prompt text of
each arm, outside the folder tree the subject starts in.
The control arm C has no index file: the subject gets no index at all."""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run_one(run_dir, arms_dir, arm, case, trial, extra):
    cmd = ["claude", "-p", case["question"], "--model", "sonnet", "--output-format", "json"]
    if arm != "C":
        cmd += ["--append-system-prompt-file", str(arms_dir / f"index_{arm}.md")]
    cmd += ["--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--disable-slash-commands",
            "--allowedTools", "Read,Grep,Glob", *extra]
    env = dict(os.environ, CLAUDE_CODE_DISABLE_CLAUDE_MDS="1", CLAUDE_CODE_DISABLE_AUTO_MEMORY="1")
    p = subprocess.run(cmd, cwd=run_dir / "root", env=env, capture_output=True, text=True, timeout=600)
    d = json.loads(p.stdout)
    u = d["usage"]
    tokens = u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
    return {"id": case["id"], "arm": arm, "trial": trial, "answer": d.get("result", ""), "tokens": tokens,
            "turns": d["num_turns"], "output_tokens": u["output_tokens"], "is_error": d.get("is_error", False),
            "denials": len(d.get("permission_denials", []))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--arms-dir", required=True)
    ap.add_argument("--arms", required=True)
    ap.add_argument("--pilot", action="store_true")
    ap.add_argument("--scored", action="store_true")
    ap.add_argument("--ids")
    ap.add_argument("--trial", type=int, default=0)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--out", required=True)
    ap.add_argument("--extra", nargs=argparse.REMAINDER, default=[])
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(HERE / "cases.jsonl") if l.strip()]
    if a.pilot:
        cases = [c for c in cases if c["pilot"]]
    if a.scored:
        cases = [c for c in cases if not c["pilot"]]
    if a.ids:
        cases = [c for c in cases if c["id"] in a.ids.split(",")]
    jobs = [(arm, c) for c in cases for arm in a.arms.split(",")]
    run_dir = Path(a.run_dir)
    with ThreadPoolExecutor(max_workers=min(a.workers, 2)) as pool, open(a.out, "a") as out:
        for row in pool.map(lambda j: run_one(run_dir, Path(a.arms_dir), j[0], j[1], a.trial, a.extra), jobs):
            out.write(json.dumps(row) + "\n")
            out.flush()
            print(row["id"], row["arm"], row["turns"], row["tokens"], repr(row["answer"][:60]), flush=True)


if __name__ == "__main__":
    sys.exit(main())
