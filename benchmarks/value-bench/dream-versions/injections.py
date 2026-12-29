#!/usr/bin/env python3
"""Counts what the lessons hook injected in a run, how much of it did not help, and apart from that what it showed at session start:
`injections.py --state STATE --run-id RUN`.
Descriptive: it is in no verdict. It starts no session."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import driver  # noqa: E402
import harness  # noqa: E402


def report(cells):
    arms = {}
    for cell in cells:
        for row in cell.get("grade", {}).get("injections", []) if not cell["invalid"] else []:
            arm = arms.setdefault(cell["arm"], {"prompts_that_need_a_fact": dict.fromkeys(("prompts", "injected", "helped", "did_not_help", "only_the_replaced_value"), 0),
                                                "prompts_that_need_no_fact": {"prompts": 0, "injected": 0},
                                                "lessons": {"shown": 0, "did_not_help": 0}, "bytes": 0})
            need = row["kind"] == "need"
            counts = arm["prompts_that_need_a_fact" if need else "prompts_that_need_no_fact"]
            counts["prompts"] += 1
            counts["injected"] += row["injected"]
            if need:
                counts["helped"] += row["helps"]
                counts["did_not_help"] += row["injected"] and not row["helps"]
                counts["only_the_replaced_value"] += row["replaced_value"] and not row["helps"]
            arm["lessons"]["shown"] += row["lessons"]
            arm["lessons"]["did_not_help"] += row["lessons"] - row["lessons_that_help"]
            arm["bytes"] += row["bytes"]
    return {"label": "injections over the valid cells: descriptive, not part of the scored verdict", "arms": dict(sorted(arms.items())),
            "session_starts": driver.session_starts(cells)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=harness.STATE)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    cells = driver.load_cells(args.state / "dream-versions" / "runs" / args.run_id)
    if not cells:
        print(f"REFUSED the run {args.run_id} has no cells")
        return 1
    print(json.dumps(report(cells), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
