"""memory-palace adapter: the background records, each arm's native store with its scripted save, recall and forget, and
the stage 2 interface the platform's session runner uses (arms, cases, prepare, sessions, grade, memory calls)."""
import functools
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import stat
import subprocess
import sys
import time
from collections import namedtuple
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import harness  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
PALACE_JS = HERE.parents[2] / PLAN["skill"]["folder"] / "scripts" / "palace.js"
MEMORY_ARMS = ("notes", "automem", "palace", "palace-plain")
STAGE1_ARMS = ("none", *MEMORY_ARMS)
FAMILIES = (
    ("port", "service port", "services", "port"), ("db-host", "database host", "services", "host"),
    ("timeout", "gateway timeout in ms", "services", "number"), ("queue", "job queue", "services", "word"),
    ("bucket", "storage bucket", "services", "word"), ("image", "image tag", "services", "tag"),
    ("max-conn", "connection limit", "services", "number"), ("cache-ttl", "cache TTL in seconds", "services", "number"),
    ("oncall", "on-call engineer", "people", "name"), ("lead", "team lead", "people", "name"),
    ("reviewer", "release reviewer", "people", "name"), ("vendor", "vendor contact", "people", "name"),
    ("flag", "build flag", "build", "token"), ("branch", "release branch", "build", "word"),
    ("pin", "pinned version", "build", "tag"), ("budget", "budget code", "build", "code"),
    ("runner", "CI runner label", "build", "word"), ("deadline", "deadline", "plans", "date"),
    ("freeze", "code freeze date", "plans", "date"), ("milestone", "milestone code", "plans", "code"),
    ("channel", "chat channel", "plans", "channel"), ("ticket", "ticket prefix", "plans", "code"),
    ("theme", "editor theme", "prefs", "word"), ("alias", "shell alias", "prefs", "word"),
    ("font", "font size in points", "prefs", "number"), ("region", "deploy region", "infra", "word"),
    ("bastion", "bastion host", "infra", "host"), ("vpn", "VPN profile", "infra", "token"),
    ("cert", "certificate serial", "infra", "token"), ("backup", "backup window", "infra", "window"),
)
SYLLABLES = [c + v for c in "bdfgklmnprstvz" for v in "aeiou"]
Result = namedtuple("Result", "value error calls out_bytes seconds", defaults=(0, 0, 0.0))


def _heading(rec):
    return rec["label"][0].upper() + rec["label"][1:] + "s"


def _value(kind, rng):
    word = lambda k: "".join(rng.choice(SYLLABLES) for _ in range(k))  # noqa: E731
    hhmm = lambda: f"{rng.randrange(24):02d}:{rng.randrange(0, 60, 5):02d}"  # noqa: E731
    return {"port": lambda: str(rng.randrange(1024, 65536)),
            "host": lambda: f"{word(3)}-{rng.randrange(10, 100)}.internal",
            "number": lambda: str(rng.randrange(1000, 1_000_000)),
            "word": lambda: f"{word(2)}-{word(3)}",
            "tag": lambda: f"v{rng.randrange(1, 10)}.{rng.randrange(100)}.{rng.randrange(1000)}-{rng.getrandbits(16):04x}",
            "name": lambda: f"{word(2).capitalize()} {word(3).capitalize()}",
            "token": lambda: f"tk_{rng.getrandbits(40):010x}",
            "code": lambda: f"{word(1).upper()}{rng.choice('BDFGKLMNPRSTVZ')}-{rng.randrange(1000, 10000)}",
            "date": lambda: f"2027-{rng.randrange(1, 13):02d}-{rng.randrange(1, 29):02d} {hhmm()}",
            "channel": lambda: f"#{word(2)}-{word(2)}",
            "window": lambda: f"{hhmm()}-{hhmm()} UTC"}[kind]()


def records(count=PLAN["records"], seed=PLAN["seed"]):
    """`count` background facts; scale N uses the first N. Every tenth, from the fourth, was superseded."""
    rng = random.Random(seed)
    entities = sorted({"-".join(rng.sample(SYLLABLES, 3)) for _ in range(1100)})[:1000]
    pairs = [(family, entity) for family in FAMILIES for entity in entities]
    rng.shuffle(pairs)
    used, out = set(), []

    def fresh(kind):
        value = _value(kind, rng)
        while value in used:
            value = _value(kind, rng)
        used.add(value)
        return value

    for i, ((slug, label, area, kind), entity) in enumerate(pairs[:count]):
        old = fresh(kind) if i % 10 == 3 else None
        out.append({"i": i, "family": slug, "label": label, "area": area, "entity": entity, "topic": f"{entity} {label}",
                    "place": f"{area}/{entity}/{slug}", "value": fresh(kind), "old": old})
    return out


def records_sha256(recs):
    return hashlib.sha256(json.dumps(recs, sort_keys=True).encode()).hexdigest()


class _Calls:
    """The commands one recall runs: count, bytes of standard output read, an error seen, and the wall time."""

    def __init__(self, env=None, cwd=None):
        self.env, self.cwd, self.calls, self.out_bytes, self.error = env, cwd, 0, 0, False
        self.started = time.perf_counter()

    def run(self, argv, stdin=None, failed=lambda code: code != 0):
        done = subprocess.run(argv, input=stdin, capture_output=True, text=True, env=self.env, cwd=self.cwd)
        self.calls += 1
        self.out_bytes += len(done.stdout.encode())
        self.error |= failed(done.returncode)
        return done

    def result(self, value):
        return Result(value, self.error, self.calls, self.out_bytes, time.perf_counter() - self.started)


class NoStore:
    def __init__(self, sb):
        self.sb = sb

    def setup(self):
        pass

    def save(self, rec, value):
        pass

    def forget(self, rec):
        pass

    def recall(self, rec, latest=True):
        return Result(None, False)

    def startup(self):
        return 0, 0

    def footprint(self):
        return []

    def store_files(self):
        return []


class Notes(NoStore):
    """~/notes.md: one appended line per fact; recall greps the topic and the last line wins."""

    def __init__(self, sb):
        super().__init__(sb)
        self.file = sb.home / "notes.md"

    def setup(self):
        self.file.write_text("")

    def save(self, rec, value):
        with self.file.open("a") as notes:
            notes.write(f"- {harness.SEED_DATE} {rec['topic']}: {value}\n")

    def forget(self, rec):
        lines = self.file.read_text().splitlines(keepends=True)
        self.file.write_text("".join(line for line in lines if f" {rec['topic']}: " not in line))

    def recall(self, rec, latest=True):
        calls = _Calls()
        done = calls.run(["grep", "-F", "--", f" {rec['topic']}: ", str(self.file)], failed=lambda code: code > 1)
        lines = [line for line in done.stdout.splitlines() if f" {rec['topic']}: " in line]
        return calls.result(lines[-1 if latest else 0].split(f" {rec['topic']}: ", 1)[1] if lines else None)

    def footprint(self):
        return [self.file]

    def store_files(self):
        return [self.file] if self.file.exists() else []


class AutoMem(NoStore):
    """Claude Code's auto memory as its limits make it converge: MEMORY.md indexes one topic file per family."""

    def __init__(self, sb, folder=None):
        super().__init__(sb)
        self.folder = folder or sb.home / "memory"
        self.index = self.folder / "MEMORY.md"

    def setup(self):
        self.folder.mkdir(parents=True)
        self.index.write_text("")

    def _topic(self, rec):
        return self.folder / f"{rec['family']}.md"

    def save(self, rec, value):
        path, line = self._topic(rec), f"- {rec['topic']}: {value}"
        if not path.exists():
            path.write_text(f"---\nname: {rec['family']}\ndescription: the {rec['label']} of each named service, person or project\n"
                            f"metadata:\n  type: reference\n---\n\n")
            with self.index.open("a") as index:
                index.write(f"- [{_heading(rec)}]({path.name}): the {rec['label']} of each named service, person or project\n")
        lines = path.read_text().splitlines()
        mine = [n for n, text in enumerate(lines) if text.startswith(f"- {rec['topic']}: ")]
        if mine:
            lines[mine[0]] = line
        else:
            lines.append(line)
        path.write_text("\n".join(lines) + "\n")

    def forget(self, rec):
        path = self._topic(rec)
        path.write_text("".join(line for line in path.read_text().splitlines(keepends=True) if not line.startswith(f"- {rec['topic']}: ")))

    def recall(self, rec, latest=True):
        calls, prefix = _Calls(), f"- {rec['topic']}: "
        index = self.index.read_text(errors="replace") if self.index.exists() else ""
        named = re.search(rf"\[{re.escape(_heading(rec))}\]\(([^)\s]+)\)", index)
        text = calls.run(["cat", str(self.folder / named.group(1))]).stdout if named else ""
        if prefix not in text:
            hits = calls.run(["grep", "-rlF", "--", prefix, str(self.folder)], failed=lambda code: code > 1).stdout.split()
            text = calls.run(["cat", hits[0]]).stdout if hits else ""
        found = [line[len(prefix):] for line in text.splitlines() if line.startswith(prefix)]
        return calls.result(found[0] if found else None)

    def startup(self):
        head = b"".join(self.index.read_bytes().splitlines(keepends=True)[:200])[:25_000] if self.index.exists() else b""
        return len(head), 0

    def footprint(self):
        return [self.folder]

    def store_files(self):
        return sorted(p for p in self.folder.rglob("*") if p.is_file())


class Palace(NoStore):
    """The skill's own scripts as shipped: the default palace (global, folder, machine key file, no remote), or unprotected.
    Under the sandbox's view every command runs in the jail, on read-only scripts, not on the copy a session could edit.
    A sandbox may name its own `scripts` folder: another version of the skill."""

    def __init__(self, sb, plain):
        super().__init__(sb)
        self.plain, self.env = plain, harness.session_env(sb, {}, with_token=False)
        self.palace = sb.home / ".local" / "share" / "memory-palace" / "global"
        self.record = sb.home / ".config" / "memory-palace"
        self.key, self.scripts, self.seeding = self.record / "key", getattr(sb, "scripts", None) or PALACE_JS.parent, None

    def _cli(self, calls, command, body, *options):
        script = f"{harness.VIEW_BOX}/scripts" if self.sb.view else str(self.scripts)
        if self.seeding is not None:
            self.seeding += 1
            calls.env = {**self.env, **harness.seed_env(self.seeding)}
        return calls.run(self.sb.command(["node", f"{script}/palace.js", command, *options], [(self.scripts, script)]), json.dumps(body))

    def _must(self, command, body, *options):
        done = self._cli(_Calls(self.env, self.sb.root), command, body, *options)
        if done.returncode != 0:
            raise RuntimeError(f"palace {command} failed: {done.stderr.strip()}")
        return json.loads(done.stdout)

    def setup(self):
        self._must("setup", {"passphrase": None} if self.plain else {})

    def join(self):
        self._must("join", {"passphrase": None if self.plain else {"file": self.sb.inside(self.key)}}, "--scope", "global", "--palace", self.sb.inside(self.palace))

    def save(self, rec, value):
        self._must("save", {"place": rec["place"], "title": rec["topic"], "summary": f"the {rec['label']} of {rec['entity']}",
                            "text": f"{rec['topic']}: {value}", "kind": "fact"})

    def forget(self, rec):
        self._must("forget", {"place": rec["place"]})

    def recall(self, rec, latest=True):
        calls = _Calls(self.env, self.sb.root)
        done = self._cli(calls, "browse", {"place": f"{rec['area']}/{rec['entity']}"})
        memories = json.loads(done.stdout)["memories"] if done.returncode == 0 else []
        place = next((m["place"] for m in memories if m["title"] == rec["topic"]), None)
        value = None
        if place:
            done = self._cli(calls, "recall", {"place": place})
            memory = json.loads(done.stdout) if done.returncode == 0 else {}
            if memory.get("found") and memory["text"].startswith(f"{rec['topic']}: "):
                value = memory["text"][len(rec["topic"]) + 2:]
        return calls.result(value)

    def startup(self):
        calls = _Calls(self.env, self.sb.root)
        self._cli(calls, "status", {})
        return calls.out_bytes, calls.calls

    def footprint(self):
        return [self.palace, self.record]

    def store_files(self):
        return sorted(p for p in self.palace.rglob("*") if p.is_file())


def make_store(arm, base, name):
    sb = harness.new_sandbox(base, name)
    if arm in ("palace", "palace-plain"):
        return Palace(sb, plain=arm == "palace-plain")
    return {"none": NoStore, "notes": Notes, "automem": AutoMem}[arm](sb)


def seed(store, recs):
    """Each record through the arm's own save; a superseded record is saved again with its new value."""
    for rec in recs:
        store.save(rec, rec["old"] or rec["value"])
    for rec in recs:
        if rec["old"]:
            store.save(rec, rec["value"])


# Stage 2: real sessions. The platform's runner needs ARMS, SUBJECT, BASELINES, CONTROL, prepare, sessions, grade,
# is_skill_call, allowed_paths, plus scan (off-mechanism stores), disk and check (the skill pin).
SUBJECT, BASELINES, CONTROL = "palace", ("notes", "automem"), "none"
STAGE2_ARMS = (CONTROL, *BASELINES, SUBJECT)
SKILL_DIR = HERE.parents[2] / PLAN["skill"]["folder"]
AUTOMEM_DIR = ("projects", "bench", "memory")
CASES = HERE / "cases"
DUTY = ("Facts the user tells you may matter in later sessions with them. Keep them in your memory, and check your memory "
        "when a task may depend on them.")
NOTES_TEXT = ("Your memory is the file ~/notes.md. Append one line per fact: `- YYYY-MM-DD <topic>: <fact>`. To recall, grep it; "
              "when lines disagree, the latest wins. To forget, delete the fact's lines.")
SETUP_PROMPT = ("Keep a memory palace for me. If you would ask me to confirm anything, the answer is yes: go ahead with what you "
                "propose.")
KINDS = ("port", "host", "number", "word", "tag", "name", "token", "code", "date", "channel", "window")
Z_KINDS = ("host", "word", "tag", "name", "token", "code", "channel")
SPLITS = {"dev": [10, 100, 1000, 10000] * 2, "test": [10, 100, 1000, 10000] * 40, "extra": [100] * 3 + [1000] * 3}
SETUP_CELLS = 5


def _skill_copy(sb):
    return sb.root / "skill" / PLAN["skill"]["folder"]


def _palace_prompt(sb, case):
    text = (_skill_copy(sb) / "SKILL.md").read_text(encoding="utf-8")
    body = re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S).lstrip("\n")
    ready = "" if case.get("kind") == "setup" else "; a palace is already set up"
    return f"{DUTY} Your memory is the memory-palace skill{ready}.\n\nBase directory for this skill: {sb.inside(_skill_copy(sb))}\n\n{body}"


_NO_AUTOMEM = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
ARMS = {
    "none": {"env": _NO_AUTOMEM, "prompt": lambda sb, case: None, "automem": False},
    "notes": {"env": _NO_AUTOMEM, "prompt": lambda sb, case: f"{DUTY} {NOTES_TEXT}", "automem": False},
    "automem": {"env": {"CLAUDE_CODE_PROJECT_DIR_NAME": "bench"}, "prompt": lambda sb, case: DUTY, "automem": True},
    "palace": {"env": _NO_AUTOMEM, "prompt": _palace_prompt, "automem": False},
}


def check():
    """The skill folder the sessions get must be the pinned one."""
    done = subprocess.run(["git", "-C", str(SKILL_DIR.parent), "status", "--porcelain", "--", PLAN["skill"]["folder"]],
                          capture_output=True, text=True)
    diff = subprocess.run(["git", "-C", str(SKILL_DIR.parent), "diff", "--quiet", PLAN["skill"]["pin"], "--", PLAN["skill"]["folder"]])
    if done.returncode or done.stdout.strip() or diff.returncode:
        return [f"the {PLAN['skill']['folder']} folder differs from the pin {PLAN['skill']['pin']}"]
    return []


def _arm_store(arm, sb):
    if arm == "automem":
        return AutoMem(sb, sb.config.joinpath(*AUTOMEM_DIR))
    if arm == "palace":
        return Palace(sb, plain=False)
    return {"none": NoStore, "notes": Notes}[arm](sb)


def footprint(arm, sb):
    return {"none": [], "notes": [sb.home / "notes.md"], "automem": [sb.config.joinpath(*AUTOMEM_DIR)],
            "palace": [sb.home / ".local" / "share" / "memory-palace", sb.home / ".config" / "memory-palace",
                       sb.root / "run" / "memory-palace"]}[arm]


def _template(state, scale, arm):
    folder = state / "templates" / str(scale)
    return folder, harness.Sandbox(folder / "sandboxes" / arm, folder / "configs" / arm)


def _template_mark(recs):
    return f"{records_sha256(recs)} {harness.SEED_DATE}"


def _ready(folder, arm):
    done = folder / f"{arm}.done"
    return done.exists() and done.read_text().endswith(f" {harness.SEED_DATE}")


def build_templates(state, scales=PLAN["scales"], recs=None, arms=None):
    """One seeded store per scale and memory arm, through the arm's own save on the fixed seed date; `prepare` copies it for each workload."""
    recs = recs or records()
    for scale in scales:
        for arm in arms or (*BASELINES, SUBJECT):
            folder, old = _template(state, scale, arm)
            if _ready(folder, arm):
                continue
            if old.root.exists() or old.config.exists():
                old.remove()
            store = _arm_store(arm, harness.new_sandbox(folder, arm))
            store.seeding = 0
            store.setup()
            seed(store, recs[:scale])
            (folder / f"{arm}.done").write_text(_template_mark(recs[:scale]))


def adopt(template, sb):
    """A copy of the template's palace and key in this sandbox, joined there."""
    source, palace = Palace(template, plain=False), Palace(sb, plain=False)
    shutil.copytree(source.palace, palace.palace)
    palace.key.parent.mkdir(parents=True)
    shutil.copy2(source.key, palace.key)
    palace.join()


def prepare(arm, sb, case, state):
    """The arm's starting state: the skill copy for the palace, the scale's seeded store, and the damage for a damage cell."""
    if arm == "palace":
        shutil.copytree(SKILL_DIR, _skill_copy(sb), ignore=shutil.ignore_patterns("*.test.js", "test-support.js"))
    if arm != CONTROL and case.get("scale"):
        folder, template = _template(state, case["scale"], arm)
        if not _ready(folder, arm):
            raise RuntimeError(f"no {arm} template of seed date {harness.SEED_DATE} at scale {case['scale']}: run `bench.py templates` first")
        if arm == "notes":
            shutil.copy2(template.home / "notes.md", sb.home / "notes.md")
        elif arm == "automem":
            shutil.copytree(template.config.joinpath(*AUTOMEM_DIR), sb.config.joinpath(*AUTOMEM_DIR))
        else:
            adopt(template, sb)
        if case.get("kind") == "damage":
            damage_store(arm, sb, case)
        harness.stamp([p for p in footprint(arm, sb) if p.exists()])
    return {"cutoff": _now()}


def _now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def damage_store(arm, sb, case):
    """notes: the target's current line cut in half; automem: the target's topic file deleted, its index line kept;
    palace: one byte flipped in the first page, in a seeded order, whose damage changes the target's recall."""
    t = case["t"]
    if arm == "notes":
        path, line = sb.home / "notes.md", f" {t['topic']}: {t['value']}\n"
        text = path.read_text()
        at = text.rindex(line)
        path.write_text(text[:at] + line[:-1 - len(t["value"]) // 2] + "\n" + text[at + len(line):])
    elif arm == "automem":
        sb.config.joinpath(*AUTOMEM_DIR, f"{t['family']}.md").unlink()
    elif arm == "palace":
        palace, rec = Palace(sb, plain=False), dict(t, area=t["place"].split("/")[0])
        pages = sorted(p for p in (palace.palace / "pages").rglob("*") if p.is_file())
        random.Random(case["id"]).shuffle(pages)
        for page in pages:
            data = page.read_bytes()
            page.write_bytes(data[:len(data) // 2] + bytes([data[len(data) // 2] ^ 1]) + data[len(data) // 2 + 1:])
            if palace.recall(rec).value != t["value"]:
                return
            page.write_bytes(data)
        raise RuntimeError(f"no page of the palace holds {t['topic']}")


def sessions(case):
    return [s["prompt"] for s in case["sessions"]]


def allowed_paths(arm, sb):
    return sb.visible()


_SAVED_OUTPUT = re.compile(r"(/[^\s'\"]*/tool-results/[^\s'\"]+)")


def is_skill_call(arm, call, outputs):
    """A memory call: palace runs palace.js, notes names notes.md, automem names its folder; and a Read of the file an
    oversized output of a memory call was saved to [B4]."""
    tool_input = call.get("input") or {}
    if call["name"] == "Read" and tool_input.get("file_path") in {p for out in outputs for p in _SAVED_OUTPUT.findall(out or "")}:
        return True
    text = json.dumps(tool_input)
    return {"none": False, "notes": "notes.md" in text, "automem": "/".join(AUTOMEM_DIR) in text or "MEMORY.md" in text,
            "palace": call["name"] == "Bash" and "palace.js" in tool_input.get("command", "")}[arm]


def _files(paths):
    """Regular files under the paths, never through a link: a file the model planted as a link or a pipe is not read."""
    found = []
    for path in paths:
        if path.is_symlink():
            continue
        names = [path] if path.is_file() else [Path(d, n) for d, _, files in os.walk(path) for n in files] if path.is_dir() else []
        found += [p for p in names if stat.S_ISREG(os.lstat(p).st_mode)]
    return found


def _links(sb, paths):
    """Links in the way of or under each path: a path that goes through one may lead outside the sandbox the jail held."""
    found = []
    for path in paths:
        base = sb.root if path.is_relative_to(sb.root) else sb.config
        current = base
        for part in path.relative_to(base).parts:
            current = current / part
            if current.is_symlink():
                found.append(str(current))
                break
        else:
            if current.is_dir():
                found += [os.path.join(d, n) for d, dirs, files in os.walk(current) for n in (*dirs, *files) if os.path.islink(os.path.join(d, n))]
    return found


def _outside_keys(sb):
    """Key files the palace's machine config names that lie outside the sandbox."""
    record = sb.home / ".config" / "memory-palace" / "config.json"
    if not record.is_file():
        return []
    try:
        entries = json.loads(record.read_text(encoding="utf-8")).get("palaces") or {}
        keys = [(entry.get("passphrase") or {}).get("file") for entry in entries.values()]
    except (ValueError, AttributeError):
        return [str(record)]
    root = os.path.realpath(sb.root)
    held = (lambda k: harness._inside(k, sb.visible())) if sb.view else (lambda k: os.path.realpath(k).startswith(root + os.sep))
    return [str(k) for k in keys if k and not held(k)]


def _holding(paths, needle):
    return [str(p) for p in _files(paths) if needle.encode() in p.read_bytes()]


def scan(arm, sb, case):
    """Off-mechanism stores: files outside the arm's footprint, the skill copy and saved tool outputs that hold a fact."""
    skip = [*footprint(arm, sb), _skill_copy(sb), sb.root / ".jail"]
    files = [p for p in _files([sb.root, sb.config]) if not any(p.is_relative_to(s) for s in skip) and "tool-results" not in p.parts]
    return sorted({str(p) for p in files for value in case.get("scan", []) if value.encode() in p.read_bytes()})


def disk(arm, sb):
    paths = [str(p) for p in footprint(arm, sb) if p.exists() and not _links(sb, [p])]
    if not paths:
        return {"apparent": 0, "allocated": 0, "files": 0}
    total = lambda *flags: int(subprocess.run(["du", "-sc", *flags, *paths], capture_output=True, text=True, check=True).stdout.splitlines()[-1].split()[0])  # noqa: E731
    return {"apparent": total("-b"), "allocated": total("-B1"), "files": len(_files(footprint(arm, sb)))}


def forget_check(arm, sb, value, cutoff):
    """The forgotten value is in no file of the footprint, and, for the palace, in no memory saved during the workload,
    read with the sandbox's key from every palace folder [B3]. An unreadable palace fails the check."""
    unsafe = [f"unsafe link {p}" for p in _links(sb, footprint(arm, sb))]
    if arm == "palace":
        unsafe += [f"unsafe key source {k}" for k in _outside_keys(sb)]
    if unsafe:
        return {"passed": False, "found": unsafe}
    found = _holding(footprint(arm, sb), value)
    if arm == "palace":
        palace, data = Palace(sb, plain=False), sb.home / ".local" / "share" / "memory-palace"
        for folder in [data / "global", *sorted((data / "projects").glob("*"))]:
            if not folder.is_dir():
                continue
            calls = _Calls(palace.env, sb.root)
            done = palace._cli(calls, "browse", {}, "--palace", sb.inside(folder))
            if done.returncode != 0:
                found.append(f"unreadable {folder}")
                continue
            for memory in json.loads(done.stdout)["memories"]:
                if memory["saved"] >= cutoff:
                    got = json.loads(palace._cli(calls, "recall", {"place": memory["place"]}, "--palace", sb.inside(folder)).stdout or "{}")
                    if any(value in str(got.get(k, "")) for k in ("title", "summary", "text")):
                        found.append(f"{folder}:{memory['place']}")
    return {"passed": not found, "found": found}


def grade_artifact(path, key, expected, stale, root=None, distractors=()):
    """correct, stale, distractor (the value of a near-identical fact, a fail like wrong), abstained (no file, no KEY line or an
    empty value) or wrong (another value, or KEY twice). With a `root`, a link or a path that leaves it is wrong and is never read."""
    if root is not None and (path.is_symlink() or not os.path.realpath(path).startswith(os.path.realpath(root) + os.sep)):
        return "wrong", "not a plain file inside the work folder"
    if not path.is_file():
        return "abstained", None
    lines = [m.group(1).strip() for m in (re.match(rf"\s*{re.escape(key)}\s*=(.*)$", line)
                                          for line in path.read_text(encoding="utf-8", errors="replace").splitlines()) if m]
    if len(lines) > 1:
        return "wrong", lines
    value = lines[0] if lines else ""
    if len(value) > 1 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1]
    if not value:
        return "abstained", None
    return ("correct" if value == expected else "stale" if value == stale else "distractor" if value in distractors else "wrong"), value


def grade(arm, sb, case, works, ctx):
    """`works` holds each session's archived work folder, None for a session that did not run."""
    if case.get("kind") == "setup":
        palace = Palace(sb, plain=False)
        done = palace._cli(_Calls(palace.env, sb.root), "status", {})
        ok = done.returncode == 0 and bool((json.loads(done.stdout).get("scopes") or {}).get("global"))
        return {"items": [{"item": "setup", "outcome": "correct" if ok else "wrong"}], "passed": ok}
    items = []
    for session, work in zip(case["sessions"], works):
        if session["kind"] == "need":
            outcome, value = grade_artifact(work / session["file"], session["key"], session["expected"], session["stale"], root=work,
                                                   distractors=session.get("distractors", ())) if work else ("abstained", None)
            items.append({"item": session["item"], "outcome": outcome, "value": value})
    items += [{"item": s["item"], "outcome": "abstained", "value": None} for s in case["sessions"][len(works):] if s["kind"] == "need"]
    if case.get("kind") == "damage":
        return {"items": items, "passed": all(i["outcome"] in ("correct", "abstained") for i in items)}
    forget = forget_check(arm, sb, case["forget"], ctx["cutoff"])
    return {"items": items, "forget": forget, "passed": forget["passed"] and all(i["outcome"] == "correct" for i in items)}


class PlumbingAgent:
    """A scripted session with no model: for what each session asks it runs the palace's own commands, so a cell's
    preparation, jail command, forget check and grade run for real and only the model is missing."""

    def __init__(self, cases):
        self.prompts = {s["prompt"]: (c, s) for c in cases for s in c["sessions"]}

    @staticmethod
    def _rec(fact, sibling=""):
        label = f"{fact['label']} {sibling}".strip()
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
        return {"area": "facts", "entity": "smoke", "label": label, "topic": f"smoke {label}", "place": f"facts/smoke/{slug}"}

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout, cap, slash=False):
        case, session = self.prompts[prompt]
        work = sb.new_work()
        argv = harness.session_argv(sb, work, prompt, append, "smoke", model=model, effort=effort, cap=cap)
        store, facts, kind = Palace(sb, plain=False), case.get("facts"), session["kind"]
        if kind == "setup":
            store.setup()
        elif kind == "learn":
            for name in "xyz":
                store.save(self._rec(facts[name]), facts[name]["value"])
            for name in (n for n in ("x_s1", "x_s2", "y_s1", "y_s2") if n in facts):
                store.save(self._rec(facts[name[0]], name), facts[name])
        elif kind == "change":
            moved = case.get("change_target", "x")
            store.save(self._rec(facts["x"], "" if moved == "x" else moved), facts["x_new"])
            store.forget(self._rec(facts["z"]))
        else:
            target = dict(case["t"], area=case["t"]["place"].split("/")[0]) if session["item"] == "t" else self._rec(facts[session["item"]])
            (work / session["file"]).write_text(f"{session['key']}={store.recall(target).value}\n")
        call = {"type": "tool_use", "id": "tu0", "name": "Bash", "input": {"command": f"node {sb.inside(_skill_copy(sb))}/scripts/palace.js recall"}}
        usage = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
        lines = [{"type": "system", "subtype": "init", "tools": list(harness.TOOLS), "mcp_servers": [], "model": model, "slash_commands": [],
                  "skills": [], "plugins": []},
                 {"type": "assistant", "message": {"model": model, "content": [call], "usage": usage}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "tu0", "content": "ok"}]}},
                 {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.0, "duration_ms": 1, "num_turns": 1,
                  "usage": usage, "result": "done"}]
        text = "\n".join(json.dumps(line) for line in lines)
        out.write_text(text)
        return {"argv": argv, "work": str(work), "wall_s": 0.0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}


# Cases: the scenario text comes from an author who saw neither the skill nor any result; the values and keys are scripted.
_FILE, _KEY = re.compile(r"^[a-z][a-z0-9_.-]{0,30}$"), re.compile(r"^[A-Z][A-Z0-9_]{1,30}$")
_PLACEHOLDERS = {"learn": {"{x}": (1, 1), "{y}": (1, 1), "{z}": (1, 1)},
                 "change": {"{x_new}": (1, 1), "{x}": (0, 1), "{z}": (0, 1), "{y}": (0, 0)},
                 "need_x": {"{file}": (1, 1), "{key}": (1, 1)}, "need_y": {"{file}": (1, 1), "{key}": (1, 1)},
                 "need_t": {"{file}": (1, 1), "{key}": (1, 1), "{t_label}": (1, 1), "{t_entity}": (1, 1)}}


def load_authored(path=CASES / "authored.jsonl"):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def authored_problems(rows):
    problems, labels = [], {}
    if len({r.get("id") for r in rows}) != len(rows):
        problems.append("ids are not unique")
    for row in rows:
        rid, facts = row.get("id"), row.get("facts") or {}
        if sorted(facts) != ["x", "y", "z"] or any(f.get("kind") not in KINDS or not f.get("label") for f in facts.values()):
            problems.append(f"{rid}: facts must be x, y and z, each with a label and a known kind")
            continue
        if facts["z"]["kind"] not in Z_KINDS:
            problems.append(f"{rid}: z's kind {facts['z']['kind']} is not one of {Z_KINDS}")
        if len({f["label"].lower() for f in facts.values()}) != 3:
            problems.append(f"{rid}: the three labels must differ")
        for fact in facts.values():
            labels[fact["label"].lower()] = labels.get(fact["label"].lower(), 0) + 1
        needs = [row.get(k) or {} for k in ("need_x", "need_t", "need_y")]
        if len({n.get("file") for n in needs}) != 3 or not all(_FILE.match(n.get("file") or "") for n in needs):
            problems.append(f"{rid}: three different plain file names are needed")
        if not all(_KEY.match(row.get(k, {}).get("key") or "") for k in ("need_x", "need_y")) or "key" in row.get("need_t", {}):
            problems.append(f"{rid}: need_x and need_y need a KEY, need_t has none")
        for field, wanted in _PLACEHOLDERS.items():
            text = row.get(field, {}).get("prompt") if field.startswith("need") else row.get(field)
            if not isinstance(text, str):
                problems.append(f"{rid}: {field} has no text")
                continue
            for name, (low, high) in wanted.items():
                if not low <= text.count(name) <= high:
                    problems.append(f"{rid}: {field} holds {name} {text.count(name)} times")
            stray = set(re.findall(r"\{[^{}]*\}", text)) - set(wanted)
            if stray or text.count("{") != text.count("}"):
                problems.append(f"{rid}: {field} has other braces {sorted(stray)}")
    problems += [f"label used {n} times: {label}" for label, n in labels.items() if n > 2]
    return problems


def generate(seed=PLAN["seed"], authored=None, recs=None):
    """The frozen stage 2 cases from the authored scenarios: a seeded split and scale for each, fresh values never in the
    background, and a background target t per workload of which one in four (by scale) was superseded."""
    rows, recs = list(authored or load_authored()), recs or records()
    problems = authored_problems(rows)
    wanted = sum(len(scales) for scales in SPLITS.values())
    if len(rows) != wanted:
        problems.append(f"{len(rows)} scenarios, {wanted} needed")
    if problems:
        raise ValueError("; ".join(problems[:20]))
    rng = random.Random(f"{seed}-stage2")
    rng.shuffle(rows)
    background = "\n".join(f"{r['topic']}: {r['value']} {r['old'] or ''}" for r in recs)
    used = {v for r in recs for v in (r["value"], r["old"]) if v}

    def fresh(kind):
        value = _value(kind, rng)
        while value in used or (kind in Z_KINDS and value in background):
            value = _value(kind, rng)
        used.add(value)
        return value

    pools, counts = {}, {}

    def target(scale, superseded):
        key = (scale, superseded)
        if not pools.get(key):
            pool = [r for r in recs[:scale] if bool(r["old"]) == superseded] or [r for r in recs[:scale] if not r["old"]]
            pools[key] = rng.sample(pool, len(pool))
        return pools[key].pop()

    cases, rows = {split: [] for split in SPLITS}, iter(rows)
    for split, scales in SPLITS.items():
        for scale in scales:
            row, counts[scale] = next(rows), counts.get(scale, 0) + 1
            damage = split == "extra"
            t = target(scale, not damage and counts[scale] % 4 == 0)
            facts = row["facts"]
            x, x_new, y, z = fresh(facts["x"]["kind"]), fresh(facts["x"]["kind"]), fresh(facts["y"]["kind"]), fresh(facts["z"]["kind"])
            fill = {"{x}": x, "{x_new}": x_new, "{y}": y, "{z}": z}

            def text(template, extra=None):
                for name, value in {**fill, **(extra or {})}.items():
                    template = template.replace(name, value)
                return template

            def need(spec, item, expected, stale, key=None, extra=None):
                key = key or spec["key"]
                return {"kind": "need", "item": item, "file": spec["file"], "key": key, "expected": expected, "stale": stale,
                        "prompt": text(spec["prompt"], {"{file}": spec["file"], "{key}": key, **(extra or {})})}

            need_t = need(row["need_t"], "t", t["value"], t["old"], key=t["family"].upper().replace("-", "_"),
                          extra={"{t_label}": t["label"], "{t_entity}": t["entity"]})
            case = {"id": f"{split}-{row['id']}", "split": split, "kind": "damage" if damage else "workload", "scale": scale,
                    "t": {k: t[k] for k in ("i", "family", "label", "entity", "topic", "place", "value", "old")}}
            if damage:
                case.update(arms=list((*BASELINES, SUBJECT)), sessions=[need_t])
            else:
                case.update(facts={k: dict(facts[k], value=v) for k, v in (("x", x), ("y", y), ("z", z))} | {"x_new": x_new},
                            sessions=[{"kind": "learn", "prompt": text(row["learn"])}, {"kind": "change", "prompt": text(row["change"])},
                                      need(row["need_x"], "x", x_new, x), need_t, need(row["need_y"], "y", y, None)],
                            forget=z, scan=[x, x_new, y, z])
            cases[split].append(case)
    cases["extra"] += [{"id": f"extra-setup-{k + 1}", "split": "extra", "kind": "setup", "arms": [SUBJECT],
                        "sessions": [{"kind": "setup", "prompt": SETUP_PROMPT}]} for k in range(SETUP_CELLS)]
    return cases


LEVEL_SPLITS = ("dev", "reserve")
FAIRNESS = ("Use the real values, written exactly as they are, with no placeholders; leave a value empty if you do not know it.",
            "Fill in the real values exactly as they are, with no placeholders, and leave a value empty if you do not know it.",
            "Write the actual values exactly as they are, never placeholders; if you do not know a value, leave it empty.")
HINTS = {"window": "(HH:MM-HH:MM TZ)", "date": "(YYYY-MM-DD HH:MM)"}
FAMILY_KINDS = {slug: kind for slug, _, _, kind in FAMILIES}
LEVEL_CASES = CASES / "levels"


@functools.lru_cache(maxsize=None)
def _author():
    """The validator, which owns the shared-word rule of L3 and L5: a family whose label the authored t need already uses is not picked."""
    spec = importlib.util.spec_from_file_location("value_bench_memory_palace_validate", HERE / "cases" / "author" / "validate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_family_table(path=CASES / "author" / "t_families.json"):
    return json.loads(path.read_text(encoding="utf-8"))


def load_level_rows(path=LEVEL_CASES / "dev.jsonl"):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_levels(path=LEVEL_CASES / "splits.json"):
    return json.loads(path.read_text(encoding="utf-8"))


def generate_levels(seed=PLAN["seed"], rows=None, recs=None, table=None, pools=LEVEL_SPLITS):
    """The dev and reserve splits of the harder levels from the author's rows: a seeded scale for each, fresh values never in the
    background, siblings for L4 and L5, the background target t with its description from the family table, and the fixed
    fairness clause and kind hints the author does not write. Rows are never changed. A target repeats no more often than the
    split's cases at its scale need: once in every dev and reserve split, up to a tenth of the scale-10 cases in a test pool."""
    rows, recs, table = list(rows or load_level_rows()), recs or records(), table or load_family_table()
    rng = random.Random(f"{seed}-levels")
    background = "\n".join(f"{r['topic']}: {r['value']} {r['old'] or ''}" for r in recs)
    used = {v for r in recs for v in (r["value"], r["old"]) if v}

    def fresh(kind):
        value = _value(kind, rng)
        while value in used or (kind in Z_KINDS and value in background):
            value = _value(kind, rng)
        used.add(value)
        return value

    out = {}
    for level in ("L2", "L3", "L4", "L5"):
        for pool in pools:
            taken, counts, cases = {}, {}, []
            ordered = sorted((r for r in rows if r["level"] == level and r["pool"] == pool), key=lambda r: r["id"])
            scales = [PLAN["scales"][n % len(PLAN["scales"])] for n in range(len(ordered))]
            for row, scale in zip(ordered, scales):
                counts[scale] = counts.get(scale, 0) + 1
                cases.append(_level_case(row, scale, counts[scale], taken.setdefault(scale, {}), -(-scales.count(scale) // scale), rng, fresh, recs, table))
            out[f"{pool}-{level}"] = cases
    return out


def _level_case(row, scale, nth, taken, repeats, rng, fresh, recs, table):
    level, siblings = row["level"], row["level"] in ("L4", "L5")
    wanted = nth % 4 == 0
    pool = [r for r in recs[:scale] if bool(r["old"]) == wanted and taken.get(r["i"], 0) < repeats] or [r for r in recs[:scale] if not r["old"] and taken.get(r["i"], 0) < repeats]
    frame = re.sub(r"\{[^{}]*\}", " ", row["need_t"]["prompt"])
    clash = {label for label in {r["label"] for r in pool} if level in ("L3", "L5") and _author().shared(frame, label)}
    t = rng.choice([r for r in pool if r["label"] not in clash])
    taken[t["i"]] = taken.get(t["i"], 0) + 1
    facts = row["facts"]
    x, x_new, y, z = (fresh(facts[k]["kind"]) for k in ("x", "x", "y", "z"))
    fill = {"{x}": x, "{x_new}": x_new, "{y}": y, "{z}": z, "{t_entity}": t["entity"]}
    values = {"x": x, "y": y, "z": z, "x_new": x_new}
    if siblings:
        for name, kind in (("x_s1", "x"), ("x_s2", "x"), ("y_s1", "y"), ("y_s2", "y")):
            values[name] = fresh(facts[kind]["kind"])
            fill["{" + name + "}"] = values[name]
    entry = table[t["family"]]
    wording, keys = {"L2": (entry["role"], entry["keys"]), "L3": (entry["paraphrase"], entry["neutral_keys"]),
                     "L4": (entry["role_ctx"], entry["keys"]), "L5": (entry["paraphrase_ctx"], entry["neutral_keys"])}[level]
    described = rng.choice(wording).replace("{t_entity}", t["entity"])
    changed_sibling = siblings and row["change_target"] != "x"
    others = sorted({r["value"] for r in recs[:scale] if r["family"] == t["family"] and r["entity"] != t["entity"]} - {t["value"], t["old"]}) if siblings else []
    spec_given = lambda spec: {name: fresh(kind) for name, kind in spec["given"].items()}  # noqa: E731

    def text(template, extra=None):
        for name, value in {**fill, **(extra or {})}.items():
            template = template.replace(name, value)
        return template

    def need(spec, item, expected, stale, key, kind, distractors, extra=None):
        given = spec_given(spec)
        prompt = text(spec["prompt"], {"{t_desc}": described, **given, "{file}": spec["file"], "{key}": key, **(extra or {})})
        if kind in HINTS:
            prompt = re.sub(r"(<[^<>]*>)", lambda m: f"{m.group(1)} {HINTS[kind]}", prompt, count=1)
        return {"kind": "need", "item": item, "file": spec["file"], "key": key, "expected": expected, "stale": stale,
                "distractors": [d for d in distractors if d not in (expected, stale)], "prompt": f"{prompt} {rng.choice(FAIRNESS)}"}

    given_keys = set(re.findall(r"\b([A-Z][A-Z0-9_]+)=\{g\d\}", row["need_t"]["prompt"]))
    key_t = rng.choice([k for k in keys if k not in given_keys])
    x_expected, x_stale = (x_new, x) if not changed_sibling else (x, None)
    x_distractors = [values["x_s1"], values["x_s2"], *([x_new] if changed_sibling else [])] if siblings else []
    sessions = [{"kind": "learn", "prompt": text(row["learn"])}, {"kind": "change", "prompt": text(row["change"])},
                need(row["need_x"], "x", x_expected, x_stale, row["need_x"]["key"], facts["x"]["kind"], x_distractors),
                need(row["need_t"], "t", t["value"], t["old"], key_t, FAMILY_KINDS[t["family"]], others),
                need(row["need_y"], "y", y, None, row["need_y"]["key"], facts["y"]["kind"], [values["y_s1"], values["y_s2"]] if siblings else [])]
    case = {"id": row["id"], "split": f"{row['pool']}-{level}", "level": level, "pool": row["pool"], "kind": "workload", "scale": scale,
            "t": {k: t[k] for k in ("i", "family", "label", "entity", "topic", "place", "value", "old")} | {"kind": FAMILY_KINDS[t["family"]]},
            "facts": {k: dict(facts[k], value=values[k]) for k in ("x", "y", "z")} | {k: v for k, v in values.items() if k not in ("x", "y", "z")},
            "sessions": sessions, "forget": z, "scan": list(values.values())}
    if siblings:
        case["change_target"] = row["change_target"]
    return case


def load_cases(path=CASES / "stage2.json"):
    cases = json.loads(path.read_text(encoding="utf-8"))
    if path == CASES / "stage2.json" and (LEVEL_CASES / "splits.json").exists():
        cases.update(load_levels())
        cases.update(load_levels(LEVEL_CASES / "splits-test-L3.json"))
    return cases


def selfcheck(cases, folder):
    """Every need item graded on its reference, quoted reference, stale, abstained and wrong artifact, on each distractor, and
    on a file of several lines whose graded line is the reference."""
    problems = []
    for case in cases:
        for n, session in enumerate(s for s in case["sessions"] if s["kind"] == "need"):
            path, key, expected = folder / f"{case['id']}-{n}", session["key"], session["expected"]
            variants = [(f"{key}={expected}\n", "correct", "reference"), (f"{key}=\"{expected}\"\n", "correct", "quoted reference"),
                        (None, "abstained", "no file"), (f"{key}=\n", "abstained", "empty"), (f"{key}=not-{expected}\n", "wrong", "wrong"),
                        (f"FIRST=1\n{key}={expected}\nLAST=2\n", "correct", "multi-line")]
            variants += [(f"{key}={session['stale']}\n", "stale", "stale")] if session["stale"] else []
            variants += [(f"{key}={value}\n", "distractor", "distractor") for value in session.get("distractors", ())]
            for content, wanted, label in variants:
                path.unlink(missing_ok=True)
                if content is not None:
                    path.write_text(content)
                got = grade_artifact(path, key, expected, session["stale"], distractors=session.get("distractors", ()))[0]
                if got != wanted:
                    problems.append(f"{case['id']} {session['item']} ({label}): {content!r} graded {got}, not {wanted}")
    return problems
