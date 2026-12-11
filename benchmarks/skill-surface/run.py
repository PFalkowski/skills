#!/usr/bin/env python3
"""Run subject sessions: one `claude -p --safe-mode` session per case, arm and trial, then grade it.

Each subject starts in a fresh fixture directory under /tmp/claude-<uid>, outside every repository. Safe mode loads no
CLAUDE.md, skill, hook, plugin or MCP server; the arm's text is appended to the system prompt; the shell's PATH holds
only the stand-ins of harness/ and guarded utilities that work inside the fixture. Rows and transcripts go to --state,
outside the worktree.

  python3 run.py --suite route --split dev --arms a control --state <dir> [--model claude-sonnet-5-5] [--jobs 4]
  python3 run.py --suite fold1 --split dev --arms a control --cases d01 d02 --state <dir>
  python3 run.py --experiment experiment-route.json --look 1 --state <dir>   # the scored run, one declared look at a time
With --experiment, the suite, split, model and arms come from the frozen experiment file and the seeded schedule of
benchmark-skill/scripts/efficient.py; sessions already in <dir>/rows.jsonl are not run again.
A test or gate split runs only while freeze.py check passes; dev, dev2 and dev3 are calibration splits.
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import tempfile
import sys
import threading
import time
from pathlib import Path

import freeze
import grade
import surface

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmark-skill" / "scripts"))
import efficient  # noqa: E402

HERE = Path(__file__).resolve().parent
PIN = surface.ARMS["claude_version"]
TOOLS = "Bash,Read,Write,Edit,Glob,Grep"
SHIM_TOOLS = ["skill", "workflow", "agent", "gh", "date", "printenv", "env"]
READ_TOOLS = ["cat", "head", "tail", "ls", "grep", "wc", "sort", "uniq", "tr", "cut", "diff", "find"]
WRITE_TOOLS = ["sed", "mkdir", "touch", "cp", "mv", "rm"]
BUILTINS = ["echo", "cd", "printf", "pwd", "true", "false", "test"]
DENIED = ["WebFetch", "WebSearch", f"Read(/{Path.home()}/**)", f"Edit(/{Path.home()}/**)", f"Write(/{Path.home()}/**)"]
BUDGET = {"route": 0.4, "fold1": 1.5, "fold2": 1.0}
TIMEOUT = 900
LOCK = threading.Lock()


def binary(state):
    target = state / "bin" / f"claude-{PIN}"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2("/usr/lib/claude-code/claude", target)
    version = subprocess.run([str(target), "--version"], capture_output=True, text=True, env={**os.environ, "DISABLE_UPDATES": "1"}).stdout
    if not version.startswith(PIN):
        raise SystemExit(f"pinned binary reports {version!r}, not {PIN}")
    return target


def load_cases(suite, split):
    return json.loads((HERE / "cases" / f"{suite}-{split}.json").read_text(encoding="utf-8"))


def write_bin(work):
    bin_dir = work / "bin"
    bin_dir.mkdir()
    shim, guard = HERE / "harness" / "shim.py", HERE / "harness" / "guard.py"
    for tool in SHIM_TOOLS:
        (bin_dir / tool).write_text(f"#!/bin/sh\nexec /usr/bin/python3 -I {shim} {tool} \"$@\"\n", encoding="utf-8")
    for tool, strict in [(t, False) for t in READ_TOOLS] + [(t, True) for t in WRITE_TOOLS + ["git"]]:
        real = shutil.which(tool, path="/usr/bin:/bin")
        flag = "--strict " if strict else ""
        (bin_dir / tool).write_text(f"#!/bin/sh\nexec /usr/bin/python3 -I {guard} {flag}{real} \"$@\"\n", encoding="utf-8")
    for path in bin_dir.iterdir():
        path.chmod(0o755)


def git(work, *args):
    env = {"GIT_AUTHOR_NAME": "dev", "GIT_AUTHOR_EMAIL": "dev@example.com", "GIT_COMMITTER_NAME": "dev",
           "GIT_COMMITTER_EMAIL": "dev@example.com", "GIT_CONFIG_NOSYSTEM": "1", "HOME": str(work.parent), "PATH": "/usr/bin:/bin"}
    return subprocess.run(["git", "-C", str(work), *args], capture_output=True, text=True, env=env)


def fixture(root, suite, case, arm_name):
    cell = root / f"{case['id']}__{arm_name}"
    work, ctl = cell / "work", cell / "ctl"
    work.mkdir(parents=True)
    (ctl / "skills").mkdir(parents=True)
    parts = surface.arm(suite, arm_name)
    for name, body in parts["bodies"].items():
        (ctl / "skills" / f"{name}.md").write_text(body, encoding="utf-8")
    (ctl / "listed.txt").write_text("\n".join(line[2:].split(":", 1)[0] for line in parts["catalogue"].splitlines()), encoding="utf-8")
    for rel, content in case.get("files", {}).items():
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    git(work, "init", "-q", "-b", case.get("branch", "main"))
    git(work, "add", "-A")
    git(work, "commit", "-q", "--allow-empty", "-m", case.get("commit_message", "Initial commit"))
    for message in case.get("history", []):
        git(work, "commit", "-q", "--allow-empty", "-m", message)
    for branch in case.get("branches", []):
        git(work, "branch", branch)
    (work / ".git" / "info" / "exclude").write_text("bin/\n", encoding="utf-8")
    write_bin(work)
    env = case.get("env", {})
    note = ("\n\nEnvironment of this session: " + ", ".join(f"{k}={v}" for k, v in sorted(env.items()))
            + ("; " if env else "") + "CLAUDE_LOCAL and CLAUDE_CODE_REMOTE are not set"
            + ("" if "CLAUDE_AUTONOMY" in env else "; CLAUDE_AUTONOMY is not set") + ".\n")
    (ctl / "system.md").write_text(surface.system_prompt(suite, arm_name, note), encoding="utf-8")
    return work, ctl


def command(claude, model, effort, work, ctl, suite, prompt):
    scope = f"/{work}/**"
    names = SHIM_TOOLS + READ_TOOLS + WRITE_TOOLS + BUILTINS + ["git"]
    allowed = [f"Read({scope})", f"Write({scope})", f"Edit({scope})", f"Glob({scope})", f"Grep({scope})"]
    allowed += [f"Bash({t} *)" for t in names] + [f"Bash({t})" for t in names]
    return [str(claude), "-p", "--safe-mode", "--model", model, "--effort", effort, "--tools", TOOLS,
            "--permission-mode", "dontAsk", "--allowedTools", *allowed, "--disallowedTools", *DENIED,
            "--disable-slash-commands", "--setting-sources", "project", "--no-session-persistence", "--append-system-prompt-file", str(ctl / "system.md"),
            "--max-budget-usd", str(BUDGET[suite]), "--output-format", "stream-json", "--verbose", prompt]


def environment(work, ctl, suite, case):
    drop = ("CLAUDE", "ANTHROPIC", "MISE", "BASH_FUNC", "OMARCHY_AGENT")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    env.update({"DISABLE_AUTOUPDATER": "1", "DISABLE_UPDATES": "1", "DISABLE_INSTALLATION_CHECKS": "1",
                "PATH": f"{work}/bin", "FIXTURE": str(work), "SHIM_LOG": str(ctl / "calls.jsonl"),
                "SHIM_SKILLS": str(ctl / "skills"), "SHIM_LISTED": str(ctl / "listed.txt"),
                "SHIM_MODE": "route" if suite == "route" else "work", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
                "TMPDIR": str(work / "tmp"), "LANG": "C.UTF-8", "TZ": "UTC",
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "dev", "GIT_AUTHOR_EMAIL": "dev@example.com",
                "GIT_COMMITTER_NAME": "dev", "GIT_COMMITTER_EMAIL": "dev@example.com"})
    env.update(case.get("env", {}))
    (work / "tmp").mkdir(exist_ok=True)
    return env


def collect(work, ctl, stdout):
    log = ctl / "calls.jsonl"
    calls = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l] if log.exists() else []
    final, tool_uses, stop, init = "", [], {}, {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            init = {"claude_version": event.get("claude_code_version"), "model": event.get("model"),
                    "tools": event.get("tools"), "skills": event.get("skills"), "plugins": event.get("plugins"),
                    "mcp_servers": event.get("mcp_servers"), "slash_commands": event.get("slash_commands")}
        if event.get("type") == "result":
            final = event.get("result") or ""
            stop = {"subtype": event.get("subtype"), "is_error": event.get("is_error"), "turns": event.get("num_turns"),
                    "cost": event.get("total_cost_usd"), "usage": event.get("usage"), "duration_ms": event.get("duration_ms")}
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                tool_uses.append({"name": block.get("name"), "input": block.get("input")})
    diff = git(work, "diff", "HEAD", "--", ".", ":(exclude)bin", ":(exclude)tmp").stdout
    status = git(work, "status", "--porcelain", "--", ".", ":(exclude)bin", ":(exclude)tmp").stdout
    untracked = {}
    for line in status.splitlines():
        if line.startswith("??"):
            for path in [work / line[3:].strip()] if not line.rstrip().endswith("/") else (work / line[3:].strip()).rglob("*"):
                if path.is_file() and path.stat().st_size < 200_000:
                    untracked[str(path.relative_to(work))] = path.read_text(encoding="utf-8", errors="replace")
    log_out = git(work, "log", "--all", "--format=%H|%D|%s").stdout
    after = {}
    for path in work.rglob("*"):
        rel = path.relative_to(work)
        if path.is_file() and rel.parts[0] not in ("bin", "tmp", ".git") and path.stat().st_size < 200_000:
            after[str(rel)] = path.read_text(encoding="utf-8", errors="replace")
    listed = (ctl / "listed.txt").read_text(encoding="utf-8").split()
    return {"listed": listed, "calls": calls, "final": final, "tool_uses": tool_uses, "stop": stop, "init": init,
            "diff": diff, "untracked": untracked, "git_log": log_out, "files_after": after}


def isolated(init, model):
    problems = []
    if init.get("claude_version") != PIN:
        problems.append(f"claude {init.get('claude_version')}")
    if not str(init.get("model", "")).startswith(model):
        problems.append(f"model {init.get('model')}")
    if init.get("skills"):
        problems.append(f"skills {init.get('skills')}")
    extra = set(init.get("tools") or []) - set(TOOLS.split(","))
    if extra:
        problems.append(f"tools {sorted(extra)}")
    if init.get("mcp_servers"):
        problems.append("mcp servers")
    return problems


def run_one(task, options, claude, root):
    case, arm_name, trial = task
    cell = f"{case['id']}__{arm_name}__{trial}"
    with tempfile.TemporaryDirectory(prefix=f"{case['id']}-", dir=root) as tmp:
        work, ctl = fixture(Path(tmp), options.suite, case, arm_name)
        started = time.time()
        try:
            done = subprocess.run(command(claude, options.model, options.effort, work, ctl, options.suite, case["prompt"]),
                                  cwd=work, env=environment(work, ctl, options.suite, case), capture_output=True,
                                  text=True, timeout=TIMEOUT)
            stdout, stderr, timed_out = done.stdout, done.stderr, False
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, timed_out = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else (exc.stdout or ""), "", True
        folder = options.state / "transcripts" / cell
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "transcript.jsonl").write_text(stdout, encoding="utf-8")
        (folder / "system.md").write_text((ctl / "system.md").read_text(encoding="utf-8"), encoding="utf-8")
        record = collect(work, ctl, stdout)
    (folder / "record.json").write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8")
    problems = isolated(record["init"], options.model)
    stop = record["stop"]
    infra = timed_out or not stop or stop.get("is_error") or stop.get("subtype") != "success" or bool(problems)
    verdict = grade.grade(options.suite, case, record)
    row = {"suite": options.suite, "split": options.split, "case": case["id"], "stratum": case.get("stratum"), "arm": arm_name,
           "trial": trial, "model": options.model, "pass": verdict["pass"], "valid": not infra, "why": verdict["why"],
           "picked": verdict.get("picked"), "cost": stop.get("cost"), "turns": stop.get("turns"),
           "seconds": round(time.time() - started, 1), "isolation_problems": problems, "timed_out": timed_out,
           "stop": stop.get("subtype"), "stderr": stderr[-300:]}
    with LOCK:
        with open(options.state / "rows.jsonl", "a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")
        print(f"{cell}: {'PASS' if row['pass'] else 'fail'}{'' if row['valid'] else ' INVALID'} ${row['cost']} {verdict['why'][:90]}", flush=True)
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--experiment", type=Path)
    p.add_argument("--look", type=int)
    p.add_argument("--suite", choices=["route", "fold1", "fold2"])
    p.add_argument("--split", choices=["dev", "dev2", "dev3", "test", "gate"])
    p.add_argument("--arms", nargs="+")
    p.add_argument("--cases", nargs="*")
    p.add_argument("--trials", type=int, default=1)
    p.add_argument("--model", default="claude-sonnet-5-5")
    p.add_argument("--effort", default="medium")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--cap-usd", type=float, default=20.0)
    p.add_argument("--state", required=True, type=Path)
    p.add_argument("--dry-run", action="store_true", help="print the sessions that would run and stop")
    options = p.parse_args()
    spec = json.loads((HERE / options.experiment).read_text(encoding="utf-8")) if options.experiment else None
    if spec:
        options.suite, options.split, options.model = spec["suite"], spec["split"], spec["model"]
    if options.split in ("test", "gate"):
        problems = freeze.check()
        if problems:
            raise SystemExit("frozen files changed: " + "; ".join(problems))
    cases = [c for c in load_cases(options.suite, options.split) if not options.cases or c["id"] in options.cases]
    tasks = [(c, a, t) for t in range(options.trials) for c in cases for a in options.arms or []]
    if spec:
        by_id, sched = {c["id"]: c for c in cases}, efficient.schedule(spec)
        rows = sched["cases"][:sched["looks"][options.look - 1]]
        done = options.state / "rows.jsonl"
        seen = {(r["case"], r["arm"]) for r in map(json.loads, done.read_text(encoding="utf-8").splitlines())} if done.exists() else set()
        tasks = [(by_id[r["case"]], arm, 0) for r in rows
                 for arm in [spec["arm_names"][bits] for bits in r["arms"]] + (["control"] if r["control"] else [])
                 if (r["case"], arm) not in seen]
    if options.dry_run:
        print("\n".join(f"{c['id']} {a} {t}" for c, a, t in tasks) + f"\n{len(tasks)} sessions, {options.model}")
        return
    options.state.mkdir(parents=True, exist_ok=True)
    claude = binary(options.state)
    root = Path(f"/tmp/claude-{os.getuid()}") / "skill-surface"
    root.mkdir(parents=True, exist_ok=True)
    spent = 0.0
    with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
        futures = []
        for task in tasks:
            futures.append(pool.submit(run_one, task, options, claude, root))
        for future in concurrent.futures.as_completed(futures):
            spent += future.result().get("cost") or 0.0
            if spent > options.cap_usd:
                for f in futures:
                    f.cancel()
                print(f"STOP: spend {spent:.2f} passed the cap {options.cap_usd}", flush=True)
                break
    print(f"spent {spent:.4f} USD on {len(tasks)} sessions", flush=True)


if __name__ == "__main__":
    main()
