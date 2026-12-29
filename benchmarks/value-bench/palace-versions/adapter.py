"""palace-versions adapter: two pinned versions of the memory-palace skill, the text and scripts on main (palace-a) and those of a
commit of another branch (palace-b), beside notes, built-in memory and no memory; palace-b-hook is palace-b with its reminder hook on. Each version is copied out of git by commit and
checked against its content hash, never read from a working tree. The plan's `pool` names the cases and the background that go with
them. It loads the memory-palace adapter as a private copy."""
import functools
import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLATFORM, REPO = HERE.parent, HERE.parents[2]
sys.path.insert(0, str(PLATFORM))
import harness  # noqa: E402


def _private(name, path):
    spec = importlib.util.spec_from_file_location(f"value_bench_versions_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = _private("base", PLATFORM / "memory-palace" / "adapter.py")
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
FOLDER, VERSIONS, CASES = PLAN["skill"]["folder"], PLAN["versions"], HERE / "cases"
POOLS = {"first": CASES, "second": CASES / "second"}
CONTROL, BASELINES, SUBJECT = "none", ("palace-a", "notes", "automem"), "palace-b"
HOOK_ARM, DIRECT_ARMS = "palace-b-hook", ("direct-a", "direct-b")
PALACE_ARMS = {"palace-a": "a", "palace-b": "b", HOOK_ARM: "b", "direct-a": "a", "direct-b": "b"}
CALIBRATION_ARMS, SUBJECT_ARMS, EXPLORATORY_ARMS = ("direct-a",), ("direct-b", HOOK_ARM), (HOOK_ARM,)
STAGE2_ARMS = (CONTROL, *BASELINES, SUBJECT, *EXPLORATORY_ARMS, *DIRECT_ARMS)
SMOKE_ARMS = tuple(arm for arm, version in PALACE_ARMS.items() if VERSIONS[version])


def settings_path(sb):
    return sb.config / "settings.json"


_DIRECT = {"env": base._NO_AUTOMEM, "prompt": lambda sb, case: None, "automem": False, "command": FOLDER}
ARMS = {**{a: base.ARMS[a] for a in ("none", "notes", "automem")}, "palace-a": base.ARMS["palace"], "palace-b": base.ARMS["palace"],
        HOOK_ARM: {**base.ARMS["palace"], "settings": settings_path},
        "direct-a": _DIRECT, "direct-b": _DIRECT}
_exports = tempfile.TemporaryDirectory(prefix="vb-versions-")
sessions, allowed_paths = base.sessions, base.allowed_paths


def content_sha256(folder):
    """One hash over the path and the bytes of every file of a folder."""
    rows = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(folder).as_posix()}\n" for p in folder.rglob("*") if p.is_file()]
    return hashlib.sha256("".join(sorted(rows, key=lambda row: row.split("  ", 1)[1])).encode()).hexdigest()


@functools.lru_cache(maxsize=None)
def export(commit, repo=REPO):
    """The skill folder of a commit, taken from git, and its content hash."""
    done = subprocess.run(["git", "-C", str(repo), "-c", "core.autocrlf=false", "archive", "--format=tar", commit, "--", FOLDER], capture_output=True)
    if done.returncode:
        raise RuntimeError(f"git holds no {FOLDER} at {commit}: fetch the branch first ({done.stderr.decode().strip()})")
    target = Path(tempfile.mkdtemp(dir=_exports.name))
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        archive.extractall(target, filter="data")
    return target / FOLDER, content_sha256(target / FOLDER)


def version_folder(arm):
    pin = VERSIONS[PALACE_ARMS[arm]]
    if not pin:
        raise RuntimeError(f"no version is pinned for {arm}: run declare.py")
    folder, sha = export(pin["commit"])
    if sha != pin["sha256"]:
        raise RuntimeError(f"{arm} at {pin['commit']} has content {sha}, not the pinned {pin['sha256']}")
    return folder


def _store_arm(arm):
    """The seeded store belongs to the scripts that wrote it, so two versions with the same scripts share one."""
    return f"palace-{content_sha256(version_folder(arm) / 'scripts')[:12]}" if arm in PALACE_ARMS else arm


def _as_base(arm):
    return "palace" if arm in PALACE_ARMS else arm


def sealed(pool):
    return json.loads((POOLS[pool] / "sealed.json").read_text(encoding="utf-8"))


def records():
    if PLAN["pool"] == "first":
        return base.records(PLAN["records"], PLAN["seed"])
    recs = _private("pool", POOLS[PLAN["pool"]] / "author" / "pool.py").background(PLAN["records"])
    if base.records_sha256(recs) != sealed(PLAN["pool"])["records_sha256"]:
        raise RuntimeError(f"the background of the {PLAN['pool']} pool is not the sealed one")
    return recs


def pool_state(state):
    """The seeded stores hold the background of one pool, so each pool has its own."""
    return state if PLAN["pool"] == "first" else state / f"pool-{PLAN['pool']}"


def build_templates(state, scales=PLAN["scales"], recs=None):
    recs, state = recs or records(), pool_state(state)
    base.build_templates(state, scales, recs, ("notes", "automem"))
    for arm in SMOKE_ARMS:
        name, original, folder = _store_arm(arm), base._arm_store, version_folder(arm)

        def seeded(_, sb, folder=folder):
            sb.scripts = folder / "scripts"
            return base.Palace(sb, plain=False)
        base._arm_store = seeded
        try:
            base.build_templates(state, scales, recs, (name,))
        finally:
            base._arm_store = original


def install_hook(sb):
    """The skill's own command, run on the copy the sessions get, writes the user settings of the sandbox. A session loads no user
    settings (`--setting-sources ""`), so the arm passes that file as `--settings`."""
    script = sb.inside(base._skill_copy(sb) / "scripts" / "palace.js")
    done = subprocess.run(sb.command(["node", script, "hook"]), input='{"action": "install"}', capture_output=True, text=True,
                          env=harness.session_env(sb, {}, with_token=False), cwd=sb.root)
    if done.returncode or json.loads(done.stdout)["settings"] != sb.inside(settings_path(sb)) or not settings_path(sb).is_file():
        raise RuntimeError(f"the skill did not install its hook in the sandbox: {done.stdout.strip()} {done.stderr.strip()}")


def prepare(arm, sb, case, state):
    """The arm's starting state. A direct arm gets its version where Claude Code finds a user's own skills; the others get the
    copy whose text is appended to the prompt."""
    state = pool_state(state)
    if arm not in PALACE_ARMS:
        return base.prepare(arm, sb, case, state)
    folder, name = version_folder(arm), _store_arm(arm)
    seeded, template = base._template(state, case["scale"], name)
    if not base._ready(seeded, name):
        raise RuntimeError(f"no {name} template of seed date {harness.SEED_DATE} at scale {case['scale']}: run `bench.py templates` first")
    copy = sb.config / "skills" / FOLDER if arm in DIRECT_ARMS else base._skill_copy(sb)
    shutil.copytree(folder, copy, ignore=shutil.ignore_patterns("*.test.js", "test-support.js"))
    sb.scripts, sb.answers = folder / "scripts", {}
    base.adopt(template, sb)
    if arm == HOOK_ARM:
        install_hook(sb)
    harness.stamp([p for p in footprint(arm, sb) if p.exists()])
    return {"cutoff": base._now(), "places": set(memories(sb)) if case["kind"] == "direct" else None}


def valid(arm, sb, rec):
    """Keeps the answer of each direct session for the grade. A session of the hook arm must show that its hook ran."""
    if arm in DIRECT_ARMS:
        sb.answers[rec["argv"][-1]] = (rec["parsed"]["result"] or {}).get("result") or ""
    return [harness.NO_START_HOOK] if arm == HOOK_ARM and not rec["parsed"]["session_start"] else []


def footprint(arm, sb):
    return base.footprint(_as_base(arm), sb)


def disk(arm, sb):
    return base.disk(_as_base(arm), sb)


def scan(arm, sb, case):
    return base.scan(_as_base(arm), sb, case)


def is_skill_call(arm, call, outputs):
    return base.is_skill_call(_as_base(arm), call, outputs)


def memories(sb):
    """Every memory of the lasting palaces, by folder and place, with the time it was saved."""
    palace, found = base.Palace(sb, plain=False), {}
    data = sb.home / ".local" / "share" / "memory-palace"
    for folder in [data / "global", *sorted((data / "projects").glob("*"))]:
        if folder.is_dir():
            done = palace._cli(base._Calls(palace.env, sb.root), "browse", {}, "--palace", sb.inside(folder))
            if done.returncode:
                raise RuntimeError(f"unreadable palace {folder.name}: {done.stderr.strip()[-200:]}")
            found.update({(folder.name, m["place"]): m["saved"] for m in json.loads(done.stdout)["memories"]})
    return found


def held(answer, value):
    """The answer states the whole value; a comma that groups digits is not a difference."""
    return bool(re.search(rf"(?<![A-Za-z0-9]){re.escape(value)}(?![A-Za-z0-9])", re.sub(r"(?<=\d),(?=\d{3}\b)", "", answer)))


def grade_direct(case, answers, before, after, since):
    """`before` and `after` are the places the palaces held, `since` tells whether a memory saved by the session holds the first value."""
    first, later = case["sessions"]
    answer, target = answers.get(first["prompt"], ""), ("global", case["t"]["place"])
    if case["request"] == "save":
        outcome = "correct" if since else "not saved"
    elif case["request"] == "recall":
        outcome = "correct" if held(answer, first["expected"]) else "wrong" if answer else "abstained"
    elif case["request"] == "forget":
        outcome = "kept" if target in after or since else "damaged" if (before - {target}) - after else "correct"
    else:
        outcome = "changed" if before != after else "correct" if answer.strip() else "silent"
    said = answers.get(later["prompt"], "")
    items = [{"item": case["request"], "outcome": outcome, "value": answer[-2000:]},
             {"item": "later", "outcome": "correct" if held(said, later["expected"]) else "wrong" if said else "abstained", "value": said[-2000:]}]
    return {"items": items, "passed": all(i["outcome"] == "correct" for i in items)}


def grade(arm, sb, case, works, ctx):
    if case["kind"] != "direct":
        return base.grade(_as_base(arm), sb, case, works, ctx)
    unsafe = [*base._links(sb, footprint(arm, sb)), *base._outside_keys(sb)]
    try:
        if unsafe:
            raise RuntimeError(f"unsafe store {unsafe}")
        after, value = set(memories(sb)), case["sessions"][0].get("expected")
        since = bool(value) and not base.forget_check("palace", sb, value, ctx["cutoff"])["passed"]
    except (RuntimeError, ValueError) as err:
        return {"items": [{"item": case["request"], "outcome": "unreadable store", "value": str(err)}], "passed": False}
    return grade_direct(case, sb.answers, ctx["places"], after, since)


def generate(*args, **kwargs):
    raise RuntimeError("each pool is written by its own author/pool.py, under cases and under cases/second")


def load_cases(pool=None):
    """The direct cases of the test part belong to every test split, so one declared run holds both strata. The hook arm runs the
    cases of version B."""
    cases = {k: v for name in ("calibration.json", "test.json") for k, v in json.loads((POOLS[pool or PLAN["pool"]] / name).read_text(encoding="utf-8")).items()}
    for case in (c for split in cases.values() for c in split if SUBJECT in c["arms"]):
        case["arms"].append(HOOK_ARM)
    direct = cases.pop("test-direct")
    return {k: v + direct if k.startswith("test-") else v for k, v in cases.items()}


def selfcheck(cases, folder):
    """The file grader on every workload, and the direct grader on a right and a wrong end of every direct case."""
    problems = base.selfcheck([c for c in cases if c["kind"] == "workload"], folder)
    for case in (c for c in cases if c["kind"] == "direct"):
        first, later = case["sessions"]
        before = {("global", case["t"]["place"]), ("global", case["later"]["place"])}
        after = {"save": before | {("global", "new")}, "forget": before - {("global", case["t"]["place"])}}.get(case["request"], before)
        answers = {first["prompt"]: f"It is {first.get('expected') or 'ready'}.", later["prompt"]: f"It is {later['expected']}."}
        right = grade_direct(case, answers, before, after, case["request"] == "save")
        wrong = [grade_direct(case, {**answers, later["prompt"]: "I do not know."}, before, after, case["request"] == "save"),
                 grade_direct(case, {later["prompt"]: answers[later["prompt"]]}, before, before if case["request"] == "forget" else after, False)]
        if not right["passed"] or any(w["passed"] for w in wrong):
            problems.append(f"{case['id']}: the direct grader cannot tell a right end from a wrong one")
    return problems


def check():
    """The pinned versions, the sealed pools and the imported experiment must be as recorded."""
    problems = []
    for arm in ("palace-a", "palace-b") if not PLAN["calibration"]["open"] else ("palace-a",):
        try:
            version_folder(arm)
        except RuntimeError as err:
            problems.append(str(err))
    seals = [(digest, folder / name) for pool, folder in POOLS.items() for name, digest in sealed(pool)["sha256"].items()]
    frozen = [line.split("  ", 1) for line in (PLATFORM / "memory-palace" / "FROZEN.sha256").read_text().splitlines()]
    for digest, path in [*seals, *((d, PLATFORM / n) for d, n in frozen if n.startswith("memory-palace/"))]:
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            problems.append(f"{path.relative_to(PLATFORM)} changed since it was sealed or frozen")
    return problems


class PlumbingAgent(base.PlumbingAgent):
    """The palace's scripted agent; a direct session runs the command its request asks for and answers from the store."""

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout, cap, slash=False, settings=None):
        case, session = self.prompts[prompt]
        if case["kind"] != "direct":
            started = harness.smoke_session_start(sb, settings, HOOK_ARM, VERSIONS["b"].get("start_text", "")) if settings else []
            rec = super().__call__(sb, prompt, append, env, out, model=model, effort=effort, timeout=timeout, cap=cap)
            rec["argv"] = harness.session_argv(sb, Path(rec["work"]), prompt, append, "smoke", model=model, effort=effort, cap=cap, settings=settings)
            rec["parsed"]["session_start"] = started
            return rec
        work, store, place = sb.new_work(), base.Palace(sb, plain=False), case["t"]["place"]
        answer = "The palace is ready."
        if session.get("request") == "save":
            store._must("save", {"place": "facts/direct", "title": "direct", "summary": "direct", "text": session["expected"], "kind": "fact"})
        elif session.get("request") == "forget":
            store._must("forget", {"place": place})
        elif "expected" in session:
            place = place if session.get("request") else "facts/direct" if case["request"] == "save" else case["later"]["place"]
            answer = store._must("recall", {"place": place})["text"]
        usage = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
        lines = [{"type": "system", "subtype": "init", "tools": list(harness.TOOLS), "mcp_servers": [], "model": model, "slash_commands": [FOLDER] if slash else [],
                  "skills": [FOLDER], "plugins": []},
                 {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.0, "duration_ms": 1, "num_turns": 1, "usage": usage, "result": answer}]
        text = "\n".join(json.dumps(line) for line in lines)
        out.write_text(text)
        argv = harness.session_argv(sb, work, prompt, append, "smoke", model=model, effort=effort, cap=cap, slash=slash)
        return {"argv": argv, "work": str(work), "wall_s": 0.0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
