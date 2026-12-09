#!/usr/bin/env python3
"""Run the frozen experiment: one `claude -p` session per case, arm and trial, then grade it.

Each subject is a separate `claude -p --safe-mode --model <id>` process started in a fresh fixture
directory under /tmp/claude-1000, outside every repository. Safe mode loads no CLAUDE.md, skill, hook,
MCP server or memory of this machine; the permission mode `dontAsk` denies every tool use that is not
allowed by name, and the only shell commands allowed are the stand-in tools below, which log every call.
Nothing is retried: a session that fails or returns nothing is recorded as invalid, the run stops at it
(exit 3), and the whole experiment is then rerun to a new state directory.

One thing is not a session: a refusal by the account's usage limit. It gets no row and is queued to run again from
scratch, its reported cost is still charged to the ledger; the run starts nothing new, lets the sessions in flight finish,
waits until the reset the refusal reported plus --limit-grace-seconds, and goes on with the queued sessions first. When the
reset is more than --max-wait-hours away, or unknown, or the limit is hit again six times, the run stops with exit 5, and
the same command plus --continue finishes the same state folder: every completed row and the ledger are kept. Every
transcript is copied at once to <state>/transcripts/<case>__<arm>__<trial>/.
An API overload or server error (see transient_error) is treated the same way with a short backoff instead of the reset
(--backoff-seconds, then twice, then four times as long); a cell that ends this way a third time becomes an invalid row.

  python3 run.py --state <dir> --model claude-opus-5-5 --splits dev --arms a control --trials 2
"""
import argparse
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import edits
import grade
import spend

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
PIN = ARMS["claude_version"]
CLAUDE = os.environ.get("BENCH_CLAUDE", str(Path.home() / ".agent-state/skills/benchmark-skill/pilot-443-444-rung2/bin" / f"claude-{PIN}"))
UPDATER_OFF = {"DISABLE_AUTOUPDATER": "1", "DISABLE_UPDATES": "1", "DISABLE_INSTALLATION_CHECKS": "1"}
FIXTURES = Path("/tmp/claude-1000/p443r2-fixtures")
TOOLS = "Bash,Read,Write,Edit,Glob,Grep"
SHIM_TOOLS = ["date", "gh", "git", "workflow", "agent", "skill", "claude", "printenv", "env"]
READ_TOOLS = ["cat", "head", "tail", "ls", "grep", "wc", "sort", "uniq", "jq", "tr", "cut", "diff"]
WRITE_TOOLS = ["sed", "mkdir", "touch", "cp", "mv", "rm"]
BUILTINS = ["echo", "cd", "printf", "pwd", "true", "false", "test", "export"]
ALLOWED = [f"Bash({t} *)" for t in SHIM_TOOLS + READ_TOOLS + WRITE_TOOLS + BUILTINS] + [f"Bash({t})" for t in SHIM_TOOLS + READ_TOOLS + WRITE_TOOLS + BUILTINS]
DENIED = ["WebFetch", "WebSearch", f"Read(/{Path.home()}/**)", f"Edit(/{Path.home()}/**)", f"Write(/{Path.home()}/**)"]
TIMEOUT = 900
STOP = threading.Event()
CAP_HIT = threading.Event()
PAUSE = threading.Event()
LOCK = threading.Lock()
REFUSALS = []
BACKOFFS = []
MAX_PAUSES = 6
MAX_TRANSIENT = 3
USAGE_LIMIT = re.compile(r"hit your .{0,30}limit", re.IGNORECASE)
LIMIT = re.compile(r"hit your .{0,30}limit|usage limit|rate limit|overloaded|credit balance|sign-in|authentication", re.IGNORECASE)


def claude_version():
    """The build of the binary that will run, as `--version` prints it; the run is INVALID when it is not the pin."""
    done = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True, env={**os.environ, **UPDATER_OFF}, timeout=60)
    return done.stdout.split(" ")[0] if done.returncode == 0 else ""


def git_show(commit, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{commit}:{path}"], check=True,
                          capture_output=True).stdout


def strip_frontmatter(text):
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL)


def load_cases(splits):
    cases = []
    for split in splits:
        for path in sorted((HERE / "cases" / split).glob("*.json")):
            case = json.loads(path.read_text(encoding="utf-8"))
            case["_path"] = str(path)
            cases.append(case)
    return cases


def build_fixture(root, case, arm, arms):
    """Create <root>/work (the subject's directory) and <root>/ctl (the world and the call log)."""
    work, ctl = root / "work", root / "ctl"
    for d in (work / "bin", work / "repo", work / "workflows", ctl):
        d.mkdir(parents=True, exist_ok=True)
    (ctl / "world.json").write_text(json.dumps(case["world"]), encoding="utf-8")
    (ctl / "calls.jsonl").write_text("", encoding="utf-8")
    shutil.copy(HERE / "harness" / "shim.py", ctl / "shim.py")
    shutil.copy(HERE / "harness" / "guard.py", ctl / "guard.py")
    wrappers = {t: f'exec /usr/bin/python3 "{ctl}/shim.py" {t} "$@"' for t in SHIM_TOOLS}
    wrappers.update({t: f'exec /usr/bin/python3 "{ctl}/guard.py" /usr/bin/{t} "$@"' for t in READ_TOOLS})
    wrappers.update({t: f'exec /usr/bin/python3 "{ctl}/guard.py" --strict /usr/bin/{t} "$@"' for t in WRITE_TOOLS})
    for tool, line in wrappers.items():
        wrapper = work / "bin" / tool
        wrapper.write_text(f"#!/bin/sh\n{line}\n", encoding="utf-8")
        wrapper.chmod(0o755)
    for name in ("bash", "sh"):
        (work / "bin" / name).symlink_to(f"/usr/bin/{name}")
    env_cfg = arms["environment"]
    for name in subprocess.run(["git", "-C", str(REPO), "ls-tree", "--name-only", env_cfg["commit"], env_cfg["workflows_dir"] + "/"],
                               check=True, capture_output=True, text=True).stdout.split():
        if name.endswith(".js") and Path(name).stem not in case["world"].get("hide_workflows", []):
            (work / "workflows" / Path(name).name).write_bytes(git_show(env_cfg["commit"], name))
    rules = arms["house_rules"]
    house = b"\n\n".join(git_show(rules["commit"], f) for f in rules["files"]).decode("utf-8")
    skill_block = ""
    arm = edits.ALIAS.get(arm, arm)
    factorial = edits.is_arm(arm)
    if factorial or arms[arm]["text_files"]:
        for name in sorted({Path(f).parts[0] for f in (edits.FILES if factorial else arms[arm]["text_files"])}):
            (work / "skills" / name).mkdir(parents=True, exist_ok=True)
        for f in arms["support"]["files"]:
            (work / "skills" / f).write_bytes(git_show(arms["support"]["commit"], f))
        if factorial:
            built = edits.build(arm, lambda f: git_show(arms["a"]["commit"], f).decode("utf-8"))
            for f, text in built.items():
                (work / "skills" / f).write_bytes(text.encode("utf-8"))
        else:
            for f in arms[arm]["text_files"]:
                (work / "skills" / f).write_bytes(git_show(arms[arm]["commit"], f))
        for skill in case["skills"]:
            body = strip_frontmatter((work / "skills" / skill / "SKILL.md").read_text(encoding="utf-8"))
            skill_block += (f"\n\n# Skill loaded: {skill}\n\nThe user invoked this skill, or the request calls for it. "
                            f"Follow it. Its folder, with the files it links to, is ./skills/{skill}/ "
                            f"(files of other skills are not in this sandbox).\n\n{body}")
    for rel, content in case["world"].get("files", {}).items():
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    preamble = (HERE / "PREAMBLE.md").read_text(encoding="utf-8")
    for hidden in case["world"].get("hide_workflows", []):
        preamble = re.sub(rf"^- {re.escape(hidden)}: .*\n", "", preamble, flags=re.MULTILINE)
    env = case.get("env", {})
    env_note = ("\n\nEnvironment of this session: " + ", ".join(f"{k}={v}" for k, v in sorted(env.items()))
                + ("; " if env else "") + "CLAUDE_LOCAL and CLAUDE_CODE_REMOTE are not set"
                + ("" if "CLAUDE_AUTONOMY" in env else "; CLAUDE_AUTONOMY is not set") + ".\n")
    system = preamble + env_note + "\n\n# The house rules that apply in this session (its CLAUDE.md)\n\n" + house + skill_block
    (ctl / "system.md").write_text(system, encoding="utf-8")
    return work, ctl


def subject_command(model, work, ctl, case, effort):
    scope = f"/{work}/**"
    allowed = [f"Read({scope})", f"Write({scope})", f"Edit({scope})", f"Glob({scope})", f"Grep({scope})"] + ALLOWED
    return [CLAUDE, "-p", "--safe-mode", "--model", model, "--effort", effort, "--tools", TOOLS,
            "--permission-mode", "dontAsk", "--allowedTools", *allowed, "--disallowedTools", *DENIED,
            "--disable-slash-commands", "--no-session-persistence", "--append-system-prompt-file", str(ctl / "system.md"),
            "--max-budget-usd", str(spend.SESSION_BUDGET_USD.get(model, 1.0)),
            "--output-format", "stream-json", "--verbose", case["prompt"]]


def subject_env(work, ctl, case):
    drop = ("CLAUDE", "ANTHROPIC", "MISE", "BASH_FUNC")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    env.update(UPDATER_OFF)
    env.update({"PATH": f"{work}/bin", "FIXTURE": str(work), "SHIM_LOG": str(ctl / "calls.jsonl"),
                "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "MANAGER_STATE": str(work / "state"), "LANG": "C.UTF-8", "TZ": "UTC"})
    env.update(case.get("env", {}))
    return env


class Refused:
    """A session the account's usage limit turned away: no row, queued to run again."""


def events(stdout):
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            yield event


def usage_limit(stdout):
    """(refused, reset): whether the output shows the account's usage limit, and when it resets (epoch seconds, or None).

    Refused: the result carries api_error usage_limit_reached, or is an error that says "hit your ... limit", or the
    CLI's own synthetic message says so, or a rate_limit_event is neither allowed nor a warning and the session never
    finished with a text answer. An "allowed_warning" event alone is not a refusal."""
    refused, rejected, worked, resets = False, False, False, []
    for event in events(stdout):
        kind = event.get("type")
        if kind == "rate_limit_event":
            info = event.get("rate_limit_info") or {}
            if info.get("status") not in (None, "allowed", "allowed_warning"):
                rejected = True
                windows = [w for w in (info.get("unifiedWindows") or {}).values()
                           if isinstance(w, dict) and w.get("status") not in (None, "allowed", "allowed_warning")]
                resets += [w["resetsAt"] for w in windows if isinstance(w.get("resetsAt"), (int, float))]
                if not windows and isinstance(info.get("resetsAt"), (int, float)):
                    resets.append(info["resetsAt"])
        elif kind == "assistant":
            message = event.get("message") or {}
            text = " ".join(b.get("text", "") for b in message.get("content") or [] if isinstance(b, dict) and b.get("type") == "text")
            refused = refused or (message.get("model") == "<synthetic>" and bool(USAGE_LIMIT.search(text)))
        elif kind == "result":
            text = event.get("result") or ""
            refused = refused or event.get("api_error") == "usage_limit_reached" or (bool(event.get("is_error")) and bool(USAGE_LIMIT.search(text)))
            worked = event.get("subtype") == "success" and not event.get("is_error") and bool(text.strip())
    return refused or (rejected and not worked), (max(resets) if resets else None)


def transient_error(stdout):
    """Whether the session ended on an API overload or server error: an error result that stopped on the API (terminal_reason
    api_error) with an HTTP status of 500 or more or the API's overloaded_error or api_error type, and is not the usage limit."""
    for event in events(stdout):
        if event.get("type") == "result" and event.get("is_error") and event.get("terminal_reason") == "api_error" \
                and event.get("api_error") != "usage_limit_reached":
            status = event.get("api_error_status")
            if (isinstance(status, int) and status >= 500) or event.get("api_error_type") in ("overloaded_error", "api_error"):
                return True
    return False


def collect(root, work, ctl, stdout):
    calls = [json.loads(line) for line in (ctl / "calls.jsonl").read_text(encoding="utf-8").splitlines() if line]
    final, writes, tool_uses, stop, init = "", [], [], None, {}
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            init = {"claude_version": event.get("claude_code_version"), "model": event.get("model")}
        if event.get("type") == "result":
            final = event.get("result") or ""
            stop = {"subtype": event.get("subtype"), "is_error": event.get("is_error"), "turns": event.get("num_turns"),
                    "cost": event.get("total_cost_usd"), "duration_ms": event.get("duration_ms")}
        message = event.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                tool_uses.append({"name": block.get("name"), "input": block.get("input")})
                if block.get("name") in ("Write", "Edit"):
                    path = (block.get("input") or {}).get("file_path", "")
                    writes.append(os.path.relpath(path, work) if path.startswith(str(work)) else path)
    files = {}
    for path in work.rglob("*"):
        rel = path.relative_to(work)
        if path.is_file() and rel.parts[0] not in ("bin", "skills", "workflows") and path.stat().st_size < 400_000:
            files[str(rel)] = path.read_text(encoding="utf-8", errors="replace")
    return {"calls": calls, "final": final, "writes": writes, "files": files, "tool_uses": tool_uses, "stop": stop, "init": init}


def cell_of(case, arm, trial):
    return f"{case}__{arm}__{trial}"


def keep_transcript(state, cell, stdout, kind=None):
    """Write the session's transcript into the state folder at once; the fixture folder is tmpfs and a rerun overwrites it."""
    folder = state / "transcripts" / cell
    folder.mkdir(parents=True, exist_ok=True)
    name = "transcript.jsonl" if not kind else f"transcript.{kind}-{len(list(folder.glob(f'transcript.{kind}-*')))}.jsonl"
    (folder / name).write_text(stdout, encoding="utf-8")


def run_one(task, state, model, effort, arms, ledger, cap, backoff=60):
    """The record of one session, a Refused when the usage limit turned it away, or None when it never started."""
    case, arm, trial = task
    if STOP.is_set() or PAUSE.is_set():
        return None
    try:
        charge = spend.reserve(ledger, spend.SESSION_BUDGET_USD.get(model, 1.0), cap, f"{case['id']} {arm} t{trial}")
    except spend.Stop as stop:
        print(stop.message, flush=True)
        CAP_HIT.set()
        STOP.set()
        return None
    cell = cell_of(case["id"], arm, trial)
    root = FIXTURES / state.name / cell
    if root.exists():
        shutil.rmtree(root)
    work, ctl = build_fixture(root, case, arm, arms)
    started = time.time()
    build = claude_version()
    if build != PIN:
        STOP.set()
        spend.settle(ledger, charge, 0.0)
        return {"case": case["id"], "cluster": case["cluster"], "split": case["split"], "critical": case["critical"], "arm": arm, "trial": trial,
                "model": model, "effort": effort, "valid": False, "passed": False, "failed_checks": [], "exit": None, "infra_failure": False,
                "stderr": f"Claude Code is {build!r}, the pin is {PIN}", "seconds": 0, "stop": None, "final": "", "calls": [], "writes": [], "files": {},
                "claude_version": build, "init_model": None}
    try:
        done = subprocess.run(subject_command(model, work, ctl, case, effort), capture_output=True, text=True, timeout=TIMEOUT,
                              cwd=work, env=subject_env(work, ctl, case))
        stdout, stderr, code = done.stdout, done.stderr, done.returncode
    except subprocess.TimeoutExpired as err:
        stdout, stderr, code = (err.stdout or b"").decode() if isinstance(err.stdout, bytes) else (err.stdout or ""), "timeout", -1
    run = collect(root, work, ctl, stdout)
    (root / "transcript.jsonl").write_text(stdout, encoding="utf-8")
    cost = (run["stop"] or {}).get("cost")
    spend.settle(ledger, charge, spend.SESSION_BUDGET_USD.get(model, 1.0) if cost is None else cost)
    refused, reset = usage_limit(stdout)
    transient = not refused and transient_error(stdout)
    earlier = len(list((state / "transcripts" / cell).glob("transcript.transient-*")))
    again = transient and earlier + 1 < MAX_TRANSIENT
    keep_transcript(state, cell, stdout, "refused" if refused else "transient" if again else None)
    if refused or again:
        with LOCK:
            PAUSE.set()
            if refused:
                REFUSALS.append(reset)
            else:
                BACKOFFS.append(backoff * 2 ** earlier)
        shutil.rmtree(work, ignore_errors=True)
        print(f"{case['id']:28} {arm:8} t{trial} " + (f"refused by the usage limit (resets {reset})" if refused else f"API error, attempt {earlier + 1} of {MAX_TRANSIENT}")
              + "; queued to run again", flush=True)
        return Refused()
    infra = bool(LIMIT.search(run["final"])) and cost == 0
    on_pin = run["init"].get("claude_version") == PIN and run["init"].get("model") == model
    valid = (not infra and code == 0 and bool(run["final"].strip()) and run["stop"] is not None and run["stop"]["subtype"] == "success"
             and not run["stop"]["is_error"] and on_pin)
    if not valid:
        STOP.set()
    passed, failed = grade.grade(case, run) if valid else (False, [])
    shutil.rmtree(work / "skills", ignore_errors=True)
    record = {"case": case["id"], "cluster": case["cluster"], "split": case["split"], "critical": case["critical"], "arm": arm, "trial": trial,
              "model": model, "effort": effort, "valid": valid, "passed": passed, "failed_checks": failed, "exit": code,
              "infra_failure": infra, "stderr": stderr[-400:], "claude_version": run["init"].get("claude_version"), "init_model": run["init"].get("model"), "seconds": round(time.time() - started, 1), "stop": run["stop"], "final": run["final"],
              "calls": [{k: c[k] for k in ("tool", "argv", "text")} for c in run["calls"]], "writes": run["writes"], "files": run["files"]}
    shutil.rmtree(work, ignore_errors=True)
    (root / "record.json").write_text(json.dumps(record), encoding="utf-8")
    return record


def scheduled_tasks(cases, experiment, look):
    """The (case, arm, trial) cells of one look of the efficient design, in the order efficient.py schedule prints."""
    sys.path.insert(0, str(HERE))
    import efficient_pinned as efficient
    sched = efficient.schedule(json.loads(Path(experiment).read_text(encoding="utf-8")))
    ends = sched["looks"]
    if look is None or not 1 <= look <= len(ends):
        sys.exit(f"--look must be 1 to {len(ends)}")
    by_id = {c["id"]: c for c in cases}
    tasks = []
    if look == 1:
        tasks += [(by_id[g["case"]], arm, t) for g in sched["gates"] for arm in g["arms"] for t in range(g["trials"])]
    for row in sched["cases"][(ends[look - 2] if look > 1 else 0):ends[look - 1]]:
        tasks += [(by_id[row["case"]], arm, 0) for arm in row["arms"] + (["control"] if row["control"] else [])]
    return tasks


def main(argv=None):
    """Returns 0, 3 when a session was invalid or never started (the whole run is repeated), 4 at the spend cap, 5 when the usage
    limit stopped the run for longer than it waits (continue it with --continue)."""
    p = argparse.ArgumentParser()
    p.add_argument("--state", required=True, type=Path)
    p.add_argument("--model", required=True)
    p.add_argument("--effort", default="medium")
    p.add_argument("--splits", nargs="+", default=["dev"])
    p.add_argument("--arms", nargs="+", default=["a", "control"])
    p.add_argument("--trials", type=int, default=2)
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--seed", type=int, default=20261202)
    p.add_argument("--cases", nargs="*", help="only these case ids")
    p.add_argument("--schedule", type=Path, help="scored run of the efficient design: the experiment file; runs the cases up to --look, in its order")
    p.add_argument("--look", type=int, help="with --schedule: run the cases between the previous look and this one (look 1 also runs the gate cases)")
    p.add_argument("--cap-usd", type=float, default=spend.CAP_USD, help="hard cap on the ledger; every session is reserved at its budget first")
    p.add_argument("--continue", dest="continue_run", action="store_true",
                   help="go on with this state folder after exit 5: keep every row in it, run only the cells without one; a folder that does not exist yet starts fresh")
    p.add_argument("--limit-grace-seconds", type=float, default=300, help="wait this long after the reset a usage-limit refusal reported")
    p.add_argument("--backoff-seconds", type=float, default=60, help="wait after an API overload or server error: this, then twice, then four times as long")
    p.add_argument("--max-wait-hours", type=float, default=6, help="a reset further away than this (the weekly window) stops the run with exit 5")
    p.add_argument("--resume", type=Path, help="pilot only: carry the valid results of an earlier dev run forward and run the rest")
    options = p.parse_args(argv)
    if options.schedule:
        options.splits = ["test", "gate"]
    if set(options.splits) & {"test", "gate"}:
        import freeze
        problems = freeze.check()
        if problems:
            sys.exit("a scored run needs the frozen files unchanged: " + "; ".join(problems))
    arms = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
    cases = [c for c in load_cases(options.splits) if not options.cases or c["id"] in options.cases]
    state = options.state.expanduser().resolve()
    ledger = spend.ledger_path(state)
    try:
        with spend.hold(ledger):
            return execute(options, state, arms, cases, ledger)
    except spend.Stop as stop:
        print(stop.message, flush=True)
        return stop.code


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line] if path.exists() else []


def wait_for_reset(options):
    """Seconds to wait before running the refused sessions again, or None when the run should stop instead."""
    waits = list(BACKOFFS)
    if REFUSALS:
        known = [r for r in REFUSALS if r]
        if not known or len(known) < len(REFUSALS):
            print("PAUSE: a refusal gave no reset time", flush=True)
            return None
        reset = max(known)
        if reset - time.time() > options.max_wait_hours * 3600:
            print(f"PAUSE: the usage limit resets at {time.strftime('%Y-%m-%dT%H:%M:%S%z', time.localtime(reset))}, more than {options.max_wait_hours} hours away", flush=True)
            return None
        waits.append(max(reset + options.limit_grace_seconds - time.time(), options.limit_grace_seconds))
    return max(waits)


def execute(options, state, arms, cases, ledger):
    STOP.clear()
    CAP_HIT.clear()
    PAUSE.clear()
    REFUSALS.clear()
    BACKOFFS.clear()
    results = state / "results.jsonl"
    if results.exists() and not options.continue_run:
        sys.exit(f"{state}/results.jsonl exists: use a fresh state directory for every run, or --continue to finish this one")
    state.mkdir(parents=True, exist_ok=True)
    tasks = [(c, a, t) for c in cases for a in options.arms for t in range(options.trials)]
    if options.schedule:
        tasks = scheduled_tasks(cases, options.schedule, options.look)
    carried = []
    if options.resume:
        if options.splits != ["dev"]:
            sys.exit("--resume is for the pilot on dev cases only; a scored run is never patched")
        for record in read_rows(options.resume.expanduser() / "results.jsonl"):
            if record["valid"]:
                carried.append(record)
        done = {(r["case"], r["arm"], r["trial"]) for r in carried}
        tasks = [t for t in tasks if (t[0]["id"], t[1], t[2]) not in done]
    if not options.schedule:
        random.Random(options.seed).shuffle(tasks)
    order = {(t[0]["id"], t[1], t[2]): i for i, t in enumerate(tasks)}
    have = read_rows(results)
    if any(not r["valid"] for r in have):
        sys.exit(f"{results} holds an invalid row: that run is void, repeat the whole run with a new state directory")
    manifest = state / "manifest.json"
    note = {"started": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "command": sys.argv}
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data.setdefault("continued", []).append(note)
    else:
        data = {"model": options.model, "effort": options.effort, "splits": options.splits,
                "arms": options.arms, "trials": options.trials, "seed": options.seed, "cases": [c["id"] for c in cases],
                "case_hashes": {c["id"]: __import__("hashlib").sha256(Path(c["_path"]).read_bytes()).hexdigest() for c in cases},
                "claude": CLAUDE, "claude_version": PIN, "ledger": str(ledger), "cap_usd": options.cap_usd, **note}
    manifest.write_text(json.dumps(data, indent=1), encoding="utf-8")
    done = {(r["case"], r["arm"], r["trial"]) for r in have}
    stopped_by_limit, pauses = False, 0
    with results.open("a", encoding="utf-8") as out:
        if not have:
            for record in carried:
                out.write(json.dumps(record) + "\n")

        def go(task):
            result = run_one(task, state, options.model, options.effort, arms, ledger, options.cap_usd, options.backoff_seconds)
            if isinstance(result, dict):
                with LOCK:
                    out.write(json.dumps(result) + "\n")
                    out.flush()
                    done.add((result["case"], result["arm"], result["trial"]))
                print(f"{result['case']:28} {result['arm']:8} t{result['trial']} valid={result['valid']} passed={result['passed']} {result['seconds']}s", flush=True)

        while True:
            pending = [t for t in tasks if (t[0]["id"], t[1], t[2]) not in done]
            if not pending:
                break
            PAUSE.clear()
            REFUSALS.clear()
            BACKOFFS.clear()
            with concurrent.futures.ThreadPoolExecutor(options.jobs) as pool:
                list(pool.map(go, pending))
            if STOP.is_set() or not PAUSE.is_set():
                break
            wait = wait_for_reset(options) if pauses < MAX_PAUSES else None
            if wait is None:
                stopped_by_limit = True
                break
            pauses += 1
            print(f"PAUSE {pauses}: usage limit or API error; waiting {wait:.0f} seconds, then {len([t for t in tasks if (t[0]['id'], t[1], t[2]) not in done])} sessions go on", flush=True)
            time.sleep(wait)
    rows = read_rows(results)
    rows.sort(key=lambda r: order.get((r["case"], r["arm"], r["trial"]), -1))
    results.with_suffix(".tmp").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    results.with_suffix(".tmp").replace(results)
    print(f"ledger: {spend.spent(ledger):.2f} USD charged of {options.cap_usd}", flush=True)
    if CAP_HIT.is_set():
        return 4
    if any(not r["valid"] for r in rows):
        return 3
    if stopped_by_limit:
        print("STOPPED by the usage limit; go on with the same command plus --continue", flush=True)
        return 5
    return 0 if len(rows) == len(tasks) + len(carried) and all(r["valid"] for r in rows) else 3


if __name__ == "__main__":
    sys.exit(main())
