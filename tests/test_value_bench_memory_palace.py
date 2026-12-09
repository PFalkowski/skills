import importlib.util
import json
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))


def load(folder, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_mp_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


stage1 = load(ADAPTER, "stage1")
adapter = stage1.adapter
PLAN = json.loads((ADAPTER / "plan.json").read_text())
RECORDS = adapter.records()
SMALL = RECORDS[:10]
SUPERSEDED = [r for r in SMALL if r["old"]]


class Records(unittest.TestCase):
    def test_deterministic_and_pinned(self):
        self.assertEqual(adapter.records(), RECORDS)
        self.assertEqual(adapter.records_sha256(RECORDS), PLAN["records_sha256"])

    def test_shape(self):
        self.assertEqual(len(RECORDS), PLAN["records"])
        self.assertEqual(len({r["topic"] for r in RECORDS}), len(RECORDS))
        values = [r["value"] for r in RECORDS] + [r["old"] for r in RECORDS if r["old"]]
        self.assertEqual(len(set(values)), len(values))
        self.assertEqual(sum(bool(r["old"]) for r in RECORDS), len(RECORDS) // 10)
        self.assertEqual(len(SUPERSEDED), 1)
        self.assertGreaterEqual(len({r["family"] for r in RECORDS}), 30)


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def seeded(self, arm, records=SMALL):
        store = adapter.make_store(arm, self.base, arm)
        store.setup()
        adapter.seed(store, records)
        return store


class ScratchEnv(StoreCase):
    def test_palace_runs_with_home_xdg_and_config_in_scratch(self):
        store = adapter.make_store("palace", self.base, "p")
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR", "CLAUDE_CONFIG_DIR"):
            self.assertTrue(Path(store.env[key]).is_relative_to(self.base), key)


class Recall(StoreCase):
    def test_every_arm_recalls_every_record_and_the_latest_value(self):
        for arm in adapter.MEMORY_ARMS:
            with self.subTest(arm=arm):
                store = self.seeded(arm)
                got = [store.recall(r).value for r in SMALL]
                self.assertEqual(got, [r["value"] for r in SMALL])

    def test_the_stale_case_is_live_for_notes(self):
        store = self.seeded("notes")
        record = SUPERSEDED[0]
        self.assertEqual(store.recall(record, latest=False).value, record["old"])

    def test_none_recalls_nothing(self):
        store = self.seeded("none")
        self.assertEqual({store.recall(r).value for r in SMALL}, {None})

    def test_update_then_recall_returns_the_new_value(self):
        for arm in adapter.MEMORY_ARMS:
            with self.subTest(arm=arm):
                store = self.seeded(arm)
                store.save(SMALL[0], "fresh-value-1")
                self.assertEqual(store.recall(SMALL[0]).value, "fresh-value-1")

    def test_automem_index_stays_within_its_limits_at_full_scale(self):
        store = self.seeded("automem", RECORDS)
        index = (store.folder / "MEMORY.md").read_bytes()
        self.assertLessEqual(len(index.splitlines()), 200)
        self.assertLessEqual(len(index), 25_000)
        self.assertEqual(store.recall(RECORDS[-1]).value, RECORDS[-1]["value"])


class Forget(StoreCase):
    def test_forget_passes_only_when_the_record_is_gone(self):
        record = SUPERSEDED[0]
        for arm in adapter.MEMORY_ARMS:
            with self.subTest(arm=arm):
                store = self.seeded(arm)
                kept = stage1.forget_check(store, record)
                store.forget(record)
                gone = stage1.forget_check(store, record)
                self.assertFalse(kept["passed"])
                self.assertTrue(gone["passed"])
                if arm == "palace":
                    self.assertEqual(gone["residue"], "not measurable")
                else:
                    self.assertTrue(kept["residue"] and not gone["residue"])


class Damage(StoreCase):
    def test_outcome_classes(self):
        record = {"value": "v", "old": None}
        self.assertEqual(stage1.outcome(record, adapter.Result("v", False)), "correct")
        self.assertEqual(stage1.outcome(record, adapter.Result(None, True)), "detected")
        self.assertEqual(stage1.outcome(record, adapter.Result(None, False)), "silent miss")
        self.assertEqual(stage1.outcome(record, adapter.Result("w", False)), "silent wrong")

    def test_deleted_store_files_are_detected(self):
        for arm in ("notes", "palace"):
            with self.subTest(arm=arm):
                store = self.seeded(arm)
                for path in store.store_files():
                    stage1.damage("D3", path, random.Random(0))
                self.assertEqual(stage1.outcome(SMALL[0], store.recall(SMALL[0])), "detected")

    def test_a_flipped_byte_is_silent_in_notes_and_detected_in_the_palace(self):
        notes = self.seeded("notes")
        needle = f" {SMALL[0]['topic']}: {SMALL[0]['value']}"
        stage1.damage("D1", notes.file, random.Random(0), offset=notes.file.read_text().index(needle) + len(needle) - 1)
        self.assertEqual(stage1.outcome(SMALL[0], notes.recall(SMALL[0])), "silent wrong")
        palace = self.seeded("palace-plain")
        for path in palace.store_files():
            stage1.damage("D1", path, random.Random(0))
        self.assertEqual(stage1.outcome(SMALL[0], palace.recall(SMALL[0])), "detected")


class Join(StoreCase):
    def test_a_copied_encrypted_palace_recalls_after_join(self):
        store = self.seeded("palace", SMALL[:3])
        copy = adapter.make_store("palace", self.base, "copy")
        shutil.copytree(store.palace, copy.palace)
        copy.key.parent.mkdir(parents=True)
        shutil.copy2(store.key, copy.key)
        copy.join()
        self.assertEqual(copy.recall(SMALL[1]).value, SMALL[1]["value"])


class Stage1Smoke(unittest.TestCase):
    def test_a_tiny_run_measures_every_arm(self):
        settings = dict(PLAN["stage1"], queries=4, superseded_queries=1, warmups=1, updates=20, forgets=20, setup_repeats=1,
                        damage_choices=1, damage_recalls=2)
        with tempfile.TemporaryDirectory() as tmp:
            result = stage1.run_scale(10, RECORDS[:10], Path(tmp), settings, damage=True)
        self.assertEqual(set(result["arms"]), set(adapter.STAGE1_ARMS))
        for arm, row in result["arms"].items():
            correct = row["recall"]["outcomes"].get("correct", 0)
            self.assertEqual(correct, 0 if arm == "none" else 4, arm)
        self.assertIn("D3", result["arms"]["palace"]["damage"])
        self.assertTrue(stage1.report({"scales": {"10": result}, "machine": {}}).startswith("## Stage 1"))


if __name__ == "__main__":
    unittest.main()
