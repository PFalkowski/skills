#!/usr/bin/env python3
"""Snapshot the three arms from git into <state>/arms and record their hashes.

  python3 prepare.py --state <state> --b-ref <commit-or-branch>      # arms a, b and control
  python3 prepare.py --state <state>                                  # arms a and control only (pilots)
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import rse

HEADING = "# Changing a skill"


def git_show(ref, path):
    return subprocess.run(["git", "-C", str(rse.REPO), "show", f"{ref}:{path}"], check=True, capture_output=True, text=True).stdout


def sections(claude_md):
    """(preamble, section): the text before the heading, without @imports, and the heading's own section."""
    head, _, rest = claude_md.partition(HEADING)
    if not rest:
        raise SystemExit(f"CLAUDE.md has no '{HEADING}' section")
    body = HEADING + rest
    section = re.split(r"\n# (?!#)", body, maxsplit=1)[0].rstrip() + "\n"
    preamble = "".join(l + "\n" for l in head.splitlines() if not l.startswith("@")).strip() + "\n"
    return preamble, section


def write_arm(state, name, ref, with_skill):
    folder = state / "arms" / name
    folder.mkdir(parents=True, exist_ok=True)
    preamble, section = sections(git_show(ref, "CLAUDE.md"))
    (folder / "skills_claude.md").write_text(preamble + ("\n" + section if with_skill else ""), encoding="utf-8")
    (folder / "other_claude.md").write_text((rse.HERE / "shared" / "other-CLAUDE.md").read_text(encoding="utf-8"), encoding="utf-8")
    if with_skill:
        (folder / "evolve-skill.md").write_text(git_show(ref, "evolve-skill/SKILL.md"), encoding="utf-8")
    old = json.loads((rse.HERE / "arms.json").read_text(encoding="utf-8"))["old_ref"]
    for doc in rse.BENCH_DOCS:
        target = folder / "benchmark-skill" / doc
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(git_show(old, f"benchmark-skill/{doc}"), encoding="utf-8")
    return {p.relative_to(folder).as_posix(): rse.sha256(p.read_bytes()) for p in sorted(folder.rglob("*")) if p.is_file()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--b-ref")
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    old = json.loads((rse.HERE / "arms.json").read_text(encoding="utf-8"))["old_ref"]
    record = {"old_ref": old, "a": write_arm(state, "a", old, True), "control": write_arm(state, "control", old, False)}
    if options.b_ref:
        sha = subprocess.run(["git", "-C", str(rse.REPO), "rev-parse", options.b_ref], check=True, capture_output=True, text=True).stdout.strip()
        record["b_ref"] = sha
        record["b"] = write_arm(state, "b", sha, True)
    (state / "arms.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(json.dumps({k: (v if isinstance(v, str) else len(v)) for k, v in record.items()}))


if __name__ == "__main__":
    main()
