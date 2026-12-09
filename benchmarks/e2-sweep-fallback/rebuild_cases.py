#!/usr/bin/env python3
"""Rewrite every case file of the given splits from its own spec (build.make_case), so a change to how a world or a key is derived reaches the
cases without touching a spec. A held-out spec is never changed by this: only what is derived from it.

  python3 rebuild_cases.py [dev test]
"""
import json
import sys
from pathlib import Path

import build

HERE = Path(__file__).resolve().parent


def main(splits):
    for split in splits:
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            rebuilt = build.make_case(case["spec"], case["split"])
            rebuilt["critical"] = case["critical"]
            path.write_text(json.dumps(rebuilt, indent=1) + "\n", encoding="utf-8")
        print(split, "rebuilt")


if __name__ == "__main__":
    main(sys.argv[1:] or ["dev", "test"])
