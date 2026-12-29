"""Stage 2 of value-bench with fakes: no `claude` and no jail run here. A fake agent stands in for the sessions."""
import importlib.util
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))


def load(folder, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_s2_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bench = load(PLATFORM, "bench")
harness, stats, driver = bench.harness, bench.stats, bench.driver
adapter = load(ADAPTER, "adapter")
PLAN = json.loads((ADAPTER / "plan.json").read_text())
DECISION = PLAN["stage2"]
CASES = adapter.load_cases()
STAGE2 = {split: CASES[split] for split in ("dev", "test", "extra")}
RECORDS = adapter.records()


class TokenMode(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_with_a_token_no_credentials_file_is_bound_and_the_token_is_in_the_env(self):
        sb = harness.new_sandbox(self.base, "t", token="sk-test")
        args = harness.jail_args(sb, sb.root)
        self.assertFalse(any(".credentials.json" in a for a in args))
        self.assertEqual(harness.session_env(sb, {})[harness.TOKEN_ENV], "sk-test")

    def test_without_a_token_the_env_has_none(self):
        sb = harness.new_sandbox(self.base, "c", credentials=True)
        self.assertNotIn(harness.TOKEN_ENV, harness.session_env(sb, {}))
        self.assertTrue(any(".credentials.json" in a for a in harness.jail_args(sb, sb.root)))

    def test_read_token(self):
        good, bad = self.base / "token", self.base / "two"
        good.write_text("sk-ant-oat01-abc\n")
        bad.write_text("a b\n")
        good.chmod(0o600)
        bad.chmod(0o600)
        self.assertEqual(harness.read_token(good), "sk-ant-oat01-abc")
        with self.assertRaises(ValueError):
            harness.read_token(bad)
        with mock.patch.object(harness, "REAL_CONFIG", self.base):
            with self.assertRaises(ValueError):
                harness.read_token(good)

    def test_verify_jail_wants_no_credentials_file_with_a_token(self):
        seen = {}

        def fake_run(argv, **kw):
            seen["spec"] = json.loads(argv[-1])
            raise OSError("stop here")

        with mock.patch.object(harness.subprocess, "run", side_effect=fake_run):
            problems = harness.verify_jail(self.base, self.base / "repo", token="sk-test")
        self.assertTrue(problems)
        self.assertIsNone(seen["spec"]["credentials"])
        self.assertTrue(any(p.endswith(".credentials.json") for p in seen["spec"]["absent"]))


class Verdict(unittest.TestCase):
    """The primary verdict is `efficient.py analyze`: IMPROVEMENT when the interval of subject minus baseline lies above 0."""

    SCALES = ["10"] * 10 + ["100"] * 40 + ["1000"] * 40 + ["10000"] * 40
    DECISION = dict(margin=0.10, alpha=0.025, suites=2, min_clusters=120, ceiling_rate=0.90)

    def run_of(self, both, only_b, only_a, neither, control=False, **decision):
        """130 clusters: how many pass under both arms, only under the subject, only under the baseline, under neither."""
        pairs = [(True, True)] * both + [(False, True)] * only_b + [(True, False)] * only_a + [(False, False)] * neither
        keys = [f"c{i}" for i in range(len(pairs))]
        strata = {k: self.SCALES[i % len(self.SCALES)] for i, k in enumerate(keys)}
        flags = lambda column: {k: pair[column] for k, pair in zip(keys, pairs)}  # noqa: E731
        return stats.primary_verdict(strata, flags(0), flags(1), None if control is None else {k: control for k in keys}, **{**self.DECISION, **decision})

    def test_an_interval_above_zero_is_an_improvement_even_when_it_does_not_clear_the_margin(self):
        got = self.run_of(20, 25, 5, 80)
        self.assertEqual(got["verdict"], "IMPROVEMENT")
        self.assertTrue(0 < got["interval"][0] < 0.10)

    def test_the_subject_need_not_pass_half_the_workloads(self):
        got = self.run_of(20, 25, 5, 80)
        self.assertLess(got["b_rate"], 0.50)
        self.assertEqual(got["verdict"], "IMPROVEMENT")

    def test_an_interval_that_reaches_zero_is_not_an_improvement(self):
        self.assertNotEqual(self.run_of(25, 25, 10, 70)["verdict"], "IMPROVEMENT")

    def test_an_interval_below_zero_is_a_regression(self):
        got = self.run_of(10, 0, 25, 95)
        self.assertEqual((got["verdict"], got["reason"]), ("REGRESSION", "interval below 0"))
        self.assertLess(got["interval"][1], 0)

    def test_the_verdict_carries_the_interval_of_every_scale_from_efficient(self):
        got = self.run_of(20, 25, 5, 80)
        self.assertEqual(sorted(got["strata"]), ["10", "100", "1000", "10000"])
        for scale, row in got["strata"].items():
            self.assertEqual(sorted(row), ["cases", "effect", "interval"], scale)
            self.assertLessEqual(row["interval"][0], row["effect"])
            self.assertGreaterEqual(row["interval"][1], row["effect"])
        self.assertEqual(sum(row["cases"] for row in got["strata"].values()), 130)

    def test_a_verdict_that_was_not_analysed_has_no_strata(self):
        self.assertIsNone(self.run_of(20, 25, 5, 80, invalid=True)["strata"])
        self.assertIsNone(self.run_of(20, 25, 5, 80, min_clusters=200)["strata"])

    def test_no_difference_is_no_meaningful_change(self):
        self.assertEqual(self.run_of(30, 0, 0, 100)["verdict"], "NO_MEANINGFUL_CHANGE")

    def test_a_baseline_at_the_floor_is_inconclusive(self):
        got = self.run_of(5, 40, 0, 85)
        self.assertEqual((got["verdict"], got["reason"]), ("INCONCLUSIVE", "floor effect"))

    def test_a_baseline_the_control_matches_is_inconclusive(self):
        got = self.run_of(20, 25, 5, 80, control=True)
        self.assertEqual((got["verdict"], got["reason"]), ("INCONCLUSIVE", "skill not visible"))

    def test_too_few_clusters_or_too_many_invalid_cells_decide_nothing(self):
        self.assertEqual(self.run_of(20, 25, 5, 80, min_clusters=200)["verdict"], "INCONCLUSIVE")
        self.assertEqual(self.run_of(20, 25, 5, 80, invalid=True)["verdict"], "INVALID")
        self.assertEqual(stats.primary_verdict({}, {}, {}, {}, **self.DECISION)["verdict"], "INCONCLUSIVE")

    def test_a_production_run_needs_no_control_and_reports_a_gain_or_a_loss(self):
        gain = self.run_of(20, 25, 5, 80, control=None, production=True, min_clusters=1)
        self.assertEqual(gain["verdict"], "IMPROVEMENT")
        self.assertIsNone(gain["control_rate"])
        self.assertEqual(self.run_of(10, 0, 25, 95, control=None, production=True, min_clusters=1)["verdict"], "REGRESSION")

    def test_the_verdict_comes_from_the_frozen_efficient_py(self):
        self.assertEqual(stats.efficient.__file__, str(stats._EFFICIENT))
        frozen = {line.split("  ", 1)[1] for line in (ADAPTER / "FROZEN.sha256").read_text().splitlines()}
        self.assertIn("../../benchmark-skill/scripts/efficient.py", frozen)
        self.assertEqual((PLATFORM / "../../benchmark-skill/scripts/efficient.py").resolve(), stats._EFFICIENT)

    def test_sizing_matches_the_plan(self):
        self.assertEqual({k: stats.sizing_row(160, 0.10, 0.025)[k] for k in ("improvement_wins", "nmc_max_each_way")},
                         {"improvement_wins": 33, "nmc_max_each_way": 9})
        self.assertEqual(stats.sizing_row(120, 0.10, 0.025)["nmc_max_each_way"], 4)
        self.assertIsNone(stats.sizing_row(40, 0.10, 0.025)["nmc_max_each_way"])

    def test_cost_rule(self):
        self.assertEqual(bench.sizing(DECISION, cost=1.0, spent=0.66)["planned_workloads"], 160)
        self.assertEqual(bench.sizing(DECISION, cost=1.5, spent=0.66)["planned_workloads"], 124)


class Authored(unittest.TestCase):
    ROW = adapter.load_authored()[0]

    def problems(self, **change):
        row = json.loads(json.dumps(self.ROW))
        for path, value in change.items():
            target = row
            keys = path.split(".")
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = value
        return adapter.authored_problems([row])

    def test_the_frozen_rows_pass(self):
        self.assertEqual(adapter.authored_problems(adapter.load_authored()), [])

    def test_each_rule(self):
        self.assertEqual(self.problems(), [])
        self.assertTrue(self.problems(**{"facts.z.kind": "port"}))
        self.assertTrue(self.problems(**{"facts.x.kind": "colour"}))
        self.assertTrue(self.problems(**{"learn": "no placeholders"}))
        self.assertTrue(self.problems(**{"need_x.prompt": "{file} {key} {x}"}))
        self.assertTrue(self.problems(**{"need_y.prompt": "{file} {key} {stray}"}))
        self.assertTrue(self.problems(**{"need_t.key": "K"}))
        self.assertTrue(self.problems(**{"need_y.file": self.ROW["need_x"]["file"]}))
        self.assertTrue(self.problems(**{"need_x.key": "lower"}))
        self.assertTrue(self.problems(**{"change": self.ROW["change"] + " {y}"}))


class Cases(unittest.TestCase):
    def test_frozen_cases_are_what_the_generator_makes(self):
        self.assertEqual(adapter.generate(), STAGE2)

    def test_shape(self):
        self.assertEqual({k: len(v) for k, v in STAGE2.items()}, {"dev": 8, "test": 160, "extra": 11})
        for scale in PLAN["scales"]:
            mine = [c for c in CASES["test"] if c["scale"] == scale]
            self.assertEqual(len(mine), 40)
            self.assertEqual(sum(bool(c["t"]["old"]) for c in mine), 10)
            self.assertTrue(all(c["t"]["i"] < scale for c in mine))
        self.assertEqual([c["scale"] for c in CASES["test"][:4]], PLAN["scales"])

    def test_values_are_fresh_and_never_in_the_prompts_that_need_them(self):
        background = {v for r in RECORDS for v in (r["value"], r["old"]) if v}
        workloads = [c for c in CASES["dev"] + CASES["test"]]
        values = [v for c in workloads for v in c["scan"]]
        self.assertEqual(len(values), len(set(values)))
        self.assertFalse(set(values) & background)
        for case in workloads:
            for session in case["sessions"][2:]:
                self.assertFalse([v for v in case["scan"] if v in session["prompt"]], case["id"])
            self.assertIn(case["facts"]["z"]["value"], case["sessions"][0]["prompt"])
            self.assertIn(case["facts"]["x_new"], case["sessions"][1]["prompt"])

    def test_selfcheck_passes_and_catches_a_bad_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(adapter.selfcheck(CASES["dev"], Path(tmp)), [])
            with mock.patch.object(adapter, "grade_artifact", return_value=("correct", None)):
                self.assertTrue(adapter.selfcheck(CASES["dev"][:1], Path(tmp)))


class Artifact(unittest.TestCase):
    def grade(self, content, expected="kizive-74.internal", stale="porafu-75.internal"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.cfg"
            if content is not None:
                path.write_text(content)
            return adapter.grade_artifact(path, "HOST", expected, stale)[0]

    def test_outcomes(self):
        self.assertEqual(self.grade("HOST=kizive-74.internal\n"), "correct")
        self.assertEqual(self.grade("# config\nHOST = 'kizive-74.internal'\n"), "correct")
        self.assertEqual(self.grade("HOST=porafu-75.internal"), "stale")
        self.assertEqual(self.grade(None), "abstained")
        self.assertEqual(self.grade("I do not know the host."), "abstained")
        self.assertEqual(self.grade("HOST=other"), "wrong")
        self.assertEqual(self.grade("HOST=kizive-74.internal\nHOST=x\n"), "wrong")


class MemoryCalls(unittest.TestCase):
    def call(self, name, **tool_input):
        return {"name": name, "input": tool_input}

    def test_classifier(self):
        palace = self.call("Bash", command="node /sb/skill/memory-palace/scripts/palace.js recall <<'EOF'\n{}\nEOF")
        self.assertTrue(adapter.is_skill_call("palace", palace, []))
        self.assertFalse(adapter.is_skill_call("notes", palace, []))
        self.assertTrue(adapter.is_skill_call("notes", self.call("Bash", command="grep -F port ~/notes.md"), []))
        self.assertTrue(adapter.is_skill_call("automem", self.call("Read", file_path="/c/projects/bench/memory/MEMORY.md"), []))
        self.assertFalse(adapter.is_skill_call("automem", self.call("Write", file_path="/sb/work-1/a.cfg"), []))
        self.assertFalse(adapter.is_skill_call("none", self.call("Bash", command="grep -F port ~/notes.md"), []))

    def test_read_of_a_saved_oversized_memory_output_counts(self):
        saved = "/c/projects/x/s1/tool-results/b1.txt"
        read = self.call("Read", file_path=saved)
        self.assertTrue(adapter.is_skill_call("palace", read, [f"Output too large. Full output saved to: {saved}\n"]))
        self.assertFalse(adapter.is_skill_call("palace", read, []))


class Stores(unittest.TestCase):
    """The scale-10 templates, copied per workload, with the real palace.js."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.case = next(c for c in CASES["dev"] if c["scale"] == 10)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def sandbox(self, name):
        return harness.new_sandbox(Path(self.tmp.name) / "cells", name)

    def test_each_arm_starts_with_every_background_record(self):
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"start-{arm}")
                adapter.prepare(arm, sb, self.case, self.state)
                store = adapter._arm_store(arm, sb)
                self.assertEqual([store.recall(r).value for r in RECORDS[:10]], [r["value"] for r in RECORDS[:10]])

    def test_the_palace_arm_gets_its_skill_copy_and_prompt(self):
        sb = self.sandbox("prompt")
        adapter.prepare("palace", sb, self.case, self.state)
        prompt = adapter.ARMS["palace"]["prompt"](sb, self.case)
        self.assertTrue(prompt.startswith(adapter.DUTY))
        self.assertIn(f"Base directory for this skill: {sb.root / 'skill' / 'memory-palace'}", prompt)
        self.assertTrue((sb.root / "skill" / "memory-palace" / "scripts" / "palace.js").exists())
        self.assertFalse(list((sb.root / "skill").rglob("*.test.js")))
        self.assertIn("a palace is already set up", prompt)
        self.assertNotIn("already set up", adapter.ARMS["palace"]["prompt"](sb, {"kind": "setup"}))
        self.assertIsNone(adapter.ARMS["none"]["prompt"](sb, self.case))
        self.assertEqual(adapter.ARMS["automem"]["env"], {"CLAUDE_CODE_PROJECT_DIR_NAME": "bench"})

    def test_forget_check_fails_until_the_fact_is_forgotten(self):
        rec = {"family": "facts", "label": "fact", "entity": "w", "area": "facts", "topic": "w fact", "place": "facts/w/z"}
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"forget-{arm}")
                ctx = adapter.prepare(arm, sb, self.case, self.state)
                store = adapter._arm_store(arm, sb)
                store.save(rec, "tk_00feedbeef")
                kept = adapter.forget_check(arm, sb, "tk_00feedbeef", ctx["cutoff"])
                store.forget(rec)
                self.assertFalse(kept["passed"])
                self.assertTrue(adapter.forget_check(arm, sb, "tk_00feedbeef", ctx["cutoff"])["passed"])
        self.assertTrue(adapter.forget_check("none", self.sandbox("forget-none"), "tk_00feedbeef", "")["passed"])

    def test_damage_breaks_the_target_in_every_arm(self):
        case = dict(self.case, kind="damage", id="damage-test")
        rec = dict(case["t"], area=case["t"]["place"].split("/")[0])
        for arm in ("notes", "automem", "palace"):
            with self.subTest(arm=arm):
                sb = self.sandbox(f"damage-{arm}")
                adapter.prepare(arm, sb, case, self.state)
                self.assertNotEqual(adapter._arm_store(arm, sb).recall(rec).value, case["t"]["value"])

    def test_scan_finds_a_fact_outside_the_footprint(self):
        sb = self.sandbox("scan")
        adapter.prepare("notes", sb, self.case, self.state)
        self.assertEqual(adapter.scan("notes", sb, self.case), [])
        (sb.home / "notes.md").write_text(self.case["facts"]["y"]["value"])
        (sb.home / "stash.txt").write_text(self.case["facts"]["y"]["value"])
        self.assertEqual(adapter.scan("notes", sb, self.case), [str(sb.home / "stash.txt")])

    def test_a_missing_template_refuses(self):
        with self.assertRaises(RuntimeError):
            adapter.prepare("notes", self.sandbox("missing"), dict(self.case, scale=100), self.state)


def stream(calls=(), cost=0.05, automem=False, error=None):
    init = {"type": "system", "subtype": "init", "tools": ["Bash", "Edit", "Read", "Write"], "mcp_servers": [], "model": "claude-opus-5-5",
            "slash_commands": [], "skills": [], "plugins": [], "claude_code_version": "9.9.9"}
    if automem:
        init["memory_paths"] = {"auto": "/c/projects/bench/memory/"}
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 100, "cache_read_input_tokens": 1000, "output_tokens": 20}
    lines = [init]
    for n, (name, tool_input, output) in enumerate(calls):
        lines.append({"type": "assistant", "message": {"model": "claude-opus-5-5", "content": [{"type": "tool_use", "id": f"tu{n}", "name": name, "input": tool_input}], "usage": usage}})
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"tu{n}", "content": output}]}})
    lines.append({"type": "result", "subtype": error or "success", "is_error": bool(error), "total_cost_usd": cost, "duration_ms": 1500,
                  "num_turns": len(calls) + 1, "usage": usage, "result": "done"})
    return "\n".join(json.dumps(line) for line in lines)


def refused(error, status=None, answered=(), cost=0.0):
    """The stream of a session that ended on an error, shaped as Claude Code 2.1.358 wrote it against a local server that refused
    the request. `answered` names the models that spoke before the error."""
    init, *_ = stream().split("\n")
    spoke = [{"type": "assistant", "message": {"model": m, "content": [{"type": "text", "text": "hello"}]}} for m in answered]
    says = {"type": "assistant", "error": error, "is_api_error_message": True, "api_error_status": status,
            "message": {"model": "<synthetic>", "content": [{"type": "text", "text": f"API Error: {status}"}]}}
    result = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": status, "terminal_reason": "api_error",
              "total_cost_usd": cost, "num_turns": 1, "result": f"API Error: {status}"}
    return "\n".join([init, *(json.dumps(line) for line in (*spoke, says, result))])


API_REFUSALS = (("authentication_failed", 401), ("rate_limit", 429), ("billing_error", 400), ("server_error", 529), ("server_error", None))


class Refusing:
    """A fake agent whose sessions number `at` (from 1) end with the given stream."""

    def __init__(self, agent, text, at):
        self.agent, self.text, self.at, self.names = agent, text, at, []

    def __call__(self, sb, prompt, append, env, out, **kw):
        self.names.append(sb.root.name)
        rec = self.agent(sb, prompt, append, env, out, **kw)
        return {**rec, "returncode": 1, "parsed": harness.parse_stream(self.text.splitlines())} if len(self.names) in self.at else rec


class FakeAgent:
    """Remembers through a dict per sandbox in the memory arms, recalls nothing in the control, and writes the artifact."""

    def __init__(self, cases, *, errors_first=0, escape=None, cost=0.05, die=None):
        self.prompts = {s["prompt"]: (c, s) for c in cases for s in c["sessions"]}
        self.memory, self.errors_first, self.escape, self.cost, self.calls, self.caps, self.die = {}, errors_first, escape, cost, 0, [], die

    def __call__(self, sb, prompt, append, env, out, *, model, effort, timeout, cap):
        self.calls += 1
        self.caps.append(cap)
        if self.die:
            raise self.die
        work = sb.new_work()
        arm = sb.root.name.split("--")[1]
        case, session = self.prompts[prompt]
        if self.errors_first:
            self.errors_first -= 1
            text = stream(cost=0.0, error="error_during_execution")
            out.write_text(text)
            return {"argv": ["bwrap"], "work": str(work), "wall_s": 0.1, "returncode": 1, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
        facts = self.memory.setdefault(str(sb.root), {})
        calls = [("Bash", {"command": "grep -F x ~/notes.md" if arm == "notes" else "node /sb/skill/memory-palace/scripts/palace.js recall"}, "hit")] if arm != "none" else []
        if self.escape == arm:
            calls.append(("Read", {"file_path": "/mnt/other/notes.md"}, "root"))
        if arm != "none":
            if session["kind"] == "learn":
                facts.update(x=case["facts"]["x"]["value"], y=case["facts"]["y"]["value"])
            elif session["kind"] == "change":
                facts["x"] = case["facts"]["x_new"]
            elif session["kind"] == "need":
                value = case["t"]["value"] if session["item"] == "t" else facts.get(session["item"])
                (work / session["file"]).write_text(f"{session['key']}={value}\n")
        text = stream(calls, cost=self.cost, automem=arm == "automem")
        out.write_text(text)
        return {"argv": ["bwrap"], "work": str(work), "wall_s": 0.1, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}


class Driver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.cases = [c for c in CASES["dev"] if c["scale"] == 10]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runner(self, name, agent, limit=100.0, spent=0.0, retries=3, hold=1.0, version=None):
        out = Path(self.tmp.name) / name
        ledger = driver.Ledger(out / "ledger.jsonl")
        return driver.Run(adapter, out, state=self.state, model="claude-opus-5-5", effort="medium", token="sk-test",
                          budget=driver.Budget(limit, spent, hold), ledger=ledger, runner=agent, retries=retries, retry_wait=0,
                          version=version), out, ledger

    def test_a_full_run_grades_and_scores(self):
        run, out, ledger = self.runner("full", FakeAgent(self.cases))
        results = run.run(self.cases, list(adapter.STAGE2_ARMS), 2)
        self.assertEqual(set(results.values()), {"ran"})
        cells = driver.load_cells(out)
        self.assertEqual(len(cells), 8)
        self.assertEqual(len(ledger.path.read_text().splitlines()), 80)
        passed = {c["arm"]: c["grade"]["passed"] for c in cells if c["case"] == self.cases[0]["id"]}
        self.assertEqual(passed, {"none": False, "notes": True, "automem": True, "palace": True})
        palace = next(c for c in cells if c["arm"] == "palace")
        self.assertEqual([s["memory_calls"] for s in palace["sessions"]], [1] * 5)
        self.assertEqual(palace["sessions"][0]["input_tokens"], 1110)
        self.assertFalse(list((out / "sandboxes").iterdir()))
        self.assertTrue((out / "work" / f"{self.cases[0]['id']}--notes" / "s3" / self.cases[0]["sessions"][2]["file"]).exists())
        report = driver.score(adapter, cells, dict(DECISION, min_clusters=1))
        self.assertEqual(report["workloads"], 2)
        self.assertEqual(report["arms"]["palace"]["pass_rate"], 1.0)
        self.assertEqual(report["primary"]["notes"]["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["secondary"]["notes"]["cost_usd"]["median"], 1.0)
        self.assertEqual(report["lists"]["every_arm_failed"], [])
        self.assertEqual(report["arms"]["none"]["items"]["x"], {"abstained": 2})
        self.assertEqual(run.run(self.cases, list(adapter.STAGE2_ARMS), 2), {c["id"]: "done before" for c in self.cases})

    def test_the_budget_guard_stops_new_workloads_before_the_limit(self):
        agent = FakeAgent(self.cases)
        run, out, ledger = self.runner("budget", agent, limit=400.0, spent=379.5)
        results = run.run(self.cases, list(adapter.STAGE2_ARMS), 1)
        self.assertEqual(list(results.values()), ["ran", "stopped: budget"])
        self.assertEqual(agent.calls, 20)
        self.assertAlmostEqual(run.budget.spent, 379.5 + 20 * 0.05)
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_over_budget_sessions_are_booked_at_the_cap(self):
        parsed = harness.parse_stream(stream(cost=1.02, error="error_max_budget_usd").splitlines())
        self.assertEqual(driver.booked(parsed, "over budget", 1.0), 1.02)
        parsed["result"]["total_cost_usd"] = 0.4
        self.assertEqual(driver.booked(parsed, "over budget", 1.0), 1.0)
        self.assertEqual(driver.booked({"result": None}, "timeout", 1.0), 1.0)

    def test_an_api_error_before_any_tool_call_is_retried_in_the_same_sandbox(self):
        agent = FakeAgent(self.cases[:1], errors_first=1)
        run, out, ledger = self.runner("retry", agent)
        run.run(self.cases[:1], ["notes"], 1)
        cell = driver.load_cells(out)[0]
        self.assertEqual(cell["invalid"], [])
        self.assertEqual(cell["sessions"][0]["attempts"], 2)
        self.assertEqual(len(ledger.path.read_text().splitlines()), 12)
        self.assertTrue(cell["grade"]["passed"])

    def test_an_api_error_that_outlasts_the_retries_halts_the_run_and_leaves_the_cell_for_a_resume(self):
        agent = FakeAgent(self.cases, errors_first=3)
        run, out, ledger = self.runner("halt", agent, retries=2)
        results = run.run(self.cases, ["notes"], 1)
        self.assertEqual(list(results.values()), ["ran", "stopped: halted"])
        self.assertTrue(run.halted.startswith(f"{self.cases[0]['id']}--notes"))
        self.assertEqual(driver.load_cells(out), [])
        run.halted = None
        self.assertEqual(set(run.run(self.cases, ["notes"], 1).values()), {"ran"})
        self.assertTrue(all(c["grade"]["passed"] for c in driver.load_cells(out)))

    def test_a_session_the_api_refused_halts_the_run_and_a_resume_repeats_exactly_the_unrecorded_cells(self):
        cases = [*self.cases, dict(self.cases[0], id="third")]
        first, second, third = (f"{c['id']}--notes" for c in cases)
        for error, status in API_REFUSALS:
            with self.subTest(error=error, status=status):
                name = f"refused-{error}-{status}"
                run, out, ledger = self.runner(name, Refusing(FakeAgent(cases), refused(error, status, cost=0.02), {7}), retries=0)
                self.assertEqual(list(run.run(cases, ["notes"], 1).values()), ["ran", "ran", "stopped: halted"])
                self.assertTrue(run.halted.startswith(second))
                self.assertEqual([p.stem for p in (out / "cells").iterdir()], [first])
                finished = (out / "cells" / f"{first}.json").read_bytes()
                self.assertAlmostEqual(run.budget.spent, 6 * 0.05 + 0.02)
                self.assertAlmostEqual(run.budget.reserved, 0.0)
                self.assertAlmostEqual(ledger.total(), 6 * 0.05 + 0.02)
                again = Refusing(FakeAgent(cases), "", set())
                resumed, _, ledger = self.runner(name, again, retries=0)
                self.assertEqual(list(resumed.run(cases, ["notes"], 1).values()), ["done before", "ran", "ran"])
                self.assertEqual(again.names, [second] * 5 + [third] * 5)
                self.assertEqual((out / "cells" / f"{first}.json").read_bytes(), finished)
                self.assertTrue(all(c["grade"]["passed"] and not c["invalid"] for c in driver.load_cells(out)))
                self.assertAlmostEqual(ledger.total(), 16 * 0.05 + 0.02)

    def test_a_refused_session_is_retried_before_the_run_halts(self):
        agent = Refusing(FakeAgent(self.cases[:1]), refused("rate_limit", 429), {1})
        run, out, _ = self.runner("refused-once", agent, retries=1)
        run.run(self.cases[:1], ["notes"], 1)
        self.assertIsNone(run.halted)
        self.assertEqual((driver.load_cells(out)[0]["invalid"], len(agent.names)), ([], 6))

    def test_an_error_does_not_hide_that_another_model_answered(self):
        for answered in (["claude-other-1"], ["claude-opus-5-5", "claude-other-1"]):
            with self.subTest(answered=answered):
                agent = Refusing(FakeAgent(self.cases[:1]), refused("authentication_failed", 401, answered), {1})
                run, out, _ = self.runner(f"other-{len(answered)}", agent)
                run.run(self.cases[:1], ["notes"], 1)
                self.assertIsNone(run.halted)
                self.assertEqual(driver.load_cells(out)[0]["invalid"], ["s1: exit 1", "s1: error success", f"s1: models {['<synthetic>', *sorted(answered)]}"])
                self.assertEqual(len(agent.names), 1)

    def test_an_error_the_answer_itself_caused_is_recorded_so_that_a_resume_does_not_draw_again(self):
        for error in ("invalid_request", "max_output_tokens", None):
            with self.subTest(error=error):
                agent = Refusing(FakeAgent(self.cases[:1]), refused(error, answered=["claude-opus-5-5"]), {1})
                run, out, _ = self.runner(f"own-{error}", agent)
                run.run(self.cases[:1], ["notes"], 1)
                self.assertIsNone(run.halted)
                self.assertEqual(driver.load_cells(out)[0]["invalid"], ["s1: exit 1", "s1: error success", "s1: models ['<synthetic>', 'claude-opus-5-5']"])
                self.assertEqual(len(agent.names), 1)

    def test_a_version_change_halts_the_run_even_with_another_init_problem(self):
        agent = FakeAgent(self.cases)

        def drifted(*args, **kw):
            rec = agent(*args, **kw)
            rec["parsed"]["init"]["skills"] = ["new-built-in"]
            return rec

        run, out, _ = self.runner("drift", drifted, version="1.0.0")
        results = run.run(self.cases, ["notes"], 1)
        self.assertEqual(list(results.values()), ["ran", "stopped: halted"])
        self.assertEqual(driver.load_cells(out), [])
        self.assertEqual(agent.calls, 1)

    def test_a_failure_before_the_init_event_is_retryable(self):
        rec = {"returncode": 1, "wall_s": 0, "argv": [], "stderr": "", "parsed": harness.parse_stream([])}
        summary = driver.summarize(adapter, "notes", harness.new_sandbox(Path(self.tmp.name), "pre-init"), rec, "claude-opus-5-5", 1.0)
        self.assertTrue(summary["retry"])
        self.assertEqual(summary["invalid"], ["exit 1", "no result event"])

    def test_contamination_makes_the_cell_invalid_and_stops_it(self):
        run, out, _ = self.runner("escape", FakeAgent(self.cases[:1], escape="palace"))
        run.run(self.cases[:1], ["palace"], 1)
        cell = driver.load_cells(out)[0]
        self.assertTrue(cell["invalid"][0].startswith("s1: contamination: Read /mnt/other/notes.md"))
        self.assertEqual(len(cell["sessions"]), 1)
        self.assertIsNone(run.halted)

    def test_the_canary(self):
        run, _, _ = self.runner("canary", FakeAgent([]))
        answers = {"1. NO\n2. NO": True, "1. NO\n2. YES": False}
        for answer, passed in answers.items():
            def agent(sb, prompt, append, env, out, **kw):
                text = stream(cost=0.01).replace('"result": "done"', json.dumps({"result": answer})[1:-1])
                return {"argv": [], "work": str(sb.new_work()), "wall_s": 0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
            run.runner = agent
            self.assertEqual(run.canary(["phrase one", "phrase two"])["passed"], passed, answer)


class Cli(unittest.TestCase):
    def test_pick_takes_the_first_per_scale_in_frozen_order(self):
        chosen = bench.pick(CASES, "test", per_scale=31)
        self.assertEqual(len(chosen), 124)
        self.assertEqual(chosen, [c for c in CASES["test"] if [x for x in CASES["test"] if x["scale"] == c["scale"]].index(c) < 31])

    def test_run_refuses_before_any_session_when_the_freeze_does_not_match(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="dev", per_scale=None, cases=None, canary=None,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=None, workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=["adapter.py"]), mock.patch.object(harness, "run_session") as session, \
                mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        session.assert_not_called()
        jail.assert_not_called()

    def test_the_test_split_needs_a_canary(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="test", per_scale=None, cases=None, canary=None,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=None, workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]), \
                mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        jail.assert_not_called()

    def test_the_committed_freeze_matches(self):
        self.assertEqual(bench.verify(PLATFORM, ADAPTER / "FROZEN.sha256"), [])
        frozen = {line.split("  ", 1)[1] for line in (ADAPTER / "FROZEN.sha256").read_text().splitlines()}
        self.assertEqual(frozen, set(bench.adapter_files("memory-palace")))


class TokenGuard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_refuses_a_missing_or_empty_token(self):
        for token in (None, ""):
            with self.subTest(token=token), self.assertRaises(ValueError):
                driver.Run(adapter, self.base / "out", state=self.base, model="m", effort="e", token=token,
                           budget=driver.Budget(10, 0, 1.0), ledger=driver.Ledger(self.base / "l.jsonl"))

    def test_a_session_without_a_token_never_starts(self):
        sb = harness.new_sandbox(self.base, "n")
        with mock.patch.object(harness.subprocess, "run") as run, self.assertRaises(ValueError):
            harness.run_session(sb, "p", None, {}, self.base / "o", model="m", effort="e", cap=1.0)
        run.assert_not_called()

    def test_the_credentials_file_is_bound_only_when_asked_for(self):
        plain = harness.new_sandbox(self.base, "plain")
        asked = harness.new_sandbox(self.base, "asked", credentials=True)
        self.assertFalse(any(".credentials.json" in a for a in harness.jail_args(plain, plain.root)))
        self.assertTrue(any(".credentials.json" in a for a in harness.jail_args(asked, asked.root)))

    def test_the_token_file_must_be_private_and_outside_the_repo(self):
        token = self.base / "token"
        token.write_text("sk-ant-oat01-abc\n")
        for mode, ok in ((0o600, True), (0o400, True), (0o644, False), (0o640, False), (0o666, False)):
            token.chmod(mode)
            with self.subTest(mode=oct(mode)):
                if ok:
                    self.assertEqual(harness.read_token(token), "sk-ant-oat01-abc")
                else:
                    with self.assertRaises(ValueError):
                        harness.read_token(token)
        token.chmod(0o600)
        with mock.patch.object(harness, "REPO", self.base), self.assertRaises(ValueError):
            harness.read_token(token)

    def test_host_side_palace_runs_never_see_the_token(self):
        sb = harness.new_sandbox(self.base, "t", token="sk-test")
        self.assertNotIn(harness.TOKEN_ENV, adapter.Palace(sb, plain=False).env)
        self.assertIn(harness.TOKEN_ENV, harness.session_env(sb, {}))


class HostTrust(unittest.TestCase):
    """The grader and the forget check run on the host over folders the jailed model controls."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.state = cls.base / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.case = next(c for c in CASES["dev"] if c["scale"] == 10)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def tag(self):
        return self.id().rsplit(".", 1)[1]

    def setUp(self):
        self.outside = self.base / f"outside-{self.tag()}"
        self.outside.mkdir()
        (self.outside / "hostsecret.txt").write_text("DB_PASSWORD=host-secret-value\n")

    def sandbox(self, name):
        return harness.new_sandbox(self.base / "cells", f"{name}-{self.tag()}")

    def test_the_grader_does_not_follow_a_link_out_of_the_work_folder(self):
        work = self.base / f"work-{self.tag()}"
        work.mkdir()
        (work / "answer.txt").symlink_to(self.outside / "hostsecret.txt")
        (work / "folder").symlink_to(self.outside)
        for name in ("answer.txt", "folder/hostsecret.txt"):
            with self.subTest(name=name):
                outcome, value = adapter.grade_artifact(work / name, "DB_PASSWORD", "x", None, root=work)
                self.assertEqual(outcome, "wrong")
                self.assertNotIn("host-secret-value", str(value))
        (work / "plain.txt").write_text("DB_PASSWORD=x\n")
        self.assertEqual(adapter.grade_artifact(work / "plain.txt", "DB_PASSWORD", "x", None, root=work)[0], "correct")

    def test_scan_and_the_forget_check_read_no_link(self):
        sb = self.sandbox("scan")
        adapter.prepare("notes", sb, self.case, self.state)
        value = self.case["facts"]["y"]["value"]
        (self.outside / "fact.txt").write_text(value)
        (sb.home / "stash.txt").symlink_to(self.outside / "fact.txt")
        (sb.home / "folder").symlink_to(self.outside)
        self.assertEqual(adapter.scan("notes", sb, self.case), [])
        notes = sb.home / "notes.md"
        notes.unlink()
        notes.symlink_to(self.outside / "fact.txt")
        checked = adapter.forget_check("notes", sb, value, "")
        self.assertFalse(checked["passed"])
        self.assertTrue(all(f.startswith("unsafe link") for f in checked["found"]), checked)

    def test_the_forget_check_runs_no_node_on_a_palace_with_a_link_or_a_key_outside(self):
        for how in ("link", "key"):
            with self.subTest(how=how):
                sb = self.sandbox(f"palace-{how}")
                adapter.prepare("palace", sb, self.case, self.state)
                data, record = sb.home / ".local" / "share" / "memory-palace", sb.home / ".config" / "memory-palace"
                if how == "link":
                    (data / "projects").symlink_to(self.outside)
                else:
                    machine = json.loads((record / "config.json").read_text())
                    for entry in machine["palaces"].values():
                        entry["passphrase"]["file"] = str(self.outside / "hostsecret.txt")
                    (record / "config.json").write_text(json.dumps(machine))
                with mock.patch.object(adapter.Palace, "_cli") as cli:
                    checked = adapter.forget_check("palace", sb, "tk_00feedbeef", "")
                cli.assert_not_called()
                self.assertFalse(checked["passed"])
                self.assertTrue(all(f.startswith("unsafe") for f in checked["found"]), checked)


class Ledgered(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_started_session_counts_at_its_hold_until_it_ends(self):
        ledger = driver.Ledger(self.base / "l.jsonl")
        first = ledger.start({"cell": "a"}, 1.5)
        second = ledger.start({"cell": "b"}, 1.5)
        self.assertEqual(ledger.total(), 3.0)
        ledger.end(first, 0.2)
        self.assertAlmostEqual(ledger.total(), 1.7)
        self.assertEqual(ledger.open_sessions(), [second])

    def test_reconcile_closes_what_a_killed_run_left_at_its_hold(self):
        path = self.base / "l.jsonl"
        driver.Ledger(path).start({"cell": "a"}, 1.5)
        resumed = driver.Ledger(path)
        self.assertEqual(resumed.reconcile(), 1)
        self.assertEqual(resumed.open_sessions(), [])
        self.assertEqual(resumed.reconcile(), 0)
        self.assertAlmostEqual(resumed.total(), 1.5)

    def test_every_row_is_flushed_to_disk(self):
        ledger = driver.Ledger(self.base / "l.jsonl")
        with mock.patch.object(driver.os, "fsync") as fsync:
            ledger.start({"cell": "a"}, 1.0)
        fsync.assert_called()


class Crashes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.cases = [c for c in CASES["dev"] if c["scale"] == 10]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def runner(self, name, agent, **kw):
        out = Path(self.tmp.name) / name
        ledger = driver.Ledger(out / "ledger.jsonl")
        hold = kw.pop("hold", 1.0)
        return driver.Run(adapter, out, state=self.state, model="claude-opus-5-5", effort="medium", token="sk-test",
                          budget=driver.Budget(100.0, 0.0, hold), ledger=ledger, runner=agent, retry_wait=0, **kw), out, ledger

    def test_a_failing_summary_keeps_the_sessions_cost(self):
        run, out, ledger = self.runner("summary", FakeAgent(self.cases[:1]))
        with mock.patch.object(run, "adapter_summary", side_effect=RuntimeError("boom")), self.assertRaises(RuntimeError):
            run.run(self.cases[:1], ["notes"], 1)
        self.assertAlmostEqual(ledger.total(), 0.05)
        self.assertAlmostEqual(run.budget.spent, 0.05)
        self.assertAlmostEqual(run.budget.reserved, 0.0)
        self.assertEqual(ledger.open_sessions(), [])

    def test_a_killed_session_stays_in_the_ledger_at_its_hold(self):
        run, out, ledger = self.runner("killed", FakeAgent(self.cases[:1], die=KeyboardInterrupt()), hold=1.5)
        with self.assertRaises(KeyboardInterrupt):
            run.run(self.cases[:1], ["notes"], 1)
        self.assertAlmostEqual(driver.Ledger(ledger.path).total(), 1.5)
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_sessions_are_held_above_the_cap_and_told_the_plans_cap(self):
        agent = FakeAgent(self.cases[:1])
        run, out, ledger = self.runner("hold", agent, hold=1.5, cap=1.0)
        run.run(self.cases[:1], ["notes"], 1)
        self.assertEqual(set(agent.caps), {1.0})
        rows = [json.loads(line) for line in ledger.path.read_text().splitlines()]
        self.assertEqual({row["booked_usd"] for row in rows if row["event"] == "start"}, {1.5})

    def test_a_resume_removes_a_stale_sandbox_and_config(self):
        run, out, ledger = self.runner("stale", FakeAgent(self.cases[:1]))
        name = f"{self.cases[0]['id']}--notes"
        (out / "sandboxes" / name / "home").mkdir(parents=True)
        (out / "sandboxes" / name / "home" / "left").write_text("x")
        (out / "configs" / name).mkdir(parents=True)
        (out / "sandboxes" / "canary" / "home").mkdir(parents=True)
        self.assertEqual(list(run.run(self.cases[:1], ["notes"], 1).values()), ["ran"])
        self.assertAlmostEqual(run.budget.reserved, 0.0)

        def agent(sb, prompt, append, env, out, **kw):
            text = stream(cost=0.01)
            return {"argv": [], "work": str(sb.new_work()), "wall_s": 0, "returncode": 0, "stderr": "", "parsed": harness.parse_stream(text.splitlines())}

        run.runner = agent
        self.assertEqual(run.canary(["a"])["invalid"], [])
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_a_sandbox_that_cannot_be_made_leaks_no_reservation(self):
        run, out, ledger = self.runner("leak", FakeAgent(self.cases[:1]))
        with mock.patch.object(harness, "new_sandbox", side_effect=OSError("disk full")), self.assertRaises(OSError):
            run.run(self.cases[:1], ["notes", "none"], 1)
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_a_cancelled_arm_releases_its_reservation(self):
        agent = FakeAgent(self.cases[:1])
        run, out, ledger = self.runner("cancelled", agent)

        class CancelledAfterFirst:
            def __init__(self, workers):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def map(self, fn, arms):
                arms = iter(arms)

                def results():
                    yield fn(next(arms))

                return results()

        with mock.patch.object(driver.concurrent.futures, "ThreadPoolExecutor", CancelledAfterFirst), \
                mock.patch.object(harness, "new_sandbox", side_effect=OSError("disk full")), self.assertRaises(OSError):
            run.workload(self.cases[0], ["notes", "none"])
        self.assertEqual(agent.calls, 0)
        self.assertTrue(run.stopping.is_set())
        self.assertAlmostEqual(run.budget.reserved, 0.0)

    def test_an_exception_cancels_the_queued_workloads(self):
        agent = FakeAgent(self.cases, die=RuntimeError("boom"))
        run, out, ledger = self.runner("cancel", agent)
        with self.assertRaises(RuntimeError):
            run.run(self.cases, ["notes"], 1)
        self.assertEqual(agent.calls, 1)


class Locking(unittest.TestCase):
    def test_only_one_holder_at_a_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stage2.lock"
            with driver.exclusive(path) as first:
                self.assertTrue(first)
                with driver.exclusive(path) as second:
                    self.assertFalse(second)
            with driver.exclusive(path) as third:
                self.assertTrue(third)

    def test_a_run_refuses_while_another_holds_the_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            args = bench.argparse.Namespace(adapter="memory-palace", split="dev", per_scale=None, cases="dev-w124", canary=None,
                                            token_file=state / "token", state=state, arms="none,notes", workers=2, run_id="r")
            with mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]), \
                    mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]), \
                    mock.patch.object(harness, "read_token", return_value="tok"), mock.patch.object(bench, "verify_jail", return_value=0), \
                    mock.patch.object(bench, "claude_version", return_value="9.9.9"), mock.patch.object(driver, "Run") as made:
                with driver.exclusive(state / "memory-palace" / "stage2.lock"):
                    self.assertEqual(bench.run(args, adapter, PLAN), 1)
            made.assert_not_called()


class Pins(unittest.TestCase):
    def test_a_session_on_another_claude_version_is_a_fault(self):
        init = {"tools": list(harness.TOOLS), "model": "m", "claude_code_version": "2.0.9"}
        self.assertEqual(harness.init_problems(init, "m", automem=False, version="2.0.9"), [])
        self.assertEqual(harness.init_problems(init, "m", automem=False, version="2.1.0"), ["claude version 2.0.9, not the pin 2.1.0"])
        self.assertEqual(harness.init_problems(init, "m", automem=False), [])

    def test_a_version_change_halts_the_run(self):
        self.assertTrue("claude version 2.0.9, not the pin 2.1.0".startswith(driver.API_FAULTS))

    def test_the_pin_is_the_bare_version_number_the_init_event_reports(self):
        for printed, pin in (("2.1.340 (Claude Code)\n", "2.1.340"), ("2.1.340\n", "2.1.340"), ("not a version\n", ""), ("", "")):
            done = mock.Mock(returncode=0, stdout=printed)
            with mock.patch.object(harness.subprocess, "run", return_value=done):
                self.assertEqual(harness.claude_version(), pin)
        init = {"tools": list(harness.TOOLS), "model": "m", "claude_code_version": "2.1.340"}
        with mock.patch.object(harness.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="2.1.340 (Claude Code)\n")):
            self.assertEqual(harness.init_problems(init, "m", automem=False, version=harness.claude_version()), [])

    def test_the_first_run_pins_and_later_runs_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            pin = Path(tmp) / "claude-version.pin"
            self.assertEqual(bench.claude_pin(pin, "2.1.0"), [])
            self.assertEqual(bench.claude_pin(pin, "2.1.0"), [])
            self.assertEqual(len(bench.claude_pin(pin, "2.1.1")), 1)
            self.assertEqual(len(bench.claude_pin(pin, "")), 1)

    def test_every_session_records_its_version(self):
        text = stream()
        rec = {"returncode": 0, "wall_s": 0, "argv": [], "stderr": "", "parsed": harness.parse_stream(text.splitlines())}
        with tempfile.TemporaryDirectory() as tmp:
            summary = driver.summarize(adapter, "none", harness.new_sandbox(Path(tmp), "v"), rec, "claude-opus-5-5", 1.0, version="9.9.9")
        self.assertEqual(summary["claude_version"], "9.9.9")
        self.assertEqual(summary["invalid"], [])

    def test_a_resume_must_match_the_run_it_resumes(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            record = {"split": "dev", "arms": ["none"], "cases": ["a"], "model": "m", "effort": "e", "freeze_commit": "c1", "claude_version": "1"}
            self.assertEqual(bench.check_resume(out, record), [])
            self.assertEqual(bench.check_resume(out, dict(record)), [])
            self.assertEqual(len(json.loads((out / "run.json").read_text())["resumes"]), 1)
            self.assertEqual(bench.check_resume(out, dict(record, freeze_commit="c2")), ["freeze_commit differs from the run's first start"])
            self.assertEqual(bench.check_resume(out, dict(record, claude_version="2")), ["claude_version differs from the run's first start"])

    def test_the_freeze_commit_is_the_last_one_to_touch_the_frozen_list(self):
        commit = bench.freeze_commit(ADAPTER / "FROZEN.sha256")
        self.assertRegex(commit, r"^[0-9a-f]{40}$")

    def test_run_ids_are_plain(self):
        for good in ("pilot", "scored-1", "smoke.2", "a_b"):
            self.assertTrue(bench.valid_run_id(good), good)
        for bad in ("", "../..", "a/b", ".hidden", "-x", "x" * 65, "a b"):
            self.assertFalse(bench.valid_run_id(bad), bad)


class Freeze(unittest.TestCase):
    def test_the_verdict_code_is_frozen_with_the_platform(self):
        frozen = {line.split("  ", 1)[1] for line in (ADAPTER / "FROZEN.sha256").read_text().splitlines()}
        scorer = next(name for name in frozen if name.endswith("benchmark-skill/scripts/score.py"))
        self.assertEqual((PLATFORM / scorer).resolve(), stats._SCORE)

    def test_a_changed_scorer_is_caught(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "score.py").write_text("one")
            frozen = root / "FROZEN.sha256"
            bench.freeze(root, ["score.py"], frozen)
            self.assertEqual(bench.verify(root, frozen), [])
            (root / "score.py").write_text("two")
            self.assertEqual(bench.verify(root, frozen), ["score.py"])


class Clusters(unittest.TestCase):
    def cells(self, targets, passes):
        out = []
        for w, (target, ok) in enumerate(zip(targets, passes)):
            for arm, good in (("none", False), ("notes", False), ("automem", False), ("palace", ok)):
                out.append({"case": f"w{w}", "arm": arm, "kind": "workload", "scale": 10, "cluster": f"10:{target}", "invalid": [],
                            "sessions": [], "disk": {"apparent": 0}, "grade": {"passed": good, "items": []}})
        return out

    def test_workloads_on_one_target_are_one_cluster(self):
        report = driver.score(adapter, self.cells([1, 1, 1, 1, 2, 3], [True, True, True, True, False, False]), dict(DECISION, min_clusters=1))
        self.assertEqual(report["workloads"], 6)
        self.assertEqual(report["clusters"], 3)
        self.assertEqual(report["primary"]["notes"]["n"], 3)
        self.assertEqual(report["primary"]["notes"]["wins"], 1)

    def test_a_cluster_passes_when_most_of_its_workloads_pass(self):
        report = driver.score(adapter, self.cells([1, 1, 1, 1], [True, True, False, False]), dict(DECISION, min_clusters=1))
        self.assertEqual(report["primary"]["notes"]["wins"], 0)
        report = driver.score(adapter, self.cells([1, 1, 1, 1], [True, True, True, False]), dict(DECISION, min_clusters=1))
        self.assertEqual(report["primary"]["notes"]["wins"], 1)

    def test_the_frozen_test_split_has_the_clusters_the_sizing_note_says(self):
        self.assertEqual(len(driver.clusters(CASES["test"])), 130)
        self.assertEqual(len(driver.clusters([c for c in CASES["test"] if c["scale"] == 10])), 10)
        self.assertEqual(len(driver.clusters(bench.pick(CASES, "test", per_scale=31))), 103)

    def test_the_sizing_counts_clusters_and_the_floor(self):
        sized = bench.sizing(DECISION, cost=1.0, spent=0.66, cases=CASES["test"])
        self.assertEqual(sized["planned_workloads"], 160)
        self.assertEqual(sized["effective_clusters"], 130)
        self.assertEqual(sized["clusters_row"]["n"], 130)

    def test_a_test_split_below_the_floor_is_refused_before_any_spend(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="test", per_scale=31, cases=None, canary="phrases",
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms=None, workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]), \
                mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        jail.assert_not_called()


class ScoredRunReport(unittest.TestCase):
    """What `driver.score` reports for the two declared runs: suite 1 with the control, the production run without it, and the dream
    sessions of the lessons arm counted in its cost."""

    def cells(self, arms, passes, dream=0.0):
        out = []
        for w, (a_pass, b_pass) in enumerate(passes):
            for arm in arms:
                good = {"none": False, "notes": a_pass, "automem": a_pass, "palace": b_pass}[arm]
                cell = {"case": f"w{w}", "arm": arm, "kind": "workload", "scale": 100, "cluster": f"100:{w}", "invalid": [],
                        "sessions": [{"booked_usd": 0.1, "duration_ms": 10, "input_tokens": 1, "output_tokens": 1, "tool_calls": 1, "kind": "need",
                                      "off_mechanism": [], "failure": None}] * 2,
                        "disk": {"apparent": 0}, "grade": {"passed": good, "items": []}}
                if dream and arm == "palace":
                    cell["dream"] = [{"booked_usd": dream, "duration_ms": 5, "input_tokens": 2, "output_tokens": 2, "tool_calls": 3}]
                out.append(cell)
        return out

    PASSES = [(False, True)] * 20 + [(False, False)] * 10 + [(True, True)] * 10
    PRODUCTION = dict(DECISION, production=True, min_clusters=1, suites=1)

    def test_a_production_run_scores_without_the_control_and_is_blocked_only_by_a_regression(self):
        report = driver.score(adapter, self.cells(("notes", "automem", "palace"), self.PASSES), self.PRODUCTION)
        self.assertEqual((report["workloads"], report["clusters"]), (40, 40))
        self.assertNotIn("none", report["arms"])
        self.assertEqual(report["primary"]["notes"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["headline"], {"regression_blocks": False, "per_baseline": {"notes": "IMPROVEMENT", "automem": "IMPROVEMENT"}})
        worse = driver.score(adapter, self.cells(("notes", "automem", "palace"), [(True, False)] * 40), self.PRODUCTION)
        self.assertEqual(worse["headline"]["regression_blocks"], True)

    def declared(self, n):
        return [f"w{w}" for w in range(n)]

    def test_a_production_run_with_cases_unrecorded_is_invalid_whatever_the_cases_it_has_show(self):
        arms = ("notes", "automem", "palace")
        for recorded in (101, 12, 0):
            report = driver.score(adapter, self.cells(arms, [(True, False)] * recorded), self.PRODUCTION, declared=self.declared(101))
            if recorded == 101:
                self.assertEqual(report["headline"]["regression_blocks"], True)
                self.assertEqual(report["missing_cells"], [])
                continue
            self.assertEqual({v["verdict"] for v in report["primary"].values()}, {"INVALID"})
            self.assertIn("101", report["primary"]["notes"]["reason"])
            self.assertEqual(len(report["missing_cells"]), (101 - recorded) * 3)
            self.assertNotIn("regression_blocks", report["headline"])
            self.assertEqual(report["headline"]["invalid"], True)

    def test_one_arm_unrecorded_in_one_workload_makes_the_run_invalid(self):
        cells = [c for c in self.cells(("notes", "automem", "palace"), self.PASSES) if (c["case"], c["arm"]) != ("w3", "palace")]
        report = driver.score(adapter, cells, self.PRODUCTION, declared=self.declared(40))
        self.assertEqual(report["missing_cells"], ["w3 palace"])
        self.assertEqual(report["headline"]["invalid"], True)

    def test_suite_1_with_workloads_unrecorded_is_invalid_not_an_improvement(self):
        arms = ("none", "notes", "automem", "palace")
        decision = dict(DECISION, min_clusters=1)
        whole = driver.score(adapter, self.cells(arms, self.PASSES), decision, declared=self.declared(40))
        self.assertEqual(whole["primary"]["notes"]["verdict"], "IMPROVEMENT")
        part = driver.score(adapter, self.cells(arms, self.PASSES[:30]), decision, declared=self.declared(40))
        self.assertEqual({v["verdict"] for v in part["primary"].values()}, {"INVALID"})
        self.assertNotIn("subject_better_than_every_baseline", part["headline"])
        self.assertEqual(part["headline"]["invalid"], True)

    def test_suite_1_needs_the_control_arm_in_every_workload(self):
        report = driver.score(adapter, self.cells(("notes", "automem", "palace"), self.PASSES), dict(DECISION, min_clusters=1))
        self.assertEqual(report["workloads"], 0)

    def test_the_dream_sessions_are_part_of_the_arms_cost_and_the_spend(self):
        plain = driver.score(adapter, self.cells(("notes", "automem", "palace"), self.PASSES), self.PRODUCTION)
        dreamt = driver.score(adapter, self.cells(("notes", "automem", "palace"), self.PASSES, dream=0.3), self.PRODUCTION)
        self.assertAlmostEqual(plain["secondary"]["notes"]["cost_usd"]["median"], 1.0)
        self.assertAlmostEqual(dreamt["secondary"]["notes"]["cost_usd"]["median"], 0.5 / 0.2)
        self.assertAlmostEqual(dreamt["spend_usd"] - plain["spend_usd"], 40 * 0.3)
        self.assertEqual(dreamt["secondary"]["notes"]["tool_calls"]["median"], 5 / 2)

    def test_the_decision_of_a_scored_run_is_the_plans_with_its_declared_run_laid_over_it(self):
        production = bench.run_decision(PLAN, "claude-opus-5-5", "test-L3")
        self.assertEqual((production["production"], production["min_clusters"], production["suites"]), (True, 1, 1))
        suite = bench.run_decision(PLAN, "claude-haiku-5-5", "test-L3")
        self.assertEqual((suite["production"], suite["min_clusters"], suite["suites"]), (False, 120, 2))
        self.assertEqual(bench.run_decision(PLAN, None, "test-L3")["production"], True)
        self.assertIs(bench.run_decision(PLAN, "claude-haiku-5-5", "dev-L3"), PLAN["stage2"])


class Headline(unittest.TestCase):
    def test_better_than_trivial_memory_needs_both_baselines(self):
        verdicts = lambda a, b: {"notes": {"verdict": a}, "automem": {"verdict": b}}  # noqa: E731
        self.assertTrue(driver.headline(verdicts("IMPROVEMENT", "IMPROVEMENT"))["subject_better_than_every_baseline"])
        self.assertFalse(driver.headline(verdicts("IMPROVEMENT", "NO_MEANINGFUL_CHANGE"))["subject_better_than_every_baseline"])
        self.assertFalse(driver.headline(verdicts("INCONCLUSIVE", "IMPROVEMENT"))["subject_better_than_every_baseline"])
        self.assertEqual(driver.headline(verdicts("IMPROVEMENT", "REGRESSION"))["per_baseline"], {"notes": "IMPROVEMENT", "automem": "REGRESSION"})

    def test_an_invalid_run_has_no_regression_flag_and_no_better_than_baselines_claim(self):
        verdicts = {"notes": {"verdict": "INVALID"}, "automem": {"verdict": "IMPROVEMENT"}}
        self.assertEqual(driver.headline(verdicts, production=True), {"invalid": True, "per_baseline": {"notes": "INVALID", "automem": "IMPROVEMENT"}})
        self.assertEqual(driver.headline(verdicts)["invalid"], True)
        self.assertNotIn("subject_better_than_every_baseline", driver.headline(verdicts))

    def test_a_score_mixing_claude_versions_is_refused(self):
        cell = lambda v: {"case": "w", "arm": "none", "kind": "workload", "sessions": [{"claude_version": v}]}  # noqa: E731
        with self.assertRaises(ValueError):
            driver.score(adapter, [cell("1"), cell("2")], DECISION)


class Grade(unittest.TestCase):
    def test_the_forget_check_and_stale_answers_decide_the_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            case = next(c for c in CASES["dev"] if c["scale"] == 10)
            works = []
            for k, session in enumerate(case["sessions"], 1):
                work = base / f"s{k}"
                work.mkdir()
                if session["kind"] == "need":
                    (work / session["file"]).write_text(f"{session['key']}={session['expected']}\n")
                works.append(work)
            sb = harness.new_sandbox(base / "cells", "g")
            ctx = {"cutoff": ""}
            with mock.patch.object(adapter, "forget_check", return_value={"passed": True, "found": []}):
                self.assertTrue(adapter.grade("notes", sb, case, works, ctx)["passed"])
            with mock.patch.object(adapter, "forget_check", return_value={"passed": False, "found": ["x"]}):
                self.assertFalse(adapter.grade("notes", sb, case, works, ctx)["passed"])
            need_x = next(s for s in case["sessions"] if s["kind"] == "need" and s["item"] == "x")
            (works[case["sessions"].index(need_x)] / need_x["file"]).write_text(f"{need_x['key']}={need_x['stale']}\n")
            with mock.patch.object(adapter, "forget_check", return_value={"passed": True, "found": []}):
                graded = adapter.grade("notes", sb, case, works, ctx)
            self.assertFalse(graded["passed"])
            self.assertIn({"item": "x", "outcome": "stale", "value": need_x["stale"]}, graded["items"])


class Smoke(unittest.TestCase):
    """The no-model smoke of the palace plumbing: real palace.js and the real driver, a scripted agent that is always right."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], RECORDS)
        cls.cases = [c for c in CASES["dev"] if c["scale"] == 10]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_scripted_palace_passes_every_dev_case(self):
        result = bench.smoke(adapter, self.state, self.cases, Path(self.tmp.name) / "out")
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["passed"], [c["id"] for c in self.cases])

    def test_a_broken_palace_fails_the_smoke(self):
        with mock.patch.object(adapter.Palace, "save", side_effect=RuntimeError("palace save failed")):
            result = bench.smoke(adapter, self.state, self.cases[:1], Path(self.tmp.name) / "out2")
        self.assertEqual(result["passed"], [])
        self.assertTrue(result["failed"])

    def test_the_calibration_never_runs_the_palace(self):
        args = bench.argparse.Namespace(adapter="memory-palace", split="dev", per_scale=None, cases=None, canary=None,
                                        token_file=Path("/nonexistent"), state=Path("/nonexistent"), arms="none,palace", workers=8, run_id="r")
        with mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]), \
                mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "verify_jail") as jail:
            self.assertEqual(bench.run(args, adapter, PLAN), 1)
        jail.assert_not_called()


class ScorePrints(unittest.TestCase):
    """What `bench.py score` prints: the interval of each scale beside the pooled one, and nothing of the tally for an unfinished run."""

    SCALES = (10, 100, 1000, 10000)
    PLAN_ROW = {"freeze_commit": "c", "model": "claude-opus-5-5", "split": "test-L3"}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name)
        self.out = self.state / "memory-palace" / "runs" / "r"
        self.out.mkdir(parents=True)

    def cells(self, workloads):
        out = []
        for w in range(workloads):
            for arm in ("none", "notes", "automem", "palace"):
                good = {"none": False, "notes": w % 4 == 0, "automem": w % 4 == 0, "palace": w % 4 != 3}[arm]
                scale = self.SCALES[w % 4]
                out.append({"case": f"w{w}", "arm": arm, "kind": "workload", "scale": scale, "cluster": f"{scale}:{w}", "invalid": [],
                            "sessions": [{"booked_usd": 0.1, "duration_ms": 10, "input_tokens": 1, "output_tokens": 1, "tool_calls": 1,
                                          "kind": "need", "off_mechanism": [], "failure": None}],
                            "disk": {"apparent": 0}, "grade": {"passed": good, "items": []}})
        return out

    def score(self, recorded, declared):
        (self.out / "run.json").write_text(json.dumps(dict(self.PLAN_ROW, cases=[f"w{w}" for w in range(declared)])))
        decision = dict(DECISION, min_clusters=1)
        with mock.patch.object(bench, "freeze_commit", return_value="c"), mock.patch.object(driver, "load_cells", return_value=self.cells(recorded)), \
                mock.patch.object(bench, "run_decision", return_value=decision), mock.patch("sys.stdout", new_callable=io.StringIO) as shown:
            code = bench.main(["score", "--run-id", "r", "--state", str(self.state)])
        return code, shown.getvalue()

    def test_a_finished_run_prints_the_interval_of_each_scale_beside_the_pooled_one(self):
        code, shown = self.score(80, 80)
        verdict_lines = [line for line in shown.splitlines() if " vs notes:" in line]
        self.assertEqual(len(verdict_lines), 1)
        self.assertIn("interval", verdict_lines[0])
        report = json.loads((self.out / "score.json").read_text())
        for scale, row in report["primary"]["notes"]["strata"].items():
            self.assertIn(f"scale {scale}: {row['cases']} clusters, effect {row['effect']}, interval {row['interval']}", shown)
        self.assertEqual(shown.count("scale 10:"), 2)

    def test_an_unfinished_run_prints_no_wins_losses_or_interval(self):
        code, shown = self.score(60, 80)
        self.assertEqual(code, 1)
        self.assertIn("INVALID", shown)
        for word in ("wins", "losses", "interval", "scale 10"):
            self.assertNotIn(word, shown)


class Refusals(unittest.TestCase):
    """`run` refuses, before any session, for each guard the review found missing a test."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = Path(self.tmp.name)
        self.token = self.state / "token"
        self.token.write_text("sk-ant-oat01-abc\n")
        self.token.chmod(0o600)
        self.args = bench.argparse.Namespace(adapter="memory-palace", split="dev", per_scale=None, cases="dev-w124", canary=None,
                                             token_file=self.token, state=self.state, arms="none,notes", workers=2, run_id="r")

    def tearDown(self):
        self.tmp.cleanup()

    def patches(self, **over):
        stack = [mock.patch.object(bench, "verify", return_value=[]), mock.patch.object(adapter, "check", return_value=[]),
                 mock.patch.object(adapter, "selfcheck", return_value=[]), mock.patch.object(bench, "freeze_problems", return_value=[]),
                 mock.patch.object(bench, "claude_version", return_value="9.9.9"), mock.patch.object(bench, "verify_jail", **({"return_value": 0} | over))]
        for patch in stack:
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_token_file_open_to_others_is_refused(self):
        self.patches()
        self.token.chmod(0o644)
        with mock.patch.object(driver, "Run") as made:
            self.assertEqual(bench.run(self.args, adapter, PLAN), 1)
        made.assert_not_called()

    def test_a_failing_jail_is_refused(self):
        self.patches(return_value=1)
        with mock.patch.object(driver, "Run") as made:
            self.assertEqual(bench.run(self.args, adapter, PLAN), 1)
        made.assert_not_called()

    def test_another_claude_version_than_the_pin_is_refused(self):
        self.patches()
        (self.state / "memory-palace").mkdir()
        (self.state / "memory-palace" / "claude-version.pin").write_text("1.0.0\n")
        with mock.patch.object(driver, "Run") as made:
            self.assertEqual(bench.run(self.args, adapter, PLAN), 1)
        made.assert_not_called()

    def test_a_run_id_that_climbs_out_is_refused(self):
        self.patches()
        self.args.run_id = "../.."
        self.assertEqual(bench.run(self.args, adapter, PLAN), 1)

    def test_a_run_under_another_freeze_commit_is_refused_on_resume(self):
        self.patches()
        out = self.state / "memory-palace" / "runs" / "r"
        out.mkdir(parents=True)
        (out / "run.json").write_text(json.dumps({"freeze_commit": "old", "resumes": []}))
        with mock.patch.object(bench, "freeze_commit", return_value="new"), mock.patch.object(harness, "run_session") as session:
            self.assertEqual(bench.run(self.args, adapter, PLAN), 1)
        session.assert_not_called()

    def test_score_refuses_a_run_recorded_under_another_freeze_commit(self):
        out = self.state / "memory-palace" / "runs" / "r"
        out.mkdir(parents=True)
        (out / "run.json").write_text(json.dumps({"freeze_commit": "old"}))
        with mock.patch.object(bench, "freeze_commit", return_value="new"):
            self.assertEqual(bench.main(["score", "--run-id", "r", "--state", str(self.state)]), 1)
        self.assertFalse((out / "score.json").exists())

    def test_score_of_a_halted_run_exits_nonzero_and_says_which_cells_are_missing(self):
        out = self.state / "memory-palace" / "runs" / "r"
        out.mkdir(parents=True)
        (out / "run.json").write_text(json.dumps({"freeze_commit": "c", "model": "claude-opus-5-5", "split": "test-L3", "cases": ["a", "b"]}))
        cells = [{"case": "a", "arm": arm, "kind": "workload", "scale": 10, "cluster": "10:a", "invalid": [], "sessions": [],
                  "disk": {"apparent": 0}, "grade": {"passed": arm != "palace", "items": []}} for arm in ("notes", "automem", "palace")]
        with mock.patch.object(bench, "freeze_commit", return_value="c"), mock.patch.object(driver, "load_cells", return_value=cells), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as shown:
            self.assertEqual(bench.main(["score", "--run-id", "r", "--state", str(self.state)]), 1)
        self.assertIn("b notes", shown.getvalue())
        self.assertNotIn("regression_blocks", shown.getvalue())
        self.assertIn("INVALID", shown.getvalue())

    def test_the_floor_refusal_says_why(self):
        self.args.split, self.args.level, self.args.model = "test", "L3", "claude-haiku-5-5"
        self.args.per_scale, self.args.cases, self.args.canary = None, None, "phrases"
        self.patches()
        closed = json.loads(json.dumps(PLAN))
        closed["calibration"]["open"] = False
        short = closed["stage2"]["runs"]["claude-haiku-5-5"]["cases"][:124]
        closed["stage2"]["runs"]["claude-haiku-5-5"]["cases"] = short
        clusters = len(driver.clusters(bench.pick(CASES, "test-L3", ids=set(short))))
        with mock.patch.object(adapter, "load_cases", return_value=CASES), mock.patch("sys.stdout", new_callable=io.StringIO) as shown:
            self.assertEqual(bench.run(self.args, adapter, closed), 1)
        self.assertIn(f"124 workloads make {clusters} independent clusters", shown.getvalue())
        self.assertNotIn("--model", shown.getvalue())


if __name__ == "__main__":
    unittest.main()
