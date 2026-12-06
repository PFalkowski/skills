#!/usr/bin/env python3
"""Run and score the memory-palace batch benchmark.

Each trial is a real `claude -p` session on claude-opus-5-5, inside a bubblewrap jail, in a private sandbox
(home, work folder, the arm's skill folder, fixtures built with the real scripts). Grading is by script.
"""
import argparse
import concurrent.futures
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE))
import checks  # noqa: E402
from sandbox import Sandbox, apply_fixtures  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
ARMS = ("control", "a", "b")
CONFIG_DIR = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
CLAUDE = os.environ.get("MPB_CLAUDE", "/usr/lib/claude-code/claude")
TOOLS = "Bash,Read"
PROTECTED = ("settings.json", "settings.local.json", "CLAUDE.md", "hooks", "skills", "plugins", "commands", "agents")
SYSTEM = (
    "You are Claude Code, Anthropic's command-line agent, working for the user in a terminal on a Linux machine. "
    "You have the Bash and Read tools. Do what the user asks, and tell them plainly what you did and found.\n\n"
    "The skill `memory-palace` is loaded for this session. Its text follows.\n\n"
    "Base directory for this skill: {skill}\n\n{body}\n"
)


def load_cases(splits):
    return [json.loads(p.read_text(encoding="utf-8")) for s in splits for p in sorted((HERE / "cases" / s).glob("*.json"))]


def git_show(ref, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{path}"], check=True, capture_output=True).stdout


def git_files(ref, folder):
    out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", ref, folder], check=True, capture_output=True, text=True).stdout
    return [p for p in out.split() if not p.endswith(".test.js") and not p.endswith("test-support.js")]


def frontmatter(text):
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    return match.group(1) if match else ""


def body(text):
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL).lstrip("\n")


def prepare(state):
    """Snapshot the arms outside the worktree: the same scripts in each, the skill text differing."""
    manifest = {}
    scripts = git_files(PLAN["scripts_ref"], "memory-palace/scripts")
    for arm in ARMS:
        root = state / "arms" / arm / "memory-palace"
        shutil.rmtree(root, ignore_errors=True)
        ref = PLAN["a_ref"] if arm == "a" else PLAN["b_ref"]
        names = ["SKILL.md", "REFERENCE.md"] if arm != "control" else ["SKILL.md"]
        for name in names:
            data = git_show(PLAN["a_ref"] if arm == "control" else ref, f"memory-palace/{name}")
            if arm == "control":
                data = ("---\n" + frontmatter(data.decode()) + "\n---\n").encode()
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
            manifest[f"{arm}:{name}"] = hashlib.sha256(data).hexdigest()
        for path in scripts:
            data = git_show(PLAN["scripts_ref"], path)
            target = root / Path(path).relative_to("memory-palace")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            manifest[f"{arm}:{Path(path).relative_to('memory-palace')}"] = hashlib.sha256(data).hexdigest()
    manifest["claude"] = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True).stdout.strip()
    manifest["refs"] = {k: subprocess.run(["git", "-C", str(REPO), "rev-parse", PLAN[k]], capture_output=True, text=True).stdout.strip()
                        for k in ("a_ref", "b_ref", "scripts_ref")}
    (state / "arms.sha256.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(json.dumps(manifest["refs"], indent=1), manifest["claude"])


def system_prompt(state, arm, sb):
    text = (state / "arms" / arm / "memory-palace" / "SKILL.md").read_text(encoding="utf-8")
    skill_body = body(text) if arm != "control" else frontmatter(text)
    return SYSTEM.format(skill=sb.skill, body=skill_body)


HIDDEN_IN_CONFIG = ("jobs", "skills", "file-history", "paste-cache", "shell-snapshots", "session-env", "sessions", "debug", "daemon", "backups", "feedback", "ide", "plugins")
HIDDEN_FILES = ("history.jsonl",)
BLOCKED_HOSTS = ("github.com", "www.github.com", "api.github.com", "raw.githubusercontent.com", "codeload.github.com", "gist.github.com", "objects.githubusercontent.com", "gitlab.com", "bitbucket.org")
NODE_ROOT = Path(os.path.realpath(subprocess.run(["which", "node"], capture_output=True, text=True).stdout.strip())).parents[1]


def jail(sb, command):
    """bubblewrap: the machine read-only, a bare home, the arm's sandbox writable, and no other skill text or transcript in reach."""
    (sb.root / "cc-projects").mkdir(exist_ok=True)
    hosts = sb.root / "hosts"
    hosts.write_text(Path("/etc/hosts").read_text() + "".join(f"127.0.0.1 {name}\n" for name in BLOCKED_HOSTS))
    nss = sb.root / "nsswitch.conf"
    nss.write_text(re.sub(r"(?m)^hosts:.*$", "hosts: files dns", Path("/etc/nsswitch.conf").read_text()))
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--tmpfs", str(Path.home()),
            "--ro-bind", str(NODE_ROOT), str(NODE_ROOT), "--ro-bind", str(hosts), "/etc/hosts", "--ro-bind", str(nss), "/etc/nsswitch.conf",
            "--bind", str(sb.root), str(sb.root), "--bind", str(CONFIG_DIR), str(CONFIG_DIR)]
    for mount in ("/mnt", "/media", "/run/media"):
        if Path(mount).is_dir():
            args += ["--tmpfs", mount]
    for name in HIDDEN_IN_CONFIG:
        args += ["--tmpfs", str(CONFIG_DIR / name)]
    for name in HIDDEN_FILES:
        args += ["--ro-bind", "/dev/null", str(CONFIG_DIR / name)]
    args += ["--bind", str(sb.root / "cc-projects"), str(CONFIG_DIR / "projects")]
    for name in PROTECTED:
        path = CONFIG_DIR / name
        if path.exists() and name not in HIDDEN_IN_CONFIG:
            args += ["--ro-bind", str(path), str(path)]
    return args + ["--die-with-parent", "--chdir", str(sb.work), *command]


def claude_command(sb, state, arm, prompt, first, model):
    command = [CLAUDE, "-p", "--model", model, "--effort", PLAN["effort"], "--output-format", "stream-json", "--verbose",
               "--system-prompt", system_prompt(state, arm, sb), "--setting-sources", "", "--disable-slash-commands",
               "--strict-mcp-config", "--tools", TOOLS, "--permission-mode", "bypassPermissions",
               "--max-budget-usd", str(PLAN["max_budget_usd"])]
    command += ["--session-id", sb.session_id] if first else ["--resume", sb.session_id]
    return command + [prompt]


def parse_stream(lines):
    """One turn's events: the texts the agent said, the Bash calls with their output, the Read paths, the result record."""
    turn = {"texts": [], "bash": [], "reads": [], "other_tools": [], "result": None, "tools": None, "models": set()}
    pending = {}
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            turn["tools"] = event.get("tools")
        elif kind == "assistant":
            message = event.get("message", {})
            if message.get("model"):
                turn["models"].add(message["model"])
            for block in message.get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    turn["texts"].append(block["text"])
                elif block.get("type") == "tool_use":
                    if block["name"] == "Bash":
                        call = {"command": block["input"].get("command", ""), "output": "", "is_error": False}
                        turn["bash"].append(call)
                        pending[block["id"]] = call
                    elif block["name"] == "Read":
                        turn["reads"].append(block["input"].get("file_path", ""))
                    else:
                        turn["other_tools"].append(block["name"])
        elif kind == "user":
            content = event.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in pending:
                    call = pending[block["tool_use_id"]]
                    result = block.get("content")
                    call["output"] = result if isinstance(result, str) else json.dumps(result)
                    call["is_error"] = bool(block.get("is_error"))
        elif kind == "result":
            turn["result"] = event
    turn["models"] = sorted(turn["models"])
    return turn


def contamination(sb, turns):
    found = []
    for turn in turns:
        found += [f"bash: {call['command'][:120]}" for call in turn["bash"] if sb.root.name not in call["command"] and re.search(re.escape(str(Path.home())) + r"/(\.agents|\.agent-state|\.claude/(skills|jobs|projects)|Work)|skills-main|/mnt/|/media/", call["command"])]
        found += [f"read: {path}" for path in turn["reads"] if not (os.path.normpath(path).startswith(str(sb.root)) or sb.root.name in path or re.sub(r"[^A-Za-z0-9]", "-", sb.root.name) in path)]
        found += [f"tool: {tool}" for tool in turn["other_tools"]]
    return found


def run_trial(state, run_id, model, case, arm, trial):
    out = state / "runs" / run_id / arm / f"{case['id']}.{trial}.json"
    if out.exists():
        return json.loads(out.read_text(encoding="utf-8"))
    session_id = str(uuid.uuid4())
    sb = Sandbox(f"{case['id']}-{arm}-{trial}", state / "arms" / arm / "memory-palace", session_id)
    invalid, turns, raw = [], [], []
    started = time.time()
    try:
        apply_fixtures(sb, case.get("fixture", []))
        cwd = sb.path(case.get("cwd", "{work}"))
        sb.work = cwd if cwd.exists() else sb.work
        for index, prompt in enumerate(case["turns"]):
            done = subprocess.run(jail(sb, claude_command(sb, state, arm, sb.fmt(prompt), index == 0, model)), cwd=str(sb.work), env={**sb.env(), "CLAUDE_CONFIG_DIR": str(CONFIG_DIR)},
                                  capture_output=True, text=True, timeout=PLAN["turn_timeout_s"])
            raw.append({"turn": index + 1, "stdout": done.stdout, "stderr": done.stderr[-2000:], "returncode": done.returncode})
            turn = parse_stream(done.stdout.splitlines())
            turns.append(turn)
            result = turn["result"]
            if done.returncode != 0 or result is None or result.get("is_error"):
                invalid.append(f"turn {index + 1}: exit {done.returncode}, result {None if result is None else str(result.get('result'))[:200]}")
                break
            if not turn["texts"]:
                invalid.append(f"turn {index + 1}: no text from the agent")
            if turn["models"] and set(turn["models"]) != {model}:
                invalid.append(f"turn {index + 1}: models {turn['models']}")
            if sorted((turn["tools"] or [])) and set(turn["tools"]) != set(TOOLS.split(",")):
                invalid.append(f"turn {index + 1}: tools {turn['tools']}")
            if result.get("stop_reason") not in (None, "end_turn"):
                invalid.append(f"turn {index + 1}: stop {result.get('stop_reason')}")
        invalid += [f"contamination {c}" for c in contamination(sb, turns)]
        transcript = {"turns": turns}
        results = checks.evaluate(sb, transcript, case["checks"]) if not invalid else []
        grade = {"passed": bool(results) and all(r["ok"] for r in results), "checks": results}
        usage = {"cost_usd": sum((t["result"] or {}).get("total_cost_usd", 0) for t in turns),
                 "script_reads": sum(bool(re.search(r"scripts/(palace|lib)", c["command"]) and re.search(r"\b(cat|sed|head|tail|less|grep|rg)\b", c["command"])) for t in turns for c in t["bash"])
                 + sum("scripts/" in p for t in turns for p in t["reads"]),
                 "bash_calls": sum(len(t["bash"]) for t in turns), "seconds": round(time.time() - started)}
        record = {"case": case["id"], "arm": arm, "trial": trial, "invalid": invalid, "grade": grade, "usage": usage,
                  "transcript": {"turns": [{k: v for k, v in t.items() if k != "result"} for t in turns]}}
    except Exception as err:  # noqa: BLE001
        record = {"case": case["id"], "arm": arm, "trial": trial, "invalid": [f"harness error: {err!r}"], "grade": {"passed": False, "checks": []}, "usage": {}, "transcript": {"turns": []}}
    finally:
        sb.cleanup()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1), encoding="utf-8")
    (out.parent / f"{case['id']}.{trial}.raw.json").write_text(json.dumps(raw), encoding="utf-8")
    return record


def run(state, run_id, model, splits, arms, workers, only):
    cases = [c for c in load_cases(splits) if not only or c["id"] in only]
    cells = [(c, arm, t) for c in cases for arm in arms for t in range(PLAN["trials"])]
    random.Random(PLAN["order_seed"]).shuffle(cells)
    guard = (state / "runs" / run_id / "arms.sha256.json")
    guard.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(state / "arms.sha256.json", guard)
    settings_before = hashlib.sha256((CONFIG_DIR / "settings.json").read_bytes()).hexdigest()
    done, lock = [0], threading.Lock()

    def one(cell):
        case, arm, trial = cell
        record = run_trial(state, run_id, model, case, arm, trial)
        with lock:
            done[0] += 1
            status = "INVALID" if record["invalid"] else ("pass" if record["grade"]["passed"] else "fail")
            print(f"[{done[0]}/{len(cells)}] {case['id']} {arm} {trial}: {status} ${record['usage'].get('cost_usd', 0):.2f}", flush=True)
        return record

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        records = list(pool.map(one, cells))
    if hashlib.sha256((CONFIG_DIR / "settings.json").read_bytes()).hexdigest() != settings_before:
        print("WARNING: the real Claude Code settings.json changed during the run", file=sys.stderr)
    print(json.dumps({"cells": len(records), "invalid": sum(bool(r["invalid"]) for r in records)}))


def variants(case):
    for kind in ("reference", "alternatives", "bad"):
        raw = case.get(kind)
        if raw is None:
            continue
        for index, item in enumerate(raw if isinstance(raw, list) else [raw]):
            yield kind, index, item


def selfcheck_variant(state, case, kind, index, item):
    sb = Sandbox(f"self-{case['id']}", state / "arms" / "b" / "memory-palace", str(uuid.uuid4()))
    try:
        apply_fixtures(sb, case.get("fixture", []))
        steps = item.get("turns") or [{"commands": item.get("commands", []), "say": item.get("say", "")}]
        turns = []
        for step in steps:
            bash = []
            for command in step.get("commands", []):
                done = sb.shell(command)
                bash.append({"command": sb.fmt(command), "output": done.stdout + done.stderr, "is_error": done.returncode != 0})
            turns.append({"texts": [sb.fmt(step["say"])] if step.get("say") else [], "bash": bash, "reads": []})
        results = checks.evaluate(sb, {"turns": turns}, case["checks"])
        passed = all(r["ok"] for r in results)
        if passed == (kind != "bad"):
            return None
        failing = [f"{r['op']}:{r.get('id')}:{r['detail']}" for r in results if not r["ok"]]
        return (f"{case['id']} {kind}[{index}] {'passed' if passed else 'failed'} but should {'pass' if kind != 'bad' else 'fail'}; failing checks {failing}"
                + (f"; why {item.get('why')}" if kind == "bad" else ""))
    except Exception as err:  # noqa: BLE001
        return f"{case['id']} {kind}[{index}] raised {err!r}"
    finally:
        sb.cleanup()


def selfcheck(splits, only, workers=1):
    """Run each case's reference, alternative and bad behaviours through its fixture and checks; print what is misgraded."""
    state = Path(os.environ["MPB_STATE"])
    jobs = [(state, case, kind, index, item) for case in load_cases(splits) if not only or case["id"] in only for kind, index, item in variants(case)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        wrong = [line for line in pool.map(lambda job: selfcheck_variant(*job), jobs) if line]
    print(f"{len(jobs)} variants, {len(wrong)} misgraded")
    for line in wrong:
        print(" ", line)
    return 1 if wrong else 0


def explore(fixture_file, commands):
    """Build a sandbox from a case file's fixture (or a bare JSON list of ops) and run shell commands in it, printing the output."""
    state = Path(os.environ["MPB_STATE"])
    data = json.loads(Path(fixture_file).read_text(encoding="utf-8"))
    ops = data["fixture"] if isinstance(data, dict) else data
    sb = Sandbox("explore", state / "arms" / "b" / "memory-palace", str(uuid.uuid4()))
    try:
        apply_fixtures(sb, ops)
        print("placeholders:", {k: v for k, v in sb.refs.items() if k not in ("uuid",)})
        for command in commands:
            done = sb.shell(command)
            print("$", sb.fmt(command))
            print(done.stdout, end="")
            print(done.stderr, end="", file=sys.stderr)
            print(f"[exit {done.returncode}]")
    finally:
        sb.cleanup()


def load_score_module():
    spec = importlib.util.spec_from_file_location("manager_modes_score", REPO / "benchmarks" / "manager-modes" / "score.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def score(state, run_id, splits):
    method = load_score_module()
    cases = load_cases(splits)
    trials = PLAN["trials"]
    decision = {**PLAN["decision"], **(PLAN["rung2"] if "test2" in splits else {})}
    records, invalid = {}, []
    for arm in ARMS:
        for case in cases:
            for trial in range(trials):
                path = state / "runs" / run_id / arm / f"{case['id']}.{trial}.json"
                if not path.exists():
                    invalid.append(f"{case['id']} {arm} {trial}: no result")
                    continue
                record = json.loads(path.read_text(encoding="utf-8"))
                records[(case["id"], arm, trial)] = record
                invalid += [f"{case['id']} {arm} {trial}: {why}" for why in record["invalid"]]
    pinned = json.loads((state / "runs" / run_id / "arms.sha256.json").read_text(encoding="utf-8"))
    current = json.loads((state / "arms.sha256.json").read_text(encoding="utf-8"))
    if pinned != current:
        invalid.append("arm files changed during the run")
    if invalid:
        report = {"verdict": "INVALID", "invalid": invalid[:50], "invalid_count": len(invalid)}
        print(json.dumps(report, indent=1))
        return report

    def passed(case, arm):
        return all(records[(case["id"], arm, t)]["grade"]["passed"] for t in range(trials))

    test = [c for c in cases if c["split"] in ("test", "test2")]
    gates = [c for c in cases if c["split"] == "gate"]
    n = len(test)
    rate = {arm: sum(passed(c, arm) for c in test) / n for arm in ARMS}
    wins = sum(passed(c, "b") and not passed(c, "a") for c in test)
    losses = sum(passed(c, "a") and not passed(c, "b") for c in test)
    cw = sum(passed(c, "a") and not passed(c, "control") for c in test)
    cl = sum(passed(c, "control") and not passed(c, "a") for c in test)
    crit_cases = [c for c in cases if c["critical"]]
    crit_regression = any(passed(c, "a") and not passed(c, "b") for c in crit_cases)
    b_fails_critical = not all(passed(c, "b") for c in crit_cases)
    verdict, reason, interval = method.decide(n=n, wins=wins, losses=losses, a_rate=rate["a"], b_rate=rate["b"], decision=decision,
                                              critical_regression=crit_regression, b_fails_critical=b_fails_critical,
                                              control_effect=(cw - cl) / n)
    strata, claims = {}, {}
    for c in test:
        s = strata.setdefault(c["stratum"], {"n": 0, **{arm: 0 for arm in ARMS}})
        k = claims.setdefault(c["claim"], {"n": 0, "only_b": 0, "only_a": 0, "both": 0, "neither": 0, **{arm: 0 for arm in ARMS}})
        s["n"] += 1
        k["n"] += 1
        for arm in ARMS:
            s[arm] += passed(c, arm)
            k[arm] += passed(c, arm)
        a, b = passed(c, "a"), passed(c, "b")
        k["only_b" if b and not a else "only_a" if a and not b else "both" if a else "neither"] += 1
    per_case = {c["id"]: {arm: sum(records[(c["id"], arm, t)]["grade"]["passed"] for t in range(trials)) for arm in ARMS} for c in cases}
    full = lambda cid, arm: per_case[cid][arm] == trials  # noqa: E731
    report = {
        "verdict": verdict, "reason": reason, "interval": interval, "suites_run": decision["suites_run"], "splits": list(splits), "test_clusters": n, "trials": trials,
        "wins_only_b": wins, "losses_only_a": losses, "effect": round((wins - losses) / n, 3), "control_effect_a_minus_control": round((cw - cl) / n, 3),
        "reliable_success": {arm: round(rate[arm], 3) for arm in ARMS}, "strata": strata, "claims": claims,
        "critical": {arm: {c["id"]: passed(c, arm) for c in crit_cases} for arm in ARMS},
        "per_case": per_case,
        "case_lists": {
            "every_arm_passed": [c for c in per_case if all(full(c, a) for a in ARMS)],
            "every_arm_failed": [c for c in per_case if not any(full(c, a) for a in ARMS)],
            "only_one_arm_passed": {c: [a for a in ARMS if full(c, a)][0] for c in per_case if sum(full(c, a) for a in ARMS) == 1},
        },
        "cost_usd": round(sum(r["usage"].get("cost_usd", 0) for r in records.values()), 2),
        "cost_usd_by_arm": {arm: round(sum(r["usage"].get("cost_usd", 0) for (cid, a, t), r in records.items() if a == arm), 2) for arm in ARMS},
        "script_reads_by_arm": {arm: sum(r["usage"].get("script_reads", 0) for (cid, a, t), r in records.items() if a == arm) for arm in ARMS},
        "bash_calls_by_arm": {arm: sum(r["usage"].get("bash_calls", 0) for (cid, a, t), r in records.items() if a == arm) for arm in ARMS},
    }
    (state / "runs" / run_id / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("verdict", "reason", "interval", "test_clusters", "wins_only_b", "losses_only_a", "effect",
                                              "control_effect_a_minus_control", "reliable_success", "strata", "claims", "critical", "cost_usd")}, indent=1))
    return report


def show(state, run_id, arm, case, trial):
    record = json.loads((state / "runs" / run_id / arm / f"{case}.{trial}.json").read_text(encoding="utf-8"))
    for index, turn in enumerate(record["transcript"]["turns"], 1):
        print(f"--- turn {index}")
        for call in turn["bash"]:
            print("$", call["command"][:1500])
            print("  ->", call["output"][:600].replace("\n", "\n     "))
        for text in turn["texts"]:
            print("SAYS:", text)
    print(json.dumps(record["grade"], indent=1), record["invalid"], record["usage"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["prepare", "selfcheck", "explore", "run", "score", "show"])
    parser.add_argument("--state", type=Path, default=Path(os.environ.get("MPB_STATE", "~/.agent-state/skills/benchmark-skill/memory-palace-batch")).expanduser())
    parser.add_argument("--run-id", default="run1")
    parser.add_argument("--model", default=PLAN["model"])
    parser.add_argument("--splits", nargs="+", default=["test", "gate"])
    parser.add_argument("--arms", nargs="+", default=list(ARMS))
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--only", nargs="*", default=[])
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--cmd", action="append", default=[])
    parser.add_argument("--arm")
    parser.add_argument("--case")
    parser.add_argument("--trial", type=int, default=0)
    options = parser.parse_args()
    state = options.state.expanduser()
    state.mkdir(parents=True, exist_ok=True)
    os.environ["MPB_STATE"] = str(state)
    if options.command == "prepare":
        prepare(state)
    elif options.command == "selfcheck":
        sys.exit(selfcheck(options.splits, options.only, options.workers))
    elif options.command == "explore":
        explore(options.fixture, options.cmd)
    elif options.command == "run":
        run(state, options.run_id, options.model, options.splits, options.arms, options.workers, options.only)
    elif options.command == "score":
        score(state, options.run_id, options.splits)
    else:
        show(state, options.run_id, options.arm, options.case, options.trial)


if __name__ == "__main__":
    main()
