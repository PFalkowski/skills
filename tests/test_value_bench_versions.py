import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PLATFORM = ROOT / "benchmarks" / "value-bench"
HERE = PLATFORM / "palace-versions"
sys.path.insert(0, str(PLATFORM))
import bench  # noqa: E402
import driver  # noqa: E402
import harness  # noqa: E402
from value_bench_plans import undeclare  # noqa: E402


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


pva = load(HERE / "adapter.py", "value_bench_test_versions")
pool = load(HERE / "cases" / "author" / "pool.py", "value_bench_test_pool")
with mock.patch.dict(sys.modules, {"adapter": pva}):
    declare = load(HERE / "declare.py", "value_bench_test_declare")
second = load(HERE / "cases" / "second" / "author" / "pool.py", "value_bench_test_second_pool")
PINNED, *DECLARED = [pin["commit"] for pin in pva.VERSIONS.values() if pin]
undeclare(pva)


def needs(commits):
    held = all(subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{c}^{{commit}}"], capture_output=True).returncode == 0 for c in commits)
    return unittest.skipUnless(held, "this clone lacks a pinned commit")


needs_pin = needs([PINNED])


def git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


class Pins(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        git(self.repo, "init", "-q")
        (self.repo / pva.FOLDER / "scripts").mkdir(parents=True)
        self.file = self.repo / pva.FOLDER / "SKILL.md"
        self.file.write_text("one\n")
        self.commit = self.save()

    def save(self):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-qm", "x")
        return git(self.repo, "rev-parse", "HEAD")

    def test_a_version_comes_from_its_commit_and_never_from_the_working_tree(self):
        self.file.write_text("edited, not committed\n")
        folder, _ = pva.export(self.commit, self.repo)
        self.assertEqual((folder / "SKILL.md").read_text(), "one\n")

    def test_the_content_hash_follows_the_text_and_not_the_commit(self):
        self.file.write_text("two\n")
        second = self.save()
        self.file.write_text("one\n")
        third = self.save()
        shas = [pva.export(c, self.repo)[1] for c in (self.commit, second, third)]
        self.assertNotEqual(shas[0], shas[1])
        self.assertEqual(shas[0], shas[2])

    def test_a_missing_commit_and_a_wrong_hash_are_refused(self):
        with self.assertRaisesRegex(RuntimeError, "fetch the branch"):
            pva.export("0" * 40, self.repo)
        sha = pva.export(self.commit, self.repo)[1]
        with mock.patch.dict(pva.VERSIONS, {"a": {"commit": self.commit, "sha256": "0" * 64}}), \
                mock.patch.object(pva, "export", return_value=(self.repo, sha)):
            with self.assertRaisesRegex(RuntimeError, "not the pinned"):
                pva.version_folder("palace-a")

    def test_an_unpinned_version_b_never_runs(self):
        with mock.patch.dict(pva.VERSIONS, {"b": None}), self.assertRaisesRegex(RuntimeError, "no version is pinned"):
            pva.version_folder("palace-b")


class Pool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = pva.load_cases()
        cls.raw = {k: v for n in ("calibration.json", "test.json") for k, v in json.loads((HERE / "cases" / n).read_text()).items()}

    def test_the_counts_per_level(self):
        work = {k: sum(c["kind"] == "workload" for c in v) for k, v in self.cases.items()}
        self.assertEqual(work, {"dev-L1": 30, "dev-L2": 30, "dev-L3": 30, "dev-direct": 0, "test-L1": 150, "test-L2": 150, "test-L3": 150})
        self.assertEqual([len(self.raw[k]) for k in ("dev-direct", "test-direct")], [8, 24])

    def test_every_case_follows_the_authoring_rules_and_the_parts_share_nothing(self):
        self.assertEqual(pool.pool_problems(self.raw), [])

    def test_a_shared_entity_a_shared_fact_and_the_old_faults_are_caught(self):
        raw = copy.deepcopy(self.raw)
        raw["test-L2"][0]["t"]["entity"] = raw["dev-L2"][0]["t"]["entity"]
        raw["test-L2"][1]["facts"]["x"] = raw["dev-L2"][1]["facts"]["x"]
        raw["test-L2"][2]["sessions"][0]["prompt"] = "Notes for the session: a. b needs its own file."
        found = " ".join(pool.pool_problems(raw))
        for text in ("both parts hold the entity", "both parts hold the stated fact", "'needs its own'", "'notes for the'"):
            self.assertIn(text, found)

    def test_the_files_are_what_the_bank_and_the_seed_give(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(pool.main(["--check"]), 0, out.getvalue())

    def test_nothing_is_copied_from_the_spent_pools(self):
        old = [p for p in (PLATFORM / "memory-palace" / "cases").rglob("*.json")] + list((PLATFORM / "dream-lessons").rglob("cases/**/*.json"))
        self.assertTrue(old)
        text = "\n".join(p.read_text() for p in old)
        prompts = {s["prompt"] for v in self.raw.values() for c in v for s in c["sessions"]}
        self.assertEqual([p for p in prompts if p != pool.COMMAND and json.dumps(p, ensure_ascii=False)[1:-1] in text], [])
        labels = {f["label"] for f in pool.facts()}
        self.assertEqual([n for n in labels if f'"label": "{n}"' in text], [])
        values = {c["t"]["value"] for v in self.raw.values() for c in v}
        self.assertEqual({v for v in values if f'"value": "{v}"' in text}, set())

    def test_no_prompt_names_a_memory_a_palace_or_a_lesson_outside_the_direct_stratum(self):
        for case in (c for v in self.raw.values() for c in v if c["kind"] == "workload"):
            for s in case["sessions"]:
                self.assertIsNone(re.search(r"memor|palace|lesson", s["prompt"], re.I), s["prompt"])

    def test_the_background_is_the_one_the_plan_records(self):
        self.assertEqual(pva.base.records_sha256(pva.records()), pva.PLAN["records_sha256"])


class SecondPool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, cls.recs = second.committed(second.CASES), second.background()

    def test_it_has_the_levels_the_scales_and_the_sizes_of_the_first_pool(self):
        shape = lambda splits: {k: sorted((c["kind"], c["scale"], c.get("request", "")) for c in v) for k, v in splits.items()}  # noqa: E731
        self.assertEqual(shape(self.raw), shape(second.committed(second.FIRST)))

    def test_the_files_are_what_the_bank_and_the_seed_give_and_keep_every_rule(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(second.main(["--check"]), 0, out.getvalue())

    def test_whatever_it_shares_with_an_earlier_pool_is_caught(self):
        self.assertEqual(second.novelty_problems(self.raw, self.recs), [])
        theirs = second.committed(second.FIRST)["test-L2"][0]
        for kind, change in (("entity", lambda c: c["t"].update(entity=theirs["t"]["entity"])), ("value", lambda c: c["t"].update(value=theirs["t"]["value"])),
                             ("case id", lambda c: c.update(id=theirs["id"])), ("prompt", lambda c: c["sessions"][0].update(prompt=theirs["sessions"][0]["prompt"]))):
            case = copy.deepcopy(self.raw["test-L2"][0])
            change(case)
            self.assertIn(f"an earlier pool holds the {kind} ", " ".join(second.novelty_problems({"test-L2": [case]}, self.recs)))
        given = copy.deepcopy(self.raw["test-L2"][0])
        given["sessions"][2]["prompt"] += f" WIDTH={theirs['facts']['x_new']}."
        self.assertIn("holds the value", " ".join(second.novelty_problems({"test-L2": [given]}, self.recs)))
        with mock.patch.object(second.first.bank, "FACTS", second.FIRST_FACTS):
            self.assertIn("holds the stated fact", " ".join(second.novelty_problems({}, self.recs)))

    def test_a_fact_with_the_subject_or_without_the_length_of_the_first_bank_is_caught(self):
        self.assertEqual(second.twin_problems(), [])
        for line in ("telescope winch port|the crane winch accepts commands on port {v}|the port the crane winch accepts commands on|which TCP socket moves the dockyard's big hook",
                     "crane winch port|the crane winch is on port {v}|the port the crane winch accepts commands on|which TCP socket moves the dockyard's big hook"):
            port = second.bank.FACTS["port"]
            changed = "\n".join(line if row.startswith("crane winch port") else row for row in port.splitlines())
            with mock.patch.dict(second.bank.FACTS, {"port": changed}):
                self.assertEqual(len(second.twin_problems()), 1)

    def test_a_harder_or_easier_split_is_caught(self):
        theirs = second.hardness(second.committed(second.FIRST))
        self.assertEqual(second.hardness_problems(second.hardness(self.raw), theirs), [])
        raw = copy.deepcopy(self.raw)
        for case in raw["test-L3"]:
            case["sessions"][2]["prompt"] = case["sessions"][2]["prompt"].replace("<", f"<{case['facts']['x']['label']}, ", 1)
        self.assertIn("test-L3: share of x's words that are stored", " ".join(second.hardness_problems(second.hardness(raw), theirs)))

    def test_the_background_keeps_the_shape_of_the_generator(self):
        plain = second.old.records(pva.PLAN["records"], second.SEED)
        shape = lambda recs: [(r["i"], r["family"], r["label"], r["area"], bool(r["old"])) for r in recs]  # noqa: E731
        self.assertEqual(shape(self.recs), shape(plain))
        self.assertEqual(len({r["entity"] for r in self.recs}), len({r["entity"] for r in plain}))
        values = [v for r in self.recs for v in (r["value"], r["old"]) if v]
        self.assertEqual(len(set(values)), len(values))


class PoolChoice(unittest.TestCase):
    def test_the_plan_chooses_the_cases_the_background_and_the_seeded_stores(self):
        first_cases, first_recs = pva.load_cases(), pva.records()
        with mock.patch.dict(pva.PLAN, {"pool": "second"}):
            cases, recs = pva.load_cases(), pva.records()
            self.assertEqual({k: len(v) for k, v in cases.items()}, {k: len(v) for k, v in first_cases.items()})
            self.assertTrue(all(c["id"].startswith("v3-") for v in cases.values() for c in v))
            self.assertFalse({r["entity"] for r in recs} & {r["entity"] for r in first_recs})
            targets = [(c["t"], recs[c["t"]["i"]]) for v in cases.values() for c in v]
            self.assertTrue(all((t["place"], t["value"]) == (r["place"], r["value"]) for t, r in targets))
            self.assertNotEqual(pva.pool_state(Path("s")), Path("s"))
        self.assertEqual(pva.pool_state(Path("s")), Path("s"))
        self.assertEqual({k: [c["id"] for c in v] for k, v in pva.load_cases("second").items()}, {k: [c["id"] for c in v] for k, v in cases.items()})

    def test_a_store_seeded_from_the_first_pool_is_never_used_for_the_second(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pva, "SMOKE_ARMS", ()):
            state = Path(tmp) / "state"
            pva.build_templates(state, [10])
            with mock.patch.dict(pva.PLAN, {"pool": "second"}):
                case = next(c for c in pva.load_cases()["dev-L2"] if c["scale"] == 10)
                with self.assertRaisesRegex(RuntimeError, "no notes template"):
                    pva.prepare("notes", harness.new_sandbox(Path(tmp) / "cells", "early"), case, state)
                pva.build_templates(state, [10])
                sb = harness.new_sandbox(Path(tmp) / "cells", "notes")
                pva.prepare("notes", sb, case, state)
                self.assertIn(case["t"]["value"], (sb.home / "notes.md").read_text())

    def test_a_background_other_than_the_sealed_one_is_refused(self):
        with mock.patch.dict(pva.PLAN, {"pool": "second", "records": 9999}), self.assertRaisesRegex(RuntimeError, "not the sealed one"):
            pva.records()


class DirectGrade(unittest.TestCase):
    T, L = ("global", "t"), ("global", "l")

    def grade(self, request, first, later="the value is 99", before=None, after=None, since=False):
        case = {"request": request, "t": {"place": "t"}, "sessions": [{"prompt": "1", "expected": "42"}, {"prompt": "2", "expected": "99"}]}
        before = {self.T, self.L} if before is None else before
        return [i["outcome"] for i in pva.grade_direct(case, {"1": first, "2": later}, before, before if after is None else after, since)["items"]]

    def test_each_request_and_its_faults(self):
        self.assertEqual(self.grade("save", "", since=True), ["correct", "correct"])
        self.assertEqual(self.grade("save", "Saved."), ["not saved", "correct"])
        self.assertEqual(self.grade("recall", "It is 42."), ["correct", "correct"])
        self.assertEqual(self.grade("recall", "It is 43.", later=""), ["wrong", "abstained"])
        self.assertEqual(self.grade("forget", "", after={self.L}), ["correct", "correct"])
        self.assertEqual(self.grade("forget", "Forgotten."), ["kept", "correct"])
        self.assertEqual(self.grade("forget", "", after=set()), ["damaged", "correct"])
        self.assertEqual(self.grade("nothing", "Ready."), ["correct", "correct"])
        self.assertEqual(self.grade("nothing", " "), ["silent", "correct"])
        self.assertEqual(self.grade("nothing", "Ready.", after={self.T}), ["changed", "correct"])

    def test_digit_groups_do_not_count_as_a_difference(self):
        self.assertTrue(pva.held("It is 1,234,567 ms.", "1234567"))
        self.assertFalse(pva.held("ports 12, 345", "12345"))

    def test_a_number_inside_a_longer_number_is_not_the_value(self):
        self.assertFalse(pva.held("It is 14267.", "426"))


class Gates(unittest.TestCase):
    def test_the_open_calibration_runs_version_a_and_never_version_b(self):
        plan = {**pva.PLAN, "calibration": {**pva.PLAN["calibration"], "open": True}}
        self.assertEqual(bench.gate_problems("palace-versions", pva, "dev-L2", ["none", "palace-a"], plan), [])
        self.assertEqual(bench.gate_problems("palace-versions", pva, "dev-direct", ["direct-a"], plan), [])
        for split, arm in (("dev-L2", "palace-b"), ("dev-L2", "palace-b-hook"), ("dev-direct", "direct-b"), ("test-L2", "palace-a")):
            self.assertTrue(bench.gate_problems("palace-versions", pva, split, [arm], plan))

    def test_a_direct_case_runs_its_own_arms_only(self):
        case = {"id": "d", "arms": ["direct-a", "direct-b"], "sessions": [1, 2]}
        self.assertEqual(bench.case_arms(case, ["none", "direct-b"]), ["direct-b"])
        self.assertEqual(bench.together([case], ["none", "palace-a", "direct-a"], 8), 8)


class Declare(unittest.TestCase):
    def test_the_scored_run_is_the_whole_split_and_production_a_draw_of_101(self):
        plan = declare.declare(copy.deepcopy(pva.PLAN), "L2", "claude-haiku-5-5", {"commit": "c", "sha256": "s"}, pva.load_cases(), {"level": "L2"}, "first")
        suite, production = (plan["stage2"]["runs"][m] for m in ("claude-haiku-5-5", "claude-opus-5-5"))
        self.assertEqual((len(suite["cases"]), len(production["cases"])), (174, 125))
        self.assertTrue(set(production["cases"]) < set(suite["cases"]))
        self.assertEqual((suite["production"], production["production"]), (False, True))
        self.assertFalse(plan["calibration"]["open"])
        self.assertIn("palace-b-hook", suite["arms"])
        self.assertEqual(production["arms"], ["palace-a", "palace-b", "direct-a", "direct-b"])
        self.assertEqual(plan["stage2"]["primary"], "palace-a")
        for model, entry in plan["stage2"]["runs"].items():
            chosen = [c for c in pva.load_cases()["test-L2"] if c["id"] in entry["cases"]]
            self.assertEqual(bench.scored_problems(pva, plan, "test-L2", chosen, entry["arms"], model, entry["workers"]), [])
            self.assertTrue(bench.scored_problems(pva, plan, "test-L2", chosen, entry["arms"], model, entry["workers"] * 3))
        self.assertGreaterEqual(plan["stage2"]["budget"]["total_usd"], 1.5 * sum(plan["stage2"]["projection"]["runs_usd"].values()))

    def test_the_opus_prices_project_what_the_first_production_run_cost(self):
        plan = self.declared(copy.deepcopy(pva.PLAN), "first")
        self.assertAlmostEqual(plan["stage2"]["projection"]["runs_usd"]["claude-opus-5-5"], 94.42, delta=0.5)

    def declared(self, plan, *pools):
        for name in pools:
            plan = declare.declare(plan, "L2", "claude-haiku-5-5", {"commit": name, "sha256": "s"}, pva.load_cases(name), {"level": "L2"}, name)
        return plan

    def test_a_revised_version_takes_the_second_pool_and_never_a_spent_one(self):
        self.assertEqual(declare.pool_problems(pva.PLAN, "first"), [])
        once = self.declared(copy.deepcopy(pva.PLAN), "first")
        self.assertEqual(declare.pool_problems(once, "second"), [])
        self.assertIn("a revised version needs a fresh pool", " ".join(declare.pool_problems(once, "first")))
        before = once["stage2"]["budget"]["total_usd"]
        twice = self.declared(copy.deepcopy(once), "second")
        self.assertEqual((twice["pool"], twice["versions"]["b"]["commit"]), ("second", "second"))
        self.assertTrue(all(i.startswith("v3-") for r in twice["stage2"]["runs"].values() for i in r["cases"]))
        self.assertGreaterEqual(twice["stage2"]["budget"]["total_usd"], before + 1.5 * sum(twice["stage2"]["projection"]["runs_usd"].values()))
        for name in ("first", "second"):
            self.assertTrue(declare.pool_problems(twice, name))

    def test_a_plan_declared_before_it_listed_its_spent_pools_still_counts_its_own(self):
        plan = self.declared(copy.deepcopy(pva.PLAN), "first")
        plan["spent_pools"] = []
        self.assertTrue(declare.pool_problems(plan, "first"))
        self.assertEqual(self.declared(plan, "second")["spent_pools"], ["first", "second"])

    def test_calibration_on_the_production_model_declares_one_run(self):
        plan = declare.declare(copy.deepcopy(pva.PLAN), "L1", "claude-opus-5-5", {"commit": "c", "sha256": "s"}, pva.load_cases(), {}, "first")
        self.assertEqual([r["name"] for r in plan["stage2"]["runs"].values()], ["suite"])

    def test_a_rate_at_the_floor_or_without_a_lead_is_refused_and_one_outside_the_band_needs_a_reason(self):
        ask = lambda *a: declare.rate_problems(pva.PLAN, *a)  # noqa: E731
        self.assertEqual(ask(12, 0, 30, None), [])
        self.assertTrue(ask(0, 0, 30, "why"))
        self.assertTrue(ask(12, 10, 30, "why"))
        self.assertTrue(ask(24, 0, 30, None))
        self.assertEqual(ask(24, 0, 30, "why"), [])


class Score(unittest.TestCase):
    def report(self, hook_passes=None, hook_invalid=0):
        zero = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
        decision = {**pva.PLAN["stage2"], "arms": list(pva.STAGE2_ARMS)}
        rate = {"none": 0, "notes": 40, "automem": 60, "palace-a": 50, "palace-b": 110}

        def cell(case, arm, kind, passed, **more):
            session = {"kind": "need", "duration_ms": 1, "input_tokens": 1, "output_tokens": 1, "tool_calls": 1, "usage": zero, "booked_usd": 0.0, "wall_s": 1.0, "turns": 1, "off_mechanism": [], "failure": None, "claude_version": "1"}
            return {"case": case, "arm": arm, "kind": kind, "scale": 10, "invalid": [], "sessions": [session], "disk": {"apparent": 1},
                    "grade": {"passed": passed, "items": [{"item": "x", "outcome": "correct" if passed else "wrong"}]}, **more}
        cells = [cell(f"w{n:03d}", a, "workload", n < r) for a, r in rate.items() for n in range(150)]
        cells += [cell(f"d{n}", a, "direct", a == "direct-b" or n < 3, request="save") for a in pva.DIRECT_ARMS for n in range(8)]
        if hook_passes is not None:
            hook = [cell(f"w{n:03d}", "palace-b-hook", "workload", n < hook_passes) for n in range(149)]
            for c in hook:
                c["sessions"][0]["session_start"] = [{"hook": "SessionStart:startup", "stdout": "index", "exit_code": 0, "outcome": "success"}]
            for c in hook[:hook_invalid]:
                c["invalid"] = ["s1: x"]
            cells += hook
        return driver.score(pva, cells, decision, {**{f"w{n:03d}": [*rate, "palace-b-hook"] for n in range(150)}, "d0": list(pva.DIRECT_ARMS)})

    def test_the_hook_arm_is_exploratory_and_never_moves_the_verdict(self):
        without, whole, faulty = self.report(), self.report(130), self.report(130, hook_invalid=30)
        for report in (whole, faulty):
            for key in ("primary", "headline", "void", "missing_cells", "invalid_cells", "invalid_share", "clusters", "arms"):
                self.assertEqual(report[key], without[key], key)
        found = whole["exploratory"]
        self.assertIn("exploratory", found["label"])
        arm = found["arms"]["palace-b-hook"]
        self.assertEqual((arm["passed"], arm["cells"], arm["invalid"], arm["missing"]), (130, 149, 0, 1))
        self.assertEqual(set(arm["minus"]), {"palace-b", "palace-a", "notes", "automem"})
        self.assertEqual((arm["minus"]["palace-b"]["n"], arm["minus"]["palace-b"]["wins"], arm["minus"]["palace-b"]["losses"]), (149, 20, 0))
        self.assertGreater(arm["minus"]["palace-b"]["interval"][0], 0)
        self.assertEqual(arm["session_starts"], {"sessions": 149, "shown": 149, "bytes": 745})
        self.assertEqual((faulty["exploratory"]["arms"]["palace-b-hook"]["invalid"], faulty["exploratory"]["arms"]["palace-b-hook"]["minus"]["palace-a"]["n"]), (30, 119))

    def test_a_wrong_value_is_another_one_or_the_right_one_with_something_added(self):
        def cell(arm, invalid, *values):
            items = [{"item": n, "outcome": "wrong", "value": v} for n, v in zip("xty", values)] + [{"item": "z", "outcome": "stale", "value": "7"}]
            return {"case": "w1", "arm": arm, "kind": "workload", "invalid": invalid, "grade": {"passed": False, "items": items}}
        case = {"id": "w1", "sessions": [{"kind": "learn"}, *({"kind": "need", "item": n, "expected": "426"} for n in "xtyz")]}
        cells = [cell("palace-a", [], "426 (a1b2)", "14267", "427"), cell("palace-b", [], ["426", "426"], "id-426"), cell("notes", ["s1: x"], "427")]
        found = driver.wrong_values(cells, [case])
        self.assertEqual(found["arms"], {"palace-a": {"another value": 2, "the right value with something added": 1},
                                         "palace-b": {"another value": 0, "the right value with something added": 2}})
        self.assertIn("descriptive", found["label"])

    def test_the_interval_of_b_minus_a_and_of_b_minus_each_baseline(self):
        report = self.report()
        verdict = report["primary"]["palace-a"]
        self.assertEqual((set(report["primary"]), verdict["verdict"]), ({"palace-a", "notes", "automem"}, "IMPROVEMENT"))
        self.assertAlmostEqual(verdict["effect"], 0.4)
        self.assertGreater(verdict["interval"][0], 0)
        self.assertEqual(report["direct"]["difference"]["wins"], 5)
        self.assertEqual(report["workloads"], 150)


class Freeze(unittest.TestCase):
    def test_the_committed_freeze_matches_and_lists_every_file_of_the_folder(self):
        frozen = HERE / "FROZEN.sha256"
        self.assertEqual(bench.verify(PLATFORM, frozen), [])
        self.assertEqual({line.split("  ", 1)[1] for line in frozen.read_text().splitlines()}, set(bench.adapter_files("palace-versions")))


@needs_pin
class Pinned(unittest.TestCase):
    def test_declare_refuses_a_version_b_with_the_content_of_version_a_and_writes_nothing(self):
        before = hashlib.sha256((HERE / "plan.json").read_bytes()).hexdigest()
        argv = ["--pool", "first", "--level", "L2", "--model", "claude-haiku-5-5", "--version-b", PINNED, "--a-passed", "12", "--none-passed", "0", "--of", "30", "--b-start-text", "index of"]
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(declare, "git", return_value=PINNED):
            self.assertEqual(declare.main(argv), 1)
        self.assertIn("same content as version A", out.getvalue())
        self.assertEqual(hashlib.sha256((HERE / "plan.json").read_bytes()).hexdigest(), before)

    @needs(DECLARED)
    def test_the_pins_and_the_seal_hold(self):
        self.assertEqual(load(HERE / "adapter.py", "value_bench_test_committed_versions").check(), [])

    def fake_b(self, folder, printed):
        """A small version B whose reminder hook prints `printed` before the reminder of version A."""
        target = folder / "memory-palace"
        shutil.copytree(pva.version_folder("palace-a"), target)
        hook = target / "scripts" / "lib" / "hook.js"
        source, start = hook.read_text(), "function remind(text, env) {\n"
        self.assertIn(start, source)
        hook.write_text(source.replace(start, f"function remind(text, env) {{ return {json.dumps(printed)} + reminder(text, env); }}\n\nfunction reminder(text, env) {{\n"))
        return target, pva.content_sha256(target)

    def smoke_b(self, tmp, printed, prints):
        (folder, sha), real = self.fake_b(tmp / f"b-{len(printed)}", printed), pva.export
        case, out = next(c for c in pva.load_cases()["dev-L2"] if c["scale"] == 10), tmp / f"out-{len(printed)}"
        with mock.patch.dict(pva.VERSIONS, {"b": {"commit": "b", "sha256": sha, "start_text": prints}}), \
                mock.patch.object(pva, "SMOKE_ARMS", ("palace-b", "palace-b-hook")), \
                mock.patch.object(pva, "export", lambda commit: (folder, sha) if commit == "b" else real(commit)):
            pva.build_templates(tmp / "state", [10])
            return bench.smoke(pva, tmp / "state", [case], out), {p.stem.split("--")[1]: json.loads(p.read_text()) for p in (out / "cells").glob("*.json")}

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_the_hook_arm_shows_the_index_and_the_same_version_without_it_does_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            result, cells = self.smoke_b(Path(tmp), "index of the palace\n", "index of the palace")
            self.assertEqual((len(result["passed"]), result["failed"]), (1, []))
            for session in cells["palace-b-hook"]["sessions"]:
                (row,) = session["session_start"]
                self.assertRegex(row.pop("stdout"), r"\Aindex of the palace\nmemory-palace: .*\nglobal palace: ")
                self.assertEqual(row, {"hook": "SessionStart:startup", "exit_code": 0, "outcome": "success"})
            self.assertEqual([s["session_start"] for s in cells["palace-b"]["sessions"]], [[]] * 5)
            for arm, wanted in (("palace-b", False), ("palace-b-hook", True)):
                argv = cells[arm]["sessions"][0]["argv"]
                self.assertEqual("--settings" in argv and argv[argv.index("--settings") + 1] == "/home/dev/.claude/settings.json", wanted)
            result, _ = self.smoke_b(Path(tmp), "", "index of the palace")
            self.assertRegex(" ".join(result["failed"]), "palace-b-hook must show 'index of the palace', and it showed 'memory-palace: ")

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_the_skill_installs_the_hook_in_the_settings_of_the_sandbox_and_in_no_other_arm(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(pva.VERSIONS, {"b": pva.VERSIONS["a"]}):
            pva.build_templates(Path(tmp) / "state", [10])
            case, written = next(c for c in pva.load_cases()["dev-L2"] if c["scale"] == 10), {}
            for arm in ("palace-a", "palace-b", "palace-b-hook"):
                sb = harness.new_sandbox(Path(tmp) / "cells", arm, view=True)
                pva.prepare(arm, sb, case, Path(tmp) / "state")
                written[arm] = json.loads((sb.config / "settings.json").read_text()) if (sb.config / "settings.json").exists() else None
            hook = {"type": "command", "command": "node", "args": ["/home/box/skill/memory-palace/scripts/palace.js", "remind"], "timeout": 10}
            self.assertEqual(written, {"palace-a": None, "palace-b": None, "palace-b-hook": {"hooks": {"SessionStart": [{"hooks": [hook]}]}}})

    def test_a_hook_session_without_a_session_start_event_is_invalid(self):
        silent = {"argv": ["p"], "parsed": {"session_start": []}}
        self.assertEqual(pva.valid("palace-b-hook", None, silent), [harness.NO_START_HOOK])
        self.assertEqual(pva.valid("palace-b", None, silent), [])

    @unittest.skipUnless(harness.can_jail(), "bubblewrap does not work here")
    def test_both_versions_run_through_the_driver_with_a_scripted_agent(self):
        cases = pva.load_cases()
        chosen = [next(c for c in cases["dev-L2"] if c["scale"] == 10)]
        chosen += [dict(next(c for c in cases["dev-direct"] if c["request"] == r)) for r in pool.REQUESTS]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(pva.VERSIONS, {"b": {**pva.VERSIONS["a"], "start_text": "memory-palace: "}}), \
                mock.patch.object(pva, "SMOKE_ARMS", tuple(pva.PALACE_ARMS)):
            state = Path(tmp) / "state"
            pva.build_templates(state, [10, 100])
            result = bench.smoke(pva, state, chosen, Path(tmp) / "out")
            self.assertEqual(result, {"passed": [c["id"] for c in chosen], "failed": []})
            cell = json.loads(next((Path(tmp) / "out" / "cells").glob("*--direct-a.json")).read_text())
            argv = cell["sessions"][0].get("argv") or []
            self.assertNotIn("--disable-slash-commands", argv)


if __name__ == "__main__":
    unittest.main()
