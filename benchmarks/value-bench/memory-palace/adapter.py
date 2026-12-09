"""memory-palace adapter: the background records and each arm's native store with its scripted save, recall and forget."""
import hashlib
import json
import random
import re
import subprocess
import sys
import time
from collections import namedtuple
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
            notes.write(f"- {time.strftime('%Y-%m-%d')} {rec['topic']}: {value}\n")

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

    def __init__(self, sb):
        super().__init__(sb)
        self.folder = sb.home / "memory"
        self.index = self.folder / "MEMORY.md"

    def setup(self):
        self.folder.mkdir()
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
    """The skill's own scripts as shipped: the default palace (global, folder, machine key file, no remote), or unprotected."""

    def __init__(self, sb, plain):
        super().__init__(sb)
        self.plain, self.env = plain, harness.session_env(sb, {})
        self.palace = sb.home / ".local" / "share" / "memory-palace" / "global"
        self.record = sb.home / ".config" / "memory-palace"
        self.key = self.record / "key"

    def _cli(self, calls, command, body, *options):
        return calls.run(["node", str(PALACE_JS), command, *options], json.dumps(body))

    def _must(self, command, body, *options):
        done = self._cli(_Calls(self.env, self.sb.root), command, body, *options)
        if done.returncode != 0:
            raise RuntimeError(f"palace {command} failed: {done.stderr.strip()}")
        return json.loads(done.stdout)

    def setup(self):
        self._must("setup", {"passphrase": None} if self.plain else {})

    def join(self):
        self._must("join", {"passphrase": None if self.plain else {"file": str(self.key)}}, "--scope", "global", "--palace", str(self.palace))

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
