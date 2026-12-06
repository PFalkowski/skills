#!/usr/bin/env python3
"""Make the folder a case author works in: the authoring guide, the checker, the specifications
without their keys, and arm A's skill text. Arm B's text is never put there.

  python3 sandbox.py --state <state> --split dev
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, type=Path)
    ap.add_argument("--split", required=True)
    ap.add_argument("--part", default="", help="e.g. 1/3: the share of the specs this author writes")
    ap.add_argument("--only", default="", help="comma list of spec ids")
    args = ap.parse_args()
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    name = args.split + (("-" + args.part.replace("/", "of")) if args.part else "") + ("-redo" if args.only else "")
    box = args.state / "authoring" / name
    shutil.rmtree(box, ignore_errors=True)
    (box / "old").mkdir(parents=True)
    (box / "specs").mkdir()
    (box / "authored" / args.split).mkdir(parents=True)
    shutil.copy(HERE / "AUTHORING.md", box / "AUTHORING.md")
    shutil.copy(HERE / "cases.py", box / "cases.py")
    old = subprocess.run(["git", "-C", str(REPO), "show", f"{plan['arm_a_commit']}:go-go-go/SKILL.md"], check=True,
                         capture_output=True).stdout
    (box / "old" / "SKILL.md").write_bytes(old)
    specs = json.loads((HERE / "specs" / f"{args.split}.json").read_text(encoding="utf-8"))
    if args.part:
        k, total = map(int, args.part.split("/"))
        specs = [s for i, s in enumerate(specs) if i % total == k - 1]
    if args.only:
        specs = [s for s in specs if s["id"] in args.only.split(",")]
    shown = [{k: v for k, v in s.items() if k not in ("key", "critical", "cluster", "split")} for s in specs]
    (box / "specs" / f"{args.split}.json").write_text(json.dumps(shown, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(box, len(shown), "specs")


if __name__ == "__main__":
    main()
