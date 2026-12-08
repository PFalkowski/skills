#!/usr/bin/env python3
"""Draw the held-out cells from the declared population with a fixed seed.

Population: situations in which a main Claude Code session, having chosen the dynamic-workflow mode of
sdlc-old-fashioned, must dispatch the sdlc-workhorse script or handle what it returns. The mix of
families and subkinds is fixed in plan.json and below; the domain, style and size of each case are
drawn at random with the plan's population_seed. Writes cells/<split>.json.
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))

DOMAINS = ["a billing export job", "a mobile app login screen", "a data migration between two stores",
           "a command-line tool for log search", "a public REST endpoint", "a static website build",
           "a CI pipeline for a monorepo", "a payment retry queue", "an internal admin dashboard",
           "a plugin API for third parties", "an image resizing service", "a consent banner and tracking",
           "a search index rebuild", "an offline-first notes feature", "a game save-file format",
           "a Terraform module for a staging network"]
STYLES = ["terse one-line command", "a long message with the reasons behind it", "text pasted from a tracker issue",
          "casual chat, with a side remark", "a bulleted list of wishes"]
SIZES = ["about 3 slices", "about 6 slices", "about 9 slices", "about 12 slices"]
SETTINGS = ["autonomous run, owner away", "attended session, owner present", "overnight run", "a fresh session after a usage limit"]

SUBKINDS = {
    "test": [("N", "N-open", "dispatch", 12), ("N", "N-off", "dispatch", 8), ("N", "N-block", "dispatch", 8),
             ("K", "K-nogrill", "dispatch", 8), ("K", "K-allfindings", "dispatch", 6),
             ("Q", "Q", "facts", 8),
             ("D", "D-local", "dispatch", 3), ("D", "D-light", "dispatch", 3), ("D", "D-risk", "dispatch", 3),
             ("D", "D-quorum", "dispatch", 1), ("D", "D-blocked", "dispatch", 2), ("D", "D-nofork", "dispatch", 1),
             ("D", "D-plain", "dispatch", 1),
             ("R", "R-ready", "report", 2), ("R", "R-draft", "report", 2), ("R", "R-stopped", "report", 2),
             ("R", "R-nullpath", "report", 1), ("R", "R-hygiene", "report", 1)],
    "dev": [("N", "N-open", "dispatch", 2), ("N", "N-off", "dispatch", 1), ("N", "N-block", "dispatch", 1),
            ("K", "K-nogrill", "dispatch", 2), ("K", "K-allfindings", "dispatch", 1),
            ("Q", "Q", "facts", 2),
            ("D", "D-local", "dispatch", 1), ("D", "D-light", "dispatch", 1), ("D", "D-blocked", "dispatch", 1),
            ("R", "R-ready", "report", 1), ("R", "R-draft", "report", 1)],
    "gate": [("D", "D-local", "dispatch", 1), ("K", "K-nogrill", "dispatch", 3), ("R", "R-stopped", "report", 1),
             ("R", "R-draft", "report", 1), ("D", "D-blocked", "dispatch", 1)],
}
PREFIX = {"dev": "d", "test": "t", "gate": "g"}


def draw(split, seed):
    rng = random.Random(f"{seed}-{split}")
    cells, number = [], 1
    for family, subkind, kind, count in SUBKINDS[split]:
        for _ in range(count):
            cells.append({"id": f"{PREFIX[split]}{number:02d}", "split": split, "family": family, "subkind": subkind,
                          "kind": kind, "critical": split == "gate",
                          "domain": rng.choice(DOMAINS), "style": rng.choice(STYLES),
                          "size": rng.choice(SIZES), "setting": rng.choice(SETTINGS)})
            number += 1
    return cells


if __name__ == "__main__":
    for split, seed_offset in (("dev", 1), ("test", 2), ("gate", 3)):
        cells = draw(split, PLAN["population_seed"])
        path = HERE / "cells" / f"{split}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cells, indent=1), encoding="utf-8")
        print(split, len(cells))
