"""dream-lessons adapter: the memory-palace experiment's facts, cases and baselines, with the dream's lessons store as the
subject arm. It loads that experiment's adapter as a private copy and never edits it, so its freeze holds. The adapter is
pilot-only: `bench.py run` refuses every split but dev for it, and a dev run is descriptive, with no verdict. The scored split
`test-L3` is the exception, for the runs the plan declares."""
import importlib.util
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLATFORM = HERE.parent
REPO = HERE.parents[2]
sys.path.insert(0, str(PLATFORM))
import harness  # noqa: E402

PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
PALACE_DIR = PLATFORM / "memory-palace"
SKILL_DIR = REPO / PLAN["skill"]["folder"]
LESSONS_JS = SKILL_DIR / "scripts" / "lessons.mjs"
STORE = Path(".agent-state", "project", "dream", "lessons")
DAMAGE_LINE = "the lessons index failed a check and was not used"


def _private_palace():
    spec = importlib.util.spec_from_file_location("value_bench_dream_lessons_base", PALACE_DIR / "adapter.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = _private_palace()
Result, NoStore, Palace, FAMILIES = base.Result, base.NoStore, base.Palace, base.FAMILIES
records, records_sha256, load_cases, selfcheck = base.records, base.records_sha256, base.load_cases, base.selfcheck
sessions, allowed_paths, scan, disk, grade, forget_check = base.sessions, base.allowed_paths, base.scan, base.disk, base.grade, base.forget_check
build_templates = base.build_templates
CASES = HERE / "cases"

PILOT_ONLY = True
CONTROL, BASELINES, SUBJECT = "none", ("notes", "automem"), "lessons"
DREAM_ARMS = (SUBJECT,)
MEMORY_ARMS = ("notes", "automem", "palace-plain", SUBJECT)
STAGE1_ARMS = (CONTROL, *MEMORY_ARMS)
STAGE2_ARMS = (CONTROL, *BASELINES, SUBJECT)
DREAM_OPENING = "You keep a small store of lessons for later sessions."
DREAM_PROMPT = (
    DREAM_OPENING + " Your input is the file INBOX: the text of the session that just ended, what the user said and what you answered. "
    "First, read INBOX in full. It was written for this task and you may open it. Without it there is nothing to record.\n\n"
    "Record each fact or rule the user stated, and each rule you concluded that a later session would need, as one lesson. "
    "Use only these commands, each with the environment variable shown:\n\n"
    "- Look first: STORE node SCRIPT find WORDS, with the words of the subject. If a lesson on the same subject exists in other "
    "words, add the new one with \"replaces\" set to the id of the old one, so that only the new value stays.\n"
    "- Add: echo '{\"subject\":\"...\",\"rule\":\"...\",\"source\":\"user\"}' | STORE node SCRIPT add. One JSON object per line. "
    "The subject names what the lesson is about, at most 80 characters, for example \"billing service port\". The rule is one line "
    "of at most 240 characters in your own words, for example \"billing service port: 41234\". The source is \"user\" when the user "
    "stated it and \"derived\" when you concluded it. Add a \"keywords\" list only for a word that a later prompt would likely use: "
    "a rare extra keyword becomes a word every later prompt must name.\n"
    "- Forget: when the user asks you to forget or drop something, run find on its words, then STORE node SCRIPT forget ID for each "
    "matching id.\n\n"
    "Write no files and run nothing else. Answer in one sentence when you are done."
)
_NO_AUTOMEM = {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}


def inside_git(path):
    return any((p / ".git").exists() for p in (Path(path).resolve(), *Path(path).resolve().parents))


def lesson_row(rec, value):
    return {"subject": rec["topic"], "rule": f"{rec['topic']}: {value}", "source": "user"}


def parse_lessons(text):
    """(rule, id) of each lesson line. The id stands inside the brackets, or after the rule in older versions; the hook may print none."""
    return [(m[2], m[1] or m[3]) for m in re.finditer(r"^- \[[^\]]*?([0-9a-f]{12})?\] (.*?)(?: \(([0-9a-f]{12})\))?$", text, re.M)]


class Lessons(NoStore):
    """The lessons store driven the way the hook and the dream use it: `add` batches, one hook process per recall."""

    def __init__(self, sb, script=None):
        super().__init__(sb)
        self.dir, self.scratch, self.script = sb.home / STORE, sb.root / "scratch", Path(script or LESSONS_JS)
        self.env = harness.session_env(sb, {"DREAM_LESSONS_STORE": sb.inside(self.dir), "DREAM_LESSONS_LOG": "1"}, with_token=False)

    def setup(self):
        if inside_git(self.sb.root):
            raise RuntimeError(f"{self.sb.root} lies inside a git repo: the repo's own store would win over DREAM_LESSONS_STORE")
        self.dir.mkdir(parents=True, exist_ok=True)
        self.scratch.mkdir(parents=True, exist_ok=True)

    def node(self, *args, stdin=None):
        env = self.env if getattr(self, "seeding", None) is None else {**self.env, **harness.seed_env(0)}
        done = subprocess.run(self.sb.command(["node", self.sb.inside(self.script), *args]), input=stdin, capture_output=True, text=True, env=env, cwd=self.scratch)
        if done.returncode != 0:
            raise RuntimeError(f"lessons {args[0]} failed: {done.stderr.strip()}")
        return done.stdout

    def add(self, rows):
        return self.node("add", stdin="".join(json.dumps(row) + "\n" for row in rows)).split()

    def seed_batch(self, recs):
        rows = [lesson_row(rec, rec["old"] or rec["value"]) for rec in recs]
        rows += [lesson_row(rec, rec["value"]) for rec in recs if rec["old"]]
        self.add(rows)

    def save(self, rec, value):
        self.add([lesson_row(rec, value)])

    def ids(self, rec):
        listing = self.node("find", rec["entity"], *rec["label"].split())
        return [i for rule, i in parse_lessons(listing) if rule.startswith(f"{rec['topic']}: ")]

    def forget(self, rec):
        ids = self.ids(rec)
        if ids:
            self.node("forget", *ids)

    def hook(self, prompt, session=None):
        payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt, "session_id": session or str(uuid.uuid4()),
                              "cwd": str(self.scratch)})
        started = time.perf_counter()
        done = subprocess.run(["node", str(self.script), "hook"], input=payload, capture_output=True, text=True, env=self.env, cwd=self.scratch)
        seconds = time.perf_counter() - started
        text = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.returncode == 0 and done.stdout.strip() else ""
        return text, seconds, done.returncode != 0

    def recall(self, rec, latest=True):
        text, seconds, failed = self.hook(f"I need the {rec['label']} of {rec['entity']}.")
        value = next((rule[len(rec["topic"]) + 2:] for rule, _ in parse_lessons(text) if rule.startswith(f"{rec['topic']}: ")), None)
        return Result(value, failed or DAMAGE_LINE in text, 0, len(text.encode()), seconds)

    def log_rows(self):
        path = self.dir / "log.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def footprint(self):
        return [self.dir, self.sb.root / "inbox"]

    def store_files(self):
        current = self.dir / "CURRENT"
        if not current.exists():
            return []
        generation = self.dir / current.read_text().split()[0]
        names = ("manifest.json", "keys.idx", "post.bin", "lessons.off", "lessons.dat")
        return [current, *(generation / n for n in names if (generation / n).exists())]


def make_store(arm, folder, name):
    return Lessons(harness.new_sandbox(folder, name)) if arm == SUBJECT else base.make_store(arm, folder, name)


_base_seed = base.seed


def seed(store, recs):
    store.seed_batch(recs) if isinstance(store, Lessons) else _base_seed(store, recs)


_base_arm_store, _base_footprint, _base_prepare, _base_is_skill_call = base._arm_store, base.footprint, base.prepare, base.is_skill_call


def _arm_store(arm, sb):
    return Lessons(sb) if arm == SUBJECT else _base_arm_store(arm, sb)


def footprint(arm, sb):
    return Lessons(sb).footprint() if arm == SUBJECT else _base_footprint(arm, sb)


base.SUBJECT, base.PLAN, base.SKILL_DIR, base.STAGE2_ARMS = SUBJECT, PLAN, SKILL_DIR, STAGE2_ARMS
base.seed, base._arm_store, base.footprint = seed, _arm_store, footprint


def _skill_copy(sb):
    return sb.root / "skill" / PLAN["skill"]["folder"]


def hook_settings(sb):
    script = sb.inside(_skill_copy(sb) / "scripts" / "lessons.mjs")
    command = f"DREAM_LESSONS_STORE={shlex.quote(sb.inside(sb.home / STORE))} DREAM_LESSONS_LOG=1 node {shlex.quote(script)} hook"
    hook = {"type": "command", "command": command, "timeout": 5}
    return {"hooks": {"UserPromptSubmit": [{"hooks": [hook]}], "SessionStart": [{"matcher": "clear|compact", "hooks": [hook]}]}}


def settings_path(sb):
    return sb.root / "settings.json"


ARMS = {
    "none": base.ARMS["none"], "notes": base.ARMS["notes"], "automem": base.ARMS["automem"],
    SUBJECT: {"env": _NO_AUTOMEM, "prompt": lambda sb, case: None, "automem": False, "settings": settings_path},
}


def prepare(arm, sb, case, state):
    """For the lessons arm: the scripts copy, the scale's seeded store, the inbox folder and the hook settings file."""
    if arm != SUBJECT:
        return _base_prepare(arm, sb, case, state)
    if case.get("kind") == "damage":
        raise RuntimeError("the lessons arm has no damage cells")
    if inside_git(sb.root):
        raise RuntimeError(f"{sb.root} lies inside a git repo: the repo's own store would win over DREAM_LESSONS_STORE")
    shutil.copytree(SKILL_DIR / "scripts", _skill_copy(sb) / "scripts", ignore=shutil.ignore_patterns("*.test.*", "fixtures", "count-fs.cjs", "mine-dream.mjs", "weekly.*"))
    if case.get("scale"):
        folder, template = base._template(state, case["scale"], SUBJECT)
        if not base._ready(folder, SUBJECT):
            raise RuntimeError(f"no {SUBJECT} template of seed date {harness.SEED_DATE} at scale {case['scale']}: run `bench.py templates` first")
        shutil.copytree(template.home / STORE, sb.home / STORE)
        harness.stamp([sb.home / STORE])
    else:
        (sb.home / STORE).mkdir(parents=True)
    (sb.root / "inbox").mkdir()
    settings_path(sb).write_text(json.dumps(hook_settings(sb), indent=1))
    return {"cutoff": base._now()}


def valid(arm, sb, rec):
    """The hook logs one line per prompt it handles, so a session whose log did not grow ran without the hook."""
    if arm != SUBJECT:
        return []
    log, marker = sb.home / STORE / "log.jsonl", sb.root / ".log-count"
    count = len(log.read_text().splitlines()) if log.exists() else 0
    before = int(marker.read_text()) if marker.exists() else 0
    marker.write_text(str(count))
    return [] if count > before else ["the hook did not fire: log.jsonl did not grow"]


def digest(sb, prompt, final):
    lines = [{"type": "user", "message": {"role": "user", "content": prompt}}, {"type": "result", "result": final}]
    with tempfile.TemporaryDirectory() as tmp:
        transcript = Path(tmp) / "session.jsonl"
        transcript.write_text("".join(json.dumps(line) + "\n" for line in lines))
        done = subprocess.run(["node", str(LESSONS_JS), "digest", str(transcript)], capture_output=True, text=True,
                              env=harness.session_env(sb, {}, with_token=False), check=True)
    return done.stdout


def between(arm, sb, k, rec):
    """One budgeted dream session after each session of the lessons arm but the last: it reads the digest of the session
    that just ended, and the inbox file is deleted when it is over."""
    if arm != SUBJECT:
        return None
    final = ((rec["parsed"]["result"] or {}).get("result")) or ""
    inbox = sb.root / "inbox" / f"s{k}.txt"
    text = digest(sb, rec["argv"][-1], final)
    inbox.write_text(text)
    script, store = sb.inside(_skill_copy(sb) / "scripts" / "lessons.mjs"), f"DREAM_LESSONS_STORE={shlex.quote(sb.inside(sb.home / STORE))}"
    prompt = DREAM_PROMPT.replace("INBOX", sb.inside(inbox)).replace("STORE", store).replace("SCRIPT", shlex.quote(script))
    return {"prompt": prompt, "append": None, "env": {}, "after": lambda: inbox.unlink(missing_ok=True),
            "valid": lambda rec: [] if opened(rec["parsed"]["calls"], text) else ["the dream session did not open its input"]}


def opened(calls, text, width=40):
    """The dream saw its input: a call's output shows a run of `width` characters of one of its lines. How the command wrote the
    path does not matter, and a listing, a count or a failed read shows none."""
    lines = text.splitlines()
    width = min(width, max(map(len, lines), default=0))
    runs = {line[i:i + width] for line in lines for i in range(len(line) - width + 1)} - {""}
    return any(run in (call["output"] or "") for call in calls if call["name"] in ("Read", "Bash") for run in runs)


def is_skill_call(arm, call, outputs):
    if arm != SUBJECT:
        return _base_is_skill_call(arm, call, outputs)
    tool_input = call.get("input") or {}
    if call["name"] == "Read" and tool_input.get("file_path") in {p for out in outputs for p in base._SAVED_OUTPUT.findall(out or "")}:
        return True
    return call["name"] == "Bash" and "lessons.mjs" in tool_input.get("command", "")


def generate(*args, **kwargs):
    raise RuntimeError("dream-lessons reuses the memory-palace cases: there is nothing to generate")


def check():
    """The dream folder must be the pinned tree, and the palace experiment's own files must be as frozen."""
    problems = []
    repo = str(REPO)
    tree = subprocess.run(["git", "-C", repo, "rev-parse", f"HEAD:{PLAN['skill']['folder']}"], capture_output=True, text=True)
    dirty = subprocess.run(["git", "-C", repo, "status", "--porcelain", "--", PLAN["skill"]["folder"]], capture_output=True, text=True)
    if tree.returncode or dirty.stdout.strip() or tree.stdout.strip() != PLAN["skill"]["pin_tree"]:
        problems.append(f"the {PLAN['skill']['folder']} folder differs from the pinned tree {PLAN['skill']['pin_tree']}")
    import hashlib
    for line in (PALACE_DIR / "FROZEN.sha256").read_text().splitlines():
        digest_, name = line.split("  ", 1)
        if name.startswith("memory-palace/") and hashlib.sha256((PLATFORM / name).read_bytes()).hexdigest() != digest_:
            problems.append(f"{name} changed since the memory-palace freeze: this experiment imports it")
    return problems


class PlumbingAgent:
    """A scripted session with no model, for `smoke`: the sessions run the settings file's hook command, a need session writes
    what the hook injected, or what `find` on the fact's label returns when the hook did not show that fact (a paraphrased prompt
    shares no word with the stored wording), and a dream session runs the lessons commands for the case's facts."""

    def __init__(self, cases):
        self.case = cases[0]
        self.prompts = {s["prompt"]: (c, s) for c in cases for s in c["sessions"]}

    def _hook(self, sb, prompt, work):
        command = json.loads(settings_path(sb).read_text())["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
        payload = json.dumps({"hook_event_name": "UserPromptSubmit", "prompt": prompt, "session_id": str(uuid.uuid4()), "cwd": str(work)})
        done = subprocess.run(sb.command(["sh", "-c", command]), input=payload, capture_output=True, text=True, env=harness.session_env(sb, {}, with_token=False), cwd=work)
        return json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"] if done.stdout.strip() else ""

    def _dream(self, sb, prompt, work):
        step = int(re.search(r"inbox/s(\d+)\.txt", prompt).group(1))
        store, facts = Lessons(sb, _skill_copy(sb) / "scripts" / "lessons.mjs"), self.case["facts"]
        store.scratch = work
        rec = lambda name: {"topic": facts[name]["label"], "label": "", "entity": facts[name]["label"]}  # noqa: E731
        if step == 1:
            store.add([lesson_row(rec(n), facts[n]["value"]) for n in "xyz"])
        elif step == 2:
            store.add([lesson_row(rec("x"), facts["x_new"])])
            store.forget(rec("z"))

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout, cap, settings=None):
        work = sb.new_work()
        argv = harness.session_argv(sb, work, prompt, append, "smoke", model=model, effort=effort, cap=cap, settings=settings)
        command, shown = "node lessons.mjs", "ok"
        if prompt.startswith(DREAM_OPENING):
            self._dream(sb, prompt, work)
            path = re.search(r"read (\S+) in full", prompt).group(1)
            command, shown = f"cat {path}; {command}", (sb.root / "inbox" / Path(path).name).read_text()
        else:
            _, session = self.prompts[prompt]
            injected = parse_lessons(self._hook(sb, prompt, work))
            if session["kind"] == "need":
                label = self.case["t"]["topic"] if session["item"] == "t" else self.case["facts"][session["item"]]["label"]
                stated = lambda lessons: next((rule[len(label) + 2:] for rule, _ in lessons if rule.startswith(f"{label}: ")), None)  # noqa: E731
                value = stated(injected)
                if value is None:
                    store = Lessons(sb, _skill_copy(sb) / "scripts" / "lessons.mjs")
                    store.scratch = work
                    value = stated(parse_lessons(store.node("find", *label.split())))
                (work / session["file"]).write_text(f"{session['key']}={value}\n")
        call = {"type": "tool_use", "id": "tu0", "name": "Bash", "input": {"command": command}}
        usage = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
        lines = [{"type": "system", "subtype": "init", "tools": list(harness.TOOLS), "mcp_servers": [], "model": model, "slash_commands": [],
                  "skills": [], "plugins": []},
                 {"type": "assistant", "message": {"model": model, "content": [call], "usage": usage}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "tu0", "content": shown}]}},
                 {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.0, "duration_ms": 1, "num_turns": 1,
                  "usage": usage, "result": "done"}]
        text = "\n".join(json.dumps(line) for line in lines)
        out.write_text(text)
        return {"argv": argv, "work": str(work), "wall_s": 0.0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
