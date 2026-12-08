#!/usr/bin/env python3
"""Rebuild real_runs.json: per-trial pass bits of the three scored runs, graded by each benchmark's own grader.

Needs the raw runs under ~/.agent-state/skills/benchmark-skill/. The committed real_runs.json is the output.
A stratum is how the case relates to the claim: the cases the change should fix, and the rest.
"""
import importlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
STATE = Path.home() / ".agent-state/skills/benchmark-skill"
OUT = Path(__file__).with_name("real_runs.json")


def load(folder):
    path = REPO / "benchmarks" / folder
    for name in ("grade", "grader", "cells", "cases", "prompt", "run", "score", "harness", "prompts"):
        sys.modules.pop(name, None)
    sys.path.insert(0, str(path))
    return path


def pack(cases, bits, trials):
    arms = {a: {cid: "".join("1" if bits[(a, cid, t)] else "0" for t in range(trials)) for cid, *_ in cases}
            for a in ("control", "a", "b")}
    return {"trials": trials, "cases": [list(c) for c in cases], "pass": arms}


def bench439():
    path = load("pilot-439-slice-review")
    grade = importlib.import_module("grade")
    cases = [c for s in ("test", "gate") for c in grade.load_cases([s])]
    rows = {}
    for f in ("test.jsonl", "gate.jsonl"):
        for line in (STATE / "pilot-439-slice-review/runs" / f).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["type"] == "result":
                rows[(r["model"], r["arm"], r["case"], r["trial"])] = r
    out = {}
    for model in ("claude-opus-5-5", "claude-sonnet-5-5"):
        bits = {(a, c["id"], t): grade.grade(c, rows[(model, a, c["id"], t)]["output"])[0]
                for c in cases for a in ("control", "a", "b") for t in (0, 1)}
        meta = [(c["id"], "change" if c["family"] in ("N", "Q") else "kept", int(c["critical"]), c["split"]) for c in cases]
        out[model] = pack(meta, bits, 2)
    sys.path.remove(str(path))
    return out


def bench440():
    path = load("pilot-440-filing-bar")
    harness, cells = importlib.import_module("harness"), importlib.import_module("cells")
    grader = importlib.import_module("grader")
    state = STATE / "pilot-440-filing-bar-suite2-run1"
    cases = harness.load_cases(["test", "gate"])
    out = {}
    for model in ("claude-opus-5-5", "claude-sonnet-5-5"):
        bits = {}
        for c in cases:
            for a in ("control", "a", "b"):
                for t in (0, 1):
                    rec = harness.load_record(state, model, a, c["id"], t)
                    assert harness.invalid_reason(rec, model) is None
                    bits[(a, c["id"], t)] = grader.grade(c, rec["cli"]["result"])["passed"]
        meta = [(c["id"], cells.stratum(c), int(c["critical"]), c["split"]) for c in cases]
        out[model] = pack(meta, bits, 2)
    sys.path.remove(str(path))
    return out


def bench441():
    path = load("pilot-441-light-tier")
    score, cases_mod = importlib.import_module("score"), importlib.import_module("cases")
    state = STATE / "pilot-441-light-tier"
    manifest, cells = score.load_cells(state, "scored1")
    case_list = [c for s in manifest["splits"].split(",") for c in cases_mod.load(s)]
    graded = score.grade_cells(case_list, cells)
    out = {}
    for model in manifest["models"]:
        bits = {(a, c["id"], t): graded[(c["split"], model, c["id"], a, t)]["passed"]
                for c in case_list for a in ("control", "a", "b") for t in (0, 1)}
        meta = [(c["id"], "light" if c["kind"] == "L" else "other", int(c["critical"]), c["split"]) for c in case_list]
        out[model] = pack(meta, bits, 2)
    sys.path.remove(str(path))
    return out


if __name__ == "__main__":
    data = {"439": bench439(), "440": bench440(), "441": bench441()}
    OUT.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("wrote", OUT, OUT.stat().st_size, "bytes")
