#!/usr/bin/env python3
"""Have fresh Claude sessions write the held-out cases from AUTHORING.md, the old skill text and the assignments.
The author never sees the key or the new text. The cases are validated by script; nothing is printed but counts."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEUTRAL = Path("/tmp/claude-1000/neutral")
sys.path.insert(0, str(HERE))
import prompts  # noqa: E402
import validate  # noqa: E402


def author_prompt(state, surface, batch):
    old = "\n".join(f"=== {p} ===\n{(state / 'arms' / 'a' / p).read_text(encoding='utf-8')}\n=== end ===\n"
                    for p in prompts.BUNDLE[surface])
    example = (HERE / "cases" / "dev" / "d02.json").read_text(encoding="utf-8")
    lines = []
    for c in batch:
        extra = ", re-review case" if c.get("round") else ""
        extra += f", ticket policy {c['tickets']}" if c.get("tickets") else ""
        lines.append(f"{c['id']} (surface {surface}{extra}): " + "; ".join(
            f"{i['id']}={i['cell']} scope={i['scope']}" + (f" author={i['author']}" if i.get('author') else "") for i in c["items"]))
    return (f"{(HERE / 'AUTHORING.md').read_text(encoding='utf-8')}\n\n# The skill text as it is today\n\n{old}\n"
            f"# One finished review case, for the shape only (a different surface and cells)\n\n{example}\n"
            "# Your assignments\n\n" + "\n".join(lines) + "\n\nWrite the cases now.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--surface", required=True, choices=list(prompts.BUNDLE))
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--size", type=int, default=10)
    parser.add_argument("--model", default="claude-opus-5-5")
    parser.add_argument("--ids", nargs="*", help="write only these case ids again")
    o = parser.parse_args()
    state = o.state.expanduser().resolve()
    assigned = [c for c in json.loads((HERE / "assignments.json").read_text(encoding="utf-8")) if c["surface"] == o.surface]
    batch = [c for c in assigned if c["id"] in o.ids] if o.ids else assigned[o.start:o.start + o.size]
    neutral = NEUTRAL
    neutral.mkdir(parents=True, exist_ok=True)
    prompt = author_prompt(state, o.surface, batch)
    done = subprocess.run(["claude", "-p", "--model", o.model, "--effort", "medium", "--tools", "", "--disable-slash-commands",
                           "--no-session-persistence", "--setting-sources", "", "--system-prompt",
                           "You write benchmark test cases exactly to the specification you are given.",
                           "--output-format", "json"], input=prompt, text=True, capture_output=True, cwd=neutral, timeout=1800)
    raw_dir = state / "author-raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / f"{o.surface}-{o.start}.json").write_text(done.stdout, encoding="utf-8")
    result = json.loads(done.stdout)["result"]
    block = re.search(r"```json\s*(.*?)```", result, re.S)
    written = json.loads(block.group(1) if block else result)
    by_id = {w["id"]: w for w in written}
    bad = 0
    for c in batch:
        w = by_id.get(c["id"])
        if not w:
            print(f"{c['id']}: not written")
            bad += 1
            continue
        theirs = {i["id"]: i for i in w["items"]}
        case = {"id": c["id"], "cluster": c["id"], "split": "test", "surface": o.surface, "critical": False, "brief": w["brief"], "items": []}
        if c.get("round"):
            case["round"] = c["round"]
        if c.get("tickets"):
            case["policy"] = {"tickets": c["tickets"]}
        for item in c["items"]:
            t = theirs.get(item["id"])
            if not t:
                bad += 1
                continue
            case["items"].append({**item, "where": t["where"], "text": t["text"], "evidence": t["evidence"]})
        problems = validate.problems(case, "test")
        if problems or len(case["items"]) != len(c["items"]):
            print(f"{c['id']}: {problems or 'items missing'}")
            bad += 1
            continue
        (HERE / "cases" / "test" / f"{c['id']}.json").write_text(json.dumps(case, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{o.surface} batch from {o.start}: {len(batch) - bad} of {len(batch)} written")


if __name__ == "__main__":
    main()
