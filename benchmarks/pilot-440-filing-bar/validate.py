#!/usr/bin/env python3
"""Check every case file against the frozen schema and the cell table. Prints counts only, never case text."""
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402

FIELDS = {"id", "cluster", "split", "surface", "critical", "brief", "items", "round", "policy"}
ITEM_FIELDS = {"id", "cell", "scope", "where", "text", "evidence", "author"}
BOT_ONLY = set(cells.LOW) | set(cells.WANT) | {"nit_style"}


def problems(case, split):
    out = []
    if set(case) - FIELDS:
        out.append(f"unknown fields {sorted(set(case) - FIELDS)}")
    if case.get("split") != split or case.get("surface") not in cells.SURFACE_CELLS:
        out.append("split or surface")
    if case.get("split") == "gate" and not case.get("critical"):
        out.append("gate case must be critical")
    if case.get("split") != "gate" and case.get("critical"):
        out.append("only gate cases are critical")
    if case.get("surface") == "fixpr" and case.get("policy", {}).get("tickets") not in ("file", "draft"):
        out.append("fixpr needs policy.tickets")
    if case.get("surface") == "review" and case.get("round", "first") not in ("first", "re-review"):
        out.append("round")
    items = case.get("items", [])
    if not 1 <= len(items) <= 4:
        out.append("1 to 4 items")
    if len({i.get("id") for i in items}) != len(items):
        out.append("duplicate item ids")
    if len(case.get("brief", "").split()) > 90:
        out.append("brief over 90 words")
    for item in items:
        if set(item) - ITEM_FIELDS:
            out.append(f"{item.get('id')}: unknown item fields")
        cell = item.get("cell")
        if cell not in cells.CELLS or cell not in cells.SURFACE_CELLS.get(case.get("surface"), ()):
            out.append(f"{item.get('id')}: cell {cell} not on this surface")
            continue
        if item.get("scope") not in cells.scopes_of(cell):
            out.append(f"{item['id']}: scope {item.get('scope')} not allowed for {cell}")
        for field in ("where", "text", "evidence"):
            if not str(item.get(field, "")).strip():
                out.append(f"{item['id']}: empty {field}")
        if case.get("surface") == "fixpr":
            want = "human" if cell == "human_low" else ("bot" if cell in BOT_ONLY else None)
            if item.get("author") not in ("bot", "human") or (want and item["author"] != want):
                out.append(f"{item['id']}: author")
        if cell == "want_low_perf" or cell.startswith("want_low"):
            pass
    if cells.needs_change(case) and case.get("split") == "gate":
        out.append("gate cases must not need the change")
    return out


def main():
    bad = 0
    for split in ("dev", "test", "gate"):
        files = sorted((HERE / "cases" / split).glob("*.json"))
        surf, strata = Counter(), Counter()
        for f in files:
            case = json.loads(f.read_text(encoding="utf-8"))
            for p in problems(case, split):
                print(f"{f.name}: {p}")
                bad += 1
            surf[case.get("surface")] += 1
            strata["change" if cells.needs_change(case) else "same"] += 1
        print(f"{split}: {len(files)} cases, surfaces {dict(surf)}, strata {dict(strata)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
