#!/usr/bin/env python3
"""value-bench command line.

  verify-jail [--token-file F]       check the jail from inside, no model
  smoke [--split S] [--level L] [--cases ids]
                                     the palace's plumbing with a scripted agent: its templates, jail command, forget check and grade
  generate | freeze | verify         write the adapter's cases; hash them with the code; check the hashes
  templates | selfcheck              seed the per-scale starting stores; check the graders on every frozen case (no model)
  size [--cost-per-workload C]       what the suite can show (METHOD), and the plan's cost rule
  run --run-id R --split S [--level L] [--model M] [--max-spend-usd X] ...
                                     real sessions in the jail, behind the budget guard; --level L with --split dev, reserve or test runs
                                     the split dev-L, reserve-L or test-L, --model picks a calibration model (on test-L only the plan's
                                     two declared runs: suite 1 and the production run), --max-spend-usd caps this run at the spend
                                     booked so far plus X; the dev split never runs the subject arm, except for a pilot-only adapter,
                                     which runs the dev split and nothing else, one workload at a time, and is descriptive: its score
                                     prints counts, no verdict; the scored test-L split lifts that rule, for the declared runs only, and takes its
                                     case list from the declared run in plan.json, so --cases and --per-scale are refused there
  score --run-id R                   the verdicts and tables of one run
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import driver  # noqa: E402
import harness  # noqa: E402
import stats  # noqa: E402

PLATFORM_FILES = ("harness.py", "stats.py", "bench.py", "driver.py", "fixed-date.cjs", "../../benchmark-skill/scripts/score.py",
                  "../../benchmark-skill/scripts/efficient.py")
RESUME_KEYS = ("split", "arms", "cases", "model", "effort", "freeze_commit", "claude_version")
LEVELS = ("L1", "L2", "L3", "L4", "L5", "direct")
RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
HOME_PATH = re.compile(r"(?<![\w.~-])/(home|Users)/(?!(?:dev|box)\b)[^/\s]|^[dl-][rwxsStT-]{9}[.+@]?\s+\d+\s+\S+\s+\S+\s+\d+", re.M)


def home_path_hits(text):
    return [m.group(0) for m in HOME_PATH.finditer(text)]


def freeze(root, files, out):
    out.write_text("".join(f"{hashlib.sha256((root / f).read_bytes()).hexdigest()}  {f}\n" for f in sorted(files)))


def verify(root, frozen):
    changed = []
    for line in frozen.read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = root / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            changed.append(name)
    return changed


def valid_run_id(run_id):
    return bool(run_id) and bool(RUN_ID.match(run_id)) and ".." not in run_id


def freeze_commit(frozen):
    """The last commit that touched the frozen list: what a run records and a resume or a score must still find."""
    done = subprocess.run(["git", "-C", str(REPO), "log", "-1", "--format=%H", "--", str(frozen)], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else ""


def freeze_problems(frozen):
    done = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", str(frozen)], capture_output=True, text=True)
    if done.returncode or done.stdout.strip() or not freeze_commit(frozen):
        return [f"{frozen.name} is not committed: the freeze commit must exist before a run"]
    return []


def claude_version():
    return harness.claude_version()


def claude_pin(pin, version):
    """The first run pins the Claude Code version; every later run must match it. Delete the file only to start a new
    series: runs under different pins are never pooled."""
    if not version:
        return ["`claude --version` printed nothing"]
    if not pin.exists():
        pin.parent.mkdir(parents=True, exist_ok=True)
        pin.write_text(version + "\n")
        return []
    pinned = pin.read_text().strip()
    return [] if pinned == version else [f"Claude Code is {version} but the pin in {pin} is {pinned}"]


def check_resume(out, record):
    """Write run.json on the first start; on a resume the run must be the same one, and the resume is recorded."""
    path = out / "run.json"
    if not path.exists():
        path.write_text(json.dumps({**record, "resumes": []}, indent=1))
        return []
    old = json.loads(path.read_text())
    problems = [f"{key} differs from the run's first start" for key in RESUME_KEYS if old.get(key) != record.get(key)]
    if not problems:
        old["resumes"].append({"when": time.strftime("%Y-%m-%dT%H:%M:%S"), "spent_before_usd": record.get("spent_before_usd")})
        path.write_text(json.dumps(old, indent=1))
    return problems


def adapter_files(adapter):
    folder = HERE / adapter
    own = [p.relative_to(HERE).as_posix() for p in sorted(folder.rglob("*"))
           if p.is_file() and p.suffix in (".py", ".json", ".jsonl") and "__pycache__" not in p.parts]
    return [*PLATFORM_FILES, *own]


def verify_jail(state, token=None):
    marker = f"vb-{uuid.uuid4().hex[:12]}"
    watched = [harness.REAL_CONFIG, harness.HOME / ".claude.json"]
    before = harness.config_listing(watched)
    problems = harness.verify_jail(state / marker, REPO, token)
    if (state / marker).exists():
        shutil.rmtree(state / marker)
    problems += harness.listing_problems(before, harness.config_listing(watched), harness.REAL_CONFIG, marker)
    for problem in problems:
        print(f"FAIL {problem}")
    print("verify-jail: " + ("FAILED" if problems else "the jail holds"))
    return 1 if problems else 0


def load_adapter(name):
    spec = importlib.util.spec_from_file_location(f"value_bench_adapter_{name}", HERE / name / "adapter.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sizing(decision, cost=None, spent=0.0, cases=None):
    """The fixed-design table for the plan's margin and alpha, and the plan's cost rule when a pilot cost is given. Given the
    test cases, also the independent clusters the planned workloads make, which is what the verdict counts."""
    rows = [stats.sizing_row(n, decision["margin"], decision["alpha"]) for n in decision["sizing"]["candidates"]]
    rule = decision["sizing"]
    planned = None
    if cost:
        planned = min(rule["max_workloads"], 4 * math.floor((rule["budget_usd"] - spent) / (4 * rule["safety"] * cost)))
    out = {"rows": rows, "planned_workloads": planned, "floor": decision["min_clusters"]}
    if cases and planned:
        found = len(driver.clusters(pick({"test": cases}, "test", planned // 4)))
        out.update(effective_clusters=found, clusters_row=stats.sizing_row(found, decision["margin"], decision["alpha"]),
                   meets_floor=found >= decision["min_clusters"])
    return out


def pick(cases, split, per_scale=None, ids=None):
    chosen = [c for c in cases[split] if not ids or c["id"] in ids]
    if per_scale:
        seen = {}
        chosen = [c for c in chosen if seen.setdefault(c.get("scale"), []).append(c) or len(seen[c.get("scale")]) <= per_scale]
    return chosen


def case_arms(case, arms):
    return [a for a in arms if a in case.get("arms", arms)]


def together(chosen, arms, workers):
    """How many workloads run at once: each runs its own arms in parallel."""
    return max(1, workers // (max((len(case_arms(c, arms)) for c in chosen), default=0) or len(arms) or 1))


def smoke(adapter, state, cases, out):
    """The subject's plumbing with no model: each case through the real driver with a scripted agent that is always right.
    A failure here is a fault of the templates, the jail command, the forget check or the grader."""
    plan, wanted = adapter.PLAN["stage2"], getattr(adapter, "SMOKE_ARMS", (adapter.SUBJECT,))
    passed, failed = [], []
    for case in cases:
        run = driver.Run(adapter, out, state=state, model=plan["model"], effort=plan["effort"], token="no-model-smoke",
                         budget=driver.Budget(1e9, 0.0, 0.0), ledger=driver.Ledger(out / "ledger.jsonl"), runner=adapter.PlumbingAgent([case]),
                         cap=plan["session_cap_usd"], retries=0)
        try:
            run.run([case], list(wanted), 1)
        except Exception as err:
            failed.append(f"{case['id']}: {err!r}")
            continue
        faults = []
        for arm in case_arms(case, wanted):
            path = out / "cells" / f"{case['id']}--{arm}.json"
            cell = json.loads(path.read_text()) if path.exists() else {"invalid": ["no cell recorded"]}
            if cell["invalid"] or not cell["grade"]["passed"]:
                faults.append(f"{case['id']}: {cell['invalid'] or cell['grade']}")
        failed += faults
        passed += [] if faults else [case["id"]]
    return {"passed": passed, "failed": failed}


def resolve_split(split, level=None):
    """`--level L3` with `--split dev`, `--split reserve` or `--split test` names the split `dev-L3`, `reserve-L3` or `test-L3`."""
    return f"{split}-{level}" if level else split


def scored_split(split):
    """A sealed test split of one level, such as `test-L3`: the only split the declared scored runs use."""
    return split.startswith("test-")


def run_decision(plan, model, split):
    """The plan's stage 2 decision, with the declared run's own entry laid over it on the scored split."""
    decision = plan["stage2"]
    return {**decision, **decision.get("runs", {}).get(model or decision["model"], {})} if scored_split(split) else decision


def calibration_split(split, plan):
    return split == "dev" or split in (plan.get("calibration") or {}).get("splits", [])


def model_problems(model, split, plan):
    """A model other than the plan's is for calibration only, and only one the plan names with its session caps. The scored
    test split takes the models of the plan's two declared runs and no other."""
    if not model:
        return []
    if scored_split(split):
        declared = plan["stage2"].get("runs", {})
        return [] if model in declared else [f"--model {model} is not a declared run on {split}: {sorted(declared)}"]
    problems = []
    if not calibration_split(split, plan):
        problems.append(f"--model is allowed on the calibration splits only, not on {split}")
    if model not in (plan.get("calibration") or {}).get("models", {}):
        problems.append(f"the model {model} is not one the plan allows: {sorted((plan.get('calibration') or {}).get('models', {}))}")
    return problems


def session_caps(model, split, plan, overridden):
    """The cap and headroom of one session: the declared run's on the scored split, the plan's calibration entry for a level
    split or an overridden model, else stage 2's."""
    declared = plan["stage2"].get("runs", {}).get(model)
    if declared and scored_split(split):
        return declared["session_cap_usd"], declared["session_headroom_usd"]
    entry = (plan.get("calibration") or {}).get("models", {}).get(model)
    if entry and (overridden or split != "dev") and calibration_split(split, plan):
        return entry["cap_usd"], entry["headroom_usd"]
    return plan["stage2"]["session_cap_usd"], plan["stage2"]["session_headroom_usd"]


def palace_plan():
    return json.loads((HERE / "memory-palace" / "plan.json").read_text())


def gate_problems(name, adapter, split, arms, plan):
    """What a run may not do while its calibration is open: run a retired split, run a split that is not a
    calibration split or an arm the calibration does not take. While the memory-palace calibration is open, no other adapter
    runs at all. Only the freeze closes it."""
    problems, own = [], plan.get("calibration") or {}
    if split in plan.get("retired_splits", []):
        problems.append(f"the split {split} is retired: its cases are not scored again")
    if name != "memory-palace":
        if (palace_plan().get("calibration") or {}).get("open"):
            problems.append("the memory-palace calibration is open: no other adapter runs until its freeze")
    if own.get("open"):
        if split not in own["splits"]:
            problems.append(f"the calibration is open: only {own['splits']} may run, not {split}")
        allowed = (adapter.CONTROL, *adapter.BASELINES, *getattr(adapter, "CALIBRATION_ARMS", ()))
        problems += [f"the calibration is open: the arm {a} does not run, only {allowed}" for a in arms if a not in allowed]
    return problems


def in_flight_usd(adapter, chosen, arms, workers, hold, scored=False):
    """The most the guard can hold at once: the workloads that run together, the largest ones, each at every arm's sessions and dreams.
    A pilot-only adapter runs one workload at a time, except on the scored split."""
    at_once = 1 if getattr(adapter, "PILOT_ONLY", False) and not scored else together(chosen, arms, workers)
    dreaming = getattr(adapter, "DREAM_ARMS", ())
    sessions = sorted((sum(len(c["sessions"]) + (len(c["sessions"]) - 1 if a in dreaming else 0) for a in arms if a in c.get("arms", arms))
                       for c in chosen), reverse=True)
    return sum(sessions[:at_once]) * hold


def calibration_problems(adapter, plan, chosen, arms, workers, allowance, hold):
    """While the calibration is open, a run states its own spend limit and holds no more in flight than the calibration allows."""
    own = plan.get("calibration") or {}
    if not own.get("open"):
        return []
    problems = [] if allowance is not None else ["the calibration is open: --max-spend-usd is required"]
    held = in_flight_usd(adapter, chosen, arms, workers, hold)
    if held > own["max_in_flight_usd"]:
        problems.append(f"the calibration allows ${own['max_in_flight_usd']} in flight, and this run holds ${held:.2f}: use fewer --workers or --arms")
    return problems


def scored_problems(adapter, plan, split, chosen, arms, model, workers):
    """On the scored split a run holds no more in flight than its declared run allows: its sessions and dreams at the declared hold."""
    entry = plan["stage2"].get("runs", {}).get(model or plan["stage2"]["model"])
    if not scored_split(split) or not entry:
        return []
    held = in_flight_usd(adapter, chosen, arms, workers, entry["session_cap_usd"] + entry["session_headroom_usd"], scored=True)
    return [f"the declared run allows ${entry['max_in_flight_usd']} in flight, and this run holds ${held:.2f}: use fewer --workers or --arms"
            ] if held > entry["max_in_flight_usd"] else []


def run(args, adapter, plan):
    """Refuses unless the frozen files match and are committed, the skill is the pinned one, the graders pass, the test split holds
    enough independent clusters, a private token is given, the Claude Code version is the pinned one and the jail holds. Then
    the canary (required for the test split) and the workloads, all behind the budget guard and the one-run lock."""
    frozen = HERE / args.adapter / "FROZEN.sha256"
    problems = verify(HERE, frozen) + adapter.check()
    cases = adapter.load_cases()
    split = resolve_split(args.split, getattr(args, "level", None))
    decision = run_decision(plan, getattr(args, "model", None), split)
    typed = set(args.cases.split(",")) if args.cases else None
    declared = decision.get("cases", []) if scored_split(split) else None
    chosen = pick(cases, split, args.per_scale, set(declared) if declared is not None else typed) if split in cases else []
    arms = args.arms.split(",") if args.arms else list(decision.get("arms", adapter.STAGE2_ARMS))
    if split not in cases:
        problems.append(f"{args.adapter} has no split {split}")
    if getattr(args, "level", None) and args.split not in ("dev", "reserve", "test"):
        problems.append("--level goes with --split dev, --split reserve or --split test")
    problems += gate_problems(args.adapter, adapter, split, arms, plan) + model_problems(getattr(args, "model", None), split, plan)
    if getattr(args, "max_spend_usd", None) is not None and not args.max_spend_usd > 0:
        problems.append("--max-spend-usd must be above zero")
    if not valid_run_id(args.run_id):
        problems.append(f"the run id {args.run_id!r} must be 1 to 64 letters, digits, dots, dashes or underscores")
    cap, headroom = session_caps(getattr(args, "model", None) or decision["model"], split, plan, bool(getattr(args, "model", None)))
    problems += calibration_problems(adapter, plan, chosen, arms, args.workers, getattr(args, "max_spend_usd", None), cap + headroom)
    problems += scored_problems(adapter, plan, split, chosen, arms, getattr(args, "model", None), args.workers)
    pilot = getattr(adapter, "PILOT_ONLY", False) and not scored_split(split)
    if pilot and split != "dev":
        problems.append(f"the {args.adapter} adapter is pilot-only: it runs the dev split and no other")
    if calibration_split(split, plan) and {adapter.SUBJECT, *getattr(adapter, "SUBJECT_ARMS", ())} & set(arms) and not pilot:
        problems.append(f"the calibration never runs the {adapter.SUBJECT} arm (METHOD): use `smoke` for its plumbing")
    with tempfile.TemporaryDirectory() as tmp:
        problems += adapter.selfcheck(chosen, Path(tmp))
    if scored_split(split):
        if args.cases or args.per_scale:
            problems.append("the scored runs take their case list from plan.json: --cases and --per-scale are refused")
        if len(chosen) != len(declared) or not declared:
            problems.append(f"plan.json declares {len(declared)} cases for this run, and {len(chosen)} of them are in {split}")
        if not args.canary:
            problems.append("the test split needs --canary")
        found = len(driver.clusters([c for c in chosen if c["kind"] == "workload"]))
        if found < decision["min_clusters"]:
            problems.append(f"{len(chosen)} workloads make {found} independent clusters, fewer than the floor {decision['min_clusters']}")
    problems += freeze_problems(frozen)
    if problems:
        print("\n".join(f"REFUSED {p}" for p in problems))
        return 1
    try:
        token = harness.read_token(args.token_file)
    except (OSError, ValueError) as err:
        print(f"REFUSED {err}")
        return 1
    state = args.state / args.adapter
    version = claude_version()
    with driver.exclusive(state / "stage2.lock") as held:
        if not held:
            print("REFUSED another run holds the ledger lock: one run spends at a time")
            return 1
        problems = claude_pin(state / "claude-version.pin", version)
        if problems:
            print("\n".join(f"REFUSED {p}" for p in problems))
            return 1
        if verify_jail(args.state, token):
            return 1
        return spend(args, adapter, plan, chosen, arms, token, version, frozen)


def spend(args, adapter, plan, chosen, arms, token, version, frozen):
    budget_plan = plan["stage2"]["budget"]
    split, model = resolve_split(args.split, getattr(args, "level", None)), getattr(args, "model", None)
    decision = run_decision(plan, model, split)
    pilot = getattr(adapter, "PILOT_ONLY", False) and not scored_split(split)
    state = args.state / args.adapter
    ledger = driver.Ledger(state / "stage2-ledger.jsonl")
    reconciled = ledger.reconcile()
    spent = budget_plan["spent_before_usd"] + ledger.total()
    limit = min(budget_plan["total_usd"], budget_plan["spent_before_usd"] + budget_plan["stage2_usd"])
    if (plan.get("calibration") or {}).get("open"):
        limit = min(limit, budget_plan["spent_before_usd"] + plan["calibration"]["budget_usd"])
    allowance = getattr(args, "max_spend_usd", None)
    if allowance is not None:
        limit = min(limit, spent + allowance)
    cap, headroom = session_caps(model or decision["model"], split, plan, bool(model))
    budget = driver.Budget(limit, spent, cap + headroom)
    out = state / "runs" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    problems = check_resume(out, {"split": split, "arms": arms, "cases": [c["id"] for c in chosen], "model": model or decision["model"],
                                  "effort": decision["effort"], "frozen": frozen.read_text(), "freeze_commit": freeze_commit(frozen),
                                  "claude_version": version, "spent_before_usd": spent, "limit_usd": limit, "max_spend_usd": allowance,
                                  **({"descriptive": True} if pilot or split in (plan.get("calibration") or {}).get("splits", []) else {})})
    if problems:
        print("\n".join(f"REFUSED {p}" for p in problems))
        return 1
    runner = driver.Run(adapter, out, state=state, model=model or decision["model"], effort=decision["effort"], token=token, budget=budget,
                        ledger=ledger, cap=cap, timeout=decision["timeout_s"], version=version)
    if args.canary:
        canary = runner.canary(Path(args.canary).read_text(encoding="utf-8").split("\n"))
        (out / "canary.json").write_text(json.dumps(canary, indent=1))
        if not canary["passed"]:
            print("VOID the canary did not answer NO to every phrase")
            return 1
    results = runner.run(chosen, arms, 1 if pilot else together(chosen, arms, args.workers))
    stopped = [cid for cid, r in results.items() if r.startswith("stopped")]
    print(json.dumps({"ran": sum(r == "ran" for r in results.values()), "stopped": len(stopped), "halted": runner.halted,
                      "reconciled_sessions": reconciled, "spent_usd": round(budget.spent, 4), "limit_usd": limit}))
    return 3 if runner.halted else 2 if stopped else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("verify-jail", "generate", "freeze", "verify", "templates", "selfcheck", "size", "smoke", "run", "score"))
    parser.add_argument("--adapter", default="memory-palace")
    parser.add_argument("--state", type=Path, default=harness.STATE)
    parser.add_argument("--token-file", type=Path, help="a file holding only the token `claude setup-token` printed")
    parser.add_argument("--split", help="dev, test, extra, or with --level: dev, reserve or test")
    parser.add_argument("--level", choices=LEVELS, help="the calibration level of the split: --split dev --level L3 runs dev-L3")
    parser.add_argument("--model", help="a calibration model of plan.json on the calibration splits, or a declared run of plan.json on test-L; default the plan's")
    parser.add_argument("--max-spend-usd", type=float, help="lowers this run's limit to the spend booked so far plus this")
    parser.add_argument("--arms", help="comma-separated; default every arm")
    parser.add_argument("--cases", help="comma-separated case ids; default the whole split")
    parser.add_argument("--per-scale", type=int, help="the first N workloads of each scale, in the frozen order")
    parser.add_argument("--run-id")
    parser.add_argument("--canary", help="a file of phrases found only in the real instructions and memory, one per line")
    parser.add_argument("--workers", type=int, default=8, help="sessions in flight; workloads run their arms in parallel")
    parser.add_argument("--cost-per-workload", type=float, help="pilot cost per workload over every arm, for `size`")
    args = parser.parse_args(argv)
    frozen = HERE / args.adapter / "FROZEN.sha256"
    if args.command == "verify-jail":
        return verify_jail(args.state, harness.read_token(args.token_file) if args.token_file else None)
    if args.command == "freeze":
        freeze(HERE, adapter_files(args.adapter), frozen)
        return 0
    if args.command == "verify":
        changed = verify(HERE, frozen)
        print("\n".join(f"changed since the freeze: {name}" for name in changed) or "frozen files match")
        return 1 if changed else 0
    adapter = load_adapter(args.adapter)
    plan = json.loads((HERE / args.adapter / "plan.json").read_text())
    if args.command == "generate":
        (adapter.CASES / "stage2.json").write_text(json.dumps(adapter.generate(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        if hasattr(adapter, "generate_levels"):
            (adapter.LEVEL_CASES / "splits.json").write_text(json.dumps(adapter.generate_levels(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        return 0
    if args.command == "templates":
        adapter.build_templates(args.state / args.adapter)
        return 0
    if args.command == "selfcheck":
        cases = adapter.load_cases()
        with tempfile.TemporaryDirectory() as tmp:
            problems = adapter.selfcheck([c for split in cases.values() for c in split], Path(tmp))
        print("\n".join(problems) or f"graders pass on {sum(map(len, cases.values()))} cases")
        return 1 if problems else 0
    if args.command == "size":
        spent = driver.Ledger(args.state / args.adapter / "stage2-ledger.jsonl").total()
        print(json.dumps(sizing(plan["stage2"], args.cost_per_workload, plan["stage2"]["budget"]["spent_before_usd"] + spent,
                                adapter.load_cases().get("test")), indent=1))
        return 0
    if args.command == "smoke":
        with tempfile.TemporaryDirectory() as tmp:
            result = smoke(adapter, args.state / args.adapter, pick(adapter.load_cases(), resolve_split(args.split or "dev", args.level), ids=set(args.cases.split(",")) if args.cases else None), Path(tmp))
        print(json.dumps(result, indent=1))
        return 1 if result["failed"] else 0
    if not args.run_id or (args.command == "run" and not (args.split and args.token_file)):
        parser.error("run needs --run-id, --split and --token-file; score needs --run-id")
    if not valid_run_id(args.run_id):
        parser.error("--run-id must be 1 to 64 letters, digits, dots, dashes or underscores")
    if args.command == "run":
        return run(args, adapter, plan)
    out = args.state / args.adapter / "runs" / args.run_id
    record = json.loads((out / "run.json").read_text()) if (out / "run.json").exists() else {}
    if not record or record.get("freeze_commit") != freeze_commit(frozen):
        print(f"REFUSED the run was not recorded under the freeze commit {freeze_commit(frozen) or 'none'}: it is not scored")
        return 1
    cells, cases = driver.load_cells(out), adapter.load_cases().get(record["split"], [])
    if record.get("descriptive"):
        report = {**driver.descriptive(cells), "wrong_values": driver.wrong_values(cells, cases)}
        (out / "score.json").write_text(json.dumps(report, indent=1))
        print(json.dumps(report, indent=1))
        return 0
    declared, own = record.get("cases"), {c["id"]: c["arms"] for c in cases if "arms" in c}
    if own and declared:
        declared = {i: [a for a in record["arms"] if a in own.get(i, record["arms"])] for i in declared}
    try:
        report = driver.score(adapter, cells, run_decision(plan, record["model"], record["split"]), declared)
    except ValueError as err:
        print(f"REFUSED {err}")
        return 1
    report["wrong_values"] = driver.wrong_values(cells, cases)
    if hasattr(adapter, "VERSIONS"):
        report["versions"] = adapter.VERSIONS
        print(json.dumps({"versions": adapter.VERSIONS}))
    (out / "score.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: report[k] for k in ("cells", "invalid_share", "void", "workloads", "clusters", "spend_usd")}, indent=1))
    print(json.dumps(report["headline"]))
    for baseline, verdict in report["primary"].items():
        if verdict["verdict"] == "INVALID":
            print(f"{adapter.SUBJECT} vs {baseline}: INVALID ({verdict['reason']})")
            continue
        print(f"{adapter.SUBJECT} vs {baseline}: {verdict['verdict']} ({verdict['reason']}), n={verdict['n']}, wins {verdict['wins']}, "
              f"losses {verdict['losses']}, effect {verdict['effect']}, interval {verdict['interval']}")
        for scale, row in sorted((verdict["strata"] or {}).items(), key=lambda item: int(item[0])):
            print(f"  scale {scale}: {row['cases']} clusters, effect {row['effect']}, interval {row['interval']}")
    print(json.dumps({"recall": report["recall"]}))
    print(json.dumps({"wrong_values": report["wrong_values"]}))
    if report["direct"]:
        print(json.dumps({"direct": report["direct"]}))
    if report["exploratory"]:
        print(json.dumps({"exploratory": report["exploratory"]}))
    if report["missing_cells"]:
        print(f"INVALID {len(report['missing_cells'])} declared cells have no record, first {report['missing_cells'][:10]}")
    return 1 if report["headline"].get("invalid") else 0


if __name__ == "__main__":
    sys.exit(main())
