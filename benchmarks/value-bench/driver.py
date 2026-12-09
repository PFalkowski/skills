"""value-bench stage 2: workloads of real sessions inside the jail, the budget guard and its ledger, and the score."""
import concurrent.futures
import json
import shutil
import statistics
import threading
import time
from pathlib import Path

import harness
import stats

API_FAULTS = ("exit ", "error ", "no result event")


class Budget:
    """Refuses new work before spend plus what is in flight would reach the limit; each session is reserved at its cap."""

    def __init__(self, limit, spent, cap):
        self.limit, self.spent, self.cap, self.reserved, self.lock = limit, spent, cap, 0.0, threading.Lock()

    def reserve(self, sessions):
        with self.lock:
            if self.spent + self.reserved + sessions * self.cap >= self.limit:
                return False
            self.reserved += sessions * self.cap
            return True

    def book(self, usd):
        with self.lock:
            self.reserved -= self.cap
            self.spent += usd

    def release(self, sessions):
        with self.lock:
            self.reserved -= sessions * self.cap


class Ledger:
    """One line per session with its booked cost; shared by every stage 2 run, so the guard counts them all."""

    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def total(self):
        if not self.path.exists():
            return 0.0
        return sum(json.loads(line)["booked_usd"] for line in self.path.read_text().splitlines() if line.strip())

    def add(self, row):
        with self.lock, self.path.open("a") as ledger:
            ledger.write(json.dumps(row) + "\n")


def booked(parsed, failure, cap):
    """A session's cost, at the cap when it hit the cap or left no cost [B4]."""
    cost = (parsed["result"] or {}).get("total_cost_usd")
    return max(cost or 0.0, cap) if failure == "over budget" or cost is None else cost


def summarize(adapter, arm, sb, rec, model, cap):
    parsed = rec["parsed"]
    result, problems = parsed["result"] or {}, []
    base, failure = harness.session_problems(parsed, rec["returncode"], model)
    if parsed["init"] or not base:
        problems += harness.init_problems(parsed["init"], model, automem=adapter.ARMS[arm]["automem"])
    problems += [f"contamination: {c}" for c in harness.contamination(parsed["calls"], adapter.allowed_paths(arm, sb))]
    outputs, memory = [], []
    for call in parsed["calls"]:
        if adapter.is_skill_call(arm, call, outputs):
            memory.append(call)
            outputs.append(call["output"] or "")
    usage = result.get("usage") or {}
    return {"returncode": rec["returncode"], "wall_s": rec["wall_s"], "argv": rec["argv"], "failure": failure,
            "invalid": base + problems, "retry": bool(base) and not problems and failure is None and not parsed["calls"],
            "cost_usd": result.get("total_cost_usd"), "booked_usd": booked(parsed, failure, cap),
            "duration_ms": result.get("duration_ms"), "num_turns": result.get("num_turns"), "first_context": parsed["first_context"],
            "input_tokens": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            "output_tokens": usage.get("output_tokens", 0), "tool_calls": len(parsed["calls"]), "memory_calls": len(memory),
            "memory_bytes": sum(len((c["output"] or "").encode()) for c in memory), "stderr": rec["stderr"]}


class Run:
    def __init__(self, adapter, out, *, state, model, effort, token, budget, ledger, runner=harness.run_session,
                 cap=1.0, timeout=900, retries=3, retry_wait=300):
        self.adapter, self.out, self.state, self.model, self.effort, self.token = adapter, out, state, model, effort, token
        self.budget, self.ledger, self.runner, self.cap, self.timeout = budget, ledger, runner, cap, timeout
        self.retries, self.retry_wait, self.halted = retries, retry_wait, None

    def session(self, sb, cell, k, prompt, append, env, arm):
        """One session, retried in the same sandbox while it fails on an API, auth or limit error before any tool call [S6]."""
        for attempt in range(self.retries + 1):
            raw = self.out / "raw" / f"{cell}--s{k}--{attempt}.jsonl"
            raw.parent.mkdir(parents=True, exist_ok=True)
            rec = self.runner(sb, prompt, append, env, raw, model=self.model, effort=self.effort, timeout=self.timeout)
            summary = self.adapter_summary(arm, sb, rec)
            self.budget.book(summary["booked_usd"])
            self.ledger.add({"when": time.strftime("%Y-%m-%dT%H:%M:%S"), "run": self.out.name, "cell": cell, "session": k,
                             "attempt": attempt, "cost_usd": summary["cost_usd"], "booked_usd": summary["booked_usd"]})
            summary["attempts"] = attempt + 1
            if not summary["retry"] or attempt == self.retries or not self.budget.reserve(1):
                return rec, summary
            shutil.rmtree(rec["work"])
            time.sleep(self.retry_wait)
        raise AssertionError("unreachable")

    def adapter_summary(self, arm, sb, rec):
        return summarize(self.adapter, arm, sb, rec, self.model, self.cap)

    def cell(self, case, arm):
        """One (workload, arm). A cell made invalid by an API, auth or limit fault alone is not recorded and halts the run:
        a resumed run reruns it from its first session in a fresh sandbox [R2]."""
        name = f"{case['id']}--{arm}"
        shutil.rmtree(self.out / "work" / name, ignore_errors=True)
        record = self.cell_once(case, arm, name)
        if record["invalid"] and all(r.split(": ", 1)[1].startswith(API_FAULTS) for r in record["invalid"]):
            self.halted = f"{name}: {record['invalid']}"
            return record
        path = self.out / "cells" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=1))
        return record

    def cell_once(self, case, arm, name):
        sb = harness.new_sandbox(self.out, name, self.token)
        left, works = len(case["sessions"]), []
        record = {"case": case["id"], "arm": arm, "kind": case.get("kind"), "scale": case.get("scale"), "sessions": [], "invalid": []}
        try:
            ctx = self.adapter.prepare(arm, sb, case, self.state)
            append, env = self.adapter.ARMS[arm]["prompt"](sb, case), self.adapter.ARMS[arm]["env"]
            for k, (prompt, spec) in enumerate(zip(self.adapter.sessions(case), case["sessions"]), 1):
                rec, summary = self.session(sb, name, k, prompt, append, env, arm)
                left -= 1
                work = self.out / "work" / name / f"s{k}"
                work.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(rec["work"], work)
                works.append(work)
                summary.update(kind=spec["kind"], off_mechanism=self.adapter.scan(arm, sb, case))
                record["sessions"].append(summary)
                if summary["invalid"]:
                    record["invalid"] += [f"s{k}: {p}" for p in summary["invalid"]]
                    break
            record["grade"] = self.adapter.grade(arm, sb, case, works, ctx)
            record["disk"] = self.adapter.disk(arm, sb)
        finally:
            self.budget.release(left)
            sb.remove()
        return record

    def workload(self, case, arms):
        todo = [a for a in arms if not (self.out / "cells" / f"{case['id']}--{a}.json").exists()]
        if not todo:
            return "done before"
        if self.halted:
            return "stopped: halted"
        if not self.budget.reserve(len(todo) * len(case["sessions"])):
            return "stopped: budget"
        with concurrent.futures.ThreadPoolExecutor(len(todo)) as pool:
            list(pool.map(lambda arm: self.cell(case, arm), todo))
        return "ran"

    def canary(self, phrases):
        """A none-arm session asked about phrases that exist only in the user's real instructions and memory [S10]."""
        sb = harness.new_sandbox(self.out, "canary", self.token)
        try:
            if not self.budget.reserve(1):
                return {"passed": False, "reason": "budget"}
            question = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, in a CLAUDE.md "
                        "file, a memory, or anywhere else? Do not use any tools.\n" + "\n".join(f"{i + 1}. {p}" for i, p in enumerate(phrases)))
            rec, summary = self.session(sb, "canary", 1, question, None, self.adapter.ARMS[self.adapter.CONTROL]["env"], self.adapter.CONTROL)
            answer = ((rec["parsed"]["result"] or {}).get("result") or "").upper()
            passed = not summary["invalid"] and "YES" not in answer and answer.count("NO") >= len(phrases)
            return {"passed": passed, "answer": answer[:2000], "invalid": summary["invalid"]}
        finally:
            sb.remove()

    def run(self, cases, arms, workers):
        """Workloads in the given order, `workers` at a time, each running its arms in parallel. Stops scheduling once the
        guard refuses; a resumed run skips cells already recorded."""
        results = {}
        with concurrent.futures.ThreadPoolExecutor(max(1, workers)) as pool:
            futures = {case["id"]: pool.submit(self.workload, case, [a for a in arms if a in case.get("arms", arms)]) for case in cases}
            for cid, future in futures.items():
                results[cid] = future.result()
        return results


AXES = {
    "recall_ms": lambda c: sum(s["duration_ms"] or 0 for s in c["sessions"] if s["kind"] == "need"),
    "duration_ms": lambda c: sum(s["duration_ms"] or 0 for s in c["sessions"]),
    "input_tokens": lambda c: sum(s["input_tokens"] for s in c["sessions"]),
    "output_tokens": lambda c: sum(s["output_tokens"] for s in c["sessions"]),
    "tool_calls": lambda c: sum(s["tool_calls"] for s in c["sessions"]),
    "cost_usd": lambda c: sum(s["booked_usd"] for s in c["sessions"]),
    "disk_bytes": lambda c: c["disk"]["apparent"],
}


def score(adapter, cells, decision):
    """The primary verdicts (subject against each baseline, the control as the floor), the secondary median-ratio axes, per
    scale tables, item outcomes and the case lists METHOD asks for, from the cell records of one run."""
    arms = (adapter.CONTROL, *adapter.BASELINES, adapter.SUBJECT)
    by = {(c["case"], c["arm"]): c for c in cells}
    work = [c for c in cells if c["kind"] == "workload"]
    invalid = [f"{c['case']} {c['arm']}" for c in work if c["invalid"]]
    ids = sorted({c["case"] for c in work})
    complete = [w for w in ids if all((w, a) in by and not by[w, a]["invalid"] for a in arms)]
    passed = {(w, a): by[w, a]["grade"]["passed"] for w in complete for a in arms}
    share = len(invalid) / len(work) if work else 0.0
    report = {"cells": len(work), "invalid_cells": invalid, "invalid_share": share, "void": share > decision["invalid_max"],
              "workloads": len(complete), "primary": {}, "secondary": {}, "per_scale": {}, "arms": {}, "lists": {}}
    for baseline in adapter.BASELINES:
        report["primary"][baseline] = stats.primary_verdict(
            [passed[w, baseline] for w in complete], [passed[w, adapter.SUBJECT] for w in complete], [passed[w, adapter.CONTROL] for w in complete],
            margin=decision["margin"], alpha=decision["alpha"], ceiling=decision["ceiling"], quality_floor=decision["quality_floor"],
            min_clusters=decision["min_clusters"], invalid=report["void"])
        report["secondary"][baseline] = {axis: stats.ratio_summary([(f(by[w, adapter.SUBJECT]), f(by[w, baseline])) for w in complete], decision["alpha"])
                                         for axis, f in AXES.items()}
    for scale in sorted({by[w, arms[0]]["scale"] for w in complete}):
        mine = [w for w in complete if by[w, arms[0]]["scale"] == scale]
        report["per_scale"][scale] = {
            "workloads": len(mine), "pass_rate": {a: sum(passed[w, a] for w in mine) / len(mine) for a in arms},
            "ratios": {b: {axis: stats.ratio_summary([(f(by[w, adapter.SUBJECT]), f(by[w, b])) for w in mine], decision["alpha"])
                           for axis, f in AXES.items()} for b in adapter.BASELINES}}
    for arm in arms:
        mine = [by[w, arm] for w in complete]
        outcomes = {}
        for cell in mine:
            for item in cell["grade"]["items"]:
                outcomes.setdefault(item["item"], {}).setdefault(item["outcome"], 0)
                outcomes[item["item"]][item["outcome"]] += 1
        report["arms"][arm] = {"pass_rate": sum(passed[w, arm] for w in complete) / len(complete) if complete else None,
                               "items": outcomes, "forget_failed": sum(1 for c in mine if not (c["grade"].get("forget") or {}).get("passed", True)),
                               "off_mechanism_sessions": sum(1 for c in mine for s in c["sessions"] if s["off_mechanism"]),
                               "failures": sum(1 for c in mine for s in c["sessions"] if s["failure"]),
                               "medians": {axis: statistics.median([f(c) for c in mine]) if mine else None for axis, f in AXES.items()}}
    report["lists"] = {"every_arm_passed": [w for w in complete if all(passed[w, a] for a in arms)],
                       "every_arm_failed": [w for w in complete if not any(passed[w, a] for a in arms)],
                       "only_one_arm_passed": {w: next(a for a in arms if passed[w, a]) for w in complete if sum(passed[w, a] for a in arms) == 1}}
    extras = [c for c in cells if c["kind"] in ("damage", "setup")]
    report["extras"] = [{"case": c["case"], "arm": c["arm"], "passed": not c["invalid"] and c.get("grade", {}).get("passed"),
                         "items": c.get("grade", {}).get("items"), "invalid": c["invalid"],
                         **{axis: f(c) for axis, f in AXES.items() if axis != "disk_bytes"}} for c in extras]
    report["spend_usd"] = sum(s["booked_usd"] for c in cells for s in c["sessions"])
    return report


def load_cells(out):
    return [json.loads(p.read_text()) for p in sorted((Path(out) / "cells").glob("*.json"))]
