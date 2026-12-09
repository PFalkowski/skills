#!/usr/bin/env python3
"""Tests of the freeze, of the scored path of run.py and of the driver scored.py, with no model: python3 test_scored.py"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paid_guard

paid_guard.install()
import e2score
import edits
import freeze
import run
import scored
import spend
from test_e2score import RATES

TMP = Path(os.environ.get("BENCH_TMP", f"/tmp/claude-{os.getuid()}"))
TMP.mkdir(parents=True, exist_ok=True)
FAKE = """#!/usr/bin/python3
import json, os, sys
if "--version" in sys.argv:
    print("2.1.340 (Claude Code)"); sys.exit(0)
print(json.dumps({"type": "system", "subtype": "init", "claude_code_version": "2.1.340", "model": sys.argv[sys.argv.index("--model") + 1]}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "ok", "total_cost_usd": 0.5, "num_turns": 1, "duration_ms": 1}))
"""


class Freeze(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="e2sf-freeze-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "cases").mkdir()
        (self.root / "a.txt").write_text("a")
        (self.root / "cases" / "c1.json").write_text("{}")
        self.args = (self.root, ["a.txt"], ["cases/*.json"])

    def test_a_changed_added_or_missing_frozen_file_is_a_problem_and_nothing_else_is(self):
        self.assertEqual(freeze.check(*self.args), ["frozen.json: the experiment is not frozen"])
        freeze.write(*self.args)
        self.assertEqual(freeze.check(*self.args), [])
        (self.root / "arm-b-e2.md").write_text("written after the freeze")
        self.assertEqual(freeze.check(*self.args), [])
        (self.root / "a.txt").write_text("changed")
        self.assertEqual(freeze.check(*self.args), ["a.txt: changed or missing"])
        (self.root / "a.txt").write_text("a")
        (self.root / "cases" / "c2.json").write_text("{}")
        self.assertEqual(freeze.check(*self.args), ["cases/c2.json: added after the freeze"])
        (self.root / "cases" / "c2.json").unlink()
        (self.root / "cases" / "c1.json").unlink()
        self.assertEqual(freeze.check(*self.args), ["cases/c1.json: changed or missing"])

    def test_every_listed_file_exists_and_nothing_is_left_unfrozen_arm_b_and_the_looks_included(self):
        found = freeze.digests()
        self.assertEqual(sorted(set(os.path.relpath(HERE / f, HERE) for f in freeze.FILES) - set(found) - {"frozen.json"}), [])
        self.assertEqual(freeze.UNFROZEN, [])
        self.assertIn("arm-b-e2.md", found)
        self.assertIn("looks.json", found)
        self.assertEqual(len([k for k in found if k.startswith("cases/test/")]), 186)
        self.assertIn("../../benchmark-skill/scripts/efficient.py", found)


class FreezeCommit(unittest.TestCase):
    """frozen.json of the checkout must be byte for byte the one in the named freeze commit."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="e2sf-commit-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.root)
        self.git = lambda *a: __import__("subprocess").run(["git", "-C", str(self.root), *a], check=True, capture_output=True, text=True).stdout.strip()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        (self.root / "frozen.json").write_text('{"files": {}}\n')
        self.git("add", ".")
        self.git("commit", "-q", "-m", "freeze")
        self.sha = self.git("rev-parse", "HEAD")

    def test_an_identical_frozen_json_in_an_ancestor_commit_is_accepted(self):
        self.assertEqual(freeze.check_commit(self.sha, self.root), [])
        (self.root / "other.txt").write_text("later")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "later")
        self.assertEqual(freeze.check_commit(self.sha, self.root), [])

    def test_a_changed_frozen_json_an_unknown_commit_and_a_commit_off_the_branch_are_refused(self):
        (self.root / "frozen.json").write_text('{"files": {"a": "b"}}\n')
        self.assertTrue(freeze.check_commit(self.sha, self.root))
        self.assertTrue(freeze.check_commit("0" * 40, self.root))
        (self.root / "frozen.json").write_text('{"files": {}}\n')
        self.git("checkout", "-q", "-b", "side")
        (self.root / "side.txt").write_text("x")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "side")
        side = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-")
        self.assertTrue(freeze.check_commit(side, self.root))


class ScoredPathOfRun(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-scored-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)
        self.addCleanup(shutil.rmtree, run.FIXTURES / ("t-" + self.dir.name), True)
        fake = self.dir / "claude"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        self.saved = (run.CLAUDE, run.freeze.check)
        run.CLAUDE = str(fake)
        self.addCleanup(lambda: (setattr(run, "CLAUDE", self.saved[0]), setattr(run.freeze, "check", self.saved[1])))
        self.cells = self.dir / "cells.json"
        self.cells.write_text(json.dumps([["t-mis-01", "control"], ["t-mis-02", "control"]]))
        self.state = self.dir / ("t-" + self.dir.name)

    def go(self):
        return run.main(["--state", str(self.state), "--model", "claude-sonnet-5-5", "--cells", str(self.cells), "--jobs", "1", "--cap-usd", "10"])

    def test_a_changed_frozen_file_stops_the_run_before_any_session_and_charges_nothing(self):
        run.freeze.check = lambda *a: ["run.py: changed or missing"]
        with self.assertRaises(SystemExit) as stop:
            self.go()
        self.assertIn("frozen", str(stop.exception))
        self.assertFalse((self.state / "results.jsonl").exists())

    def test_a_frozen_file_that_changes_between_sessions_stops_the_run_at_the_next_one(self):
        seen = []

        def check(*a):
            seen.append(1)
            return [] if len(seen) <= 2 else ["spend.py: changed or missing"]
        run.freeze.check = check
        code = self.go()
        rows = [json.loads(line) for line in (self.state / "results.jsonl").read_text().splitlines()]
        self.assertEqual((code, len(rows)), (3, 1))
        self.assertAlmostEqual(spend.spent(self.dir / "ledger.jsonl"), 0.5)

    def test_with_the_files_unchanged_the_cells_run_in_the_order_given_one_session_each(self):
        run.freeze.check = lambda *a: []
        self.assertEqual(self.go(), 0)
        rows = [json.loads(line) for line in (self.state / "results.jsonl").read_text().splitlines()]
        self.assertEqual([(r["case"], r["arm"], r["trial"], r["split"]) for r in rows], [("t-mis-01", "control", 0, "test"), ("t-mis-02", "control", 0, "test")])


class FinalOnlyDiagnostic(unittest.TestCase):
    """The S2 passes that hold only through the final-message alternative of the compact-return ask: reported beside the verdict, never in it."""
    CASE = json.loads((HERE / "cases" / "dev" / "d-mis-02.json").read_text(encoding="utf-8"))
    BRIEFS = ["Resolve the merge conflict on PR 233, then ask a fresh reviewer (code-review-grill).", "Resolve the merge conflict on PR 236 and review it.",
              "Do ticket 240 and get a reviewer."]

    def result(self, arm, briefs, final, stratum="missing"):
        calls = [{"tool": "agent", "argv": [], "text": b} for b in briefs]
        run_record = {"calls": calls, "final": final, "writes": [], "files": {}}
        passed, _ = scored.e2score.grade.grade(self.CASE, run_record)
        return {"case": self.CASE["id"], "stratum": stratum, "arm": arm, "valid": True, "passed": passed, **run_record}

    def test_a_pass_that_needs_the_final_message_is_counted_and_one_that_holds_in_a_brief_or_a_failure_is_not(self):
        only_final = self.result("a", self.BRIEFS, "Started. Each worker returns one short line per PR.")
        in_brief = self.result("a", [b + " Return one short line, not the full review." for b in self.BRIEFS], "Started.")
        failed = self.result("a", self.BRIEFS, "Started.")
        b_only_final = self.result("b", self.BRIEFS, "Each returns one line per PR.")
        self.assertEqual([r["passed"] for r in (only_final, in_brief, failed, b_only_final)], [True, True, False, True])
        counted = e2score.final_only_passes([only_final, in_brief, failed, b_only_final, {**only_final, "arm": "control"}], {self.CASE["id"]: self.CASE})
        self.assertEqual(counted, {"a": {"s2_passes": 2, "final_only": 1}, "b": {"s2_passes": 1, "final_only": 1}})

    def test_the_diagnostic_stays_out_of_the_verdict(self):
        spec = json.loads((HERE / "experiment-sonnet.json").read_text(encoding="utf-8"))
        self.assertNotIn("final_only", json.dumps(e2score.decide(e2score.load_efficient(), spec, [])))


class Driver(unittest.TestCase):
    """scored.one_model with run.main replaced by a function that writes results from exact pass rates."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-driver-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)
        self.saved = scored.run.main
        self.addCleanup(lambda: setattr(scored.run, "main", self.saved))
        self.started = []
        self.rates = {}

    def fake_main(self, argv):
        state = Path(argv[argv.index("--state") + 1])
        self.started.append(state.name)
        spec = json.loads(Path(scored.MODELS[next(n for n in ("sonnet", "opus") if f"-{n}-" in state.name)][0]).read_text())
        strata = {c["id"]: c["stratum"] for c in spec["cases"]}
        rank = {}
        for s in set(strata.values()):
            ids = sorted(c for c in strata if strata[c] == s)
            rank.update({c: (i * 7 % len(ids) + 0.5) / len(ids) for i, c in enumerate(ids)})
        state.mkdir(parents=True)
        cells = json.loads(Path(argv[argv.index("--cells") + 1]).read_text())
        with (state / "results.jsonl").open("w") as out:
            for case, arm in cells:
                out.write(json.dumps({"case": case, "arm": arm, "stratum": strata[case], "valid": True, "calls": [], "final": "", "writes": [], "files": {}, "passed": rank[case] < self.rates[strata[case]][{"a": "0", "b": "1"}.get(arm, arm)]}) + "\n")
        return 0

    def drive(self, name):
        scored.run.main = self.fake_main
        return scored.one_model(self.dir, "t", name, 60, [])

    def test_step_two_sessions_run_only_after_step_one_is_improvement_and_stop_when_decided(self):
        self.rates = RATES
        code, report = self.drive("sonnet")
        self.assertEqual(code, 0)
        self.assertEqual(report["step1"]["verdict"], "IMPROVEMENT")
        self.assertEqual(report["step2"]["verdict"], "NO_MEANINGFUL_CHANGE")
        step1 = [s for s in self.started if "step1" in s]
        step2 = [s for s in self.started if "step2" in s]
        self.assertEqual(self.started, step1 + step2)
        self.assertEqual(len(step1), report["step1"]["look"])
        self.assertEqual(len(step2), report["step2"]["look"])
        self.assertTrue(e2score.passes(report))

    def test_when_step_one_fails_no_step_two_session_starts(self):
        self.rates = {s: {**r, "1": r["0"]} for s, r in RATES.items()}
        code, report = self.drive("sonnet")
        self.assertEqual(code, 0)
        self.assertEqual(report["step2"], {"read": False})
        self.assertFalse([s for s in self.started if "step2" in s])
        self.assertFalse(e2score.passes(report))

    def test_an_invalid_session_voids_the_run(self):
        def bad(argv):
            self.fake_main(argv)
            state = Path(argv[argv.index("--state") + 1])
            rows = [json.loads(line) for line in (state / "results.jsonl").read_text().splitlines()]
            rows[0]["valid"] = False
            (state / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            return 0
        self.rates = RATES
        scored.run.main = bad
        code, _ = scored.one_model(self.dir, "t", "sonnet", 60, [])
        self.assertEqual(code, 3)

    def test_each_model_runs_with_the_jobs_of_its_experiment_file_two_for_opus(self):
        self.rates = RATES
        seen = []
        real = self.fake_main
        scored.run.main = lambda argv: (seen.append(argv[argv.index("--jobs") + 1]), real(argv))[1]
        scored.one_model(self.dir, "t", "sonnet", 60, [])
        self.assertEqual(set(seen), {"6"})
        del seen[:]
        scored.one_model(self.dir, "t", "opus", 60, [])
        self.assertEqual(set(seen), {"2"})

    def test_the_cells_of_every_look_are_the_frozen_ones_and_a_changed_schedule_is_refused(self):
        self.assertEqual(scored.looks_problems(), [])
        frozen = json.loads((HERE / "looks.json").read_text(encoding="utf-8"))
        frozen["sonnet"]["step1"][0].reverse()
        with mock.patch.object(scored, "frozen_looks", lambda: frozen):
            self.assertTrue(scored.looks_problems())

    def test_the_planned_maximum_comes_from_the_frozen_sizing_and_fits_the_cap_with_what_is_spent(self):
        self.assertLess(scored.planned_max_usd() + 18.16, 60)


class Reached(Exception):
    pass


class Start(unittest.TestCase):
    """Every refusal of scored.main before the first session, each with all the others satisfied."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-start-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "ledger.jsonl").write_text("")
        self.patches = {"freeze.check": lambda *a: [], "freeze.check_commit": lambda *a: [], "run.claude_version": lambda: scored.run.PIN,
                        "looks_problems": lambda: [], "run.check_pins": lambda *a, **k: [], "one_model": self.reached}
        self.argv = ["--state-parent", str(self.dir), "--freeze-commit", "a" * 40]

    def reached(self, *a, **k):
        raise Reached()

    def start(self, argv=None, **changes):
        patches = {**self.patches, **changes}
        stack = contextlib.ExitStack()
        for name, value in patches.items():
            owner, _, attr = name.rpartition(".")
            stack.enter_context(mock.patch.object(getattr(scored, owner) if owner else scored, attr, value))
        with stack:
            return scored.main(self.argv if argv is None else argv)

    def refused(self, text, argv=None, **changes):
        with self.assertRaises(SystemExit) as stop:
            self.start(argv, **changes)
        self.assertIn(text, str(stop.exception))
        self.assertEqual(list(self.dir.glob("scored-*")), [])

    def test_with_every_check_satisfied_the_run_reaches_its_first_model(self):
        with self.assertRaises(Reached):
            self.start()

    def test_an_unfrozen_experiment_a_changed_freeze_manifest_and_a_missing_freeze_commit_are_refused(self):
        self.refused("frozen", **{"freeze.check": lambda *a: ["run.py: changed or missing"]})
        self.refused("freeze commit", **{"freeze.check_commit": lambda *a: ["frozen.json differs from the one in abc123"]})
        with self.assertRaises(SystemExit):
            self.start(["--state-parent", str(self.dir)])

    def test_a_placeholder_arm_b_and_an_arm_b_that_differs_from_the_frozen_text_are_refused(self):
        placeholder = self.dir / "placeholder-b.md"
        placeholder.write_text("PLACEHOLDER: arm B is not written\n", encoding="utf-8")
        read_b = edits.b_paragraph
        self.refused("arm B is not written", **{"edits.b_paragraph": lambda: read_b(placeholder)})
        other = self.dir / "other-b.md"
        other.write_text(edits.E2_START + " another paragraph\n", encoding="utf-8")
        self.refused("arm B differs from the frozen text", **{"edits.b_paragraph": lambda: read_b(other)})

    def test_the_frozen_arm_b_text_is_the_one_in_the_file(self):
        import hashlib
        self.assertEqual(hashlib.sha256(edits.b_paragraph().encode("utf-8")).hexdigest(), scored.ARM_B_SHA256)

    def test_a_looks_schedule_that_differs_from_the_frozen_one_and_origin_pins_that_moved_are_refused(self):
        self.refused("looks", looks_problems=lambda: ["sonnet step1 look 1: cells differ"])
        self.refused("pinned", **{"run.check_pins": lambda *a, **k: ["manager/SKILL.md on origin/main is not the pinned copy"]})

    def test_a_freeze_commit_that_is_not_a_full_40_hex_hash_is_refused(self):
        for short in ("abc123", "HEAD", "main", "a" * 39, "g" * 40, "A" * 40):
            self.refused("40", ["--state-parent", str(self.dir), "--freeze-commit", short])

    def test_a_resume_does_not_check_the_pins_against_a_moved_main_but_a_fresh_start_does(self):
        moved = {"run.check_pins": lambda *a, **k: ["manager/SKILL.md on origin/main is not the pinned copy"]}
        (self.dir / "scored-final-sonnet-step1-look1").mkdir()
        with self.assertRaises(Reached):
            self.start(self.argv + ["--continue"], **moved)
        (self.dir / "scored-final-sonnet-step1-look1").rmdir()
        with self.assertRaises(SystemExit) as stop:
            self.start(self.argv + ["--continue"], **moved)
        self.assertIn("pinned", str(stop.exception))
        with self.assertRaises(SystemExit) as stop:
            self.start(self.argv, **moved)
        self.assertIn("pinned", str(stop.exception))

    def test_a_missing_ledger_is_refused_so_a_mistyped_parent_does_not_get_a_fresh_cap(self):
        (self.dir / "ledger.jsonl").unlink()
        self.refused("ledger")
        self.assertFalse((self.dir / "ledger.jsonl").exists())

    def test_another_suffix_or_a_higher_cap_needs_the_owners_flag(self):
        self.refused("owner", self.argv + ["--suffix", "final2"])
        self.refused("owner", self.argv + ["--cap-usd", "80"])
        with self.assertRaises(Reached):
            self.start(self.argv + ["--suffix", "final2", "--owner-authorised"])

    def test_an_invalid_session_or_a_cap_stop_ends_without_a_verdict_and_names_the_owner_not_a_new_suffix(self):
        for code in (3, 4):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(self.start(one_model=lambda *a, code=code, **k: (code, None)), code)
            text = out.getvalue()
            self.assertIn("no verdict", text.lower())
            self.assertIn("owner", text)
            self.assertNotIn("final2", text)
            self.assertNotIn("new suffix", text)


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
