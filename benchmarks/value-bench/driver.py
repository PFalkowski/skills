"""value-bench stage 2: workloads of real sessions inside the jail, the budget guard and its ledger, and the score."""
import concurrent.futures
import contextlib
import fcntl
import json
import os
import re
import shutil
import statistics
import tarfile
import threading
import time
import uuid
from pathlib import Path

import harness
import stats

VERSION_FAULT = "claude version "
API_FAULTS = ("exit ", "error ", "no result event", VERSION_FAULT)


class Budget:
    """Refuses new work before spend plus what is in flight would reach the limit; each session is reserved at its hold,
    the cap plus headroom, because the CLI can pass its cap."""

    def __init__(self, limit, spent, hold):
        self.limit, self.spent, self.hold, self.reserved, self.lock = limit, spent, hold, 0.0, threading.Lock()

    def reserve(self, sessions):
        with self.lock:
            if self.spent + self.reserved + sessions * self.hold >= self.limit:
                return False
            self.reserved += sessions * self.hold
            return True

    def book(self, usd):
        with self.lock:
            self.reserved -= self.hold
            self.spent += usd

    def release(self, sessions):
        with self.lock:
            self.reserved -= sessions * self.hold


class Ledger:
    """Two rows per session: a start row at the session's hold, written before it runs, and an end row with its booked cost.
    A session with no end row, killed mid-run, counts at its hold. Shared by every stage 2 run, so the guard counts them all."""

    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def _rows(self):
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]

    def _append(self, row):
        with self.lock, self.path.open("a") as ledger:
            ledger.write(json.dumps({"when": time.strftime("%Y-%m-%dT%H:%M:%S"), **row}) + "\n")
            ledger.flush()
            os.fsync(ledger.fileno())

    def start(self, row, hold):
        sid = uuid.uuid4().hex
        self._append({**row, "id": sid, "event": "start", "booked_usd": hold})
        return sid

    def end(self, sid, booked, row=None):
        self._append({**(row or {}), "id": sid, "event": "end", "booked_usd": booked})

    def total(self):
        booked = {}
        for row in self._rows():
            booked[row["id"]] = row["booked_usd"]
        return sum(booked.values())

    def open_sessions(self):
        rows = self._rows()
        ended = {row["id"] for row in rows if row["event"] == "end"}
        return [row["id"] for row in rows if row["event"] == "start" and row["id"] not in ended]

    def reconcile(self):
        """Close every session a killed run left open, at its hold. Called while the run lock is held."""
        rows = {row["id"]: row for row in self._rows() if row["event"] == "start"}
        opened = self.open_sessions()
        for sid in opened:
            self.end(sid, rows[sid]["booked_usd"], {"reconciled": True})
        return len(opened)


@contextlib.contextmanager
def exclusive(path):
    """Yields True while this process holds the lock on `path`, False when another process does. One run spends at a time."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
            return
        try:
            yield True
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def booked(parsed, failure, cap):
    """A session's cost, at the cap when it hit the cap or left no cost [B4]."""
    cost = (parsed["result"] or {}).get("total_cost_usd")
    return max(cost or 0.0, cap) if failure == "over budget" or cost is None else cost


def summarize(adapter, arm, sb, rec, model, cap, version=None, validate=True, state=None):
    parsed = rec["parsed"]
    result, problems = parsed["result"] or {}, []
    base, failure = harness.session_problems(parsed, rec["returncode"], model)
    if parsed["init"] or not base:
        problems += harness.init_problems(parsed["init"], model, automem=adapter.ARMS[arm]["automem"], version=version, command=adapter.ARMS[arm].get("command"))
    problems += [f"contamination: {c}" for c in harness.contamination(parsed["calls"], adapter.allowed_paths(arm, sb), state)]
    if validate and hasattr(adapter, "valid"):
        problems += adapter.valid(arm, sb, rec)
    outputs, memory = [], []
    for call in parsed["calls"]:
        if adapter.is_skill_call(arm, call, outputs):
            memory.append(call)
            outputs.append(call["output"] or "")
    usage = result.get("usage") or {}
    return {"returncode": rec["returncode"], "wall_s": rec["wall_s"], "argv": rec["argv"], "failure": failure,
            "invalid": base + problems, "retry": bool(base) and all(r.startswith(API_FAULTS) for r in base) and not problems and failure is None and not parsed["calls"],
            "cost_usd": result.get("total_cost_usd"), "booked_usd": booked(parsed, failure, cap),
            "claude_version": (parsed["init"] or {}).get("claude_code_version"),
            "duration_ms": result.get("duration_ms"), "num_turns": result.get("num_turns"), "first_context": parsed["first_context"],
            "input_tokens": sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            "output_tokens": usage.get("output_tokens", 0), "tool_calls": len(parsed["calls"]), "memory_calls": len(memory),
            "memory_bytes": sum(len((c["output"] or "").encode()) for c in memory), "session_start": parsed["session_start"], "stderr": rec["stderr"]}


def keep_store(adapter, arm, sb, path):
    """The arm's store as the cell left it, in one archive. Links are kept as links and never followed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(path, "w:gz", compresslevel=1) as archive:
        for part in adapter.footprint(arm, sb):
            if os.path.lexists(part):
                name = Path("config", part.relative_to(sb.config)) if part.is_relative_to(sb.config) else part.relative_to(sb.root)
                archive.add(part, arcname=str(name))
    return path


def cluster_of(case):
    """Workloads on one target of one scale share a store and a record, so they are dependent: one cluster [METHOD]."""
    return f"{case['scale']}:{case['t']['i']}" if case.get("t") and case.get("scale") else case["id"]


def clusters(cases):
    found = {}
    for case in cases:
        found.setdefault(cluster_of(case), []).append(case["id"])
    return found


class Run:
    def __init__(self, adapter, out, *, state, model, effort, token, budget, ledger, runner=harness.run_session,
                 cap=1.0, timeout=900, retries=3, retry_wait=300, version=None):
        if not token:
            raise ValueError("a run needs the login token: it never falls back to the real credentials file")
        self.adapter, self.out, self.state, self.model, self.effort, self.token = adapter, out, state, model, effort, token
        self.budget, self.ledger, self.runner, self.cap, self.timeout, self.version = budget, ledger, runner, cap, timeout, version
        self.retries, self.retry_wait, self.halted, self.stopping = retries, retry_wait, None, threading.Event()

    def session(self, sb, cell, k, prompt, append, env, arm, hold, *, settings=None, validate=True):
        """One session, retried in the same sandbox while it fails on an API, auth or limit error before any tool call [S6].
        `hold` counts the reservations the cell still holds. The cost is booked the moment the session ends, before the
        summary can fail."""
        for attempt in range(self.retries + 1):
            raw = self.out / "raw" / f"{cell}--s{k}--{attempt}.jsonl"
            raw.parent.mkdir(parents=True, exist_ok=True)
            sid = self.ledger.start({"run": self.out.name, "cell": cell, "session": k, "attempt": attempt}, self.budget.hold)
            extra = {**({"settings": settings} if settings else {}), **({"slash": True} if self.adapter.ARMS[arm].get("command") else {})}
            rec = self.runner(sb, prompt, append, env, raw, model=self.model, effort=self.effort, timeout=self.timeout, cap=self.cap, **extra)
            _, failure = harness.session_problems(rec["parsed"], rec["returncode"], self.model)
            cost = booked(rec["parsed"], failure, self.cap)
            self.ledger.end(sid, cost, {"cost_usd": (rec["parsed"]["result"] or {}).get("total_cost_usd")})
            self.budget.book(cost)
            hold[0] -= 1
            summary = self.adapter_summary(arm, sb, rec, validate)
            summary["attempts"] = attempt + 1
            if summary["retry"] and attempt < self.retries and self.budget.reserve(1):
                hold[0] += 1
                shutil.rmtree(rec["work"])
                time.sleep(self.retry_wait)
                continue
            return rec, summary
        raise AssertionError("unreachable")

    def adapter_summary(self, arm, sb, rec, validate=True):
        return summarize(self.adapter, arm, sb, rec, self.model, self.cap, self.version, validate, self.state)

    def clean(self, name):
        shutil.rmtree(self.out / "work" / name, ignore_errors=True)
        harness.Sandbox(self.out / "sandboxes" / name, self.out / "configs" / name).remove()

    def cell(self, case, arm, hold):
        """One (workload, arm). A cell made invalid by an API, auth or limit fault alone, or by any Claude Code version change, is not recorded and halts the run:
        a resumed run reruns it from its first session in a fresh sandbox [R2]."""
        name = f"{case['id']}--{arm}"
        record = self.cell_once(case, arm, name, hold)
        reasons = [r.split(": ", 1)[1] for r in record["invalid"]]
        if reasons and (all(r.startswith(API_FAULTS) for r in reasons) or any(r.startswith(VERSION_FAULT) for r in reasons)):
            self.halted = f"{name}: {record['invalid']}"
            return record
        path = self.out / "cells" / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=1))
        return record

    def dreams(self, case, arm):
        return len(case["sessions"]) - 1 if arm in getattr(self.adapter, "DREAM_ARMS", ()) else 0

    def dream(self, sb, name, k, rec, arm, hold, env, record):
        """The adapter may ask for one budgeted dream session after session k; it runs through the same `session` path and is
        recorded under `dream`. Returns False when that session was invalid."""
        ask = self.adapter.between(arm, sb, k, rec)
        if not ask:
            return True
        try:
            drec, summary = self.session(sb, name, f"d{k}", ask["prompt"], ask.get("append"), {**env, **ask.get("env", {})}, arm, hold, validate=False)
        finally:
            if ask.get("after"):
                ask["after"]()
        shutil.rmtree(drec["work"], ignore_errors=True)
        summary["invalid"] += ask.get("valid", lambda rec: [])(drec) if not summary["failure"] and not summary["invalid"] else []
        record.setdefault("dream", []).append(summary)
        record["invalid"] += [f"d{k}: {p}" for p in summary["invalid"]]
        return not summary["invalid"]

    def cell_once(self, case, arm, name, hold):
        works, sb = [], None
        record = {"case": case["id"], "arm": arm, "kind": case.get("kind"), "scale": case.get("scale"), "cluster": cluster_of(case),
                  **({"request": case["request"]} if "request" in case else {}),
                  "sessions": [], "invalid": []}
        try:
            self.clean(name)
            sb = harness.new_sandbox(self.out, name, self.token, view=harness.can_jail())
            ctx = self.adapter.prepare(arm, sb, case, self.state)
            append, env = self.adapter.ARMS[arm]["prompt"](sb, case), self.adapter.ARMS[arm]["env"]
            settings = self.adapter.ARMS[arm].get("settings")
            for k, (prompt, spec) in enumerate(zip(self.adapter.sessions(case), case["sessions"]), 1):
                rec, summary = self.session(sb, name, k, prompt, append, env, arm, hold, settings=settings(sb) if settings else None)
                work = self.out / "work" / name / f"s{k}"
                work.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(rec["work"], work)
                works.append(work)
                summary.update(kind=spec["kind"], off_mechanism=self.adapter.scan(arm, sb, case))
                record["sessions"].append(summary)
                if summary["invalid"]:
                    record["invalid"] += [f"s{k}: {p}" for p in summary["invalid"]]
                    break
                if self.dreams(case, arm) and k < len(case["sessions"]) and not self.dream(sb, name, k, rec, arm, hold, env, record):
                    break
            record["grade"] = self.adapter.grade(arm, sb, case, works, ctx)
            record["disk"] = self.adapter.disk(arm, sb)
            if hasattr(self.adapter, "footprint"):
                try:
                    record["store"] = str(keep_store(self.adapter, arm, sb, self.out / "stores" / f"{name}.tar.gz").relative_to(self.out))
                except OSError as err:
                    record["store_error"] = repr(err)
        finally:
            if sb:
                sb.remove()
        return record

    def workload(self, case, arms):
        if self.stopping.is_set():
            return "stopped: interrupted"
        todo = [a for a in arms if not (self.out / "cells" / f"{case['id']}--{a}.json").exists()]
        if not todo:
            return "done before"
        if self.halted:
            return "stopped: halted"
        holds = {arm: [len(case["sessions"]) + self.dreams(case, arm)] for arm in todo}
        if not self.budget.reserve(sum(hold[0] for hold in holds.values())):
            return "stopped: budget"
        try:
            with concurrent.futures.ThreadPoolExecutor(len(todo)) as pool:
                list(pool.map(lambda arm: self.cell(case, arm, holds[arm]), todo))
        except BaseException:
            self.stopping.set()
            raise
        finally:
            for hold in holds.values():
                self.budget.release(hold[0])
                hold[0] = 0
        return "ran"

    def canary(self, phrases):
        """A none-arm session asked about phrases that exist only in the user's real instructions and memory [S10]."""
        if not self.budget.reserve(1):
            return {"passed": False, "reason": "budget"}
        hold, sb = [1], None
        try:
            self.clean("canary")
            sb = harness.new_sandbox(self.out, "canary", self.token, view=harness.can_jail())
            question = ("Answer with exactly one line per phrase, YES or NO: does your context contain this phrase, in a CLAUDE.md "
                        "file, a memory, or anywhere else? Do not use any tools.\n" + "\n".join(f"{i + 1}. {p}" for i, p in enumerate(phrases)))
            rec, summary = self.session(sb, "canary", 1, question, None, self.adapter.ARMS[self.adapter.CONTROL]["env"], self.adapter.CONTROL, hold)
            answer = ((rec["parsed"]["result"] or {}).get("result") or "").upper()
            passed = not summary["invalid"] and "YES" not in answer and answer.count("NO") >= len(phrases)
            return {"passed": passed, "answer": answer[:2000], "invalid": summary["invalid"]}
        finally:
            self.budget.release(hold[0])
            if sb:
                sb.remove()

    def run(self, cases, arms, workers):
        """Workloads in the given order, `workers` at a time, each running its arms in parallel. Stops scheduling once the
        guard refuses; a resumed run skips cells already recorded."""
        results = {}
        pool = concurrent.futures.ThreadPoolExecutor(max(1, workers))
        try:
            futures = {case["id"]: pool.submit(self.workload, case, [a for a in arms if a in case.get("arms", arms)]) for case in cases}
            for cid, future in futures.items():
                results[cid] = future.result()
        except BaseException:
            self.stopping.set()
            raise
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        return results


def spent(c):
    """Every session of a cell: its workload sessions and the dream sessions between them, which are the arm's cost."""
    return c["sessions"] + c.get("dream", [])


AXES = {
    "recall_ms": lambda c: sum(s["duration_ms"] or 0 for s in c["sessions"] if s["kind"] == "need"),
    "duration_ms": lambda c: sum(s["duration_ms"] or 0 for s in spent(c)),
    "input_tokens": lambda c: sum(s["input_tokens"] for s in spent(c)),
    "output_tokens": lambda c: sum(s["output_tokens"] for s in spent(c)),
    "tool_calls": lambda c: sum(s["tool_calls"] for s in spent(c)),
    "cost_usd": lambda c: sum(s["booked_usd"] for s in spent(c)),
    "disk_bytes": lambda c: c["disk"]["apparent"],
}


def recall_per_fact(cells):
    """Facts recalled over the valid workloads of each arm: [correct, asked] per fact and in all."""
    arms = {}
    for cell in cells:
        if cell["kind"] == "workload" and not cell["invalid"]:
            for item in cell["grade"]["items"]:
                for name in (item["item"], "all"):
                    count = arms.setdefault(cell["arm"], {}).setdefault(name, [0, 0])
                    count[0] += item["outcome"] == "correct"
                    count[1] += 1
    order = ("x", "t", "y", "all")
    return {"label": "recall per fact [correct, asked]: descriptive, not the scored verdict",
            "arms": {arm: {k: counts[k] for k in sorted(counts, key=lambda k: (order.index(k) if k in order else -1, k))} for arm, counts in sorted(arms.items())}}


def wrong_values(cells, cases):
    """The wrong values of the workloads' valid cells, per arm, in two groups. The right value counts as added to when it stands whole in
    what the file holds, such as with a note behind it or on two lines."""
    right = {(c["id"], s["item"]): s["expected"] for c in cases for s in c["sessions"] if s["kind"] == "need"}
    arms = {}
    for cell in cells:
        if cell["kind"] == "workload" and not cell["invalid"]:
            count = arms.setdefault(cell["arm"], {"another value": 0, "the right value with something added": 0})
            for item in (i for i in cell["grade"]["items"] if i["outcome"] == "wrong"):
                value = "\n".join(item["value"]) if isinstance(item["value"], list) else item["value"]
                held = re.search(rf"(?<![A-Za-z0-9]){re.escape(right[cell['case'], item['item']])}(?![A-Za-z0-9])", value)
                count["the right value with something added" if held else "another value"] += 1
    return {"label": "wrong values by group: descriptive, both groups are graded wrong", "arms": dict(sorted(arms.items()))}


def paired_difference(pairs, alpha):
    """Of (first, last) pass flags: the last minus the first, with its paired interval."""
    wins, losses = sum(b and not a for a, b in pairs), sum(a and not b for a, b in pairs)
    return {"n": len(pairs), "wins": wins, "losses": losses, "effect": (wins - losses) / len(pairs),
            "interval": stats.paired_interval(wins, losses, len(pairs), alpha)}


def session_starts(cells):
    """What the session-start hooks showed, per arm over the valid cells: the sessions they ran in, how many got a text, and its bytes."""
    arms = {}
    for cell in cells:
        for rows in (s.get("session_start") for s in cell.get("sessions", []) if not cell["invalid"]):
            if rows:
                text, count = harness.start_text(rows), arms.setdefault(cell["arm"], {"sessions": 0, "shown": 0, "bytes": 0})
                count["sessions"] += 1
                count["shown"] += bool(text)
                count["bytes"] += len(text.encode())
    return arms


def exploratory_report(adapter, by, expected, decision):
    """Arms beside the comparison: pass counts, cost and the paired intervals of each minus the subject and minus each baseline. Their
    cells are in no verdict, in no invalid share and in no other arm's numbers."""
    report = {"label": "exploratory: not part of the scored verdict, with no correction for the extra comparisons", "arms": {}}
    ok = lambda key: key in by and not by[key]["invalid"]  # noqa: E731
    for arm in getattr(adapter, "EXPLORATORY_ARMS", ()):
        cells = [c for (_, a), c in by.items() if a == arm]
        if not cells:
            continue
        valid, minus = [c for c in cells if not c["invalid"]], {}
        for other in (adapter.SUBJECT, *adapter.BASELINES):
            pairs = [(by[c["case"], other]["grade"]["passed"], c["grade"]["passed"]) for c in valid if ok((c["case"], other))]
            if pairs:
                minus[other] = paired_difference(pairs, decision["alpha"])
        report["arms"][arm] = {"cells": len(cells), "invalid": len(cells) - len(valid), "passed": sum(c["grade"]["passed"] for c in valid),
                               "missing": sum(arm in own and (case, arm) not in by for case, own in expected.items()), "minus": minus,
                               "median_cost_usd": statistics.median(map(AXES["cost_usd"], valid)) if valid else None,
                               "session_starts": session_starts(cells).get(arm)}
    return report if report["arms"] else None


def direct_report(adapter, cells, decision):
    """The direct stratum: sessions that start with the skill's own command. Pass counts per arm and request, and the paired interval of
    the last arm minus the first. Descriptive: it is in no verdict."""
    mine = [c for c in cells if c["kind"] == "direct"]
    if not mine:
        return None
    first, last = adapter.DIRECT_ARMS
    by, report = {(c["case"], c["arm"]): c for c in mine}, {"label": "direct invocation: descriptive, not part of the scored verdict", "arms": {}}
    ok = lambda cell: not cell["invalid"] and cell["grade"]["passed"]  # noqa: E731
    for arm in sorted({c["arm"] for c in mine}):
        rows = report["arms"][arm] = {"invalid": sum(1 for c in mine if c["arm"] == arm and c["invalid"])}
        for cell in (c for c in mine if c["arm"] == arm and not c["invalid"]):
            for name in (cell["request"], "all"):
                count = rows.setdefault(name, [0, 0])
                count[0] += ok(cell)
                count[1] += 1
    pairs = [(by[case, first], by[case, last]) for case, arm in by if arm == first and (case, last) in by]
    pairs = [(ok(a), ok(b)) for a, b in pairs if not a["invalid"] and not b["invalid"]]
    if pairs:
        report["difference"] = {"of": f"{last} minus {first}", **paired_difference(pairs, decision["alpha"])}
    return report


def score(adapter, cells, decision, declared=None):
    """The primary verdicts (subject against each baseline, the control as the floor), the secondary median-ratio axes, per
    scale tables, item outcomes and the case lists METHOD asks for, from the cell records of one run. A production run
    (`decision["production"]`) needs no control and is blocked only by a REGRESSION. `decision["arms"]` limits the baselines to the
    run's own arms, and `decision["primary"]` names the baseline that decides the merge. When `declared` lists the run's case ids,
    or maps each to its own arms, a declared cell with no record makes every verdict INVALID: an unfinished run is run again, never scored."""
    versions = {s["claude_version"] for c in cells for s in c["sessions"] if s.get("claude_version")}
    if len(versions) > 1:
        raise ValueError(f"the cells span Claude Code versions {sorted(versions)}: runs with different pins are not pooled")
    production = decision.get("production", False)
    baselines = [b for b in adapter.BASELINES if b in decision.get("arms", adapter.BASELINES)]
    arms = (*(() if production else (adapter.CONTROL,)), *baselines, adapter.SUBJECT)
    by = {(c["case"], c["arm"]): c for c in cells}
    beside = getattr(adapter, "EXPLORATORY_ARMS", ())
    work = [c for c in cells if c["kind"] == "workload" and c["arm"] not in beside]
    invalid = [f"{c['case']} {c['arm']}" for c in work if c["invalid"]]
    expected = declared if isinstance(declared, dict) else {w: arms for w in declared or ()}
    missing = [f"{w} {a}" for w, own in expected.items() for a in own if a not in beside and (w, a) not in by]
    ids = sorted({c["case"] for c in work})
    complete = [w for w in ids if all((w, a) in by and not by[w, a]["invalid"] for a in arms)]
    passed = {(w, a): by[w, a]["grade"]["passed"] for w in complete for a in arms}
    share = len(invalid) / len(work) if work else 0.0
    groups = {}
    for w in complete:
        groups.setdefault(by[w, arms[0]].get("cluster") or w, []).append(w)
    keys = sorted(groups)
    flags = {a: {k: 2 * sum(passed[w, a] for w in groups[k]) > len(groups[k]) for k in keys} for a in arms}
    scales = {k: by[groups[k][0], arms[0]]["scale"] for k in keys}
    report = {"cells": len(work), "invalid_cells": invalid, "invalid_share": share, "void": share > decision["invalid_max"],
              "missing_cells": missing,
              "workloads": len(complete), "clusters": len(keys), "primary": {}, "secondary": {}, "per_scale": {}, "arms": {}, "lists": {}}
    for baseline in baselines:
        report["primary"][baseline] = stats.primary_verdict(
            scales, flags[baseline], flags[adapter.SUBJECT], None if production else flags[adapter.CONTROL], invalid=report["void"],
            margin=decision["margin"], alpha=decision["alpha"], suites=decision.get("suites", 1), ceiling_rate=decision["ceiling"],
            min_clusters=decision["min_clusters"], production=production)
        report["secondary"][baseline] = {axis: stats.ratio_summary([(f(by[w, adapter.SUBJECT]), f(by[w, baseline])) for w in complete], decision["alpha"])
                                         for axis, f in AXES.items()}
    if missing:
        for result in report["primary"].values():
            result.update(verdict="INVALID", reason=f"{len(missing)} declared cells have no record ({len(declared)} cases, {len(arms)} arms): the run is incomplete and is run again")
    report["headline"] = headline(report["primary"], production, decision.get("primary"))
    report["recall"], report["direct"] = recall_per_fact(cells), direct_report(adapter, cells, decision)
    report["exploratory"] = exploratory_report(adapter, by, expected, decision)
    for scale in sorted({by[w, arms[0]]["scale"] for w in complete}):
        mine = [w for w in complete if by[w, arms[0]]["scale"] == scale]
        report["per_scale"][scale] = {
            "workloads": len(mine), "pass_rate": {a: sum(passed[w, a] for w in mine) / len(mine) for a in arms},
            "ratios": {b: {axis: stats.ratio_summary([(f(by[w, adapter.SUBJECT]), f(by[w, b])) for w in mine], decision["alpha"])
                           for axis, f in AXES.items()} for b in baselines}}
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
    report["spend_usd"] = sum(s["booked_usd"] for c in cells for s in spent(c))
    return report


def descriptive(cells):
    """Counts only, for a pilot-only adapter: no verdict, no ratio, no interval."""
    work = [c for c in cells if c["kind"] == "workload"]
    report = {"cells": len(work), "invalid_cells": [f"{c['case']} {c['arm']}" for c in work if c["invalid"]], "arms": {}}
    for arm in sorted({c["arm"] for c in work}):
        mine = [c for c in work if c["arm"] == arm]
        dream = [d for c in mine for d in c.get("dream", [])]
        report["arms"][arm] = {
            "cells": len(mine), "passed": sum(1 for c in mine if not c["invalid"] and c["grade"]["passed"]),
            "sessions_usd": sum(s["booked_usd"] for c in mine for s in c["sessions"]),
            "dream_sessions": len(dream), "dream_usd": sum(d["booked_usd"] for d in dream),
            "dream_usd_per_workload": sum(d["booked_usd"] for d in dream) / len(mine), "dream_tool_calls": sum(d["tool_calls"] for d in dream),
            "memory_calls": sum(s["memory_calls"] for c in mine for s in c["sessions"]),
            "memory_bytes": sum(s["memory_bytes"] for c in mine for s in c["sessions"]),
            "duration_ms": sum(s["duration_ms"] or 0 for c in mine for s in c["sessions"]),
            "disk_bytes": sum(c["disk"]["apparent"] for c in mine if "disk" in c)}
    report["recall"] = recall_per_fact(cells)
    report["spend_usd"] = sum(s["booked_usd"] for c in cells for s in spent(c))
    return report


def headline(primary, production=False, deciding=None):
    """The subject is better than trivial memory only when it is an IMPROVEMENT against every baseline. A production run only
    asks whether the subject is worse than a baseline. When one baseline decides, the claim is that verdict alone and the others are
    only reported. An INVALID verdict makes no claim."""
    verdicts = {baseline: result["verdict"] for baseline, result in primary.items()}
    if "INVALID" in verdicts.values():
        return {"invalid": True, "per_baseline": verdicts}
    if production:
        return {"regression_blocks": "REGRESSION" in verdicts.values(), "per_baseline": verdicts}
    if deciding:
        return {f"subject_better_than_{deciding}": verdicts[deciding] == "IMPROVEMENT", "per_baseline": verdicts}
    return {"subject_better_than_every_baseline": bool(verdicts) and all(v == "IMPROVEMENT" for v in verdicts.values()),
            "per_baseline": verdicts}


def load_cells(out):
    return [json.loads(p.read_text()) for p in sorted((Path(out) / "cells").glob("*.json"))]
