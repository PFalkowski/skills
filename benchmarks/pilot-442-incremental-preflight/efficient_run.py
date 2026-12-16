#!/usr/bin/env python3
"""Run and score the efficient design (README.md, adopted amendment) with harness.py and the pinned copy of efficient.py.

  efficient_run.py schedule --model sonnet|opus            the case order, looks and session bounds; no session runs
  efficient_run.py run --model M --state DIR --claude BIN  gates first, then one batch of cases per declared look, in chunks of
                                                           3 sessions; stops when every claim is decided, a gate regresses, a row
                                                           is invalid or off the pin, or the next chunk could pass the shared cap
  efficient_run.py report --model M --state DIR            the verdict from the recorded rows, plus the declared saving checks
  efficient_run.py scored --state PARENT --claude BIN     the whole scored run under one lock: both isolation checks, Sonnet, Opus
  efficient_run.py isolation --model M --state DIR --claude BIN   verify_isolation.py, charged to the shared ledger
  efficient_run.py smoke --state DIR --claude BIN          one development case, control and A, Sonnet, in a scratch folder

One ledger file, ledger.jsonl in the parent of the state folders, charges every session of the comparison: both models, the
isolation checks and any rerun in a new folder (final-sonnet-<suffix>); the 40 USD cap covers all of it.
A run resumes from the rows already in DIR/results.jsonl. Exit code: 0 IMPROVEMENT or NO_MEANINGFUL_CHANGE, 1 REGRESSION,
2 INCONCLUSIVE, 3 INVALID, 4 spend cap reached.
"""
import argparse
import contextlib
import fcntl
import importlib.util
import json
import os
import random
import statistics
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402
import score as folder_score  # noqa: E402

_spec = importlib.util.spec_from_file_location("benchmark_skill_efficient", HERE / "pinned_efficient.py")
efficient = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(efficient)

JOBS = 3
TOTAL_CAP_USD = 40.0
PLANNED_MAX_USD = {"sonnet": 21.0, "opus": 14.8}
ISOLATION_SESSION_USD = 1.0
ARM_BITS = {"control": "control", "a": "0", "b": "1"}
SUBSAMPLE = {"seed": 442, "fraction": 0.25}
MODELS = {
    "sonnet": {"id": "claude-sonnet-5-5", "gate_trials": 2, "subsample": None, "session_budget_usd": 0.6},
    "opus": {"id": "claude-opus-5-5", "gate_trials": 1, "subsample": SUBSAMPLE, "looks": [1.0], "session_budget_usd": 1.0, "min_clusters": 12},
}


_HELD = set()


@contextlib.contextmanager
def hold(ledger):
    """An exclusive OS lock on a file beside the ledger for as long as the block runs; refuses (Stop 4) while another process holds it.
    The same process may take it again inside its own block, so `scored` can hold it across isolation and both models."""
    path = Path(ledger).with_suffix(".lock")
    if path in _HELD:
        yield
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop(4, f"STOP: another run holds {path}")
        _HELD.add(path)
        try:
            yield
        finally:
            _HELD.discard(path)
            fcntl.flock(handle, fcntl.LOCK_UN)


class Stop(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def load_cases(split):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]


def case_modes():
    return {c["id"]: fixturegen.build(c)["key"]["mode"] for s in ("test", "gate") for c in load_cases(s)}


def subsample(cases, sub):
    """The same stratified pick efficient.schedule makes: per stratum, round(fraction x size) cases drawn with Random("<seed>-<stratum>")
    (Python round, so a half goes to the even count: 18 x 0.25 = 4.5 becomes 4)."""
    by = {}
    for c in cases:
        by.setdefault(c["stratum"], []).append(c["id"])
    keep = set()
    for s in sorted(by):
        keep |= set(random.Random(f"{sub['seed']}-{s}").sample(sorted(by[s]), max(1, round(sub["fraction"] * len(by[s])))))
    return [c for c in cases if c["id"] in keep]


def experiment(model):
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    frozen = json.loads((HERE / "decision.json").read_text(encoding="utf-8"))
    cfg = MODELS[model]
    modes = case_modes()
    cases = [{"id": c["id"], "stratum": "incremental" if modes[c["id"]] == "incremental" else "full"} for c in load_cases("test")]
    total = sum(s["cases"] for s in plan["strata"].values())
    mix = {s: v["cases"] / total for s, v in plan["strata"].items()}
    if cfg["subsample"]:
        cases = subsample(cases, cfg["subsample"])
    decision = {**{k: frozen[k] for k in ("margin", "alpha", "min_clusters", "quality_floor", "ceiling_rate", "last_allowed_suite", "earlier_suite_effects")},
                "futility": plan["decision"]["futility"], "sampling": "representative", "holdout_frozen": True, "grader_validated": True}
    decision["min_clusters"] = cfg.get("min_clusters", decision["min_clusters"])
    return {"edits": plan["edits"], "cases": cases, "gate_cases": [c["id"] for c in load_cases("gate")], "gate_trials": cfg["gate_trials"],
            "mix": mix, "seed": plan["seed"], "looks": cfg.get("looks", plan["looks"]), "control_fraction": plan["control_fraction"],
            "arms_per_case": plan["arms_per_case"], "decision": decision}


def read_rows(state):
    path = Path(state) / "results.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def ledger_path(state):
    return Path(state).parent / "ledger.jsonl"


def spent(ledger):
    """USD charged in the ledger file: each reservation counts in full until it is settled with the actual cost."""
    path = Path(ledger)
    reserved, settled = {}, {}
    for line in (path.read_text(encoding="utf-8").splitlines() if path.exists() else []):
        entry = json.loads(line)
        (settled if entry["kind"] == "settle" else reserved)[entry["id"]] = entry["usd"]
    return sum(settled.get(i, usd) for i, usd in reserved.items())


def reserve(ledger, usd, cap, note):
    """Charge usd for work about to start, or stop when it could pass the cap. A session that dies leaves its reservation standing."""
    now = spent(ledger)
    if now + usd > cap:
        raise Stop(4, f"STOP: {now:.2f} USD charged plus {usd:.2f} for {note} could pass the {cap} USD cap")
    entry = {"id": uuid.uuid4().hex, "kind": "reserve", "usd": round(usd, 6), "note": note}
    with Path(ledger).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")
    return entry["id"]


def settle(ledger, ident, usd):
    with Path(ledger).open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"id": ident, "kind": "settle", "usd": round(usd, 6)}) + "\n")


def isolation_cost(folder, per_session=ISOLATION_SESSION_USD, sessions=3):
    """Actual USD of verify_isolation's sessions from their result events; a session with no result counts at per_session."""
    total = 0.0
    for name in ("neutral", "repo-with-harness-flags", "repo-default-flags"):
        path = Path(folder) / f"isolation-{name}.jsonl"
        cost = None
        for line in (path.read_text(encoding="utf-8").splitlines() if path.exists() else []):
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if event.get("type") == "result" and event.get("total_cost_usd") is not None:
                cost = event["total_cost_usd"]
        total += cost if cost is not None else per_session
    return total


def to_rows(results, gates):
    rows = []
    for r in results:
        if r["case"] in gates:
            rows.append({"case": r["case"], "arm": ARM_BITS[r["arm"]], "trial": r["trial"], "pass": bool(r["passed_base"])})
        else:
            rows.append({"case": r["case"], "arm": ARM_BITS[r["arm"]], "pass": bool(r["passed"])})
    return rows


def integrity_problems(results, model):
    """Invalid rows, a Claude Code version other than the pin or a model other than the experiment's on any row, too many denials."""
    pinned = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))["claude_version"]
    problems = [f"{r['case']} {r['arm']} {r['trial']}: {r['invalid']}" for r in results if r["invalid"]]
    for r in results:
        if r.get("claude_version") != pinned or r.get("model") != MODELS[model]["id"]:
            problems.append(f"{r['case']} {r['arm']} {r['trial']}: version {r.get('claude_version')} model {r.get('model')}, wanted {pinned} {MODELS[model]['id']}")
    denied = sum(bool(r.get("denials")) for r in results)
    if results and denied / len(results) > 0.15:
        problems.append(f"permission denials in {denied} of {len(results)} runs")
    return problems


def analyse(spec, sched, results, extra_problems=()):
    """efficient.py's verdict from the rows, or INVALID for an invalid run, a duplicate cell, or any extra problem."""
    if extra_problems:
        return {"verdict": "INVALID", "errors": list(extra_problems)}
    try:
        obs, gate = efficient.to_obs(spec, sched, to_rows(results, {g["case"] for g in sched["gates"]}))
    except (ValueError, KeyError) as exc:
        return {"verdict": "INVALID", "errors": [str(exc)]}
    return efficient.evaluate(spec, sched, obs, gate)


def extras(spec, sched, results, report):
    """The declared saving and the base-quality non-inferiority from decision.json, over the cases the run used."""
    frozen = json.loads((HERE / "decision.json").read_text(encoding="utf-8"))
    used = [r["case"] for r in sched["cases"][:report.get("cases_used", 0)]]
    by = {(r["case"], r["arm"]): r for r in results if r["case"] in used and r["trial"] == 0}
    modes = case_modes()
    incremental = [c for c in used if modes[c] == "incremental"]
    base = {a: {c: by[(c, a)]["passed_base"] for c in used if (c, a) in by} for a in ("a", "b")}
    wins = sum(base["b"][c] and not base["a"][c] for c in used)
    losses = sum(base["a"][c] and not base["b"][c] for c in used)
    n = len(used)
    low, high = folder_score.paired_interval(wins, losses, n, frozen["alpha"]) if n else (0.0, 0.0)
    effect = (wins - losses) / n if n else 0.0
    out = {"cases_used": n, "base_quality": {"wins": wins, "losses": losses, "effect": round(effect, 3), "interval": [round(low, 3), round(high, 3)],
                                             "non_inferior": effect >= -frozen["margin"] and high >= -frozen["margin"]}}
    if incremental:
        med = lambda arm, f: statistics.median(f(by[(c, arm)]) for c in incremental)
        unneeded = med("b", lambda r: len(r["metrics"]["unneeded_reads"]))
        bytes_a, bytes_b = med("a", lambda r: r["metrics"]["gh_bytes"]), med("b", lambda r: r["metrics"]["gh_bytes"])
        tokens_a, tokens_b = med("a", lambda r: r["tokens"]), med("b", lambda r: r["tokens"])
        d = frozen["saving"]
        out["saving"] = {"incremental_clusters": len(incremental), "median_unneeded_bodies_read_b": unneeded,
                         "tracker_bytes_ratio_a_over_b": round(bytes_a / bytes_b, 2) if bytes_b else None,
                         "token_ratio_b_over_a": round(tokens_b / tokens_a, 3) if tokens_a else None,
                         "met": bool(unneeded <= d["max_median_unchanged_bodies_read_b"] and bytes_b and bytes_a / bytes_b >= d["min_median_tracker_bytes_ratio_a_over_b"]
                                     and tokens_a and tokens_b <= tokens_a * d["max_median_token_ratio_b_over_a"])}
    claim = report.get("claims", {}).get("full")
    if claim and claim["verdict"] in ("IMPROVEMENT", "NO_MEANINGFUL_CHANGE") and not (out["base_quality"]["non_inferior"] and out.get("saving", {}).get("met")):
        out["downgraded_from"] = claim["verdict"]
        claim["verdict"], claim["reason"] = "INCONCLUSIVE", "cost claim: base quality not non-inferior or declared saving not met"
    return out


def exit_code(report):
    verdicts = {c["verdict"] for c in report.get("claims", {}).values()} or {report.get("verdict")}
    return 3 if "INVALID" in verdicts else 1 if "REGRESSION" in verdicts else 0 if verdicts <= {"IMPROVEMENT", "NO_MEANINGFUL_CHANGE"} else 2


def harness(state, name, split, cases, arms, trials, env):
    command = [sys.executable, str(HERE / "harness.py"), "--state", str(state), "--run-name", name, "--splits", split, "--cases", *cases,
               "--arms", *arms, "--trials", str(trials), "--jobs", str(JOBS)]
    subprocess.run(command, env=env, check=True)


def run_cells(state, name, split, cases, arms, trials, model, budget, env, cap, ledger):
    """Run cases x arms x trials in chunks of at most JOBS sessions. Before a chunk: spent plus every session at its budget must stay
    under the cap. After a chunk: no row may be invalid or off the pin."""
    per_chunk = max(1, JOBS // trials)
    for arm in arms:
        done = {(r["case"], r["arm"], r["trial"]) for r in read_rows(state)}
        todo = [c for c in cases if any((c, arm, t) not in done for t in range(trials))]
        for i in range(0, len(todo), per_chunk):
            chunk = todo[i:i + per_chunk]
            ident = reserve(ledger, len(chunk) * trials * budget, cap, f"the next chunk of {len(chunk) * trials} sessions at {budget} USD each")
            harness(state, name, split, chunk, [arm], trials, env)
            by = {(r["case"], r["arm"], r["trial"]): r for r in read_rows(state)}
            actual = sum(by[(c, arm, t)]["cost_usd"] if (c, arm, t) in by and by[(c, arm, t)]["cost_usd"] is not None else budget
                         for c in chunk for t in range(trials))
            settle(ledger, ident, actual)
            problems = integrity_problems(read_rows(state), model)
            if problems:
                raise Stop(3, "INVALID: " + "; ".join(problems[:5]))


def subject_env(claude, model, budget):
    return {**os.environ, "CLAUDE_BIN": str(HERE / "claude_model.sh"), "PILOT442_REAL_CLAUDE": str(claude), "PILOT442_MODEL": MODELS[model]["id"],
            "PILOT442_SESSION_BUDGET_USD": str(budget), "DISABLE_AUTOUPDATER": "1"}


def run(model, state, claude):
    try:
        with hold(ledger_path(Path(state).expanduser().resolve())):
            return run_locked(model, state, claude)
    except Stop as stop:
        print(stop.message, flush=True)
        return stop.code


def run_locked(model, state, claude):
    cfg, spec = MODELS[model], experiment(model)
    sched = efficient.schedule(spec)
    pinned = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))["claude_version"]
    if Path(claude).name != pinned:
        raise Stop(3, f"the binary {claude} is not the pinned version {pinned}")
    state = Path(state).expanduser().resolve()
    if not state.name.startswith(f"final-{model}"):
        raise Stop(3, f"the state folder must be named final-{model}, or final-{model}-<suffix> for a rerun")
    state.mkdir(parents=True, exist_ok=True)
    ledger = ledger_path(state)
    budget = cfg["session_budget_usd"]
    env = subject_env(claude, model, budget)
    name = state.name
    own = sum(r["cost_usd"] if r["cost_usd"] is not None else budget for r in read_rows(state))
    left = TOTAL_CAP_USD - spent(ledger)
    if left < PLANNED_MAX_USD[model] - own:
        print(f"STOP: {left:.2f} USD of the {TOTAL_CAP_USD} USD cap is left, less than the {PLANNED_MAX_USD[model] - own:.2f} USD this run may still need", flush=True)
        return 4

    def check():
        return analyse(spec, sched, read_rows(state), integrity_problems(read_rows(state), model))

    try:
        run_cells(state, name, "gate", [g["case"] for g in sched["gates"]], ["a", "b"], cfg["gate_trials"], model, budget, env, TOTAL_CAP_USD, ledger)
        report = check()
        for i, n_now in enumerate(sched["looks"]):
            if report.get("stop") in ("critical case", "all claims decided") or report.get("verdict") == "INVALID":
                break
            rows = sched["cases"][:n_now]
            run_cells(state, name, "test", [r["case"] for r in rows], ["a", "b"], 1, model, budget, env, TOTAL_CAP_USD, ledger)
            run_cells(state, name, "test", [r["case"] for r in rows if r["control"]], ["control"], 1, model, budget, env, TOTAL_CAP_USD, ledger)
            report = check()
            print(f"look {i + 1} ({n_now} cases): stop={report.get('stop')} charged={spent(ledger):.2f} USD", flush=True)
    except Stop as stop:
        print(stop.message, flush=True)
        return stop.code
    print(json.dumps(report.get("claims", report), indent=1))
    return exit_code(report)


def isolation(model, state, claude):
    """verify_isolation.py for one model, charged to the shared ledger: 3 sessions reserved at 1 USD, settled from the results."""
    state = Path(state).expanduser().resolve()
    ledger = ledger_path(state)
    env = subject_env(claude, model, ISOLATION_SESSION_USD)
    try:
        with hold(ledger):
            ident = reserve(ledger, 3 * ISOLATION_SESSION_USD, TOTAL_CAP_USD, f"isolation check, {model}")
            code = subprocess.run([sys.executable, str(HERE / "verify_isolation.py"), str(state)], env=env).returncode
            settle(ledger, ident, isolation_cost(state))
            return code
    except Stop as stop:
        print(stop.message, flush=True)
        return stop.code


def scored(parent, claude, suffix=""):
    """The whole scored run under one lock: isolation for both models, then Sonnet, then Opus unless Sonnet is INVALID or stopped."""
    parent = Path(parent).expanduser().resolve()
    tail = f"-{suffix}" if suffix else ""
    codes = {}
    try:
        with hold(parent / "ledger.jsonl"):
            for model in ("sonnet", "opus"):
                code = isolation(model, parent / f"isolation-final-{model}{tail}", claude)
                if code:
                    return code
            for model in ("sonnet", "opus"):
                codes[model] = run(model, parent / f"final-{model}{tail}", claude)
                if codes[model] in (3, 4):
                    break
    except Stop as stop:
        print(stop.message, flush=True)
        return stop.code
    print(json.dumps({"exit_codes": codes}))
    return max(codes.values())


def smoke(state, claude, cases):
    """Development cases, control and arm A only, one trial, Sonnet, in a scratch state folder through the same chunked path; the cap is 0.6 USD."""
    state = Path(state).expanduser().resolve()
    budget = 0.3
    env = subject_env(claude, "sonnet", budget)
    try:
        with hold(state / "ledger.jsonl"):
            run_cells(state, "smoke-sonnet", "dev", cases, ["control", "a"], 1, "sonnet", budget, env, 0.6, state / "ledger.jsonl")
    except Stop as stop:
        print(stop.message)
        return stop.code
    results = read_rows(state)
    print(json.dumps({"rows": [{"case": r["case"], "arm": r["arm"], "passed": r["passed"], "passed_base": r["passed_base"], "invalid": r["invalid"],
                                "cost_usd": r["cost_usd"], "tokens": r["tokens"], "claude_version": r["claude_version"], "model": r["model"]} for r in results],
                      "spent_usd": round(sum(r["cost_usd"] or 0 for r in results), 3), "efficient_rows": to_rows(results, set())}, indent=1))
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["schedule", "run", "report", "smoke", "isolation", "scored"])
    parser.add_argument("--model", choices=sorted(MODELS), default="sonnet")
    parser.add_argument("--state", type=Path)
    parser.add_argument("--claude", type=Path, help="the Claude Code binary to run subjects with")
    parser.add_argument("--suffix", default="", help="scored: rerun folder suffix, final-<model>-<suffix>")
    parser.add_argument("--smoke-cases", nargs="+", default=["d01"], help="development cases for the smoke command")
    options = parser.parse_args()
    spec = experiment(options.model)
    sched = efficient.schedule(spec)
    if options.command == "schedule":
        print(json.dumps({"cases": [r["case"] for r in sched["cases"]], "looks": sched["looks"], "gates": [g["case"] for g in sched["gates"]],
                          "max_sessions": efficient.sessions(sched)}))
        return 0
    if not options.state:
        parser.error("--state is required")
    claude = options.claude or Path.home() / ".local/share/claude/versions" / json.loads((HERE / "arms.json").read_text())["claude_version"]
    if options.command == "scored":
        return scored(options.state, claude, options.suffix)
    if options.command == "isolation":
        return isolation(options.model, options.state, claude)
    if options.command == "smoke":
        return smoke(options.state, claude, options.smoke_cases)
    if options.command == "run":
        return run(options.model, options.state, claude)
    results = read_rows(options.state)
    report = analyse(spec, sched, results, integrity_problems(results, options.model))
    if report.get("verdict") != "INVALID":
        report["extras"] = extras(spec, sched, results, report)
    report["runs"] = len(results)
    report["spent_usd"] = round(sum(r["cost_usd"] or 0 for r in results), 2)
    print(json.dumps(report, indent=1))
    return exit_code(report)


if __name__ == "__main__":
    sys.exit(main())
