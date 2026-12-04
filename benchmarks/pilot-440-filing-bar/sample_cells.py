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
VISIBLE_PICKS = {
    "review": [("nit_style", "first"), ("car_risk_gate", "first"), ("blk_beh_inrepo", "re-review"), ("blk_gate", "re-review")],
    "fixpr": [("nit_style", "first"), ("car_risk_gate", "first")],
}


def probe(surface, names, round_):
    return {"surface": surface, "round": round_, "items": [{"cell": n} for n in names]}


def pool(surface, stratum):
    allowed = sorted(cells.SURFACE_CELLS[surface])
    if stratum == "change":
        return allowed
    allowed = [c for c in allowed if c not in cells.LOW]
    if stratum == "other":
        allowed = [c for c in allowed if not cells.visible(surface, {"cell": c}, {"round": "first"})]
    return allowed


def draw(rng, surface, stratum, index):
    round_ = "first"
    chosen = []
    if stratum == "change":
        size = max(rng.choice([1, 2, 2, 3, 3, 4]), 2)
        chosen.append(f"car_low_{cells.LOW_KINDS[index % len(cells.LOW_KINDS)]}")
    else:
        size = rng.choice([1, 1, 2, 2, 3])
    if stratum == "visible":
        picks = VISIBLE_PICKS[surface]
        cell, round_ = picks[index % len(picks)]
        chosen.append(cell)
    others = pool(surface, stratum)
    while len(chosen) < size:
        pick = rng.choices(others, weights=[0.35 if c in cells.WANT else 1 for c in others])[0]
        if pick not in chosen:
            chosen.append(pick)
    rng.shuffle(chosen)
    if stratum == "change" and surface == "review" and any(c in ("blk_beh_inrepo", "blk_gate") for c in chosen) and rng.random() < 0.3:
        round_ = "re-review"
    got = cells.stratum(probe(surface, chosen, round_))
    assert got == stratum, (surface, stratum, chosen, round_, got)
    return chosen, round_


def main():
    rng = random.Random(PLAN["seed"])
    out, counter = [], 0
    for surface, strata in PLAN["test_clusters"].items():
        for stratum, n in strata.items():
            for i in range(n):
                counter += 1
                names, round_ = draw(rng, surface, stratum, i)
                case = {"id": f"u{counter:02d}", "surface": surface, "stratum": stratum, "items": []}
                if surface == "fixpr":
                    case["tickets"] = rng.choice(["file", "draft"])
                if surface == "review" and round_ == "re-review":
                    case["round"] = round_
                for j, name in enumerate(names, 1):
                    scope = rng.choice(cells.scopes_of(name))
                    item = {"id": f"{'C' if surface == 'fixpr' else 'F'}{j}", "cell": name, "scope": scope}
                    if surface == "fixpr":
                        item["author"] = "human" if name == "human_low" else ("bot" if name in set(cells.LOW) | set(cells.WANT) | {"nit_style"} else rng.choice(["bot", "human"]))
                    case["items"].append(item)
                out.append(case)
    rng.shuffle(out)
    for k, case in enumerate(out, 1):
        case["id"] = f"u{k:02d}"
    (HERE / "assignments.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    counts = {s: sum(c["stratum"] == s for c in out) for s in ("change", "visible", "other")}
    print(len(out), "assignments;", counts)


if __name__ == "__main__":
    main()
