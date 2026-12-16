#!/usr/bin/env python3
"""Check the scorer's verdicts on synthetic results for the frozen suite: python3 test_score.py"""
import json
import unittest
from pathlib import Path

import score

HERE = Path(__file__).resolve().parent
PLAN = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
CASES = score.load_cases(["test", "gate"])
TRIALS = PLAN["trials"]


def cells(a_pass, b_pass, control_pass):
    out = {}
    for case in CASES:
        for arm, rule in (("a", a_pass), ("b", b_pass), ("control", control_pass)):
            for t in range(TRIALS):
                out[(case["id"], arm, t)] = {"valid": True, "passed": rule(case)}
    return out


CRITICAL_ID = next(c["id"] for c in CASES if c["split"] == "gate")
test_cases = [c for c in CASES if c["split"] == "test"]
need = [c["id"] for c in test_cases if c["stratum"] == "need"]
keep = [c["id"] for c in test_cases if c["stratum"] == "keep"]
a_need = set(need[::2])
a_pass = lambda c: c["split"] == "gate" or c["stratum"] == "keep" or c["id"] in a_need
control_pass = lambda c: c["split"] == "gate" and False or (c["stratum"] == "keep" and c["id"] in keep[::3])


class Verdicts(unittest.TestCase):
    def verdict(self, b_pass, ctl=control_pass):
        return score.analyze(PLAN, CASES, cells(a_pass, b_pass, ctl))

    def test_gain_of_every_need_cluster_a_failed_is_improvement(self):
        report = self.verdict(lambda c: True)
        self.assertEqual(report["verdict"], "IMPROVEMENT", report)

    def test_same_behaviour_is_not_a_win(self):
        report = self.verdict(a_pass)
        self.assertNotEqual(report["verdict"], "IMPROVEMENT")
        self.assertEqual(report["paired_effect"], 0)

    def test_losing_keep_clusters_is_regression(self):
        lost = set(keep)
        report = self.verdict(lambda c: a_pass(c) and c["id"] not in lost)
        self.assertEqual(report["verdict"], "REGRESSION", report)

    def test_a_critical_case_lost_is_regression(self):
        report = self.verdict(lambda c: a_pass(c) and c["id"] != CRITICAL_ID)
        self.assertEqual(report["verdict"], "REGRESSION", report)

    def test_missing_cell_is_invalid(self):
        broken = cells(a_pass, a_pass, control_pass)
        del broken[(CASES[0]["id"], "b", 0)]
        self.assertEqual(score.analyze(PLAN, CASES, broken)["verdict"], "INVALID")

    def test_skill_not_visible_when_control_matches_a(self):
        report = self.verdict(lambda c: True, ctl=a_pass)
        self.assertEqual(report["verdict"], "INCONCLUSIVE")
        self.assertEqual(report["reason"], "skill not visible")


if __name__ == "__main__":
    unittest.main()
