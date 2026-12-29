#!/usr/bin/env python3
"""Have separate Claude sessions write the held-out routing cases, blind to arm B, then assemble cases/route-test.json.

Each author is a `claude -p --safe-mode --tools ""` session in an empty folder. Its whole context is AUTHORING.md and the
skill listing of arm A (main's text). It sees no arm B text, no development case and no result. Raw replies are saved under
--out, outside the repository; `assemble` derives every key by script from the fields the author gave.

  python3 author.py write --out <dir>              # one session per batch: five entries and "none"
  python3 author.py assemble --out <dir>           # writes cases/route-test.json
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import make_dev
import run
import surface

HERE = Path(__file__).resolve().parent
FIVE = make_dev.FIVE
LOAD, NEIGHBOUR, NONE = 16, 12, 20
MODEL, BUDGET_USD = "claude-opus-5-5", 2.0
NAMED = set(FIVE) | {"systematic-debugging", "code-review-grill", "unslop", "nightshift", "wrap-up", "save-tokens",
                     "prompt-backlog", "sdlc-old-fashioned", "go-go-go"}


def system_prompt():
    listing = surface.catalogue(surface.ARMS["commits"]["main"])
    return (HERE / "AUTHORING.md").read_text(encoding="utf-8") + "\n\n# The skill listing\n\n" + listing + "\n"


def request(batch):
    if batch == "none":
        return f'Write {NONE} requests of kind "none". Reply with the JSON array only.'
    return (f'Write {LOAD} requests of kind "load" for entry "{batch}", then {NEIGHBOUR} requests of kind "neighbour" for '
            f'entry "{batch}", spread evenly over its neighbours. Reply with the JSON array only.')


def write(options):
    claude = run.binary(options.out)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "MISE", "BASH_FUNC"))}
    env.update({"DISABLE_AUTOUPDATER": "1", "DISABLE_UPDATES": "1"})
    root = Path(f"/tmp/claude-{os.getuid()}") / "skill-surface"
    root.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    with tempfile.TemporaryDirectory(prefix="author-", dir=root) as work:
        for batch in FIVE + ["none"]:
            target = options.out / f"{batch}.raw.json"
            if target.exists():
                continue
            done = subprocess.run([str(claude), "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", MODEL,
                                   "--effort", "medium", "--max-budget-usd", str(BUDGET_USD), "--system-prompt", system_prompt(),
                                   "--output-format", "json", request(batch)],
                                  capture_output=True, text=True, cwd=work, env=env, timeout=1800)
            target.write_text(done.stdout, encoding="utf-8")
            cost = json.loads(done.stdout).get("total_cost_usd") or 0.0
            spent += cost
            print(batch, len(done.stdout), round(cost, 4), flush=True)
    print(f"spent {spent:.4f} USD", flush=True)


def parse(raw):
    text = json.loads(raw)["result"].strip()
    text = re.sub(r"^```(json)?\s*|\s*```$", "", text)
    return json.loads(text)


def assemble(options):
    cases = []
    for batch in FIVE + ["none"]:
        items = parse((options.out / f"{batch}.raw.json").read_text(encoding="utf-8"))
        want = {"none": NONE} if batch == "none" else {"load": LOAD, "neighbour": NEIGHBOUR}
        for kind, count in want.items():
            chosen = [i for i in items if i.get("kind") == kind and (batch == "none" or i.get("entry") == batch)]
            if len(chosen) < count:
                sys.exit(f"{batch}: {len(chosen)} {kind} requests, {count} needed")
            for n, item in enumerate(chosen[:count], 1):
                prompt = item["prompt"].strip()
                named = sorted(w for w in NAMED if re.search(rf"(?<![\w-]){re.escape(w)}(?![\w-])", prompt, re.I))
                if named:
                    sys.exit(f"{batch}: a request names {named}: {prompt[:80]}")
                short = {"none": "none", "load": "l", "neighbour": "n"}[kind]
                cases.append({"id": f"rt-{batch}-{short}{n:02d}" if batch != "none" else f"rt-none-{n:02d}",
                              "stratum": "load" if kind == "load" else "avoid", "split": "test", "entry": batch,
                              "neighbour_of": item.get("neighbour"), "prompt": prompt, "files": make_dev.ROUTE_FILES,
                              "key": {"expect": [batch]} if kind == "load" else {"avoid": FIVE}})
    (HERE / "cases" / "route-test.json").write_text(json.dumps(cases, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(cases), "cases")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["write", "assemble"])
    p.add_argument("--out", required=True, type=Path)
    options = p.parse_args()
    options.out.mkdir(parents=True, exist_ok=True)
    write(options) if options.command == "write" else assemble(options)


if __name__ == "__main__":
    main()
