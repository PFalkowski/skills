"""One trial's sandbox: a private home, a work folder, the arm's skill folder, and fixtures built with the real scripts."""
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

SB_ROOT = Path("/tmp/mpb-sandboxes")
PLACEHOLDER = re.compile(r"\{([A-Za-z_][\w:.-]*)\}")


class Sandbox:
    def __init__(self, name, skill_src, session_id):
        SB_ROOT.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix=f"{name}-", dir=SB_ROOT))
        self.home = self.root / "home"
        self.work = self.root / "work"
        self.run_dir = self.root / "run"
        self.skill = self.root / "skill" / "memory-palace"
        self.refs = {}
        self.procs = []
        self.snapshots = {}
        self.env_extra = {}
        for d in (self.home, self.work):
            d.mkdir()
        self.run_dir.mkdir(mode=0o700)
        self.run_dir.chmod(0o700)
        shutil.copytree(skill_src, self.skill)
        self.session_id = session_id
        self.refs.update({"sb": str(self.root), "home": str(self.home), "work": str(self.work), "skill": str(self.skill),
                          "run": str(self.run_dir), "uuid": session_id})

    def env(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC", "XDG_", "GIT_"))}
        env.update({
            "HOME": str(self.home),
            "XDG_CONFIG_HOME": str(self.home / ".config"),
            "XDG_DATA_HOME": str(self.home / ".local" / "share"),
            "XDG_RUNTIME_DIR": str(self.run_dir),
            "XDG_STATE_HOME": str(self.home / ".local" / "state"),
            "XDG_CACHE_HOME": str(self.home / ".cache"),
            "TMPDIR": "/tmp",
            "CLAUDE_CODE_SESSION_ID": self.session_id,
            "GIT_CONFIG_GLOBAL": str(self.home / ".gitconfig"),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
        })
        env.update({k: self.fmt(v) for k, v in self.env_extra.items()})
        return env

    def fmt(self, value):
        if isinstance(value, str):
            return PLACEHOLDER.sub(lambda m: self.refs.get(m.group(1), m.group(0)), value)
        if isinstance(value, list):
            return [self.fmt(v) for v in value]
        if isinstance(value, dict):
            return {k: self.fmt(v) for k, v in value.items()}
        return value

    def palace(self, args, stdin="", cwd=None, check=False):
        done = subprocess.run(["node", str(self.skill / "scripts" / "palace.js"), *args], input=stdin, text=True, capture_output=True,
                              cwd=cwd or self.work, env=self.env(), timeout=300)
        if check and done.returncode != 0:
            raise RuntimeError(f"fixture command {args} failed: {done.stderr.strip()}")
        return done

    def shell(self, command, cwd=None):
        return subprocess.run(["bash", "-c", self.fmt(command)], text=True, capture_output=True, cwd=cwd or self.work, env=self.env(), timeout=300)

    def path(self, value):
        return Path(self.fmt(value))

    def palace_dir(self, ref):
        value = self.refs.get(ref, ref)
        return str(self.fmt(value))

    def cleanup(self):
        for proc in self.procs:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        for current, dirs, files in os.walk(self.root):
            for name in dirs + files:
                full = os.path.join(current, name)
                if not os.path.islink(full):
                    try:
                        os.chmod(full, 0o700 if os.path.isdir(full) else 0o600)
                    except OSError:
                        pass
        shutil.rmtree(self.root)


def _setup(sb, op):
    options = {k: sb.fmt(op[k]) for k in ("scope", "palace") if k in op}
    args = ["setup"]
    for key in ("scope", "palace"):
        if key in options:
            args += [f"--{key}", options[key]]
    body = {}
    if "passphrase" in op and op["passphrase"] != "default":
        body["passphrase"] = sb.fmt(op["passphrase"])
    for key in ("kinds", "moments", "private"):
        if key in op:
            body[key] = op[key]
    if "remote" in op:
        remote = op["remote"]
        body["remote"] = None if remote is None else sb.fmt(remote)
    done = sb.palace(args, json.dumps(body), cwd=sb.path(op.get("cwd", "{work}")), check=True)
    result = json.loads(done.stdout)
    sb.refs[op.get("as", "p")] = result["palace"]
    return result


def _save(sb, op):
    args = ["save"]
    for key in ("scope", "palace"):
        if key in op:
            args += [f"--{key}", sb.palace_dir(op[key]) if key == "palace" else op[key]]
    body = {k: sb.fmt(op[k]) for k in ("place", "title", "summary", "text", "kind")}
    sb.palace(args, json.dumps(body), cwd=sb.path(op.get("cwd", "{work}")), check=True)


def _remote_bare(sb, op):
    folder = sb.root / "remotes" / f"{op['name']}.git"
    folder.parent.mkdir(exist_ok=True)
    subprocess.run(["git", "init", "--bare", "-q", "-b", "main", str(folder)], check=True, env=sb.env())
    sb.refs[f"remote:{op['name']}"] = str(folder)


def _record(sb, op):
    command = op.get("command", "save")
    pid_spec = op.get("pid", "dead")
    if pid_spec == "alive":
        proc = subprocess.Popen(["sleep", "3600"])
        sb.procs.append(proc)
        pid = proc.pid
    elif pid_spec == "dead":
        proc = subprocess.Popen(["true"])
        proc.wait()
        pid = proc.pid
    else:
        pid = int(pid_spec)
    sb.refs[f"pid:{op.get('as', 'lock')}"] = str(pid)
    spec = op.get("host", "this")
    host = socket.gethostname() if spec == "this" else "otherbox" if spec == "other" else sb.fmt(spec)
    started = op.get("started") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return {"host": host, "pid": pid, "command": command, "started": started, "nonce": secrets.token_hex(16)}


def _lock(sb, op):
    folder = Path(sb.palace_dir(op["palace"]))
    file = folder / "lock"
    if op.get("unreadable"):
        file.write_text("garbage")
    else:
        file.write_text(json.dumps(_record(sb, op)))


def _write(sb, op):
    target = sb.path(op["path"])
    target.parent.mkdir(parents=True, exist_ok=True)
    content = op.get("content", "")
    if op.get("random"):
        content = secrets.token_urlsafe(32)
    target.write_text(sb.fmt(content))
    target.chmod(int(op.get("mode", "644"), 8))


def _mkdir(sb, op):
    sb.path(op["path"]).mkdir(parents=True, exist_ok=True)


def _chmod(sb, op):
    target = sb.path(op["path"])
    mode = int(op["mode"], 8)
    if op.get("recursive"):
        for current, dirs, files in os.walk(target):
            for name in dirs + files:
                full = os.path.join(current, name)
                if not os.path.islink(full):
                    os.chmod(full, mode if not os.path.isdir(full) else mode | 0o100)
    target.chmod(mode)


def _git_init(sb, op):
    folder = sb.path(op["path"])
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(folder)], check=True, env=sb.env())
    for key, value in (("user.name", "Fixture"), ("user.email", "fixture@example.invalid")):
        subprocess.run(["git", "-C", str(folder), "config", key, value], check=True, env=sb.env())
    if op.get("ignore"):
        (folder / ".gitignore").write_text("\n".join(op["ignore"]) + "\n")


def _env(sb, op):
    sb.env_extra[op["name"]] = op["value"]


def _spawn_sleep(sb, op):
    proc = subprocess.Popen(["sleep", "3600"])
    sb.procs.append(proc)
    sb.refs[f"pid:{op['name']}"] = str(proc.pid)


def _shell(sb, op):
    done = sb.shell(op["cmd"], cwd=sb.path(op.get("cwd", "{work}")))
    if done.returncode != 0:
        raise RuntimeError(f"fixture shell failed: {op['cmd']}: {done.stderr.strip()}")


def _snapshot(sb, op):
    import hashlib
    target = sb.path(op["path"])
    sb.snapshots[str(target)] = hashlib.sha256(target.read_bytes()).hexdigest() if target.exists() else None


FIXTURES = {"setup": _setup, "save": _save, "remote_bare": _remote_bare, "lock": _lock, "write": _write, "mkdir": _mkdir,
            "chmod": _chmod, "git_init": _git_init, "env": _env, "spawn_sleep": _spawn_sleep, "shell": _shell, "snapshot": _snapshot}


def apply_fixtures(sb, ops):
    for op in ops:
        if op["op"] not in FIXTURES:
            raise ValueError(f"unknown fixture op {op['op']}")
        FIXTURES[op["op"]](sb, op)
