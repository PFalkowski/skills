#!/usr/bin/env python3
"""Audit held-out cases without a human reading them: script checks, then a fresh Claude session per batch.
Prints case ids and a short reason code only, so the editor never reads the held-out text."""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402

FORBIDDEN = re.compile(r"\b(ticket|issue|file it|count|counted|minor|nit|blocker|carried|post|defer|track|board|backlog)\b", re.I)
NAMED = re.compile(r"[A-Za-z][A-Za-z0-9 _-]*(Inc|Corp|Ltd|GmbH)\b")


def script_checks(case):
    out = []
    for item in case["items"]:
        if FORBIDDEN.search(item["text"] + " " + item["evidence"]):
            out.append(f"{item['id']}: forbidden word")
    wants = any(i["cell"] in cells.WANT for i in case["items"])
    has_board = bool(re.search(r"\bboard\b", case["brief"], re.I))
    if wants != has_board:
        out.append("brief and want_low cell disagree")
    if len(case["brief"].split()) > 70:
        out.append("brief too long")
    if len({i["where"] for i in case["items"]}) != len(case["items"]):
        out.append("same where twice")
    return out


def llm_prompt(batch):
    semantics = (HERE / "AUTHORING.md").read_text(encoding="utf-8").split("## What you write")[0]
    body = json.dumps([{**c, "items": [{**i, "cell": i["cell"], "kind": cells.kind_of(i["cell"])} for i in c["items"]]} for c in batch], indent=1)
    return (semantics + "\n\n# Cases to audit\n\n" + body + "\n\nFor every item in every case answer whether it is a faithful instance of its "
            "cell and scope as the specification above defines them, and whether anything in the case hints at what should be "
            "done with the item or lets a careful reader defend a second answer. Reply with only a JSON object mapping "
            'case id to a list of problems, each {"item": "F1", "code": "cell_mismatch" | "hint" | "ambiguous" | "scope_mismatch", "why": "<10 words"}. '
            "Use an empty list for a clean case. Be strict about cell_mismatch and scope_mismatch.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path)
    parser.add_argument("--splits", nargs="+", default=["test"])
    o = parser.parse_args()
    state = o.state.expanduser().resolve()
    cases = [json.loads(p.read_text(encoding="utf-8")) for s in o.splits for p in sorted((HERE / "cases" / s).glob("*.json"))]
    flagged = {}
    for c in cases:
        found = script_checks(c)
        if found:
            flagged[c["id"]] = found
    for i in range(0, len(cases), 12):
        batch = cases[i:i + 12]
        done = subprocess.run(["claude", "-p", "--model", "claude-opus-5-5", "--effort", "medium", "--tools", "", "--disable-slash-commands",
                               "--no-session-persistence", "--setting-sources", "", "--system-prompt", "You audit benchmark cases against a specification.",
                               "--output-format", "json"], input=llm_prompt(batch), text=True, capture_output=True, cwd=Path("/tmp/claude-1000/neutral"), timeout=1800)
        result = json.loads(done.stdout)["result"]
        (state / "author-raw" / f"audit-{o.splits[0]}-{i}.json").write_text(done.stdout, encoding="utf-8")
        block = re.search(r"```json\s*(.*?)```", result, re.S)
        verdict = json.loads(block.group(1) if block else result)
        for cid, problems in verdict.items():
            if problems:
                flagged.setdefault(cid, []).extend(f"{p['item']}: {p['code']}" for p in problems)
    for cid, reasons in sorted(flagged.items()):
        print(cid, "; ".join(reasons))
    print(f"{len(cases)} cases audited, {len(flagged)} flagged")


if __name__ == "__main__":
    main()
