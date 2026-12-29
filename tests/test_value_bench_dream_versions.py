import contextlib
import copy
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT / "benchmarks" / "value-bench"
HERE = PLATFORM / "dream-versions"
sys.path.insert(0, str(PLATFORM))
import bench  # noqa: E402
import harness  # noqa: E402
from value_bench_plans import undeclare  # noqa: E402


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


dva = load(HERE / "adapter.py", "value_bench_test_dream_versions")
with mock.patch.dict(sys.modules, {"adapter": dva}):
    declare = load(HERE / "declare.py", "value_bench_test_dream_declare")
injections = load(HERE / "injections.py", "value_bench_test_injections")
PINNED, *DECLARED = [pin["commit"] for pin in dva.VERSIONS.values() if pin]
undeclare(dva)


def needs(commits):
    held = all(subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{c}^{{commit}}"], capture_output=True).returncode == 0 for c in commits)
    return unittest.skipUnless(held, "this clone lacks a pinned commit")


needs_pin = needs([PINNED])


class Freeze(unittest.TestCase):
    def test_the_committed_freeze_matches_and_lists_every_file_of_the_folder(self):
        frozen = HERE / "FROZEN.sha256"
        self.assertEqual(bench.verify(PLATFORM, frozen), [])
        self.assertEqual({line.split("  ", 1)[1] for line in frozen.read_text().splitlines()}, set(bench.adapter_files("dream-versions")))

    def test_a_changed_file_of_another_experiment_refuses_a_run(self):
        with mock.patch.object(dva.pool, "check", return_value=[]):
            self.assertEqual(dva.check(), [])
            with mock.patch.dict(dva.PLAN["imports"], {"dream-lessons/adapter.py": "0" * 64}):
                self.assertEqual(dva.check(), ["dream-lessons/adapter.py changed since this experiment recorded it"])


class Readme(unittest.TestCase):
    def test_the_scored_commands_state_the_workers_that_declare_writes(self):
        text = (HERE / "README.md").read_text(encoding="utf-8")
        for name, workers in declare.shared.WORKERS.items():
            line = next(row for row in text.splitlines() if f"run --adapter dream-versions --state <state> --run-id versions-{name} " in row)
            self.assertIn(f" --workers {workers} ", line)


class Pool(unittest.TestCase):
    def test_the_cases_are_the_workloads_of_the_palace_pool_in_the_lessons_arms(self):
        cases, theirs = dva.load_cases(), dva.pool.load_cases()
        self.assertEqual({k: len(v) for k, v in cases.items()}, {"dev-L1": 30, "dev-L2": 30, "dev-L3": 30, "test-L1": 150, "test-L2": 150, "test-L3": 150})
        for split, mine in cases.items():
            self.assertEqual([c["sessions"] for c in mine], [c["sessions"] for c in theirs[split] if c["kind"] == "workload"])
            self.assertTrue(all(set(c["arms"]) == set(dva.STAGE2_ARMS) for c in mine))
        self.assertEqual(dva.pool.base.records_sha256(dva.records()), dva.PLAN["records_sha256"])

    def test_its_own_plan_chooses_the_pool_whatever_the_palace_plan_says(self):
        with mock.patch.dict(dva.PLAN, {"pool": "second"}), tempfile.TemporaryDirectory() as tmp, mock.patch.object(dva, "SMOKE_ARMS", ()):
            cases, state = dva.load_cases(), Path(tmp) / "state"
            self.assertEqual({k: len(v) for k, v in cases.items()}, {"dev-L1": 30, "dev-L2": 30, "dev-L3": 30, "test-L1": 150, "test-L2": 150, "test-L3": 150})
            self.assertTrue(all(c["id"].startswith("v3-") and set(c["arms"]) == set(dva.STAGE2_ARMS) for v in cases.values() for c in v))
            dva.build_templates(state, [10])
            case = next(c for c in cases["dev-L2"] if c["scale"] == 10)
            sb = harness.new_sandbox(Path(tmp) / "cells", "notes")
            dva.prepare("notes", sb, case, state)
            self.assertIn(case["t"]["value"], (sb.home / "notes.md").read_text())
        self.assertEqual({c["id"][:3] for v in dva.load_cases("second").values() for c in v}, {"v3-"})


class Gates(unittest.TestCase):
    def test_the_open_calibration_runs_version_a_and_never_version_b(self):
        plan = {**dva.PLAN, "calibration": {**dva.PLAN["calibration"], "open": True}}
        self.assertEqual(bench.gate_problems("dream-versions", dva, "dev-L2", ["none", "lessons-a"], plan), [])
        for split, arm in (("dev-L2", "lessons-b"), ("test-L2", "lessons-a")):
            self.assertTrue(bench.gate_problems("dream-versions", dva, split, [arm], plan))

    def test_the_documented_calibration_steps_fit_the_money_in_flight(self):
        plan = {**dva.PLAN, "calibration": {**dva.PLAN["calibration"], "open": True}}
        chosen = dva.load_cases()["dev-L2"]
        for model, workers in (("claude-haiku-5-5", 8), ("claude-sonnet-5-6", 4), ("claude-opus-5-5", 4)):
            hold = sum(plan["calibration"]["models"][model].values())
            self.assertEqual(bench.calibration_problems(dva, plan, chosen, ["none", "lessons-a"], workers, 1.0, hold), [])

    def test_an_unpinned_version_b_never_runs(self):
        with mock.patch.dict(dva.VERSIONS, {"b": None}), self.assertRaisesRegex(RuntimeError, "no version is pinned"):
            dva.pool.version_folder("lessons-b")


class Declare(unittest.TestCase):
    def test_the_scored_runs_hold_the_lessons_arms_and_the_money_of_their_dreams(self):
        plan = declare.shared.declare(copy.deepcopy(dva.PLAN), "L2", "claude-haiku-5-5", {"commit": "c", "sha256": "s"}, dva.load_cases(), {}, "first")
        suite, production = (plan["stage2"]["runs"][m] for m in ("claude-haiku-5-5", "claude-opus-5-5"))
        self.assertEqual((suite["arms"], len(suite["cases"])), (list(dva.STAGE2_ARMS), 150))
        self.assertEqual((production["arms"], len(production["cases"])), (["lessons-a", "lessons-b"], 101))
        for model, entry in plan["stage2"]["runs"].items():
            chosen = [c for c in dva.load_cases()["test-L2"] if c["id"] in entry["cases"]]
            ask = lambda workers: bench.scored_problems(dva, plan, "test-L2", chosen, entry["arms"], model, workers)  # noqa: E731,B023
            self.assertEqual(ask(entry["workers"]), [])
            self.assertTrue(ask(entry["workers"] * 3))
        self.assertAlmostEqual(plan["stage2"]["projection"]["runs_usd"]["claude-haiku-5-5"], 150 * (0.0066 + 0.0082 + 0.0123 + 2 * 0.0165), places=2)

    def test_the_opus_prices_project_what_the_first_production_run_cost(self):
        plan = declare.shared.declare(copy.deepcopy(dva.PLAN), "L1", "claude-haiku-5-5", {"commit": "c", "sha256": "s"}, dva.load_cases(), {}, "first")
        self.assertAlmostEqual(plan["stage2"]["projection"]["runs_usd"]["claude-opus-5-5"], 56.84, delta=0.5)


class Registration(unittest.TestCase):
    def test_a_normal_start_fires_the_session_start_hook_and_the_command_is_unchanged(self):
        sb = harness.Sandbox(Path("/x/root"), Path("/x/config"), view=True)
        before = dva.plain.hook_settings(sb)
        after = dva.with_start(before)
        self.assertEqual(after["hooks"]["SessionStart"][0].pop("matcher"), "startup|clear|compact")
        self.assertEqual(before["hooks"]["SessionStart"][0].pop("matcher"), "clear|compact")
        self.assertEqual(after, before)


class Injections(unittest.TestCase):
    NEED = {"kind": "need", "item": "x", "expected": "41234", "stale": "8080"}

    def test_an_injection_helps_only_when_it_holds_the_value_the_prompt_needs(self):
        row = dva.injection(self.NEED, "Lessons:\n- [user] port: 41234 (aaaaaaaaaaaa)\n- [derived] write no placeholders (bbbbbbbbbbbb)")
        self.assertEqual((row["injected"], row["helps"], row["lessons"], row["lessons_that_help"]), (True, True, 2, 1))
        row = dva.injection(self.NEED, "- [user] port: 8080 (aaaaaaaaaaaa)")
        self.assertEqual((row["helps"], row["replaced_value"]), (False, True))
        self.assertFalse(dva.injection(self.NEED, "- [user] port: 141234 (aaaaaaaaaaaa)")["helps"])
        self.assertFalse(dva.injection(self.NEED, "")["injected"])
        self.assertFalse(dva.injection({"kind": "learn"}, "- something")["helps"])

    def test_the_report_counts_them_per_arm_and_leaves_invalid_cells_out(self):
        rows = [dva.injection(self.NEED, t) for t in ("- 41234\n- junk", "- junk", "- 8080", "")] + [dva.injection({"kind": "learn"}, "- junk")]
        cell = {"arm": "lessons-a", "invalid": [], "grade": {"injections": rows}}
        got = injections.report([cell, {**cell, "invalid": ["s1: x"]}, {"arm": "none", "invalid": [], "grade": {}}])["arms"]
        self.assertEqual(list(got), ["lessons-a"])
        self.assertEqual(got["lessons-a"]["prompts_that_need_a_fact"], {"prompts": 4, "injected": 3, "helped": 1, "did_not_help": 2, "only_the_replaced_value": 1})
        self.assertEqual(got["lessons-a"]["prompts_that_need_no_fact"], {"prompts": 1, "injected": 1})
        self.assertEqual(got["lessons-a"]["lessons"], {"shown": 5, "did_not_help": 4})

    def test_the_report_counts_the_session_starts_apart_from_the_injections(self):
        started = {"hook": "SessionStart:startup", "stdout": "index", "exit_code": 0, "outcome": "success"}
        sessions = [{"session_start": [started]}, {"session_start": [{**started, "stdout": ""}]}, {"session_start": []}]
        got = injections.report([{"arm": "lessons-b", "invalid": [], "grade": {}, "sessions": sessions}])
        self.assertEqual(got["session_starts"], {"lessons-b": {"sessions": 2, "shown": 1, "bytes": 5}})
        self.assertEqual(got["arms"], {})


@needs_pin
class Pinned(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "state"

    @needs(DECLARED)
    def test_the_pins_and_the_seal_hold(self):
        self.assertEqual(load(HERE / "adapter.py", "value_bench_test_committed_dream_versions").check(), [])

    def test_declare_refuses_a_version_b_with_the_scripts_of_version_a_and_writes_nothing(self):
        before = (HERE / "plan.json").read_bytes()
        argv = ["--pool", "first", "--level", "L2", "--model", "claude-haiku-5-5", "--version-b", PINNED, "--a-passed", "12", "--none-passed", "0", "--of", "30", "--b-start-text", "index of"]
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(declare.shared, "git", return_value=PINNED):
            self.assertEqual(declare.shared.main(argv), 1)
        self.assertIn("same content as version A", out.getvalue())
        self.assertEqual((HERE / "plan.json").read_bytes(), before)

    def test_each_arm_runs_the_scripts_of_its_own_version(self):
        other = Path(self.tmp.name) / "dream" / "scripts"
        other.mkdir(parents=True)
        for path in dva.pool.version_folder("lessons-a").glob("*.mjs"):
            (other / path.name).write_bytes(path.read_bytes())
        (other / "lessons.mjs").write_text((other / "lessons.mjs").read_text() + "// version b\n")
        sha, real = dva.pool.content_sha256(other), dva.pool.export
        self.addCleanup(dva.lessons.cache_clear)
        with mock.patch.dict(dva.VERSIONS, {"b": {"commit": "b", "sha256": sha}}), mock.patch.object(dva, "SMOKE_ARMS", tuple(dva.VERSION_ARMS)), \
                mock.patch.object(dva.pool, "export", lambda commit: (other, sha) if commit == "b" else real(commit)):
            dva.build_templates(self.state, [10])
            case = next(c for c in dva.load_cases()["dev-L2"] if c["scale"] == 10)
            found = {}
            for arm in dva.VERSION_ARMS:
                sb = harness.new_sandbox(Path(self.tmp.name) / "cells", arm)
                dva.prepare(arm, sb, case, self.state)
                found[arm] = (sb.root / "skill" / "dream" / "scripts" / "lessons.mjs").read_text().endswith("// version b\n")
        self.assertEqual(found, {"lessons-a": False, "lessons-b": True})
        self.assertEqual(len(list((self.state / "templates" / "10").glob("lessons-*.done"))), 2)

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_both_versions_run_through_the_driver_and_every_hook_run_is_counted(self):
        self.addCleanup(dva.lessons.cache_clear)
        chosen = [next(c for c in dva.load_cases()[split] if c["scale"] == 10) for split in ("dev-L1", "dev-L3")]
        chosen.append(next(c for c in dva.load_cases()["dev-L3"] if c["id"] == "v2-L3-dev-002"))  # its hook shows another fact
        out = Path(self.tmp.name) / "out"
        with mock.patch.dict(dva.VERSIONS, {"b": dva.VERSIONS["a"]}), mock.patch.object(dva, "SMOKE_ARMS", tuple(dva.VERSION_ARMS)):
            dva.build_templates(self.state, sorted({c["scale"] for c in chosen}))
            self.assertEqual(bench.smoke(dva, self.state, chosen, out), {"passed": [c["id"] for c in chosen], "failed": []})
        cells = [json.loads(p.read_text()) for p in (out / "cells").glob("*.json")]
        self.assertEqual(len(cells), 6)
        for cell in cells:
            self.assertEqual((len(cell["dream"]), len(cell["grade"]["injections"])), (4, 5))
            self.assertEqual([s["off_mechanism"] for s in cell["sessions"]], [[]] * 5)
        named = [r for c in cells if "L1" in c["case"] for r in c["grade"]["injections"] if r["kind"] == "need"]
        self.assertTrue(all(r["helps"] for r in named), named)

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_the_smoke_fails_at_every_level_when_the_hook_of_a_version_shows_nothing(self):
        broken = Path(self.tmp.name) / "dream" / "scripts"
        broken.mkdir(parents=True)
        for path in dva.pool.version_folder("lessons-a").glob("*.mjs"):
            (broken / path.name).write_bytes(path.read_bytes())
        source, start = (broken / "lessons.mjs").read_text(), "export function hook(rawInput) {\n"
        self.assertIn(start, source)
        (broken / "lessons.mjs").write_text(source.replace(start, start + "  throw new Error('broken hook');\n"))
        sha, real = dva.pool.content_sha256(broken), dva.pool.export
        self.addCleanup(dva.lessons.cache_clear)
        chosen = [next(c for c in dva.load_cases()[f"dev-{level}"] if c["scale"] == 10) for level in ("L1", "L2", "L3")]
        with mock.patch.dict(dva.VERSIONS, {"b": {"commit": "b", "sha256": sha}}), mock.patch.object(dva, "SMOKE_ARMS", ("lessons-b",)), \
                mock.patch.object(dva.pool, "export", lambda commit: (broken, sha) if commit == "b" else real(commit)):
            dva.build_templates(self.state, [10])
            got = bench.smoke(dva, self.state, chosen, Path(self.tmp.name) / "out")
        self.assertEqual((got["passed"], len(got["failed"])), ([], 3), got)
        self.assertTrue(all("the prompt hook of lessons-b did not show" in line for line in got["failed"]), got)

    def start_printer(self):
        """A small version B: at a normal start its hook also prints an index of the store, as plain text."""
        scripts = Path(self.tmp.name) / "dream" / "scripts"
        scripts.mkdir(parents=True)
        for path in dva.pool.version_folder("lessons-a").glob("*.mjs"):
            (scripts / path.name).write_bytes(path.read_bytes())
        source, start = (scripts / "lessons.mjs").read_text(), "export function hook(rawInput) {\n"
        self.assertIn(start, source)
        (scripts / "lessons.mjs").write_text(source.replace(
            start, start + "  if (JSON.parse(rawInput).source === 'startup') return 'index of ' + process.env.DREAM_LESSONS_STORE;\n"))
        return scripts, dva.pool.content_sha256(scripts)

    def smoke_b(self, prints, arms=("lessons-b",)):
        (scripts, sha), real = self.start_printer(), dva.pool.export
        self.addCleanup(dva.lessons.cache_clear)
        case, out = next(c for c in dva.load_cases()["dev-L1"] if c["scale"] == 10), Path(self.tmp.name) / "out"
        with mock.patch.dict(dva.VERSIONS, {"b": {"commit": "b", "sha256": sha, "start_text": prints}}), mock.patch.object(dva, "SMOKE_ARMS", arms), \
                mock.patch.object(dva.pool, "export", lambda commit: (scripts, sha) if commit == "b" else real(commit)):
            dva.build_templates(self.state, [10])
            return bench.smoke(dva, self.state, [case], out), {p.stem.split("--")[1]: json.loads(p.read_text()) for p in (out / "cells").glob("*.json")}

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_the_index_of_version_b_is_recorded_in_every_session_and_version_a_prints_nothing(self):
        result, cells = self.smoke_b("index of", tuple(dva.VERSION_ARMS))
        self.assertEqual((len(result["passed"]), result["failed"]), (1, []))
        for arm, printed in (("lessons-a", ""), ("lessons-b", "index of /home/dev/.agent-state/project/dream/lessons\n")):
            rows = [s["session_start"] for s in cells[arm]["sessions"]]
            self.assertEqual(rows, [[{"hook": "SessionStart:startup", "stdout": printed, "exit_code": 0, "outcome": "success"}]] * 5)
            self.assertEqual(len(cells[arm]["grade"]["injections"]), 5)
            self.assertFalse(any("index of" in json.dumps(row) for row in cells[arm]["grade"]["injections"]))
            self.assertEqual([d["session_start"] for d in cells[arm]["dream"]], [[]] * 4)

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_the_smoke_fails_when_a_version_does_not_print_at_a_normal_start_as_declared(self):
        result, _ = self.smoke_b("")
        self.assertRegex(" ".join(result["failed"]), "lessons-b must show 'nothing', and it showed 'index of")
        with mock.patch.dict(dva.VERSIONS, {"a": {**dva.VERSIONS["a"], "start_text": "index of"}}):
            case = next(c for c in dva.load_cases()["dev-L1"] if c["scale"] == 10)
            dva.build_templates(self.state, [10])
            result = bench.smoke(dva, self.state, [case], Path(self.tmp.name) / "silent")
        self.assertRegex(" ".join(result["failed"]), "lessons-a must show 'index of', and it showed ''")

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_a_session_whose_hook_did_not_fire_is_invalid(self):
        dva.build_templates(self.state, [10])
        case = next(c for c in dva.load_cases()["dev-L2"] if c["scale"] == 10)
        sb = harness.new_sandbox(Path(self.tmp.name) / "cells", "w", view=True)
        dva.prepare("lessons-a", sb, case, self.state)
        started = {"hook": "SessionStart:startup", "stdout": "", "exit_code": 0, "outcome": "success"}
        rec, agent = {"argv": ["hello there world"], "parsed": {"session_start": [started]}}, dva.lessons("lessons-a").PlumbingAgent([case])
        agent._hook(sb, "hello there world", sb.new_work())
        self.assertEqual(dva.valid("lessons-a", sb, rec), [])
        self.assertEqual(dva.valid("lessons-a", sb, rec), ["the hook did not fire: it left no output"])
        self.assertEqual(dva.valid("notes", sb, rec), [])
        agent._hook(sb, "hello there world", sb.new_work())
        self.assertEqual(dva.valid("lessons-a", sb, {**rec, "parsed": {"session_start": []}}), [harness.NO_START_HOOK])


if __name__ == "__main__":
    unittest.main()
