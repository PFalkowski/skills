"""dream-versions adapter: two pinned versions of the dream's lessons store, the scripts on main (lessons-a) and those of a commit of
another branch (lessons-b), beside notes, built-in memory and no memory. The pool, the pinning and the seal come from palace-versions,
the arms from dream-lessons; both are loaded as private copies and never edited."""
import functools
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLATFORM = HERE.parent
sys.path.insert(0, str(PLATFORM))
import harness  # noqa: E402


def _private(folder):
    spec = importlib.util.spec_from_file_location(f"value_bench_dream_versions_{folder.replace('-', '_')}", PLATFORM / folder / "adapter.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
VERSIONS, VERSION_ARMS = PLAN["versions"], {"lessons-a": "a", "lessons-b": "b"}
pool, plain = _private("palace-versions"), _private("dream-lessons")
pool.PLAN, pool.FOLDER, pool.VERSIONS, pool.PALACE_ARMS = PLAN, PLAN["skill"]["folder"], VERSIONS, {**pool.PALACE_ARMS, **VERSION_ARMS}
CONTROL, BASELINES, SUBJECT = "none", ("lessons-a", "notes", "automem"), "lessons-b"
DREAM_ARMS, DIRECT_ARMS, STAGE2_ARMS = tuple(VERSION_ARMS), (), (CONTROL, *BASELINES, SUBJECT)
SMOKE_ARMS = tuple(arm for arm, version in VERSION_ARMS.items() if VERSIONS[version])
PALACE_ARMS = {}  # read by the shared declare.py: here every arm has its own price
ARMS = {arm: plain.ARMS[plain.SUBJECT if arm in VERSION_ARMS else arm] for arm in STAGE2_ARMS}
REPO, CASES, POOLS, export, records = pool.REPO, pool.CASES, pool.POOLS, pool.export, pool.records
sessions, allowed_paths, selfcheck = plain.sessions, plain.allowed_paths, plain.selfcheck


@functools.lru_cache(maxsize=None)
def lessons(arm):
    """The dream-lessons adapter over the scripts of one version. Its arm is named after their content, and so is its seeded store."""
    scripts, module = pool.version_folder(arm), _private("dream-lessons")
    module.SUBJECT = f"lessons-{VERSIONS[VERSION_ARMS[arm]]['sha256'][:12]}"
    module.SKILL_DIR, module.LESSONS_JS = scripts.parent, scripts / "lessons.mjs"
    return module


def _call(name, arm, *args):
    module = lessons(arm) if arm in VERSION_ARMS else plain
    return getattr(module, name)(module.SUBJECT if arm in VERSION_ARMS else arm, *args)


between, disk, footprint, is_skill_call, scan = (functools.partial(_call, name) for name in ("between", "disk", "footprint", "is_skill_call", "scan"))


def build_templates(state, scales=PLAN["scales"], recs=None):
    recs, state = recs or records(), pool.pool_state(state)
    plain.build_templates(state, scales, recs, ("notes", "automem"))
    for arm in SMOKE_ARMS:
        lessons(arm).build_templates(state, scales, recs, (lessons(arm).SUBJECT,))


def _hook_output(sb):
    return sb.root / "hook" / "out"


def with_start(settings):
    """The hook also runs when a new session starts. Every session of a run is one, and the matcher of dream-lessons leaves it out."""
    start = settings["hooks"]["SessionStart"][0]
    return {"hooks": {**settings["hooks"], "SessionStart": [{**start, "matcher": f"startup|{start['matcher']}"}]}}


def prepare(arm, sb, case, state):
    """The arm's starting state, with the hook registered for a normal session start too. In a lessons arm every run of the prompt hook also leaves its output, empty or not, for `valid`."""
    context = _call("prepare", arm, sb, case, pool.pool_state(state))
    if arm in VERSION_ARMS:
        sb.arm, sb.version, sb.injected, path = arm, lessons(arm), {}, plain.settings_path(sb)
        _hook_output(sb).parent.mkdir()
        settings = with_start(json.loads(path.read_text()))
        hook = settings["hooks"]["UserPromptSubmit"][0]["hooks"][0]
        hook["command"] = f"out=$({hook['command']}); code=$?; printf '\\036%s' \"$out\" >> {sb.inside(_hook_output(sb))}; printf '%s' \"$out\"; exit $code"
        path.write_text(json.dumps(settings, indent=1))
    return context


def injected_text(output):
    try:
        return json.loads(output)["hookSpecificOutput"]["additionalContext"]
    except (ValueError, KeyError, TypeError):
        return output


def valid(arm, sb, rec):
    """Takes the hook's output away before the graders look for stray facts, and keeps its text by prompt for `grade`."""
    if arm not in VERSION_ARMS:
        return []
    path = _hook_output(sb)
    runs = path.read_text(encoding="utf-8").split("\x1e")[1:] if path.exists() else []
    path.unlink(missing_ok=True)
    sb.injected[rec["argv"][-1]] = "\n".join(filter(None, map(injected_text, runs)))
    return ([] if runs else ["the hook did not fire: it left no output"]) + ([] if rec["parsed"]["session_start"] else [harness.NO_START_HOOK])


def injection(session, text):
    """What the hook showed on one prompt. It helps when it holds the value that prompt needs; a lesson is a line that starts with a dash."""
    value, stale = session.get("expected"), session.get("stale")
    shown = [line for line in text.splitlines() if line.startswith("- ")]
    has = lambda part, wanted: bool(wanted) and pool.held(part, wanted)  # noqa: E731
    return {"kind": session["kind"], "item": session.get("item"), "injected": bool(text), "helps": has(text, value), "replaced_value": has(text, stale),
            "lessons": len(shown), "lessons_that_help": sum(has(line, value) for line in shown), "bytes": len(text.encode())}


def grade(arm, sb, case, works, ctx):
    result = _call("grade", arm, sb, case, works, ctx)
    if arm in VERSION_ARMS:
        result["injections"] = [injection(s, sb.injected[s["prompt"]]) for s in case["sessions"] if s["prompt"] in sb.injected]
    return result


def generate(*args, **kwargs):
    raise RuntimeError("the pool is the one of palace-versions: there is nothing to generate")


def load_cases(name=None):
    """The workloads of the palace-versions pool this folder's plan names, with the two lessons arms in the place of the two palace arms."""
    names = {"palace-a": "lessons-a", "palace-b": "lessons-b"}
    return {split: [{**c, "arms": [names.get(a, a) for a in c["arms"] if names.get(a, a) in ARMS]} for c in cases if c["kind"] == "workload"]
            for split, cases in pool.load_cases(name).items() if split != "dev-direct"}


def check():
    """The pinned versions, the sealed pools, and the files of other experiments this one runs on must be as recorded."""
    return pool.check() + [f"{name} changed since this experiment recorded it" for name, digest in PLAN["imports"].items()
                           if hashlib.sha256((PLATFORM / name).read_bytes()).hexdigest() != digest]


class PlumbingAgent:
    """The scripted agent of dream-lessons, over the version the sandbox holds. A paraphrased prompt may rightly inject nothing, so each
    need session also asks the hook in the words the fact is stored under, where every version must show the value. Each session first
    runs the session-start hook, which must show the phrase the version declares, or nothing; a dream session has no hooks."""

    def __init__(self, cases):
        self.cases = cases
        self.needs = {s["prompt"]: (c["t"]["topic"] if s["item"] == "t" else c["facts"][s["item"]]["label"], s["expected"])
                      for c in cases for s in c["sessions"] if s["kind"] == "need"}

    def __call__(self, sb, prompt, *args, settings=None, **kwargs):
        agent, version = sb.version.PlumbingAgent(self.cases), VERSIONS[VERSION_ARMS[sb.arm]]
        started = harness.smoke_session_start(sb, settings, sb.arm, version.get("start_text", "")) if settings else []
        rec = agent(sb, prompt, *args, settings=settings, **kwargs)
        rec["parsed"]["session_start"] = started
        if prompt in self.needs:
            self._probe(agent, sb, Path(rec["work"]), *self.needs[prompt])
        return rec

    def _probe(self, agent, sb, work, subject, value):
        path = _hook_output(sb)
        session_output = path.read_bytes()
        text = agent._hook(sb, f"What is the {subject}?", work)
        path.write_bytes(session_output)
        if not pool.held(text, value):
            raise RuntimeError(f"the prompt hook of {sb.arm} did not show the {subject} when asked for it in its stored words")
