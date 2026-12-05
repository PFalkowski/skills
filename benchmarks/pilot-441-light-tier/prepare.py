#!/usr/bin/env python3
"""Snapshot arm A (the text before PR 448) and arm B (the merged text) from git into the state folder.

Prints only file names and sizes. The text of arm B is data for the subjects; the person who designs
or edits the benchmark does not read it.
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
        files = []
        for rel in PLAN["arm_files"]:
            data = git("show", f"{sha}:{rel}")
            target = args.state / "arms" / arm / Path(rel).relative_to("sdlc-old-fashioned")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            files.append({"path": str(Path(rel).relative_to("sdlc-old-fashioned")), "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
        manifest[arm] = {"commit": sha, "files": files}
        print(arm, sha[:10], [(f["path"], f["bytes"]) for f in files])
    (args.state / "arms.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
