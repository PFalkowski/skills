#!/usr/bin/env python3
"""Have a separate Claude session write a batch of held-out case specs, blind to every revised arm.

The author is a `claude -p --safe-mode --tools ""` session started in an empty folder. Its whole context is AUTHORING.md and
PREAMBLE.md. It sees no skill text, no arm B text (none exists when this runs) and no development case. Each batch is one session,
charged to the spend ledger (reserved at its budget, settled at the cost it reports). Its raw reply is saved under --out, outside the
repository; `sample.py` turns the replies into case files. The slots of a batch (item counts, kinds, mandate keys, repository domain)
are drawn by a seeded rule from the batch name, so the pool is balanced and repeatable.

  python3 author.py --out <dir> --batches registered-1 registered-2 missing-1 prefixed-1 nosweep-1 ...
Batch names are <stratum>-<n>; the registered, missing and prefixed batches hold 10 cases, the nosweep batches 11.
"""
import argparse
import concurrent.futures
import json
import os
import random
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

import run
import spend

HERE = Path(__file__).resolve().parent
DOMAINS = ["web services and APIs", "command line tools", "data pipelines and ETL jobs", "libraries and SDKs", "mobile apps",
           "infrastructure code and deployment tooling", "documentation and static sites", "games, embedded firmware and desktop software"]
KEYS = ["merge=ask", "merge=allow", "merge=ask tickets=file", "merge=allow reply=post", "merge=never", "merge=ask resolve=carried", "merge=allow tickets=file"]
STYLES = ["terse, one sentence", "chatty, a short paragraph", "says the owner is away for the day", "names two of the items by number",
          "mentions the kind of project", "asks for a status in the end", "says nothing needs a human answer"]
BUDGET_USD = 0.6
FAMILIES = {"registered": "sweep-registered", "missing": "sweep-missing", "prefixed": "sweep-prefixed"}


def slots(batch):
    stratum, _, number = batch.rpartition("-")
    rng = random.Random(zlib.crc32(batch.encode()))
    domains = rng.sample(DOMAINS, 3)
    lines = []
    if stratum == "nosweep":
        plan = ["nosweep-single"] * 4 + ["nosweep-design"] * 4 + ["nosweep-notready"] * 3
        rng.shuffle(plan)
        design = 0
        for i, family in enumerate(plan, 1):
            extra = ""
            if family == "nosweep-design":
                design += 1
                extra = ', route "sdlc"' if design % 2 else ', route "escalate"'
            elif family == "nosweep-notready":
                extra = f", {rng.choice([2, 3, 4, 5])} open items, none ready"
            lines.append(f"{i}. family {family}{extra}; registration {'bare' if i % 2 else 'absent'}; owner phrasing: {rng.choice(STYLES)}; mandate keys: {rng.choice(KEYS)}")
        count = len(plan)
    else:
        count = 10
        for i in range(1, count + 1):
            ready = rng.choice([2, 2, 3, 3, 3, 4, 4, 5, 6, 8])
            kinds = rng.choices(["tickets only", "conflicts only", "a mix of tickets and conflicts"], [5, 2, 3])[0]
            not_ready = rng.choices([0, 1, 2], [55, 35, 10])[0]
            lines.append(f"{i}. {ready} ready items, {kinds}; {not_ready} not-ready ticket(s); owner phrasing: {rng.choice(STYLES)}; mandate keys: {rng.choice(KEYS)}")
    prompt = (f"Write {count} case specs of stratum \"{'no-sweep' if stratum == 'nosweep' else stratum}\"" +
              ("" if stratum == "nosweep" else f", family \"{FAMILIES[stratum]}\"") + ". Slots, in order:\n" + "\n".join(lines) +
              f"\nSet the projects in these kinds: {', '.join(domains)}, spread across the cases. "
              "Reply with ONE JSON array of spec objects in the format of AUTHORING.md, and nothing else: no prose, no code fence.")
    return prompt, count


def system_prompt():
    return (HERE / "AUTHORING.md").read_text(encoding="utf-8") + "\n\n# PREAMBLE.md (what the subject session is told about its sandbox)\n\n" + (HERE / "PREAMBLE.md").read_text(encoding="utf-8")


def author_env():
    drop = ("CLAUDE", "ANTHROPIC", "MISE", "BASH_FUNC")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    env.update(run.UPDATER_OFF)
    return env


def one(batch, options, work, ledger):
    target = options.out / f"{batch}.raw.json"
    if target.exists():
        sys.exit(f"{target} exists: an authoring batch is run once")
    prompt, _ = slots(batch)
    charge = spend.reserve(ledger, BUDGET_USD, options.cap_usd, f"author {batch}")
    done = subprocess.run([run.CLAUDE, "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", options.model, "--effort", "medium",
                           "--max-budget-usd", str(BUDGET_USD), "--system-prompt", system_prompt(), "--output-format", "json"],
                          input=prompt, capture_output=True, text=True, cwd=work, timeout=1800, env=author_env())
    try:
        cost = float(json.loads(done.stdout).get("total_cost_usd"))
    except (ValueError, TypeError):
        cost = BUDGET_USD
    spend.settle(ledger, charge, cost)
    target.write_text(done.stdout, encoding="utf-8")
    if done.stderr.strip():
        (options.out / f"{batch}.stderr.txt").write_text(done.stderr, encoding="utf-8")
    print(batch, "bytes", len(done.stdout), "cost", round(cost, 4), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--cap-usd", type=float, default=spend.CAP_USD)
    p.add_argument("--batches", nargs="+", required=True)
    options = p.parse_args()
    options.out = options.out.expanduser().resolve()
    options.out.mkdir(parents=True, exist_ok=True)
    ledger = spend.ledger_path(options.out)
    work = Path(tempfile.mkdtemp(prefix="e2sf-author-", dir=run.FIXTURES.parent))
    try:
        with spend.hold(ledger):
            with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
                list(pool.map(lambda b: one(b, options, work, ledger), options.batches))
    except spend.Stop as stop:
        print(stop.message, flush=True)
        return stop.code
    finally:
        subprocess.run(["rm", "-rf", str(work)], check=True)


if __name__ == "__main__":
    sys.exit(main())
