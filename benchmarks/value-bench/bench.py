#!/usr/bin/env python3
"""value-bench command line.

  verify-jail [--token-file F]       check the jail from inside, no model
  generate | freeze | verify         write the adapter's cases; hash them with the code; check the hashes
  templates | selfcheck              seed the per-scale starting stores; check the graders on every frozen case (no model)
  size [--cost-per-workload C]       what the suite can show (METHOD), and the plan's cost rule
  run --run-id R --split S ...       real sessions in the jail, behind the budget guard
  score --run-id R                   the verdicts and tables of one run
"""
import argparse
import hashlib
import importlib.util
import json
import math
import re
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import driver  # noqa: E402
import harness  # noqa: E402
import stats  # noqa: E402

PLATFORM_FILES = ("harness.py", "stats.py", "bench.py", "driver.py")
HOME_PATH = re.compile(r"(?<![\w.~-])/(home|Users)/[^/\s]|^[dl-][rwxsStT-]{9}[.+@]?\s+\d+\s+\S+\s+\S+\s+\d+", re.M)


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


def sizing(decision, cost=None, spent=0.0):
    """The fixed-design table for the plan's margin and alpha, and the plan's cost rule when a pilot cost is given."""
    rows = [stats.sizing_row(n, decision["margin"], decision["alpha"]) for n in decision["sizing"]["candidates"]]
    rule = decision["sizing"]
    planned = None
    if cost:
        planned = min(rule["max_workloads"], 4 * math.floor((rule["budget_usd"] - spent) / (4 * rule["safety"] * cost)))
    return {"rows": rows, "planned_workloads": planned, "floor": decision["min_clusters"]}


def pick(cases, split, per_scale=None, ids=None):
    chosen = [c for c in cases[split] if not ids or c["id"] in ids]
    if per_scale:
        seen = {}
        chosen = [c for c in chosen if seen.setdefault(c.get("scale"), []).append(c) or len(seen[c.get("scale")]) <= per_scale]
    return chosen


def run(args, adapter, plan):
    """Refuses unless the frozen files match, the skill is the pinned one, the graders pass, a token is given and the jail
    holds. Then the canary (required for the test split) and the workloads, all behind the budget guard."""
    decision, budget_plan = plan["stage2"], plan["stage2"]["budget"]
    problems = verify(HERE, HERE / args.adapter / "FROZEN.sha256") + adapter.check()
    cases = adapter.load_cases()
    chosen = pick(cases, args.split, args.per_scale, set(args.cases.split(",")) if args.cases else None)
    with tempfile.TemporaryDirectory() as tmp:
        problems += adapter.selfcheck(chosen, Path(tmp))
    if args.split == "test" and not args.canary:
        problems.append("the test split needs --canary")
    if problems:
        print("\n".join(f"REFUSED {p}" for p in problems))
        return 1
    token = harness.read_token(args.token_file)
    if verify_jail(args.state, token):
        return 1
    state = args.state / args.adapter
    ledger = driver.Ledger(state / "stage2-ledger.jsonl")
    spent = budget_plan["spent_before_usd"] + ledger.total()
    limit = min(budget_plan["total_usd"], budget_plan["spent_before_usd"] + budget_plan["stage2_usd"])
    budget = driver.Budget(limit, spent, decision["session_cap_usd"])
    out = state / "runs" / args.run_id
    out.mkdir(parents=True, exist_ok=True)
    arms = args.arms.split(",") if args.arms else list(adapter.STAGE2_ARMS)
    (out / "run.json").write_text(json.dumps({"split": args.split, "arms": arms, "cases": [c["id"] for c in chosen], "model": decision["model"],
                                              "effort": decision["effort"], "frozen": (HERE / args.adapter / "FROZEN.sha256").read_text(),
                                              "spent_before_usd": spent, "limit_usd": limit}, indent=1))
    runner = driver.Run(adapter, out, state=state, model=decision["model"], effort=decision["effort"], token=token, budget=budget,
                        ledger=ledger, cap=decision["session_cap_usd"], timeout=decision["timeout_s"])
    if args.canary:
        canary = runner.canary(Path(args.canary).read_text(encoding="utf-8").split("\n"))
        (out / "canary.json").write_text(json.dumps(canary, indent=1))
        if not canary["passed"]:
            print("VOID the canary did not answer NO to every phrase")
            return 1
    results = runner.run(chosen, arms, max(1, args.workers // len(arms)))
    stopped = [cid for cid, r in results.items() if r.startswith("stopped")]
    print(json.dumps({"ran": sum(r == "ran" for r in results.values()), "stopped": len(stopped), "halted": runner.halted,
                      "spent_usd": round(budget.spent, 4), "limit_usd": limit}))
    return 3 if runner.halted else 2 if stopped else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("verify-jail", "generate", "freeze", "verify", "templates", "selfcheck", "size", "run", "score"))
    parser.add_argument("--adapter", default="memory-palace")
    parser.add_argument("--state", type=Path, default=harness.STATE)
    parser.add_argument("--token-file", type=Path, help="a file holding only the token `claude setup-token` printed")
    parser.add_argument("--split", choices=("dev", "test", "extra"))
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
        print(json.dumps(sizing(plan["stage2"], args.cost_per_workload, plan["stage2"]["budget"]["spent_before_usd"] + spent), indent=1))
        return 0
    if not args.run_id or (args.command == "run" and not (args.split and args.token_file)):
        parser.error("run needs --run-id, --split and --token-file; score needs --run-id")
    if args.command == "run":
        return run(args, adapter, plan)
    out = args.state / args.adapter / "runs" / args.run_id
    report = driver.score(adapter, driver.load_cells(out), plan["stage2"])
    (out / "score.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: report[k] for k in ("cells", "invalid_share", "void", "workloads", "spend_usd")}, indent=1))
    for baseline, verdict in report["primary"].items():
        print(f"{adapter.SUBJECT} vs {baseline}: {verdict['verdict']} ({verdict['reason']}), n={verdict['n']}, wins {verdict['wins']}, "
              f"losses {verdict['losses']}, interval {verdict['interval']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
