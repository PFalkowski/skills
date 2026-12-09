#!/usr/bin/env python3
"""Tests of the freeze, of the scored path of run.py and of the driver scored.py, with no model: python3 test_scored.py"""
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

    def test_every_listed_file_exists_and_arm_b_is_the_one_unfrozen_file(self):
        found = freeze.digests()
        self.assertEqual(sorted(set(os.path.relpath(HERE / f, HERE) for f in freeze.FILES) - set(found) - {"frozen.json"}), [])
        self.assertEqual(freeze.UNFROZEN, ["arm-b-e2.md"])
        self.assertNotIn("arm-b-e2.md", found)
        self.assertEqual(len([k for k in found if k.startswith("cases/test/")]), 186)
        self.assertIn("../../benchmark-skill/scripts/efficient.py", found)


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
                out.write(json.dumps({"case": case, "arm": arm, "valid": True, "passed": rank[case] < self.rates[strata[case]][{"a": "0", "b": "1"}.get(arm, arm)]}) + "\n")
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

    def test_the_planned_maximum_comes_from_the_frozen_sizing_and_fits_the_cap_with_what_is_spent(self):
        self.assertLess(scored.planned_max_usd() + 17.16, 60)

    def test_main_refuses_an_unfrozen_experiment_and_a_placeholder_arm_b(self):
        placeholder = self.dir / "placeholder-b.md"
        placeholder.write_text("PLACEHOLDER: arm B is not written\n", encoding="utf-8")
        read_b = edits.b_paragraph
        with mock.patch.object(scored.freeze, "check", lambda *a: ["run.py: changed or missing"]):
            with self.assertRaises(SystemExit) as stop:
                scored.main(["--state-parent", str(self.dir)])
        self.assertIn("frozen", str(stop.exception))
        with mock.patch.object(scored.freeze, "check", lambda *a: []), mock.patch.object(scored.run, "claude_version", lambda: scored.run.PIN), \
                mock.patch.object(scored.edits, "b_paragraph", lambda: read_b(placeholder)):
            with self.assertRaises(SystemExit) as stop:
                scored.main(["--state-parent", str(self.dir)])
        self.assertIn("arm B is not written", str(stop.exception))
        self.assertEqual(list(self.dir.glob("scored-*")), [])


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
