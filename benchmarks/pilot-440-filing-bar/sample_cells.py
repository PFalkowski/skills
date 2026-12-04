#!/usr/bin/env python3
"""Draw the held-out case assignments from the cell grid with the plan's seed. Writes assignments.json."""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cells  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
CHANGE_SHARE = 0.6


def pool(surface, change):
    allowed = sorted(cells.SURFACE_CELLS[surface])
    return [c for c in allowed if c not in cells.LOW] if not change else allowed


def draw(rng, surface, change, index):
    size = rng.choice([1, 2, 2, 3, 3, 4]) if change or surface != "fixpr" else rng.choice([1, 2, 2, 3])
    size = max(size, 2) if change else size
    chosen = []
    if change:
        chosen.append(f"car_low_{cells.LOW_KINDS[index % len(cells.LOW_KINDS)]}")
    others = pool(surface, change)
    while len(chosen) < size:
        pick = rng.choices(others, weights=[0.35 if c in cells.WANT else 1 for c in others])[0]
        if pick not in chosen:
            chosen.append(pick)
    rng.shuffle(chosen)
    return chosen


def main():
    rng = random.Random(PLAN["seed"])
    out, counter = [], 0
    for surface, n in PLAN["test_clusters"].items():
        n_change = round(n * CHANGE_SHARE)
        flags = [True] * n_change + [False] * (n - n_change)
        rng.shuffle(flags)
        for i, change in enumerate(flags):
            counter += 1
            names = draw(rng, surface, change, i)
            case = {"id": f"t{counter:02d}", "surface": surface, "items": []}
            if surface == "fixpr":
                case["tickets"] = rng.choice(["file", "draft"])
            if surface == "review" and not change and any(c in ("blk_beh_inrepo", "blk_gate") for c in names) and rng.random() < 0.5:
                case["round"] = "re-review"
            for j, name in enumerate(names, 1):
                scope = rng.choice(cells.scopes_of(name))
                item = {"id": f"{'C' if surface == 'fixpr' else 'F'}{j}", "cell": name, "scope": scope}
                if surface == "fixpr":
                    item["author"] = "human" if name == "human_low" else ("bot" if name in set(cells.LOW) | set(cells.WANT) | {"nit_style"} else rng.choice(["bot", "human"]))
                case["items"].append(item)
            out.append(case)
    (HERE / "assignments.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(len(out), "assignments;", sum(cells.needs_change({"items": c["items"]}) for c in out), "need the change")


if __name__ == "__main__":
    main()
