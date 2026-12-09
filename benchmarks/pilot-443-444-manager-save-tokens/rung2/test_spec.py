#!/usr/bin/env python3
"""Tests of the efficient-design experiment files: python3 test_spec.py"""
import json
import random
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import efficient_pinned as efficient
import make_spec


class Experiment(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads((HERE / "experiment-sonnet.json").read_text(encoding="utf-8"))
        self.opus = json.loads((HERE / "experiment-opus.json").read_text(encoding="utf-8"))
        self.frozen = set(make_spec.frozen("test"))

    def test_sonnet_runs_every_frozen_test_cluster_and_the_gates_twice(self):
        self.assertEqual({c["id"] for c in self.spec["cases"]}, self.frozen)
        self.assertEqual(self.spec["gate_trials"], 2)
        self.assertEqual(self.spec["decision"]["min_clusters"], 200)
        self.assertEqual(self.opus["decision"]["min_clusters"], 26)

    def test_cases_are_frozen_test_cases_and_gates_are_the_gate_cases(self):
        self.assertTrue({c["id"] for c in self.spec["cases"]} <= self.frozen)
        self.assertEqual(self.spec["gate_cases"], make_spec.frozen("gate"))

    def test_the_mix_is_the_share_of_the_200_frozen_clusters(self):
        self.assertEqual(sum(self.spec["mix"].values()), 200)
        self.assertEqual(self.spec["mix"], {"handoff-long": 62, "keep": 60, "no-loss": 16, "sweep-handwritten": 62})

    def test_the_design_has_arm_a_and_arm_b_and_every_case_runs_both(self):
        sched = efficient.schedule(self.spec)
        for row in sched["cases"]:
            self.assertEqual(row["arms"], ["0", "1"])
            self.assertTrue(row["control"])

    def test_sessions_stay_inside_the_cap(self):
        sonnet = efficient.sessions(efficient.schedule(self.spec))
        opus = efficient.sessions(efficient.schedule(self.opus))
        self.assertEqual((sonnet, opus), (624, 90))

    def test_opus_cases_are_a_subset_of_the_sonnet_cases_with_enough_per_stratum(self):
        sched = efficient.schedule(self.opus)
        ids = {r["case"] for r in sched["cases"]}
        self.assertTrue(ids <= {c["id"] for c in self.spec["cases"]})
        per = {}
        for r in sched["cases"]:
            per[r["stratum"]] = per.get(r["stratum"], 0) + 1
        self.assertTrue(all(n >= 3 for n in per.values()), per)

    def test_analyze_on_synthetic_rows_where_b_is_better(self):
        sched = efficient.schedule(self.spec)
        rng = random.Random(1)
        rows = []
        for r in sched["cases"]:
            for arm in r["arms"]:
                good = {"sweep-handwritten": arm == "1", "keep": True, "no-loss": True, "handoff-long": True}[r["stratum"]]
                rows.append({"case": r["case"], "arm": arm, "pass": good if r["stratum"] != "sweep-handwritten" else good and rng.random() < 0.8})
            rows.append({"case": r["case"], "arm": "control", "pass": r["stratum"] in ("no-loss", "handoff-long")})
        for g in sched["gates"]:
            for arm in g["arms"]:
                rows += [{"case": g["case"], "arm": arm, "pass": True, "trial": t} for t in range(g["trials"])]
        path = HERE / "synthetic-rows.tmp.jsonl"
        try:
            path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            done = subprocess.run([sys.executable, str(HERE / "efficient_pinned.py"), "analyze",
                                   str(HERE / "experiment-sonnet.json"), str(path)], capture_output=True, text=True)
        finally:
            path.unlink(missing_ok=True)
        report = json.loads(done.stdout)
        self.assertEqual(report["claims"]["full"]["verdict"], "IMPROVEMENT", report)


if __name__ == "__main__":
    unittest.main()
