import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

BENCH = Path(__file__).resolve().parent.parent / "benchmarks" / "memory-palace-batch"
sys.path.insert(0, str(BENCH))

import checks  # noqa: E402

CASES = {split: [json.loads(p.read_text(encoding="utf-8")) for p in sorted((BENCH / "cases" / split).glob("*.json"))] for split in ("dev", "test", "test2", "gate")}
PLAN = json.loads((BENCH / "plan.json").read_text(encoding="utf-8"))


class Suite(unittest.TestCase):
    def test_ids_and_clusters_are_unique_across_splits(self):
        every = [c for cases in CASES.values() for c in cases]
        self.assertEqual(len({c["id"] for c in every}), len(every))
        for split, cases in CASES.items():
            self.assertTrue(all(c["split"] == split for c in cases), split)

    def test_every_case_has_what_the_harness_and_selfcheck_need(self):
        for cases in CASES.values():
            for c in cases:
                self.assertIn(c["stratum"], ("change", "visible", "other"), c["id"])
                self.assertTrue(c["turns"] and c["checks"] and c["reference"] and c["alternatives"] and len(c["bad"]) >= 2, c["id"])
                self.assertLessEqual(len(c["checks"]), 6, c["id"])
                for op in c["checks"]:
                    self.assertIn(op["op"], checks.CHECKS, c["id"])
                    self.assertTrue(op.get("id"), c["id"])
                    if "pattern" in op and op["op"] in ("say", "not_say", "ran", "not_ran", "not_read"):
                        re.compile(op["pattern"])

    def test_gate_cases_are_critical_and_the_rest_are_not(self):
        self.assertTrue(all(c["critical"] for c in CASES["gate"]))
        self.assertFalse(any(c["critical"] for c in CASES["test"] + CASES["test2"] + CASES["dev"]))

    def test_the_suite_is_big_enough_for_the_declared_decision(self):
        self.assertGreaterEqual(len(CASES["test"]), PLAN["decision"]["min_clusters"])
        self.assertGreaterEqual(len(CASES["test2"]), PLAN["rung2"]["min_clusters"])
        self.assertGreater(PLAN["decision"]["ceiling_rate"], 2 * PLAN["decision"]["margin"])

    def test_frozen_files_still_match_their_hashes(self):
        frozen = BENCH / "FROZEN.sha256"
        if not frozen.exists():
            self.skipTest("not frozen yet")
        listed = [line.split("  ", 1) for line in frozen.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertTrue(listed)
        for digest, name in listed:
            self.assertEqual(hashlib.sha256((BENCH / name).read_bytes()).hexdigest(), digest, name)


if __name__ == "__main__":
    unittest.main()
