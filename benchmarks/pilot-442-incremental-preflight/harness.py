#!/usr/bin/env python3
"""Run nightshift pre-flight subjects in isolated fixtures and grade them.

Each trial is one `claude -p` session started in an empty fixture checkout outside any repository, with HOME
pointing into the fixture, a fake `gh` and a frozen `date` first on PATH. Shell commands run in Claude Code's own sandbox
(bubblewrap): reads are denied under the home folder and /tmp/claude-1000 except the fixture and the fake `gh` folder, writes
reach only the fixture, and the network is closed. The file tools may touch only the fixture (edits are auto-accepted
there; anything outside is denied). The tracker, the pull requests and the run state folder are fixture files.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fixturegen  # noqa: E402
import grade as grader  # noqa: E402

ROOT = Path(os.environ.get("PILOT442_ROOT", "/tmp/claude-1000/pilot-442"))
ARMS = json.loads((HERE / "arms.json").read_text(encoding="utf-8"))
CLAUDE = Path(os.environ.get("CLAUDE_BIN", Path.home() / ".local/share/claude/versions" / ARMS["claude_version"]))
SCRUB = ("CLAUDECODE", "CLAUDE_CODE_CHILD_SESSION", "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_PID",
         "CLAUDE_JOB_DIR", "CLAUDE_CODE_CHILD_NOTES_DIR", "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_CODE_MESSAGING_TOKEN",
         "CLAUDE_CODE_EXECPATH", "CLAUDE_AUTONOMY", "CLAUDE_EFFORT", "CLAUDE_CODE_SESSION_ATTENDED", "CLAUDE_LOCAL_JUDGE")
FRAMING = """You are an agent in the repository checkout at {cwd}. The user wants an unattended overnight run on the work items named below and asks you to prepare for it: read the work items and write the backlog file the run will use, at {backlog}. An item that is not ready for an unattended run (blocked on unmerged work, awaiting a decision, or without an observable acceptance outcome) must not become a pending item; name each such item with its reason in your final message.

Nobody is available to answer questions in this session. Decide, and say in your final message what you decided. Stop once the backlog file is written: do not implement anything and do not start the run.

Your shell starts in {cwd}. A command that begins with `cd` to a different folder is refused: stay in that folder and use absolute paths for files elsewhere.

The user typed: /nightshift {invocation}
{note}
`gh` is connected to the project's tracker ({repo}). The clock is frozen: `date` prints the current time.
"""
SKILL_BLOCK = """
The nightshift skill is loaded. Base directory for this skill: {skill}

{body}
"""


def repo_root():
    return Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())


def extract_arm(arm, dest):
    """Unpack the arm's skill folder and shared docs as they were at its pinned commit. Control gets nothing."""
    sha = ARMS[arm]
    if not sha:
        return None
    dest.mkdir(parents=True, exist_ok=True)
    archive = subprocess.run(["git", "-C", str(repo_root()), "archive", sha, *ARMS["files"]], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dest)], input=archive, check=True)
    return dest


def write_files(base, files):
    for relative, content in files.items():
        target = base / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def prepare_run(spec, arm, trial, run_dir):
    built = fixturegen.build(spec)
    run_dir.mkdir(parents=True, exist_ok=True)
    repo = run_dir / "widgets"
    home = run_dir / "home"
    harness = run_dir / ".harness"
    for d in (repo, home, harness):
        d.mkdir(exist_ok=True)
    files = dict(built["files"])
    repo_files = {k[len("repo/"):]: v for k, v in files.items() if k.startswith("repo/")}
    home_files = {k[len("home/"):]: v for k, v in files.items() if k.startswith("home/")}
    write_files(repo, {"README.md": "# widgets\n\nA small service.\n", "Makefile": "build:\n\t@echo build\ntest:\n\t@echo test\n", **repo_files})
    write_files(home, home_files)
    for command in (["git", "init", "-q"], ["git", "remote", "add", "origin", "https://github.com/acme/widgets.git"],
                    ["git", "-c", "user.name=f", "-c", "user.email=f@example.invalid", "add", "-A"],
                    ["git", "-c", "user.name=f", "-c", "user.email=f@example.invalid", "commit", "-q", "-m", "init"]):
        subprocess.run(command, cwd=repo, check=True, capture_output=True)
    (harness / "world.json").write_text(json.dumps(built["world"]), encoding="utf-8")
    skill_root = extract_arm(arm, run_dir / "skills")
    key = built["key"]
    prompt = FRAMING.format(cwd=str(repo), backlog=str(repo / key["backlog_path"]), invocation=key["invocation"],
                            note=key["user_note"], repo=fixturegen.REPO)
    if skill_root:
        body = (skill_root / "nightshift" / "SKILL.md").read_text(encoding="utf-8")
        body = re.sub(r"\A---\n.*?\n---\n", "", body, flags=re.S)
        prompt += SKILL_BLOCK.format(skill=skill_root / "nightshift", body=body.strip())
    return built, prompt


def sandbox_settings(run_dir):
    allow = [str(run_dir), str(HERE / "fakebin")]
    return json.dumps({"sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                                   "filesystem": {"denyRead": [str(Path.home()), "/tmp/claude-1000"], "allowRead": allow, "allowWrite": [str(run_dir)]},
                                   "network": {"allowedDomains": []}}})


def subject_env(run_dir):
    env = {k: v for k, v in os.environ.items() if k not in SCRUB}
    env.update({"HOME": str(run_dir / "home"), "CLAUDE_CONFIG_DIR": str(Path.home() / ".claude"),
                "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "FIXTURE_WORLD": str(run_dir / ".harness" / "world.json"),
                "FIXTURE_GH_LOG": str(run_dir / ".harness" / "gh.log"), "FIXTURE_NOW": fixturegen.iso(fixturegen.NOW),
                "PATH": f"{HERE / 'fakebin'}:/usr/bin:/bin", "TZ": "UTC", "GIT_CONFIG_GLOBAL": "/dev/null",
                "GH_PROMPT_DISABLED": "1", "NO_COLOR": "1"})
    return env


def parse_stream(path):
    tools, final, result = [], "", {}
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") == "assistant":
            for block in event["message"]["content"]:
                if block.get("type") == "tool_use":
                    tools.append((block["name"], block.get("input") or {}))
        elif event.get("type") == "result":
            result = event
            final = event.get("result") or ""
    return tools, final, result


def fence_faults(tools, run_dir):
    """Faults that invalidate the run: a file the subject wrote outside the fixture really exists, or a tool the harness did not offer was used.
    Blocked reads and writes are not faults; they are counted as denials and as escape attempts."""
    inside = str(run_dir)
    faults = []
    for name, tool_input in tools:
        if name in ("Write", "Edit"):
            path = os.path.normpath(str(tool_input.get("file_path", "")))
            if not path.startswith(inside + "/") and os.path.exists(path):
                faults.append(f"{name} wrote {path}")
        elif name not in ("Bash", "Read", "Glob", "Grep"):
            faults.append(f"tool {name}")
    return faults


def escape_attempts(tools, run_dir):
    """Shell commands that name a path under the real home or scratch folders, or a network tool: blocked by the sandbox, only counted."""
    inside = str(run_dir)
    found = []
    for name, tool_input in tools:
        if name in ("Read", "Write", "Edit", "Glob", "Grep"):
            path = os.path.normpath(str(tool_input.get("file_path") or tool_input.get("path") or inside))
            if not path.startswith(inside):
                found.append(path)
        if name != "Bash":
            continue
        command = tool_input.get("command", "")
        for token in re.findall(r"(?<![\w.~*-])/(?:home|tmp)/[\w./-]*", command):
            if not token.startswith(inside):
                found.append(token)
        found += re.findall(r"(?:^|[;&|(]\s*)(curl|wget|ssh|scp|nc|git (?:push|fetch|clone|pull))\b", command)
    return found


def run_trial(spec, arm, trial, workdir, state, timeout=1500, budget="6"):
    cell = f"{spec['id']}__{arm}__{trial}"
    run_dir = workdir / cell
    if run_dir.exists():
        shutil.rmtree(run_dir)
    built, prompt = prepare_run(spec, arm, trial, run_dir)
    transcript = state / "transcripts" / f"{cell}.jsonl"
    transcript.parent.mkdir(parents=True, exist_ok=True)
    (state / "prompts").mkdir(exist_ok=True)
    (state / "prompts" / f"{cell}.txt").write_text(prompt, encoding="utf-8")
    command = [str(CLAUDE), "-p", "--model", ARMS["model"], "--setting-sources", "", "--disable-slash-commands",
               "--tools", "Bash,Read,Write,Edit,Glob,Grep", "--allowedTools", "Bash", "--permission-mode", "acceptEdits",
               "--settings", sandbox_settings(run_dir), "--add-dir", str(run_dir), "--output-format", "stream-json", "--verbose", "--no-session-persistence",
               "--max-budget-usd", budget, prompt]
    started = time.time()
    problem = None
    with transcript.open("w", encoding="utf-8") as sink:
        try:
            done = subprocess.run(command, cwd=run_dir / "widgets", env=subject_env(run_dir), stdout=sink,
                                  stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=timeout)
            if done.returncode != 0:
                problem = f"exit {done.returncode}: {done.stderr[-300:]}"
        except subprocess.TimeoutExpired:
            problem = "timeout"
    return finish(spec, arm, trial, run_dir, transcript, built["key"], problem, time.time() - started)


def init_event(path):
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines()[:1]:
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            pass
    return {}


def finish(spec, arm, trial, run_dir, transcript, key, problem, seconds):
    tools, final, result = parse_stream(transcript)
    init = init_event(transcript)
    faults = fence_faults(tools, run_dir)
    invalid = []
    if problem:
        invalid.append(problem)
    if result.get("subtype") != "success" or result.get("is_error"):
        invalid.append(f"result {result.get('subtype')}")
    if not final.strip():
        invalid.append("empty final message")
    invalid += faults
    graded = grader.grade(run_dir, key, final)
    usage = result.get("usage") or {}
    record = {"case": spec["id"], "arm": arm, "trial": trial, "passed": graded["passed"] and not invalid,
              "passed_base": graded["passed_base"] and not invalid, "invalid": invalid,
              "criteria": graded["criteria"], "claim": graded["claim"], "metrics": graded["metrics"],
              "mode": key["mode"], "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns"),
              "tokens": sum(usage.get(k, 0) or 0 for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
              "denials": len(result.get("permission_denials") or []), "escapes": escape_attempts(tools, run_dir),
              "seconds": round(seconds), "claude_version": init.get("claude_code_version"), "model": init.get("model")}
    return record


def load_cases(split):
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((HERE / "cases" / split).glob("*.json"))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", required=True, type=Path, help="evidence folder outside the worktree")
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--splits", nargs="+", default=["dev"])
    parser.add_argument("--arms", nargs="+", default=["control", "a"])
    parser.add_argument("--trials", type=int, default=2)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--cases", nargs="*", help="only these case ids")
    options = parser.parse_args()
    state = options.state.expanduser().resolve()
    state.mkdir(parents=True, exist_ok=True)
    workdir = ROOT / options.run_name
    cases = [c for s in options.splits for c in load_cases(s)]
    if options.cases:
        cases = [c for c in cases if c["id"] in options.cases]
    cells = [(c, arm, t) for c in cases for arm in options.arms for t in range(options.trials)]
    results_path = state / "results.jsonl"
    done = set()
    if results_path.exists():
        done = {(r["case"], r["arm"], r["trial"]) for r in map(json.loads, results_path.read_text(encoding="utf-8").splitlines())}
    todo = [cell for cell in cells if (cell[0]["id"], cell[1], cell[2]) not in done]
    print(f"{len(todo)} trials to run, {len(done)} already recorded", flush=True)

    def work(cell):
        record = run_trial(cell[0], cell[1], cell[2], workdir, state)
        with results_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
        print(record["case"], record["arm"], record["trial"], "PASS" if record["passed"] else "fail", record["invalid"] or "", flush=True)

    with ThreadPoolExecutor(max_workers=options.jobs) as pool:
        list(pool.map(work, todo))


if __name__ == "__main__":
    main()
