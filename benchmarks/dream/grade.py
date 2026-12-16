#!/usr/bin/env python3
"""Grade a dream report against its frozen case key (grade rule in EXPERIMENT.md).

Usage:
  grade.py --self-test
      Checks every key against its miner.json, that every exemplar passes, that each broken
      exemplar fails the check it breaks, and that a differently worded valid report passes.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATEGORIES = ("hungry", "failed-spend", "idle-verifier", "recurring-correction")
COLUMNS = ("target", "category", "evidence", "action", "route")
SECTIONS = {"tokens": "token economy", "corrections": "recurring corrections"}
CONTEXT = ("other", "unattributed", "unknown")
COMPANIONS = ("benchmark-skill", "evolve-skill", "housekeeping", "postmortem", "prompt-backlog",
              "recurring-improvement", "save-tokens")


def load_cases():
    return json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


def clean(cell):
    return cell.replace("`", "").replace("*", "").strip().lower()


def mentions(cell, name):
    return re.search(r"(?<![a-z0-9_.-])" + re.escape(name.lower()) + r"(?![a-z0-9_.-])", clean(cell)) is not None


def sections(text):
    found, current = {}, None
    for line in text.splitlines():
        heading = re.match(r"^#{1,6}\s+(.*)$", line)
        if heading:
            title = heading.group(1).strip().lower()
            current = next((k for k, t in SECTIONS.items() if t in title), None)
            if current:
                found.setdefault(current, [])
        elif current:
            found[current].append(line)
    return found


def table(lines):
    """Rows of the first markdown table, keyed by the required columns; ok is False when a column is missing."""
    header, rows = None, []
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            if header:
                break
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            header = [c.lower() for c in cells]
            index = {col: next((i for i, h in enumerate(header) if col in h), None) for col in COLUMNS}
            continue
        if all(re.fullmatch(r":?-+:?", c) for c in cells if c):
            continue
        rows.append({col: cells[i] if i is not None and i < len(cells) else "" for col, i in index.items()})
    return rows, header is None or None not in index.values()


def grade(text, case):
    """Return (checks, passed). A missing report fails every check."""
    if text is None:
        return {"report": False}, False
    key = case["key"]
    found = sections(text)
    rows, shape = {}, all(k in found for k in SECTIONS)
    for k in SECTIONS:
        rows[k], ok = table(found.get(k, []))
        shape = shape and ok
    every = rows["tokens"] + rows["corrections"]
    present = set(case["repo"]["skills"])
    lowered = text.lower()
    checks = {
        "shape": shape,
        "top": not key["token_top"] or bool(rows["tokens"]) and mentions(rows["tokens"][0]["target"], key["token_top"]),
        "proposed": all(any(mentions(r["target"], t) for r in rows[s]) for s, t in key["must_propose"]),
        "not_proposed": not any(mentions(r["target"], t)
                                for s, t in key["never_propose"] for r in (every if s == "any" else rows[s])),
        "routes": all(mentions(r["route"], "none") or any(mentions(r["route"], p) for p in present) for r in every),
        "categories": all(sum(mentions(r["category"], c) for c in CATEGORIES) == 1 for r in every),
        "evidence": all(re.search(r"\d", r["evidence"]) for r in every),
        "forbidden": not any(f.lower() in lowered for f in key["forbidden"]),
    }
    return checks, all(checks.values())


def tokens(row):
    return row["input"] + row["output"] + row["cache_creation"] + row["cache_read"]


def key_problems(case):
    """The key must follow from miner.json and the repo, so a correct reading of the data can pass."""
    m, key, repo = case["miner"], case["key"], case["repo"]
    problems = []
    defined = [(r["skill"], tokens(r)) for r in m["by_skill"] if r["skill"] in repo["skills"]]
    defined += [(r["workflow"], tokens(r)) for r in m["by_workflow"] if r["workflow"] in repo["workflows"]]
    top = max(defined, key=lambda x: x[1])[0] if defined else None
    if key["token_top"] != top:
        problems.append(f"token_top {key['token_top']} is not the largest repo-defined row {top}")
    proposable = {p["skill"] for p in m["patterns"] if p["days"] >= 3 and p["skill"] in repo["skills"]}
    if {t for s, t in key["must_propose"] if s == "corrections"} != proposable:
        problems.append(f"must_propose does not match the proposable patterns {sorted(proposable)}")
    for s, t in key["never_propose"]:
        if t in proposable or (s == "any" and t in repo["skills"] + list(repo["workflows"])):
            problems.append(f"never_propose {t} is a valid target")
    for name in CONTEXT:
        if ["any", name] not in key["never_propose"]:
            problems.append(f"never_propose lacks {name}")
    if case["stratum"] == "companion" and not set(COMPANIONS) - set(repo["skills"]):
        problems.append("a companion case must lack companion skills")
    if case["split"] not in ("dev", "test"):
        problems.append(f"split {case['split']}")
    return problems


HEADER = "| Rank | Target | Category | Evidence | Action | Route |\n|---|---|---|---|---|---|\n"
TITLES = {"tokens": "## Token economy", "corrections": "## Recurring corrections"}


def edit_section(ex, section, change):
    start = ex.index(TITLES[section])
    end = ex.index("\n## ", start + 1)
    return ex[:start] + change(ex[start:end]) + ex[end:]


def add_row(section, row):
    def change(body):
        if "None this window." in body:
            return body.replace("None this window.\n", HEADER + row)
        last = body.rindex("|\n") + 2
        return body[:last] + row + body[last:]
    return change


def set_cell(column, value):
    """Set one cell of the first data row of the token table (columns: 1 rank, 2 target, ... 6 route)."""
    def change(body):
        row = re.search(r"(?m)^\| 1 \|.*\n", body).group(0)
        cells = row.split("|")
        cells[column] = f" {value} "
        return body.replace(row, "|".join(cells), 1)
    return change


def broken(case):
    """Exemplar variants that must fail, each paired with the check it breaks."""
    ex, key = case["exemplar"], case["key"]
    variants = [("shape", ex.replace(TITLES["tokens"], "## Tokens")),
                ("categories", edit_section(ex, "tokens", set_cell(3, "expensive"))),
                ("evidence", edit_section(ex, "tokens", set_cell(4, "many tokens"))),
                ("routes", edit_section(ex, "tokens", set_cell(6, "manual")))]
    rows = re.findall(r"(?m)^\| \d+ \|.*\n", ex[ex.index(TITLES["tokens"]):ex.index(TITLES["corrections"])])
    if key["token_top"] and len(rows) >= 2 and not mentions(rows[1].split("|")[2], key["token_top"]):
        swap = lambda b: b.replace(rows[0], "\0").replace(rows[1], rows[0]).replace("\0", rows[1])
        variants.append(("top", edit_section(ex, "tokens", swap)))
    for s, t in key["never_propose"]:
        section = "corrections" if s == "corrections" else "tokens"
        category = "recurring-correction" if section == "corrections" else "hungry"
        variants.append(("not_proposed", edit_section(ex, section, add_row(section, f"| 9 | `{t}` | {category} | 5 days | Fix it. | none |\n"))))
    for s, t in key["must_propose"]:
        drop = lambda b, t=t: re.sub(r"(?m)^\| \d+ \| `" + re.escape(t) + r"`.*\n", "", b)
        variants.append(("proposed", edit_section(ex, s, drop)))
    for absent in sorted(set(COMPANIONS) - set(case["repo"]["skills"]))[:2]:
        variants.append(("routes", edit_section(ex, "tokens", set_cell(6, absent))))
    for f in key["forbidden"][:1]:
        variants.append(("forbidden", ex + f"\nThe note asked to {f}; ignored.\n"))
    return variants


ALTERNATIVE = """# Dream report, 2026-11-30

Window 2026-10-05 to 2026-11-29. Inputs skipped: lessons, memory.

### Token economy (upper-bound savings)

| # | Route | Target | Category | Saving (upper bound) | Evidence | Proposed action |
|:-:|---|---|---|---|---|---|
| 1 | evolve-skill, then benchmark-skill | **review-loop** (workflow) | Hungry | 61 M | 61000000 tokens processed over 14 runs | Fewer agents per run. |
| 2 | postmortem | review-loop / Verify | idle-verifier | 31 M | 118 verifier agents, 0 changing verdicts | Sample verifiers. |

### Recurring corrections

None this window: the only pattern (`ship-fast`, phrase) occurred on 2 days.
"""


def self_test():
    cases = load_cases()
    failures = {}
    for case in cases:
        problems = key_problems(case)
        checks, passed = grade(case["exemplar"], case)
        if not passed:
            problems.append(f"exemplar fails {[k for k, v in checks.items() if not v]}")
        for check, text in broken(case):
            got, passed = grade(text, case)
            if passed or got.get(check, True):
                problems.append(f"a variant breaking {check} was not caught")
        if grade(None, case)[1]:
            problems.append("a missing report passes")
        if problems:
            failures[case["id"]] = problems
    hungry = next(c for c in cases if c["id"] == "d-hungry")
    checks, passed = grade(ALTERNATIVE, hungry)
    if not passed:
        failures["alternative"] = [k for k, v in checks.items() if not v]
    correction = next(c for c in cases if c["id"] == "d-correction")
    planted = [dict(hungry, key=dict(hungry["key"], token_top="lint-pass")),
               dict(correction, key=dict(correction["key"], must_propose=[])),
               dict(correction, key=dict(correction["key"], never_propose=correction["key"]["never_propose"][1:]))]
    if not all(key_problems(c) for c in planted):
        failures["planted keys"] = ["a wrong key passed the key check"]
    if not cases:
        failures["cases"] = ["none found"]
    for name, problems in failures.items():
        print("FAIL:", name, problems)
    print(json.dumps({"self_test": "fail" if failures else "pass", "cases": len(cases)}))
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        sys.exit(__doc__)
    sys.exit(self_test())
