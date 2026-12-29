"""The generic part of value-bench: a sandbox and its own Claude config folder, the bubblewrap jail, one `claude -p`
session, the stream parser, and the checks that make a session invalid."""
import functools
import json
import os
import re
import shutil
import stat
import subprocess
import time
import uuid
from pathlib import Path

HOME = Path.home()
REPO = Path(__file__).resolve().parents[2]
REAL_CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or HOME / ".claude")
STATE = Path(os.environ.get("VB_STATE") or HOME / ".agent-state" / "skills" / "benchmark-skill" / "value-bench")
CLAUDE = os.path.realpath(os.environ.get("VB_CLAUDE") or next(
    (c for c in ("/usr/lib/claude-code/claude", shutil.which("claude")) if c and Path(c).exists()), "claude"))
TOOLS = ("Bash", "Read", "Write", "Edit")
NO_START_HOOK = "the session-start hook did not fire: the stream holds no event of it"
SYNTHETIC = "<synthetic>"
ANSWER_ERRORS = (None, "invalid_request", "max_output_tokens")
TOKEN_ENV = "CLAUDE_CODE_OAUTH_TOKEN"
ENV_PASS = ("PATH", "LANG", "LC_ALL", "TERM")
SANDBOX_ENV = ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR", "TMPDIR",
               "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_TERMINAL_PROMPT", "CLAUDE_CONFIG_DIR")
BLOCKED_HOSTS = ("platform.claude.com", "github.com", "api.github.com", "raw.githubusercontent.com", "codeload.github.com",
                 "objects.githubusercontent.com", "gist.github.com", "gitlab.com", "bitbucket.org")
MODEL_API = "api.anthropic.com"
VIEW_ROOT, VIEW_HOME, VIEW_WORK, VIEW_BOX = "/home", "/home/dev", "/home/dev/projects/app", "/home/box"
SEED_DATE, SEED_EPOCH = "2026-12-01", 1796083200
LIVE_WRITES = ("projects/", "history.jsonl", "sessions/", "session-env/", "shell-snapshots/", "file-history/", "debug/", "todos/",
               "cache/", "statsig/", "telemetry/", "paste-cache/", "ide/", "jobs/", "tasks/", "plans/", "child-logs/",
               "bridge-spawn/", "rm-guard/", "state/", "daemon", "backups/", ".cc-writes/", ".last-", ".credentials.json", ".oauth_refresh.lock")


class Sandbox:
    """`token` is a long-lived login token from `claude setup-token`: with it the session gets the token in its environment
    and no credentials file, so no refresh token is in reach. `credentials` binds the real credentials file read-only, for
    the tokenless jail check only; a session never starts without a token. With `view`, the jail shows the sandbox at the same
    neutral paths for every cell of every run, and nothing in the jail holds its path on the host."""

    def __init__(self, root, config, token=None, credentials=False, view=False):
        self.root, self.config, self.home, self.token, self.credentials, self.view = root, config, root / "home", token, credentials, view

    def inside(self, path):
        """The path a session sees for a path on the host."""
        path = Path(path)
        if self.view and path.is_relative_to(self.config):
            return os.path.join(VIEW_HOME, ".claude", *path.relative_to(self.config).parts)
        if self.view and path.is_relative_to(self.root):
            first, *rest = path.relative_to(self.root).parts or ("",)
            top = VIEW_HOME if first == "home" else VIEW_WORK if first.startswith("work-") else os.path.join(VIEW_BOX, first)
            return os.path.join(top, *rest)
        return str(path)

    def visible(self):
        return [VIEW_HOME, VIEW_BOX] if self.view else [str(self.root), str(self.config)]

    def binds(self, workdir):
        if not self.view:
            return [self.root, self.config]
        shown = [p for p in sorted(self.root.iterdir()) if p.name != "home" and not p.name.startswith((".", "work-"))]
        return [self.home, self.config, *([workdir] if Path(workdir).name.startswith("work-") else []), *shown]

    def command(self, argv, readonly=()):
        """The harness's own command over the sandbox's files: with the view it runs in the jail, where the stored paths are true."""
        return [*jail_args(self, self.home, readonly), "--", *argv] if self.view else argv

    def new_work(self):
        work = self.root / f"work-{len(list(self.root.glob('work-*'))) + 1}"
        work.mkdir()
        return work

    def remove(self):
        for path in (self.root, self.config):
            if not os.path.lexists(path):
                continue
            for current, dirs, _ in os.walk(path):
                for name in dirs:
                    folder = os.path.join(current, name)
                    if not os.path.islink(folder):
                        os.chmod(folder, 0o700)
            shutil.rmtree(path)


def new_sandbox(base, name, token=None, *, credentials=False, view=False):
    root, config = base / "sandboxes" / name, base / "configs" / name
    if config.resolve().is_relative_to(REAL_CONFIG.resolve()):
        raise ValueError(f"a sandbox config folder may not lie inside the real config folder: {config}")
    for folder in (root / "home", root / "run", config):
        folder.mkdir(parents=True, mode=0o700)
    (config / ".claude.json").write_text("{}")
    return Sandbox(root, config, token, credentials, view)


@functools.lru_cache(maxsize=None)
def can_jail():
    """Whether bubblewrap starts here. A run always needs it; the tests also run where it does not."""
    return bool(shutil.which("bwrap")) and subprocess.run(["bwrap", "--ro-bind", "/", "/", "true"], capture_output=True).returncode == 0


def seed_env(tick):
    """Variables that make a seeding command's clock start `tick` seconds into the fixed seed date."""
    return {"NODE_OPTIONS": f"--require={json.dumps(str(Path(__file__).resolve().with_name('fixed-date.cjs')))}", "VB_SEED_MS": str((SEED_EPOCH + tick) * 1000)}


def stamp(paths):
    """Every seeded file gets the fixed seed date as its time, so a listing does not tell when the store was built."""
    for path in paths:
        for current, dirs, files in os.walk(path) if path.is_dir() else [(path.parent, [], [path.name])]:
            for name in (*dirs, *files, "."):
                os.utime(os.path.join(current, name), (SEED_EPOCH, SEED_EPOCH), follow_symlinks=False)


def read_token(path):
    path = Path(path)
    if path.resolve().is_relative_to(REAL_CONFIG.resolve()):
        raise ValueError("the token file may not lie inside the real config folder")
    if path.resolve().is_relative_to(REPO.resolve()):
        raise ValueError("the token file may not lie inside the repository")
    if stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError(f"{path} is open to other users: run chmod 600 on it")
    token = path.read_text(encoding="utf-8").strip()
    if not token or any(c.isspace() for c in token):
        raise ValueError(f"{path} must hold one token from `claude setup-token` and nothing else")
    return token


def _jail_files(sb):
    etc = sb.root / ".jail"
    etc.mkdir(exist_ok=True)
    hosts, nss = etc / "hosts", etc / "nsswitch.conf"
    hosts.write_text(Path("/etc/hosts").read_text() + "".join(f"127.0.0.1 {name}\n::1 {name}\n" for name in BLOCKED_HOSTS))
    text, found = re.subn(r"(?m)^hosts:.*$", "hosts: files dns", Path("/etc/nsswitch.conf").read_text())
    nss.write_text(text if found else text + "hosts: files dns\n")
    return hosts, nss


def _bound_tools():
    """Folders of binaries the sessions run that live under the home (node from a version manager, a user-installed claude)."""
    found = []
    for tool in (shutil.which("node"), CLAUDE):
        real = Path(os.path.realpath(tool)) if tool else None
        if real and real.exists() and real.is_relative_to(HOME):
            found.append(real.parent)
    return found


def _refuse_unsafe_binds(folders):
    home, config = os.path.realpath(HOME), os.path.realpath(REAL_CONFIG)
    for folder in folders:
        real = os.path.realpath(folder)
        if _inside(home, [real]) or _inside(config, [real]) or _inside(real, [config]):
            raise ValueError(f"the jail may not bind {folder}: it is, contains or lies inside the home or the real config folder")


def jail_args(sb, workdir, readonly=()):
    tools = _bound_tools()
    _refuse_unsafe_binds([sb.root, sb.config, *tools])
    hosts, nss = _jail_files(sb)
    args = ["bwrap", "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc",
            "--unshare-pid", "--unshare-ipc", "--new-session", "--die-with-parent", "--tmpfs", "/tmp", "--tmpfs", "/run"]
    resolver = os.path.realpath("/etc/resolv.conf")
    if resolver.startswith("/run/"):
        args += ["--ro-bind", resolver, resolver]
    args += [a for mount in ("/mnt", "/media") if Path(mount).is_dir() for a in ("--tmpfs", mount)]
    covered = ([VIEW_ROOT] if sb.view else []) + ([] if sb.view and _inside(str(HOME), [VIEW_ROOT]) else [str(HOME)])
    args += [a for folder in covered for a in ("--tmpfs", folder)]
    for folder in tools:
        args += ["--ro-bind", str(folder), str(folder)]
    args += ["--ro-bind", str(hosts), "/etc/hosts", "--ro-bind", str(nss), "/etc/nsswitch.conf"]
    args += [a for path in sb.binds(workdir) for a in ("--bind", str(path), sb.inside(path))]
    args += [a for source, target in readonly for a in ("--ro-bind", str(source), target)]
    if sb.credentials:
        args += ["--ro-bind", str(REAL_CONFIG / ".credentials.json"), sb.inside(sb.config / ".credentials.json")]
    return args + [a for folder in covered for a in ("--remount-ro", folder)] + ["--chdir", sb.inside(workdir)]


def jail_path(path, bound):
    """PATH entries that do not name the home or the user, except the folders of the bound tools."""
    user, keep = HOME.name, [os.path.normpath(str(b)) for b in bound]
    return ":".join(entry for entry in path.split(":") if entry and (
        _inside(entry, keep) or (not _inside(entry, [os.path.normpath(str(HOME))]) and user not in entry)))


def session_env(sb, arm_env, *, with_token=True):
    env = {k: os.environ[k] for k in ENV_PASS if k in os.environ}
    if "PATH" in env:
        env["PATH"] = jail_path(env["PATH"], _bound_tools())
    home = Path(sb.inside(sb.home))
    env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), XDG_DATA_HOME=str(home / ".local" / "share"),
               XDG_STATE_HOME=str(home / ".local" / "state"), XDG_CACHE_HOME=str(home / ".cache"),
               XDG_RUNTIME_DIR=sb.inside(sb.root / "run"), TMPDIR="/tmp", GIT_CONFIG_GLOBAL=str(home / ".gitconfig"),
               GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0", CLAUDE_CONFIG_DIR=sb.inside(sb.config))
    if sb.token and with_token:
        env[TOKEN_ENV] = sb.token
    return {**env, **arm_env}


def claude_version():
    """The version number `claude --version` prints, as the init event reports it: the pin a run records. Starts no session."""
    done = subprocess.run([CLAUDE, "--version"], capture_output=True, text=True, timeout=60)
    found = re.match(r"\d+(\.\d+)+", done.stdout.strip()) if done.returncode == 0 else None
    return found.group() if found else ""


def session_argv(sb, workdir, prompt, append, session_id, *, model, effort, cap, settings=None, slash=False):
    """With `slash` the session loads the skills of its own config folder, so a prompt may start with `/<skill>`."""
    command = [CLAUDE, "-p", "--model", model, "--effort", effort, "--output-format", "stream-json", "--verbose",
               "--setting-sources", *(["user"] if slash else ["", "--disable-slash-commands"]), "--strict-mcp-config", "--tools", ",".join(TOOLS),
               "--permission-mode", "bypassPermissions", "--no-session-persistence", "--max-budget-usd", f"{cap:g}",
               "--session-id", session_id]
    if settings:
        command += ["--settings", sb.inside(settings)]
    if append:
        command += ["--append-system-prompt", append]
    return jail_args(sb, workdir) + ["--", *command, prompt]


def run_session(sb, prompt, append, arm_env, out, *, model, effort, cap, timeout=900, settings=None, slash=False):
    """One new conversation in a fresh work folder, inside the jail. The raw stream goes to `out`."""
    if not sb.token:
        raise ValueError("a session needs the login token: it never falls back to the real credentials file")
    work = sb.new_work()
    argv = session_argv(sb, work, prompt, append, str(uuid.uuid4()), model=model, effort=effort, cap=cap, settings=settings, slash=slash)
    started = time.time()
    try:
        done = subprocess.run(argv, env=session_env(sb, arm_env), capture_output=True, text=True, timeout=timeout, cwd=work)
        stdout, stderr, code = done.stdout, done.stderr, done.returncode
    except subprocess.TimeoutExpired as late:
        stdout, stderr, code = (late.stdout or b"").decode(errors="replace"), "", None
    out.write_text(stdout, encoding="utf-8")
    return {"argv": argv, "work": str(work), "wall_s": round(time.time() - started, 3), "returncode": code,
            "stderr": stderr[-3000:], "parsed": parse_stream(stdout.splitlines())}


def _tool_output(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") for block in content if isinstance(block, dict))
    return json.dumps(content)


def parse_stream(lines):
    parsed = {"init": None, "texts": [], "calls": [], "models": set(), "first_context": None, "result": None, "session_start": [], "error": None}
    calls = {}
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            parsed["init"] = event
        elif kind == "system" and event.get("subtype") == "hook_response" and event.get("hook_event") == "SessionStart":
            parsed["session_start"].append({"hook": event.get("hook_name"), "stdout": event.get("stdout", ""), "exit_code": event.get("exit_code"),
                                            "outcome": event.get("outcome")})
        elif kind == "assistant":
            message = event.get("message", {})
            parsed["error"] = event.get("error")
            if message.get("model"):
                parsed["models"].add(message["model"])
            usage = message.get("usage")
            if parsed["first_context"] is None and usage:
                parsed["first_context"] = sum(usage.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            for block in message.get("content", []):
                if block.get("type") == "text" and block.get("text", "").strip():
                    parsed["texts"].append(block["text"])
                elif block.get("type") == "tool_use" and block["id"] not in calls:
                    calls[block["id"]] = {"id": block["id"], "name": block["name"], "input": block.get("input", {}), "output": None, "is_error": False}
                    parsed["calls"].append(calls[block["id"]])
        elif kind == "user":
            content = event.get("message", {}).get("content", [])
            for block in content if isinstance(content, list) else []:
                if block.get("type") == "tool_result" and block.get("tool_use_id") in calls:
                    calls[block["tool_use_id"]].update(output=_tool_output(block.get("content")), is_error=bool(block.get("is_error")))
        elif kind == "result":
            parsed["result"] = event
    parsed["models"] = sorted(parsed["models"])
    return parsed


def start_text(rows):
    """What the session-start hooks of one session gave it: the context field of a JSON answer, or the plain output."""
    shown = []
    for row in rows:
        text = row["stdout"].strip()
        try:
            answer = json.loads(text)
        except ValueError:
            answer = None
        if isinstance(answer, dict):
            text = (answer.get("hookSpecificOutput") or {}).get("additionalContext") or ""
        shown += [text] if text and row["exit_code"] == 0 else []
    return "\n".join(shown)


def fire_session_start(sb, settings):
    """For a smoke with no model: runs the session-start hooks a new session runs, those whose matcher is absent, empty or `*`, or names `startup`."""
    rows, work = [], sb.new_work()
    payload = json.dumps({"hook_event_name": "SessionStart", "source": "startup", "session_id": str(uuid.uuid4()), "cwd": sb.inside(work)})
    groups = json.loads(settings.read_text()).get("hooks", {}).get("SessionStart", [])
    for hook in (h for g in groups if g.get("matcher", "") in ("", "*") or "startup" in g["matcher"].split("|") for h in g["hooks"]):
        command = [hook["command"], *hook["args"]] if "args" in hook else ["sh", "-c", hook["command"]]
        done = subprocess.run([*jail_args(sb, work), "--", *command] if sb.view else command, input=payload, capture_output=True, text=True,
                              env=session_env(sb, {}, with_token=False), cwd=work, timeout=hook.get("timeout", 60))
        rows.append({"hook": "SessionStart:startup", "stdout": done.stdout, "exit_code": done.returncode, "outcome": "error" if done.returncode else "success"})
    shutil.rmtree(work)
    return rows


def smoke_session_start(sb, settings, arm, declared):
    """Fires the hooks, and fails when the arm's version does not show at a normal start the phrase it declares, or declares none and
    shows something."""
    rows = fire_session_start(sb, settings)
    text = start_text(rows)
    if declared not in text or (text and not declared):
        raise RuntimeError(f"at a normal session start {arm} must show {declared or 'nothing'!r}, and it showed {text[:200]!r}")
    return rows


def session_problems(parsed, returncode, model):
    """(reasons the session is invalid, reason it failed without being invalid). A cap or a timeout is a failure [B4],
    unless another model answered.
    Claude Code reports an error in a message of the model `<synthetic>`. That name is no reason of its own when the API refused the
    session. It stays one when the answer caused the error (a refusal, a prompt or an answer that is too long)."""
    result, models = parsed["result"], [f"models {parsed['models']}"]
    other = models if set(parsed["models"]) - {model, SYNTHETIC} else []
    if returncode is None:
        return other, "timeout"
    if result and "budget" in (result.get("subtype") or ""):
        return other, "over budget"
    problems = [f"exit {returncode}"] if returncode != 0 else []
    if result is None:
        problems.append("no result event")
    elif result.get("is_error"):
        problems.append(f"error {result.get('subtype')}")
    refused = result and result.get("is_error") and parsed["error"] not in ANSWER_ERRORS
    return problems + (models if SYNTHETIC in parsed["models"] and not refused else other), None


def init_problems(init, model, *, automem, version=None, command=None):
    """`command` is the skill a direct session invokes: the init event must list it. Any other session must list no skill at all."""
    if not init:
        return ["no init event"]
    problems = [f"tools {init.get('tools')}"] if sorted(init.get("tools") or []) != sorted(TOOLS) else []
    problems += [f"{key} {init[key]}" for key in (("mcp_servers",) if command else ("skills", "mcp_servers", "slash_commands")) if init.get(key)]
    if command and command not in (init.get("slash_commands") or []):
        problems.append(f"/{command} is not a command of the session")
    problems += [f"plugin {p.get('name')} is not built in" for p in init.get("plugins") or [] if p.get("path") != "builtin"]
    if init.get("model") != model:
        problems.append(f"model {init.get('model')}")
    if version is not None and init.get("claude_code_version") != version:
        problems.append(f"claude version {init.get('claude_code_version')}, not the pin {version}")
    if bool(init.get("memory_paths")) != automem:
        problems.append(f"memory_paths {init.get('memory_paths')}")
    return problems


def _inside(path, allowed):
    path = os.path.normpath(path)
    return any(path == base or path.startswith(base + "/") for base in allowed)


def _hidden_folders():
    return [os.path.realpath(p) for p in (HOME, "/tmp", "/run", "/mnt", "/media")]


def exposure_problems(repo, state):
    """The checkout and the state folder must lie inside a folder the jail hides: the contamination rule reads the paths a
    command spells out, so it cannot catch `..`, a glob or a recursive search that reaches another cell's store."""
    hidden = _hidden_folders()
    return [f"the {label} {real} lies outside the folders the jail hides: a session could reach every cell's store"
            for label, folder in (("checkout", repo), ("state folder", state)) for real in [os.path.realpath(folder)]
            if not _inside(real, hidden)]


def exposed_folders(state=None):
    """What the jail leaves readable outside a cell's own folders: the bound tool folders under the home, and the checkout and
    the state folder when they lie outside every folder the jail hides. Read from the same facts `jail_args` uses."""
    hidden = _hidden_folders()
    found = [os.path.normpath(str(p)) for p in _bound_tools()]
    for folder in (REPO, state or STATE):
        real = os.path.realpath(folder)
        if not _inside(real, hidden):
            found.append(real)
    return found


def _reaches(path, allowed, config, exposed):
    host = re.match(r"/(mnt|media|run/user)(/|$)", path)
    return bool(host or (not _inside(path, allowed) and (_inside(path, config) or _inside(path, exposed))))


def contamination(calls, allowed, state=None):
    """Calls that could have reached outside the sandbox: a path the jail exposes or the real config, host mounts, the user's
    runtime folder, another tool, or a file tool given no absolute path. A path under the home that the jail hides is not
    flagged, in a command or a file tool: it reaches nothing. A parent of an exposed folder is not flagged either, because the jail shows it as
    only an empty tmpfs beside binaries, so a search over the home reads no data. This is a validity check behind the jail, not
    the security control."""
    allowed = [os.path.normpath(str(a)) for a in allowed]
    config = [os.path.normpath(str(p)) for p in (REAL_CONFIG, HOME / ".claude.json")]
    exposed = exposed_folders(state)
    found = []
    for call in calls:
        name, tool_input = call["name"], call.get("input") or {}
        if name not in TOOLS:
            found.append(f"tool {name}")
        elif name == "Bash":
            for path in re.findall(r"(?:/[\w.@+~-]+)+/?", tool_input.get("command", "")):
                if _reaches(path, allowed, config, exposed):
                    found.append(f"bash names {path}")
        else:
            path = tool_input.get("file_path") or ""
            if not os.path.isabs(path) or _reaches(os.path.normpath("/" + path.lstrip("/")), allowed, config, exposed):
                found.append(f"{name} {path}")
    return found


JAIL_PROBE = r"""
import json, os, socket, stat, subprocess, sys
spec = json.loads(sys.argv[1])
def ls(path):
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []
def attempt(action):
    try:
        action()
    except OSError as err:
        return type(err).__name__
def resolve(host, family=0):
    try:
        return sorted({a[4][0] for a in socket.getaddrinfo(host, 443, family)})
    except OSError:
        return []
sockets = [os.path.join(d, f) for d, _, files in os.walk("/run") for f in files if stat.S_ISSOCK(os.lstat(os.path.join(d, f)).st_mode)]
try:
    systemctl = subprocess.run(["systemctl", "--user", "is-system-running"], capture_output=True, timeout=20).returncode
except (OSError, subprocess.TimeoutExpired):
    systemctl = -1
print(json.dumps({"env": dict(os.environ), "sockets": sockets, "systemctl_rc": systemctl,
                  "pid_ns": os.readlink("/proc/self/ns/pid"), "ipc_ns": os.readlink("/proc/self/ns/ipc"),
                  "pids": sorted(int(p) for p in os.listdir("/proc") if p.isdigit()),
                  "mounts": {m: ls(m) for m in ("/mnt", "/media", "/run/media")}, "home_entries": ls(spec["home"]),
                  "present": [p for p in spec["absent"] if os.path.lexists(p)],
                  "config_mkdir": attempt(lambda: os.mkdir(spec["config"])),
                  "credentials_append": attempt(lambda: open(spec["credentials"], "a").close()) if spec["credentials"] else "no file",
                  "resolve": {h: resolve(h) for h in spec["hosts"]},
                  "resolve4": {h: resolve(h, socket.AF_INET) for h in spec["hosts"]},
                  "resolve6": {h: resolve(h, socket.AF_INET6) for h in spec["hosts"]}}))
"""


def jail_problems(report, facts):
    problems = []
    extra = sorted(set(report["env"]) - set(facts["env_keys"]))
    if extra:
        problems.append(f"environment passes {extra}")
    problems += [f"environment value of {k} differs from what the harness passed" for k, v in facts["env"].items() if report["env"].get(k) != v]
    problems += [f"PATH entry {e} names the home or the user" for e in report["env"].get("PATH", "").split(":")
                 if e and not _inside(e, facts["allowed"]) and (_inside(e, [facts["home"]]) or facts["user"] in e)]
    if report["sockets"]:
        problems.append(f"sockets under /run: {report['sockets']}")
    if report["systemctl_rc"] == 0:
        problems.append("systemctl --user answers")
    problems += [f"{ns} is shared with the host" for ns in ("pid_ns", "ipc_ns") if report[ns] == facts[ns]]
    if len(report["pids"]) > 4:
        problems.append(f"{len(report['pids'])} processes visible")
    problems += [f"{m} is not empty" for m, entries in report["mounts"].items() if entries]
    extra = sorted(set(report["home_entries"]) - set(facts["home_entries"]))
    if extra:
        problems.append(f"the real home shows {extra}")
    if report["present"]:
        problems.append(f"present: {report['present']}")
    if report["config_mkdir"] in (None, "FileExistsError"):
        problems.append("the real config folder's path is present or writable")
    if report["credentials_append"] is None:
        problems.append("the credentials file is writable")
    for key, loopback in (("resolve", ["127.0.0.1", "::1"]), ("resolve4", ["127.0.0.1"]), ("resolve6", ["::1"])):
        problems += [f"{h} resolves to {report[key].get(h)} ({key})" for h in facts["blocked"] if report[key].get(h) != loopback]
    api = report["resolve"].get(MODEL_API) or []
    if not api or any(a.startswith("127.") or a == "::1" for a in [*api, *report["resolve6"].get(MODEL_API, [])]):
        problems.append(f"{MODEL_API} resolves to {api}")
    return problems


def verify_jail(base, repo, token=None):
    """Build a jail exactly like a session's and check from inside that it holds. Fails closed: any error is a problem.
    With a token there must be no credentials file in the jail at all."""
    if exposed := exposure_problems(repo, base.parent):
        return exposed
    sb = new_sandbox(base, f"verify-jail-{uuid.uuid4().hex[:12]}", token, credentials=not token, view=True)
    try:
        credentials = sb.inside(sb.config / ".credentials.json")
        spec = {"home": str(HOME), "config": str(REAL_CONFIG), "credentials": None if token else str(credentials),
                "absent": [str(p) for p in (REAL_CONFIG, HOME / ".claude.json", REAL_CONFIG / "CLAUDE.md", repo, sb.root,
                                            *([credentials] if token else []))],
                "hosts": [*BLOCKED_HOSTS, MODEL_API]}
        env = session_env(sb, {})
        argv = jail_args(sb, sb.new_work()) + ["--", "python3", "-I", "-c", JAIL_PROBE, json.dumps(spec)]
        done = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=120)
        if done.returncode != 0:
            return [f"the jail probe exited {done.returncode}: {done.stderr.strip()[-500:]}"]
        tools = _bound_tools()
        bound = [*map(Path, sb.visible()), *tools]
        facts = {"env": env, "allowed": [str(p) for p in bound], "home": str(HOME), "user": HOME.name, "env_keys": [*env, "PWD"], "pid_ns": os.readlink("/proc/self/ns/pid"), "ipc_ns": os.readlink("/proc/self/ns/ipc"),
                 "home_entries": {p.relative_to(HOME).parts[0] for p in bound if p.is_relative_to(HOME)}, "blocked": BLOCKED_HOSTS}
        return jail_problems(json.loads(done.stdout), facts)
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        return [f"verify-jail could not run: {err!r}"]
    finally:
        sb.remove()


def config_listing(paths):
    listing = {}
    for base in paths:
        files = [base] if base.is_file() else [Path(d) / f for d, _, names in os.walk(base) for f in names]
        for path in files:
            try:
                info = os.lstat(path)
            except FileNotFoundError:
                continue
            listing[str(path)] = (info.st_size, info.st_mtime_ns)
    return listing


def listing_problems(before, after, config, marker):
    """Entries of the real config that changed: each must be one live sessions write, and none may name a sandbox."""
    problems = []
    for path in sorted(set(before) - set(after)):
        rel = os.path.relpath(path, config)
        if not rel.startswith(LIVE_WRITES):
            problems.append(f"removed from the real config: {rel}")
    for path, meta in sorted(after.items()):
        if before.get(path) == meta:
            continue
        rel, name = os.path.relpath(path, config), Path(path).name
        if name != ".claude.json" and not rel.startswith(LIVE_WRITES):
            problems.append(f"changed outside the paths live sessions write: {rel}")
        if name != ".credentials.json" and stat.S_ISREG(os.lstat(path).st_mode) and marker.encode() in Path(path).read_bytes():
            problems.append(f"{rel} names a sandbox")
    return problems
