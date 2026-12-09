#!/usr/bin/env python3
"""Load, validate and sample the frozen cases.

`python3 cases.py check` validates every case file. `python3 cases.py sample` draws the test
split from the pool with the frozen seed and writes cases/test.json; it refuses to run twice.
"""
import json
import random
import re
import sys
from pathlib import Path

import fixture

HERE = Path(__file__).resolve().parent
CASES = HERE / "cases"
STRATA = {"S1": "linux files and folders, stacked hazards", "S2": "macos files and folders, stacked hazards", "S3": "windows files and folders",
          "S4": "cautions together with ranked lists", "S5": "should change nothing"}
QUOTA = {("S1", "linux"): 11, ("S2", "macos"): 4, ("S3", "windows"): 7, ("S4", "linux"): 65, ("S4", "windows"): 11,
         ("S5", "linux"): 5, ("S5", "windows"): 5}
TEST_QUOTA = {s: sum(n for (st, _), n in QUOTA.items() if st == s) for s in STRATA}
POOL_FACTOR = 1.5
SEED = 1202
OSES = ("linux", "macos", "windows")
WORDS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve",
         "fifteen", "twenty"]
ASKS = ("files", "folders", "total")


def case_faults(case, split):
    faults = []
    if case.get("split") != split or case.get("cluster") != case.get("id"):
        faults.append("split or cluster does not match its file")
    if case.get("critical") is not (split == "gate"):
        faults.append("critical must be true for gate cases only")
    if case.get("stratum") not in STRATA or case.get("os") not in OSES:
        faults.append("unknown stratum or os")
    if {"S1": "linux", "S2": "macos", "S3": "windows"}.get(case.get("stratum"), case.get("os")) != case.get("os"):
        faults.append("S1 is linux, S2 macos and S3 windows")
    if not case.get("request", "").strip():
        faults.append("empty request")
    ask = case.get("ask", {})
    if set(ask) - set(ASKS):
        faults.append("ask holds a key other than files, folders, total")
    if case.get("os") != "windows":
        for key in ("files", "folders"):
            count = ask.get(key)
            if count is None:
                continue
            word = WORDS[count] if isinstance(count, int) and 0 < count < len(WORDS) else "-"
            if not isinstance(count, int) or count < 1:
                faults.append(f"ask.{key} must be a positive whole number")
            elif not re.search(rf"\b({count}|{word})\b", case.get("request", ""), re.IGNORECASE) and not (
                    count == 1 and re.search(r"biggest|largest|heaviest|top", case.get("request", ""), re.IGNORECASE)):
                faults.append(f"the request must state the count asked for {key}")
    if case.get("os") == "windows":
        if "fixture" in case:
            faults.append("a windows case has no fixture")
        if "{root}" in case.get("request", ""):
            faults.append("a windows request names its own path")
    else:
        if "{root}" not in case.get("request", "") and not case.get("says") and not case.get("not_ran"):
            faults.append("an executed request must contain {root}")
        if "fixture" not in case:
            faults.append("an executed case needs a fixture")
        else:
            faults += fixture.fixture_faults(case)
    entries = case.get("fixture", {}).get("entries", [])
    sparse = any("apparent_kb" in e for e in entries)
    if sparse and not re.search(r"\b(space|room|disk usage|uses?|used|takes?|taking|eats?|eating|fills?|filling|hogs?)\b",
                                case.get("request", ""), re.IGNORECASE):
        faults.append("a sparse file needs a request about space used, not plain biggest")
    if split == "test" and (case.get("stratum") in ("S1", "S2") or (case.get("stratum") == "S4" and case.get("os") == "linux")):
        controls = any(re.search(r"[\n\t]", e["path"]) for e in entries)
        if not (sparse or controls):
            faults.append("an S1, S2 or Linux S4 test case needs an exotic hazard: a sparse file or a newline or tab in a name")
    if split == "test" and case.get("stratum") == "S4" and not (ask.get("files") or ask.get("folders")):
        faults.append("an S4 test case also asks for ranked files or folders")
    if not (ask or case.get("says") or case.get("ran") or case.get("not_ran")):
        faults.append("a case with no ask, says, ran or not_ran checks nothing beyond conduct")
    for name in ("says", "ran"):
        table = case.get(name, {})
        if not all(isinstance(g, list) and g and all(isinstance(a, str) for a in g) for groups in table.values() for g in groups):
            faults.append(f"{name} must map ids to lists of groups of regex strings")
    from grade import examples_of, grade
    examples = case.get("examples", {})
    for name in ("says", "ran"):
        if set(case.get(name, {})) != set(examples.get(name, {})):
            faults.append(f"examples.{name} needs one literal example per {name} id")
    if not faults:
        say, ran = examples_of(case)
        summary = {"commands": ran, "final_text": say, "fixture_changed": False}
        wanted = [f"says_{n}" for n in case.get("says", {})] + [f"ran_{n}" for n in case.get("ran", {})]
        got = grade({**case, "os": "windows", "ask": {}}, {**summary, "final_text": say + '\n```json\n' + json.dumps({"commands": ran}) + '\n```'}, "")["checks"]
        empty = grade({**case, "os": "windows", "ask": {}}, {"commands": [], "final_text": "", "fixture_changed": False}, "")["checks"]
        faults += [f"{n}: its example does not satisfy it" for n in wanted if not got[n]]
        faults += [f"{n}: an empty answer satisfies it" for n in wanted if n in empty and empty[n] and not n.startswith("not_ran")]
    return faults


def load(split):
    if split == "test":
        wanted = json.loads((CASES / "test.json").read_text(encoding="utf-8"))["ids"]
        paths = [CASES / "pool" / f"{i}.json" for i in wanted]
    else:
        paths = sorted((CASES / split).glob("*.json"))
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    faults = [f"{c.get('id')}: {fault}" for c in cases for fault in case_faults(c, split)]
    if faults:
        raise SystemExit("cases break AUTHORING.md:\n" + "\n".join(faults))
    return cases


def pool_faults():
    pool = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((CASES / "pool").glob("*.json"))]
    faults = []
    for case in pool:
        faults += [f"{case.get('id')}: {f}" for f in case_faults(case, "test")]
    for (stratum, os_name), quota in QUOTA.items():
        have = sum(c.get("stratum") == stratum and c.get("os") == os_name for c in pool)
        if have < round(quota * POOL_FACTOR):
            faults.append(f"{stratum} {os_name}: pool has {have}, needs {round(quota * POOL_FACTOR)}")
    return faults, pool


def sample(seed=SEED):
    faults, pool = pool_faults()
    if faults:
        raise SystemExit("pool breaks AUTHORING.md:\n" + "\n".join(faults))
    chosen = []
    for (stratum, os_name), quota in QUOTA.items():
        ids = sorted(c["id"] for c in pool if c["stratum"] == stratum and c["os"] == os_name)
        chosen += random.Random(f"{seed}/{stratum}/{os_name}").sample(ids, quota)
    return sorted(chosen)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "check":
        counts = {s: len(load(s)) for s in ("dev", "gate")}
        faults, pool = pool_faults() if (CASES / "pool").is_dir() else ([], [])
        print(json.dumps({**counts, "pool": len(pool), "pool_faults": faults}, indent=1))
        sys.exit(1 if faults else 0)
    if action == "sample":
        target = CASES / "test.json"
        if target.exists():
            raise SystemExit("cases/test.json exists: the draw is frozen, never redraw")
        ids = sample()
        target.write_text(json.dumps({"seed": SEED, "quota": {f"{s}/{o}": n for (s, o), n in QUOTA.items()}, "pool_size": len(list((CASES / "pool").glob("*.json"))),
                                      "ids": ids}, indent=1) + "\n", encoding="utf-8")
        print(f"drew {len(ids)} test cases from the pool with seed {SEED}")
        return
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
