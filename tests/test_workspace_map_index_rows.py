import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DIR = Path(__file__).resolve().parents[1] / "benchmarks" / "workspace-map-index"
ARMS = ("A", "B", "B2", "C")


class RowsTests(unittest.TestCase):
    def rows(self, chosen=None):
        case = next(c for c in map(json.loads, (DIR / "cases.jsonl").read_text().splitlines())
                    if not c["pilot"])
        with tempfile.TemporaryDirectory() as tmp:
            scored = Path(tmp) / "scored.jsonl"
            scored.write_text("".join(
                json.dumps({"id": case["id"], "arm": arm, "trial": 0, "answer": case["expect"][0],
                            "tokens": 1, "turns": 1}) + "\n" for arm in ARMS))
            cmd = [sys.executable, str(DIR / "rows.py"), str(DIR / "cases.jsonl"), str(scored)]
            result = subprocess.run(cmd + ([chosen] if chosen else []), capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line)["arm"] for line in result.stdout.splitlines()]

    def test_four_arm_results_give_the_chosen_arm_against_a_and_the_control(self):
        for chosen in ("B", "B2"):
            self.assertEqual(sorted(self.rows(chosen)), ["0", "1", "control"])

    def test_default_chosen_arm_is_b(self):
        self.assertEqual(sorted(self.rows()), ["0", "1", "control"])


if __name__ == "__main__":
    unittest.main()
