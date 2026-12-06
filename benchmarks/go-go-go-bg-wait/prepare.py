#!/usr/bin/env python3
"""Snapshot arm A (go-go-go/SKILL.md before PR 459) and arm B (the merged text) from git into the state folder.

  python3 prepare.py --state <state>
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, type=Path)
    args = ap.parse_args()
    manifest = {}
    for arm, rev in (("a", PLAN["arm_a_commit"]), ("b", PLAN["arm_b_commit"])):
        sha = git("rev-parse", rev).decode().strip()
        data = git("show", f"{sha}:go-go-go/SKILL.md")
        target = args.state / "arms" / arm / "SKILL.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        manifest[arm] = {"commit": sha, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        print(arm, sha[:10], len(data), "bytes")
    (args.state / "arms.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
