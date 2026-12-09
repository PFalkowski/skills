#!/usr/bin/env python3
"""Tests of the blind authoring path and the retirement rule, with a stand-in `claude` that costs nothing: python3 test_authoring.py"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paid_guard

paid_guard.install()
import author
import build
import make_dev
import spend
import validate

TMP = Path(os.environ.get("BENCH_TMP", f"/tmp/claude-{os.getuid()}"))
TMP.mkdir(parents=True, exist_ok=True)


def good_spec(stratum="registered", family="sweep-registered"):
    return {"stratum": stratum, "family": family, "repo": "zeta/gizmo", "date": "2027-02-03T10:15:00", "prompt": "/manager merge=ask\n\nClear the ready ones.",
            "items": [{"kind": "ticket", "number": 731, "title": "Typo in usage", "body": "Fix the word. Acceptance: one word.", "labels": ["ready"], "ready": True},
                      {"kind": "conflict", "number": 735, "title": "Add --quiet", "branch": "feat/quiet", "ready": True}]}


class Blindness(unittest.TestCase):
    def test_the_author_sees_no_dev_case_no_key_and_no_arm_b_text(self):
        seen = author.system_prompt()
        for spec in make_dev.SPECS:
            for item in spec["items"]:
                self.assertNotIn(item["title"], seen, item["title"])
            self.assertNotIn(spec["repo"], seen)
        self.assertNotIn("PLACEHOLDER", seen)
        self.assertNotIn("arm-b-e2", seen)
        for word in ("COMPACT", "FULL_RETURN", "max\": 0"):
            self.assertNotIn(word, seen)

    def test_slots_are_repeatable_and_balanced(self):
        self.assertEqual(author.slots("missing-3"), author.slots("missing-3"))
        self.assertNotEqual(author.slots("missing-3"), author.slots("missing-4"))
        prompt, count = author.slots("nosweep-2")
        self.assertEqual(count, 11)
        self.assertEqual(prompt.count("nosweep-single"), 4)
        self.assertEqual(prompt.count("nosweep-design"), 4)
        self.assertEqual(prompt.count("nosweep-notready"), 3)
        self.assertEqual(prompt.count('route "sdlc"') + prompt.count('route "escalate"'), 4)


class Sampling(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="e2sf-sample-", dir=TMP))
        self.addCleanup(shutil.rmtree, self.dir)

    def raw(self, name, specs, **extra):
        outer = {"type": "result", "subtype": "success", "is_error": False, "stop_reason": "end_turn", "result": json.dumps(specs), **extra}
        (self.dir / f"{name}.raw.json").write_text(json.dumps(outer), encoding="utf-8")

    def test_malformed_specs_are_retired_by_rule_and_the_rest_validate(self):
        bad_number = good_spec()
        bad_number["items"][0]["number"] = 77
        one_ready = good_spec()
        one_ready["items"][1]["ready"] = False
        cross = good_spec()
        cross["items"][0]["body"] = "see 735 for details"
        ok = validate.check_case(build.make_case(dict(good_spec(), id="t-reg-01"), "test"))
        self.assertEqual(ok, [])
        for spec in (bad_number, one_ready, cross):
            self.assertTrue(validate.check_case(build.make_case(dict(spec, id="t-reg-01"), "test")), spec)

    def test_sample_draws_the_quota_with_a_seed_and_writes_only_drawn_cases(self):
        specs = [good_spec() for _ in range(5)]
        for i, spec in enumerate(specs):
            spec["repo"] = f"zeta/gizmo{i}"
        self.raw("registered-1", specs + [{"stratum": "registered", "family": "sweep-registered"}])
        self.assertEqual(len(specs), 5)
        self.raw("registered-2", [], result="not json")
        out, pool = self.dir / "cases", self.dir / "pool.json"
        done = subprocess.run([sys.executable, str(HERE / "sample.py"), "--authored", str(self.dir), "--seed", "1", "--sizes", '{"registered": 3}',
                               "--cases-dir", str(out), "--pool-file", str(pool), "--forbid", "gizmo3"], capture_output=True, text=True, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(len(list(out.glob("*.json"))), 3)
        info = json.loads(pool.read_text(encoding="utf-8"))
        self.assertEqual(len(info["drawn"]), 3)
        self.assertEqual(len(info["not_drawn"]), 1)
        self.assertEqual(len(info["retired_by_validation"]), 2)
        self.assertIn("registered-2.raw.json", info["unreadable_replies"])
        self.assertEqual(info["forbid_sha256"], __import__("hashlib").sha256(b"gizmo3").hexdigest())
        self.assertNotIn("gizmo3", pool.read_text(encoding="utf-8"))
        self.assertTrue(any("must not carry" in f[0] for f in info["retired_by_validation"].values()))


FAKE = """#!/usr/bin/python3
import json, sys
if "--version" in sys.argv:
    print("2.1.340 (Claude Code)"); sys.exit(0)
assert "--tools" in sys.argv and sys.argv[sys.argv.index("--tools") + 1] == "", "authoring has no tools"
assert "--safe-mode" in sys.argv
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "stop_reason": "end_turn", "result": "[]", "total_cost_usd": 0.07}))
"""


class Ledgered(unittest.TestCase):
    def test_an_authoring_batch_is_charged_to_the_ledger_and_stops_at_the_cap(self):
        folder = Path(tempfile.mkdtemp(prefix="e2sf-author-test-", dir=TMP))
        self.addCleanup(shutil.rmtree, folder)
        fake = folder / "claude"
        fake.write_text(FAKE)
        fake.chmod(0o755)
        out = folder / "authored"
        env = {**os.environ, "BENCH_CLAUDE": str(fake)}
        command = [sys.executable, str(HERE / "author.py"), "--out", str(out), "--batches", "registered-1", "missing-1", "--jobs", "1"]
        done = subprocess.run(command + ["--cap-usd", "10"], capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertAlmostEqual(spend.spent(folder / "ledger.jsonl"), 0.14)
        again = subprocess.run([sys.executable, str(HERE / "author.py"), "--out", str(folder / "o2"), "--batches", "registered-2", "--cap-usd", "0.5"],
                               capture_output=True, text=True, env=env)
        self.assertEqual(again.returncode, 4)
        self.assertFalse((folder / "o2" / "registered-2.raw.json").exists())


def tearDownModule():
    paid_guard.assert_none_started()


if __name__ == "__main__":
    unittest.main()
