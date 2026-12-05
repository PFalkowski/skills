#!/usr/bin/env python3
"""Have a fresh `claude -p` session write cases for the cells of one split, one batch at a time.

  python3 author.py --state DIR --split dev --model claude-opus-5-5 [--batch 7]

The author sees AUTHORING.md, arm A's text (the old reference file) and its cells, and nothing else:
no arm B text, no plan.json, no earlier outputs. A case whose key or examples fail the grader is sent
back to a new session with the faults named, up to twice. Cases land in cases/<split>/<id>.json.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import grade  # noqa: E402
import run  # noqa: E402

SYSTEM = "You write test cases for an evaluation. Reply with the single fenced JSON block asked for and nothing else."


def ask(prompt, model, state):
    run.FLAGS[-1] = SYSTEM
    record = run.call(model, prompt, run.neutral_cwd(state))
    if not record["valid"]:
        sys.exit(f"author call failed: {record.get('why')} {record.get('stderr')}")
    return record["output"]


def parse_cases(text):
    import re
    blocks = re.findall(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    for block in reversed(blocks):
        try:
            value = json.loads(block)
        except json.JSONDecodeError:
            continue
        if isinstance(value, list):
            return value
    return None


def faults(case, cell):
    problems = grade.validate_case(case) if all(f in case for f in ("id", "cluster", "split", "family", "critical", "kind", "situation", "key", "examples")) else ["missing fields"]
    for field in ("id", "split", "family", "subkind", "kind", "critical"):
        if case.get(field) != cell[field]:
            problems.append(f"{field} must be {cell[field]!r}")
    if case.get("cluster") != cell["id"]:
        problems.append("cluster must equal id")
    if not problems:
        problems += grade.check_examples(case)
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--split", required=True)
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--batch", type=int, default=7)
    parser.add_argument("--only", nargs="*")
    o = parser.parse_args()
    state = o.state.expanduser().resolve()
    cells = json.loads((HERE / "cells" / f"{o.split}.json").read_text(encoding="utf-8"))
    if o.only:
        cells = [c for c in cells if c["id"] in o.only]
    spec = (HERE / "AUTHORING.md").read_text(encoding="utf-8")
    reference = (state / "arms" / "a.md").read_text(encoding="utf-8")
    out_dir = HERE / "cases" / o.split
    out_dir.mkdir(parents=True, exist_ok=True)
    for start in range(0, len(cells), o.batch):
        batch = [c for c in cells[start:start + o.batch] if not (out_dir / f"{c['id']}.json").exists()]
        pending, note = batch, ""
        for attempt in range(3):
            if not pending:
                break
            prompt = (f"{spec}\n\n# The reference file as it is now\n\n<reference>\n{reference}\n</reference>\n\n"
                      f"# Your cells\n\n```json\n{json.dumps(pending, indent=1)}\n```\n{note}\nWrite the cases now.")
            cases = parse_cases(ask(prompt, o.model, state)) or []
            by_id = {c.get("id"): c for c in cases if isinstance(c, dict)}
            failed, notes = [], []
            for cell in pending:
                case = by_id.get(cell["id"])
                problems = faults(case, cell) if case else ["no case returned"]
                if problems:
                    failed.append(cell)
                    notes.append(f"- {cell['id']}: {'; '.join(problems)}")
                else:
                    (out_dir / f"{cell['id']}.json").write_text(json.dumps(case, indent=1) + "\n", encoding="utf-8")
            pending = failed
            note = ("\nA previous attempt for these cells failed the grader's checks; write them again, fixing each fault:\n" + "\n".join(notes) + "\n") if failed else ""
            print(f"batch {start}: attempt {attempt + 1}, {len(failed)} failed", flush=True)
        if pending:
            print("unresolved:", [c["id"] for c in pending])


if __name__ == "__main__":
    main()
