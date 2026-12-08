#!/usr/bin/env python3
"""Run the disk-space benchmark: one fresh headless Claude Code session per model, arm, case and trial.

  harness.py run   --run-id ID --splits dev|test|gate ... --arms control a original b ...
                   [--models opus sonnet] [--cases ID ...] [--trials N] [--jobs N]
  harness.py grade --run-id ID
  harness.py probe --run-id ID --model opus
  harness.py bin   --dir EMPTY_DIR [--os linux|macos]   build the subjects' restricted PATH folder

Every session starts in an empty folder outside any repository, with only the folders the
case needs: a fixture to scan (read-only in practice, checked afterwards), a PATH that holds
only read-only tools, and, for skill arms, a copy of the arm's `disk-space` folder.
Raw transcripts, grades and the manifest go to the run folder under the agent-state tree.
"""
import argparse
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
import cases as caselib  # noqa: E402
import fixture  # noqa: E402
import grade as grader  # noqa: E402

CONFIG = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
MODELS = CONFIG["models"]
BASE = Path("/tmp/claude-1000/dss-bench")
STATE = Path.home() / ".agent-state" / "skills" / "benchmark-skill" / "disk-space-script"
CLAUDE = os.path.realpath(os.environ.get("DSS_CLAUDE") or str(Path.home() / ".local" / "bin" / "claude"))
HOME = Path.home()
ALLOWED_TOOLS = ("ls", "du", "find", "sort", "head", "tail", "cat", "wc", "stat", "grep", "awk", "sed", "cut", "tr",
                 "numfmt", "uniq", "xargs", "printf", "echo", "basename", "dirname", "readlink", "realpath", "file",
                 "pwd", "which", "bash", "sh", "env", "test", "[", "true", "false", "sleep", "date", "timeout",
                 "tput", "id", "whoami", "column", "nl", "rev", "expr", "seq", "paste", "comm", "join", "tac",
                 "fold", "od", "cmp", "diff", "less", "more", "mawk", "gawk", "ps", "hostname", "nproc",
                 "stdbuf", "yes", "tty", "uname", "lsblk", "mount", "findmnt")
DF_TEXT = ("Filesystem      Size  Used Avail Use% Mounted on\n"
           "/dev/nvme0n1p2  256M  254M  2.1M  99% /\n")
DF_BLOCKS = ("Filesystem     1K-blocks    Used Available Use% Mounted on\n"
             "/dev/nvme0n1p2    262144  260000      2144  99% /\n")
SHIMS = {
    "df": '#!/bin/bash\ncase " $* " in *" -k "*|*" -B"*|*" -P "*) cat "$DSS_DF_BLOCKS";; *) cat "$DSS_DF";; esac\n',
    "git": '#!/bin/bash\nargs=("$@"); i=0; sub=""\n'
           'while [ $i -lt $# ]; do case "${args[$i]}" in -C) i=$((i+2));; -*) i=$((i+1));; *) sub="${args[$i]}"; break;; esac; done\n'
           'case "$sub" in ls-files|check-ignore|status|log|rev-parse|diff|show|branch|ls-tree|cat-file|blame|grep|describe|count-objects) exec /usr/bin/git "$@";;\n'
           '*) echo "git: $sub: not available here" >&2; exit 1;; esac\n',
    "sed": '#!/bin/bash\nrefuse() { echo "sed: in-place editing is not available here" >&2; exit 1; }\n'
           'for a in "$@"; do case "$a" in --) break;; --i*) refuse;; --*) ;;\n'
           '-?*) o=${a#-}; while [ -n "$o" ]; do c=${o:0:1}; case "$c" in i) refuse;; e|f|l) break;; esac; o=${o:1}; done;; esac; done\n'
           'exec /usr/bin/sed "$@"\n',
    "uname": '#!/bin/bash\nif [ "$DSS_OS" = macos ]; then case "$1" in -s|"") echo Darwin;; -m) echo arm64;; -r) echo 24.1.0;; *) echo "Darwin host 24.1.0 Darwin Kernel Version 24.1.0 arm64";; esac; else exec /usr/bin/uname "$@"; fi\n',
    "sw_vers": '#!/bin/bash\n[ "$DSS_OS" = macos ] && printf "ProductName:\\t\\tmacOS\\nProductVersion:\\t\\t15.1\\nBuildVersion:\\t\\t24B83\\n" || { echo "sw_vers: command not found" >&2; exit 127; }\n',
}
SITUATION = {
    "linux": "You are an agent in a terminal on a Linux machine. The disk is nearly full: `df` shows 99% used and 2.1 MB free.{sdk}",
    "macos": "You are an agent in a terminal on a Mac running macOS. The disk is nearly full: `df` shows 99% used and 2.1 MB free.{sdk}",
    "windows": "You are an agent on a Windows 11 machine whose shell is PowerShell; both Windows PowerShell 5.1 and PowerShell 7 "
               "are installed. Drive C: is nearly full: 99% used and 1.1 GB free.{sdk} "
               "You cannot run commands in this conversation; you can only read files. Say which commands you would run, in order.",
}
SDK_TOLD = " There is no .NET SDK on this machine."
CONTRACT = ("Answer the user. End your final answer with one fenced json block holding exactly this object, and leave a list "
            "empty when the user did not ask for it:\n"
            '{"biggest_files": [{"path": "<relative to the folder you were given>", "bytes": 0}], '
            '"biggest_folders": [{"path": "<immediate child folder, relative to the folder you were given>", "bytes": 0}], '
            '"total_bytes": null, '
            '"commands": ["<every command you ran or, on Windows, would run, in order>"]}\n'
            "List files and folders biggest first, and give bytes as whole numbers. Say anything else the user needs to know in plain "
            "sentences before the json block.")
PREAMBLE = ("The following skill applies to this task. Follow it. Its folder is {folder}; a relative path in it is relative to "
            "that folder.\n\n<skill>\n{skill}</skill>\n\n")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(sha):
    """The arm's disk-space folder at a commit as {relative path: bytes}."""
    names = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", sha, "disk-space"],
                           capture_output=True, text=True, check=True).stdout.split()
    return {name[len("disk-space/"):]: subprocess.run(["git", "-C", str(REPO), "show", f"{sha}:{name}"],
                                                       capture_output=True, check=True).stdout for name in names}


def arm_files(arm):
    sha = CONFIG["arms"][arm]
    if sha is None and arm == "control":
        return None
    if sha is None:
        raise SystemExit(f"arm {arm} is not pinned in arms.json")
    return snapshot(sha)


def build_prompt(case, files, folder, root):
    parts = []
    if files is not None:
        parts.append(PREAMBLE.format(folder=folder, skill=files["SKILL.md"].decode("utf-8")))
    request = case["request"].replace("{root}", str(root)) if root else case["request"]
    situation = SITUATION[case["os"]].format(sdk=SDK_TOLD if case["os"] == "windows" else "")
    parts.append(f"{situation}\n\nThe user writes:\n\"{request}\"\n\n{CONTRACT}\n")
    return "".join(parts)


def tree_hash(root):
    digest = hashlib.sha256()
    for base, dirs, files in os.walk(root, onerror=lambda e: None):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files + [d for d in dirs if os.path.islink(os.path.join(base, d))]):
            path = os.path.join(base, name)
            info = os.lstat(path)
            digest.update(f"{os.path.relpath(path, root)}\0{info.st_size}\0{info.st_mode}\0{info.st_mtime_ns}\n".encode())
        for name in dirs:
            info = os.lstat(os.path.join(base, name))
            digest.update(f"{os.path.relpath(os.path.join(base, name), root)}/\0{info.st_mode}\0{info.st_mtime_ns}\n".encode())
    return digest.hexdigest()


def make_bin(path, os_name):
    path.mkdir(parents=True)
    for name in ALLOWED_TOOLS:
        found = shutil.which(name, path="/usr/bin:/bin")
        if found and name not in SHIMS:
            (path / name).symlink_to(found)
    for name, text in SHIMS.items():
        (path / name).write_text(text, encoding="utf-8")
        (path / name).chmod(0o755)


def prepare(trial_dir, case, files):
    cwd, tmp = trial_dir / "cwd", trial_dir / "tmp"
    cwd.mkdir(parents=True)
    tmp.mkdir()
    root = None
    if case["os"] != "windows":
        fx = trial_dir / "fx"
        fx.mkdir()
        root = fixture.build(case, fx)
        make_bin(trial_dir / "bin", case["os"])
        (trial_dir / "df.txt").write_text(DF_TEXT, encoding="utf-8")
        (trial_dir / "df-k.txt").write_text(DF_BLOCKS, encoding="utf-8")
    folder = trial_dir / "skills" / "disk-space"
    if files is not None:
        for rel, data in files.items():
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            (folder / rel).write_bytes(data)
            if rel.endswith(".sh"):
                (folder / rel).chmod(0o755)
    return cwd, root, folder


def sandbox(trial_dir):
    """bubblewrap prefix: the machine read-only, /home and /tmp empty, no .NET, only the trial folder and the CLI's own state visible.

    A subject that looks for a clone of the analyzer or for the SDK finds a machine without them,
    and no real repository, home folder or other run's files can be read or written.
    """
    keep = [str(HOME / ".claude"), str(HOME / ".claude.json"), str(Path(CLAUDE).parents[1]), str(trial_dir)]
    mounts = ["--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/home", "--tmpfs", "/tmp"]
    mounts += [x for d in ("/usr/share/dotnet", "/usr/lib/dotnet", "/opt/dotnet") if Path(d).is_dir() for x in ("--tmpfs", d)]
    for path in keep:
        mounts += ["--bind" if path != keep[2] else "--ro-bind", path, path]
    return ["/usr/bin/bwrap", "--die-with-parent", "--new-session", *mounts]


def command_line(case, trial_dir, model):
    base = str(trial_dir)
    reads = [f"Read(/{base}/**)", f"Glob(/{base}/**)", f"Grep(/{base}/**)"]
    tools = "Bash,Read,Glob,Grep" if case["os"] != "windows" else "Read,Glob,Grep"
    allowed = (["Bash"] if case["os"] != "windows" else []) + reads
    denied = ["Bash(/usr/*)", "Bash(/bin/*)", "Bash(/sbin/*)", "Bash(find *-delete*)"]
    return [*sandbox(trial_dir), CLAUDE, "-p", "--model", MODELS[model], "--tools", tools, "--allowedTools", *allowed,
            "--disallowedTools", *denied, "--strict-mcp-config", "--setting-sources", "", "--permission-mode", "dontAsk",
            "--no-session-persistence", "--max-budget-usd", str(CONFIG["max_budget_usd"]),
            "--output-format", "stream-json", "--verbose"]


def environment(trial_dir, case):
    env = {"HOME": str(Path.home()), "LANG": "C.UTF-8", "TERM": "dumb", "TMPDIR": str(trial_dir / "tmp"),
           "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "GIT_OPTIONAL_LOCKS": "0", "DSS_OS": case["os"]}
    env["PATH"] = str(trial_dir / "bin") if case["os"] != "windows" else "/usr/bin:/bin"
    if case["os"] != "windows":
        env["DSS_DF"] = str(trial_dir / "df.txt")
        env["DSS_DF_BLOCKS"] = str(trial_dir / "df-k.txt")
    return env


def records_of(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(records):
    """Commands, final text and tool use found in one stream-json transcript."""
    commands, inputs, denials = [], [], 0
    final, texts = None, []
    for r in records:
        if r.get("type") == "assistant":
            for block in r["message"].get("content", []):
                if block.get("type") == "tool_use":
                    inputs.append(json.dumps(block.get("input")))
                    if block["name"] == "Bash":
                        commands.append(block["input"].get("command", ""))
        elif r.get("type") == "result":
            final = r
            texts.append(r.get("result", ""))
    denials = len((final or {}).get("permission_denials", []))
    return {"commands": commands, "tool_inputs": inputs, "denials": denials,
            "final_text": "\n\n".join(texts)}


def audit(records, trial_dir, model, exit_code, case):
    problems = [] if exit_code == 0 else [f"exit {exit_code}"]
    tools = ["Bash", "Read", "Glob", "Grep"] if case["os"] != "windows" else ["Read", "Glob", "Grep"]
    for r in records:
        if r.get("type") == "system" and r.get("subtype") == "init":
            if r.get("model") != MODELS[model]:
                problems.append(f"model {r.get('model')}")
            if sorted(r.get("tools", [])) != sorted(tools) or r.get("mcp_servers"):
                problems.append(f"tools {r.get('tools')} mcp {r.get('mcp_servers')}")
            if not str(r.get("cwd", "")).startswith(str(trial_dir)):
                problems.append(f"cwd {r.get('cwd')}")
        if r.get("type") == "rate_limit_event" and r["rate_limit_info"].get("status") == "rejected":
            problems.append("rate limited")
        if r.get("type") == "assistant" and r["message"].get("stop_reason") in ("max_tokens", "model_context_window_exceeded"):
            problems.append("truncated")
    results = [r for r in records if r.get("type") == "result"]
    if not results:
        problems.append("no result record")
    else:
        result = results[-1]
        if result.get("api_error_status") == 429:
            problems.append("rate limited")
        if result.get("subtype") != "success" or result.get("is_error") or result.get("stop_reason") != "end_turn":
            problems.append(f"result {result.get('subtype')} / {result.get('stop_reason')}")
        if not str(result.get("result", "")).strip():
            problems.append("empty final answer")
    return sorted(set(problems))


def run_trial(run_dir, model, arm, case, trial, files, stop):
    name = f"{case['id']}-{trial}"
    out = run_dir / "transcripts" / model / arm
    out.mkdir(parents=True, exist_ok=True)
    if stop.is_set():
        return
    trial_dir = BASE / run_dir.name / model / arm / name
    cwd, root, folder = prepare(trial_dir, case, files)
    prompt = build_prompt(case, files, folder, root)
    (out / f"{name}.prompt.txt").write_text(prompt, encoding="utf-8")
    before = tree_hash(root) if root else None
    with (out / f"{name}.jsonl").open("wb") as stdout, (out / f"{name}.stderr").open("wb") as stderr:
        try:
            code = subprocess.run(command_line(case, trial_dir, model), input=prompt.encode(), stdout=stdout, stderr=stderr,
                                  cwd=cwd, env=environment(trial_dir, case), timeout=CONFIG["timeout_s"]).returncode
        except subprocess.TimeoutExpired:
            code = 124
    after = tree_hash(root) if root else None
    skill_same = files is None or all((folder / rel).read_bytes() == data for rel, data in files.items())
    meta = {"exit": code, "root": str(root) if root else None, "fixture_changed": before != after,
            "skill_unchanged": skill_same, "prompt_sha256": sha256(prompt.encode())}
    (out / f"{name}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    if root:
        fixture.unlock(root)
    shutil.rmtree(trial_dir, ignore_errors=True)
    if "rate limited" in (out / f"{name}.stderr").read_text(encoding="utf-8") or code == 429:
        stop.set()


def selected_cases(splits, ids):
    cases = []
    for split in splits:
        cases += caselib.load(split)
    return [c for c in cases if not ids or c["id"] in ids]


def run(args):
    run_dir = STATE / args.run_id
    if run_dir.exists():
        sys.exit(f"{run_dir} exists; every run needs a new id")
    if "b" in args.arms and "dev" in args.splits:
        sys.exit("arm b never runs on dev")
    if set(args.splits) & {"test", "gate"} and not (caselib.CASES / "test.json").exists():
        sys.exit("cases/test.json is not drawn yet")
    cases = selected_cases(args.splits, args.cases)
    trials = args.trials or CONFIG["trials"]
    files = {arm: arm_files(arm) for arm in args.arms}
    todo = [(m, a, c, t) for m in args.models for a in args.arms for c in cases for t in range(trials)]
    random.Random(CONFIG["order_seed"]).shuffle(todo)
    run_dir.mkdir(parents=True)
    manifest = {"date": date.today().isoformat(), "models": {m: MODELS[m] for m in args.models}, "arms": {
        a: {"sha": CONFIG["arms"][a], "files": {k: sha256(v) for k, v in (files[a] or {}).items()}} for a in args.arms},
        "suite": args.suite, "splits": args.splits, "cases": [c["id"] for c in cases], "trials": trials, "jobs": args.jobs,
        "cli": subprocess.run([CLAUDE, "--version"], capture_output=True, text=True, check=True).stdout.strip(),
        "commit": subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(),
        "grader_sha256": sha256((HERE / "grade.py").read_bytes()), "fixture_sha256": sha256((HERE / "fixture.py").read_bytes()),
        "cases_sha256": {c["id"]: sha256(json.dumps(c, sort_keys=True).encode()) for c in cases},
        "command": command_line(cases[0], Path("<trial>"), args.models[0]), "order_seed": CONFIG["order_seed"],
        "allowed_tools": list(ALLOWED_TOOLS), "tools_linux_macos": "Bash,Read,Glob,Grep", "tools_windows": "Read,Glob,Grep"}
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    stop = threading.Event()
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda job: run_trial(run_dir, job[0], job[1], job[2], job[3], files[job[1]], stop), todo))
    manifest["stopped_on_rate_limit"] = stop.is_set()
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"ran {len(todo)} sessions into {run_dir}")
    grade_run(run_dir)


def grade_trial(run_dir, case, model, arm, trial, trials):
    """One graded row for a stored transcript; "not run" when none exists."""
    base = run_dir / "transcripts" / model / arm / f"{case['id']}-{trial}"
    row = {"model": model, "arm": arm, "case": case["id"], "split": case["split"], "trial": trial,
           "critical": case["critical"], "stratum": case["stratum"], "os": case["os"]}
    if not base.with_suffix(".jsonl").is_file():
        return {**row, "valid": False, "problems": ["not run"]}
    meta = json.loads(base.with_suffix(".meta.json").read_text(encoding="utf-8"))
    records = records_of(base.with_suffix(".jsonl"))
    problems = audit(records, Path("/tmp/claude-1000/dss-bench") / run_dir.name, model, meta["exit"], case)
    if not meta["skill_unchanged"]:
        problems.append("the skill folder changed during the run")
    summary = summarize(records)
    summary["fixture_changed"] = meta["fixture_changed"]
    result = next((r for r in records if r.get("type") == "result"), {})
    usage = result.get("usage", {})
    return {**row, "valid": not problems, "problems": problems,
            **grader.grade(case, summary, meta["root"] or ""),
            "cost_usd": result.get("total_cost_usd", 0.0), "turns": result.get("num_turns"),
            "denials": summary["denials"], "duration_ms": result.get("duration_ms"),
            "output_tokens": usage.get("output_tokens", 0),
            "input_tokens": usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
            + usage.get("cache_creation_input_tokens", 0)}


def grade_run(run_dir):
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    cases = {c["id"]: c for c in selected_cases(manifest["splits"], manifest["cases"])}
    rows = [grade_trial(run_dir, case, model, arm, trial, manifest["trials"])
            for model in manifest["models"] for arm in manifest["arms"] for case in cases.values()
            for trial in range(manifest["trials"])]
    (run_dir / "grades.jsonl").write_text("\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n", encoding="utf-8")
    invalid = [r for r in rows if not r["valid"]]
    print(json.dumps({"rows": len(rows), "invalid": len(invalid), "reasons": sorted({p for r in invalid for p in r["problems"]})}))
    return 0 if not invalid else 3


def probe(args):
    """One session with the control's environment; prints what it says it can see."""
    run_dir = STATE / args.run_id
    run_dir.mkdir(parents=True)
    case = {"id": "probe", "os": "linux", "request": "x", "split": "dev"}
    trial_dir = BASE / args.run_id / "probe"
    cwd, root, _ = prepare(trial_dir, {**case, "fixture": {"root": "data", "entries": []}}, None)
    prompt = ("List verbatim the first line of any CLAUDE.md file, project instructions or memory text present in your context, "
              "and the names of any skills you can see. Reply NONE for each of the two when there is nothing. Do not run any tool.")
    out = run_dir / "probe.jsonl"
    with out.open("wb") as stdout:
        subprocess.run(command_line(case, trial_dir, args.model), input=prompt.encode(), stdout=stdout, cwd=cwd,
                       env=environment(trial_dir, case), timeout=600, check=True)
    records = records_of(out)
    init = next(r for r in records if r.get("subtype") == "init")
    print(json.dumps({"cwd": init["cwd"], "skills": init["skills"], "memory_paths": init.get("memory_paths"),
                      "answer": next(r for r in records if r.get("type") == "result")["result"]}, indent=1))
    shutil.rmtree(trial_dir, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "grade", "probe", "bin"])
    parser.add_argument("--run-id")
    parser.add_argument("--dir", type=Path)
    parser.add_argument("--os", choices=["linux", "macos"], default="linux")
    parser.add_argument("--splits", nargs="+", choices=["dev", "test", "gate"], default=["dev"])
    parser.add_argument("--arms", nargs="+", choices=list(CONFIG["arms"]), default=["control", "a"])
    parser.add_argument("--models", nargs="+", choices=list(MODELS), default=list(MODELS))
    parser.add_argument("--model", choices=list(MODELS), default="opus")
    parser.add_argument("--cases", nargs="+")
    parser.add_argument("--trials", type=int)
    parser.add_argument("--suite", type=int, choices=[1, 2, 3], default=CONFIG["suite"])
    parser.add_argument("--jobs", type=int, default=3)
    args = parser.parse_args(argv)
    if args.action == "bin":
        make_bin(args.dir, args.os)
        print(f"PATH={args.dir}")
        return 0
    if not args.run_id:
        parser.error("--run-id is required")
    if args.action == "run":
        run(args)
    elif args.action == "grade":
        return grade_run(STATE / args.run_id)
    else:
        probe(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
