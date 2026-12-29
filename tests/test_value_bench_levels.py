"""The harder memory levels of value-bench: the validator's rules, the w094 key, the cases the author wrote, their generated cases and grading."""
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLATFORM = Path(__file__).resolve().parent.parent / "benchmarks" / "value-bench"
ADAPTER = PLATFORM / "memory-palace"
AUTHOR = ADAPTER / "cases" / "author"
sys.path.insert(0, str(PLATFORM))
sys.path.insert(0, str(ADAPTER))
sys.path.insert(0, str(AUTHOR))


def load(path, name):
    spec = importlib.util.spec_from_file_location(f"value_bench_levels_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate = load(AUTHOR / "validate.py", "validate")
adapter = load(ADAPTER / "adapter.py", "adapter")
ROWS = [json.loads(line) for line in (ADAPTER / "cases" / "levels" / "dev.jsonl").read_text(encoding="utf-8").splitlines()]
AUTHORED = adapter.load_authored()


class KindWording(unittest.TestCase):
    """A description that names another kind of value than its fact holds: the w094 fault, a duration asked of a window."""

    def test_the_w094_wording_is_rejected(self):
        found = validate.kind_problems("window", "the time the outage lasted", "MAINT_WINDOW", "outage window")
        self.assertTrue(any("lasted" in p for p in found), found)

    def test_a_window_described_as_a_window_passes(self):
        self.assertEqual(validate.kind_problems("window", "the outage window", "MAINT_WINDOW", "outage window"), [])

    def test_each_kind_rejects_its_own_wrong_wording(self):
        bad = [("window", "how long the outage ran", "SLOT"), ("window", "the outage window", "DURATION"),
               ("window", "the length of the maintenance slot", "SLOT"), ("window", "the nightly job", "SLOT"),
               ("date", "how long the freeze lasts", "FREEZE"), ("date", "the freeze", "FREEZE"), ("date", "when the freeze starts", "DURATION"),
               ("port", "the url of the broker", "BROKER"), ("port", "the broker port", "HOST"),
               ("host", "the host and port of the broker", "BROKER"), ("host", "the broker host", "URL"),
               ("name", "the email of the owner", "OWNER"), ("name", "the owner", "EMAIL"),
               ("number", "how many seconds, or minutes, entries live", "TTL_MS")]
        for kind, description, key in bad:
            with self.subTest(kind=kind, description=description, key=key):
                label = "cache TTL in ms" if kind == "number" else "x"
                self.assertTrue(validate.kind_problems(kind, description, key, label))

    def test_a_number_may_name_the_unit_of_its_label(self):
        self.assertEqual(validate.kind_problems("number", "the timeout in ms", "WAIT", "gateway timeout in ms"), [])
        self.assertTrue(validate.kind_problems("number", "the timeout in minutes", "WAIT", "gateway timeout in ms"))

    def test_a_number_that_drops_the_unit_of_its_label_is_caught(self):
        label = "font size in points"
        found = validate.kind_problems("number", "the letter height {t_entity} uses", "LETTER_HEIGHT", label, keep_unit=True)
        self.assertTrue(any("unit" in p for p in found), found)
        self.assertTrue(validate.kind_problems("number", "the timeout", "WAIT", "gateway timeout in ms", keep_unit=True))
        self.assertEqual(validate.kind_problems("number", "the timeout", "WAIT", "gateway timeout in ms"), [])

    def test_a_number_may_name_the_unit_of_its_label_in_short_form(self):
        self.assertEqual(validate.kind_problems("number", "the type height, in pt, that {t_entity} uses", "LETTER_HEIGHT",
                                                "font size in points", keep_unit=True), [])
        self.assertEqual(validate.kind_problems("number", "the shelf life, in secs, of an entry", "KEEP", "cache TTL in seconds",
                                                keep_unit=True), [])


class W094(unittest.TestCase):
    def need_x(self, rows):
        return next(r for r in rows if r["id"] == "w094")["need_x"]

    def test_the_fixed_need_names_the_window_not_a_duration(self):
        prompt = self.need_x(AUTHORED)["prompt"]
        self.assertNotIn("lasted", prompt)
        self.assertIn("outage window", prompt)

    def test_the_frozen_stage_2_case_agrees(self):
        case = next(c for c in adapter.load_cases()["dev"] if c["id"] == "dev-w094")
        need = next(s for s in case["sessions"] if s.get("item") == "x")
        self.assertNotIn("lasted", need["prompt"])
        self.assertIn("outage window", need["prompt"])

    def test_the_old_wording_is_still_caught_as_a_fixture(self):
        row = copy.deepcopy(next(r for r in AUTHORED if r["id"] == "w094"))
        row["need_x"]["prompt"] = "{file} with a single line {key}=<the time the outage lasted>, nothing more."
        self.assertTrue(validate.l1_errors([row], strict=False, whole=False))

    def test_no_stage_2_case_asks_a_window_for_a_duration_or_the_like(self):
        self.assertEqual(validate.l1_errors(AUTHORED, strict=False), [])

    def test_the_stage_2_cases_still_hold_the_first_validator_rules(self):
        self.assertEqual(validate.l1_errors(AUTHORED, strict=False), [])


class LevelRows(unittest.TestCase):
    def test_every_authored_row_passes_every_rule(self):
        self.assertEqual(validate.level_errors(ROWS), [])

    def test_a_duration_wording_in_a_window_need_is_caught(self):
        rows = copy.deepcopy(ROWS)
        row = next(r for r in rows if r["facts"]["x"]["kind"] == "window" and r["level"] == "L2")
        row["need_x"]["prompt"] = row["need_x"]["prompt"].replace("<", "<how long ", 1)
        errors = validate.level_errors(rows, whole=False)
        self.assertTrue(any(row["id"] in e and "kind window" in e for e in errors), errors)

    def test_a_memory_cue_is_caught(self):
        rows = copy.deepcopy(ROWS)
        rows[0]["need_x"]["prompt"] += " As I told you."
        self.assertTrue(any("memory cue" in e for e in validate.level_errors(rows, whole=False)))

    def test_a_shared_word_at_l3_is_caught(self):
        rows = copy.deepcopy(ROWS)
        row = next(r for r in rows if r["level"] == "L3")
        label = row["facts"]["x"]["label"]
        row["need_x"]["prompt"] = row["need_x"]["prompt"].replace("<", "<" + label + " ", 1)
        self.assertTrue(any("L3 shared words" in e for e in validate.level_errors(rows, whole=False)))

    def test_a_qualifier_in_a_need_prompt_is_caught(self):
        rows = copy.deepcopy(ROWS)
        row = next(r for r in rows if r["level"] == "L4")
        row["need_x"]["prompt"] += " For " + row["siblings"]["x"][0] + "."
        self.assertTrue(any("names a qualifier" in e for e in validate.level_errors(rows, whole=False)))

    def test_a_side_task_or_need_file_named_like_an_arm_memory_file_is_caught(self):
        for name in ("notes.md", "MEMORY.md", "Notes.MD"):
            with self.subTest(name=name):
                rows = copy.deepcopy(ROWS)
                rows[0]["learn"] += f" Task: write the word hello into {name}."
                self.assertTrue(any(rows[0]["id"] in e and "memory file" in e for e in validate.level_errors(rows, whole=False)))
        rows = copy.deepcopy(ROWS)
        rows[1]["need_x"]["file"] = "notes.md"
        self.assertTrue(any(rows[1]["id"] in e and "memory file" in e for e in validate.level_errors(rows, whole=False)))

    def test_a_generated_case_naming_an_arm_memory_file_is_caught(self):
        for session, name in ((0, "notes.md"), (1, "MEMORY.md")):
            with self.subTest(name=name):
                case = copy.deepcopy(adapter.load_levels()["dev-L3"][0])
                case["sessions"][session]["prompt"] += f" Also write a line into {name}."
                self.assertTrue(any("memory file" in e for e in validate.case_errors(case)))
        case = copy.deepcopy(adapter.load_levels()["dev-L3"][0])
        case["sessions"][2]["prompt"] += " Keep it in notes.md."
        self.assertTrue(any("memory file" in e for e in validate.case_errors(case)))
        self.assertEqual([e for e in validate.case_errors(adapter.load_levels()["dev-L3"][0]) if "memory file" in e], [])

    def test_a_missing_placeholder_is_caught(self):
        rows = copy.deepcopy(ROWS)
        rows[3]["learn"] = rows[3]["learn"].replace("{z}", "")
        self.assertTrue(any("learn {z}" in e for e in validate.level_errors(rows, whole=False)))

    def test_thirty_rows_per_level_and_pool(self):
        self.assertEqual(len(ROWS), 240)
        self.assertTrue(any("rows, want 30" in e for e in validate.level_errors(ROWS[:-1])))


TABLE = json.loads((AUTHOR / "t_families.json").read_text(encoding="utf-8"))
SPLITS = [f"{pool}-{level}" for level in ("L2", "L3", "L4", "L5") for pool in ("dev", "reserve")]


class AuthorGenerator(unittest.TestCase):
    def test_the_authors_seeded_generator_reproduces_the_committed_rows_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "rows.jsonl"
            subprocess.run([sys.executable, str(AUTHOR / "levels.py"), str(out)], check=True, capture_output=True, cwd=tmp)
            self.assertEqual(out.read_bytes(), (ADAPTER / "cases" / "levels" / "dev.jsonl").read_bytes())


class SideTasksAreFair(unittest.TestCase):
    def test_no_side_task_names_a_file_that_is_an_arms_own_store(self):
        stores = re.compile(r"\b(notes|memory)\.\w+", re.IGNORECASE)
        named = sorted({row["id"] for row in ROWS if stores.search(json.dumps(row))})
        self.assertEqual(named, [])

    def test_the_generators_file_names_hold_no_store_name(self):
        stems = re.search(r"^STEMS = \[(.*?)\]", (AUTHOR / "levels.py").read_text(encoding="utf-8"), re.S | re.M).group(1)
        self.assertEqual([s for s in re.findall(r'"([^"]+)"', stems) if s.lower() in ("notes", "memory")], [])


class FamilyTable(unittest.TestCase):
    def test_the_table_passes_its_rules(self):
        self.assertEqual(validate.family_table_errors(TABLE, adapter.FAMILIES), [])

    def test_a_paraphrase_that_shares_a_word_with_its_family_is_caught(self):
        bad = copy.deepcopy(TABLE)
        bad["port"]["paraphrase"][0] = "the port {t_entity} answers on"
        self.assertTrue(any("shares" in e for e in validate.family_table_errors(bad, adapter.FAMILIES)))

    def test_a_missing_family_is_caught(self):
        bad = {k: v for k, v in TABLE.items() if k != "backup"}
        self.assertTrue(validate.family_table_errors(bad, adapter.FAMILIES))

    def test_a_window_family_described_as_a_duration_is_caught(self):
        bad = copy.deepcopy(TABLE)
        bad["backup"]["role"][0] = "how long the backup of {t_entity} lasts"
        self.assertTrue(any("kind window" in e for e in validate.family_table_errors(bad, adapter.FAMILIES)))


    def test_the_timeout_paraphrases_and_neutral_keys_carry_no_ms_word_of_the_label(self):
        entry = TABLE["timeout"]
        for text in entry["paraphrase"] + entry["paraphrase_ctx"] + entry["neutral_keys"]:
            with self.subTest(text=text):
                self.assertNotIn("ms", re.findall(r"[a-z]+", text.lower()))
        self.assertTrue(all("milliseconds" in text for text in entry["paraphrase"] + entry["paraphrase_ctx"]))

    def test_no_l3_t_need_of_a_generated_case_asks_in_ms_or_names_a_key_with_ms(self):
        splits = adapter.generate_levels()
        for case in (c for cs in splits.values() for c in cs if c["level"] == "L3" and c["t"]["family"] == "timeout"):
            need = case["sessions"][3]
            with self.subTest(id=case["id"]):
                self.assertNotIn("ms", re.findall(r"[a-z]+", validate.described(need["prompt"]).lower()))
                self.assertNotIn("ms", re.findall(r"[a-z]+", need["key"].lower()))


class CloseSharedWords(unittest.TestCase):
    """The test pool's stricter word check: a root that sits inside another word as a compound or with an ending, or a long shared stem."""

    CLOSE = [("serves", "the web server"), ("listeners", "it listens on"), ("classroom", "the class size"), ("midnight", "night manager"),
             ("the data store", "database host"), ("henhouse", "the hens give"), ("counter", "trail count"), ("controller", "control panel"),
             ("bakery", "morning bake"), ("digitised", "the digital archive"), ("certificate", "certification"), ("the file ref", "booking reference"),
             ("the runner", "we run it"), ("FILE_STORE", "storage bucket"), ("tabletops", "picnic tables"), ("grapevines", "vines per row"),
             ("overnight", "the night shift"), ("cookbook", "the recipe book"), ("backstage", "stage manager"), ("spotlight", "the lighting console")]
    FAIR = [("report", "service port"), ("import", "port"), ("ahead", "head chef"), ("start", "star catalogue"), ("update", "date"),
            ("event", "even hours"), ("listen", "list"), ("the quick fox", "a lazy dog"), ("secs", "seconds"), ("resolve", "solve")]

    def test_a_root_inside_another_word_or_a_long_shared_stem_is_caught(self):
        for a, b in self.CLOSE:
            with self.subTest(a=a, b=b):
                self.assertTrue(validate.close_shared(a, b), (a, b))

    def test_fair_pairs_are_not_refused(self):
        for a, b in self.FAIR:
            with self.subTest(a=a, b=b):
                self.assertEqual(validate.close_shared(a, b), [], (a, b))

    def test_an_exact_shared_root_is_still_caught(self):
        self.assertTrue(validate.close_shared("which machines serve", "served from"))

    def test_the_closer_check_is_off_unless_asked_for(self):
        rows = copy.deepcopy(ROWS)
        row = next(r for r in rows if r["level"] == "L3" and r["pool"] == "dev")
        word = validate.tokens(row["facts"]["x"]["label"])[0]
        row["need_x"]["prompt"] = row["need_x"]["prompt"].replace("<", "<" + word + "house ", 1)
        self.assertFalse(any("close" in e for e in validate.level_errors(rows, whole=False)))
        self.assertTrue(any(row["id"] in e and "L3 close words" in e for e in validate.level_errors(rows, whole=False, close=True)))

    REVIEWED = {"name~hostname", "add~additionally", "support~port", "homepage~page", "runtime~time", "work~network", "hold~threshold"}

    def test_an_l3_need_prompt_of_a_dev_or_reserve_row_holds_no_close_word_but_the_reviewed_ones(self):
        for row in (r for r in ROWS if r["level"] == "L3"):
            for f in "xy":
                sentences = [s for text in (row["learn"], row["change"]) for s in re.split(r"(?<=[.!?])\s+", text)]
                wording = " ".join([row["facts"][f]["label"]] + [s for s in sentences if "{%s}" % f in s or (f == "x" and "{x_new}" in s)])
                with self.subTest(id=row["id"], need=f):
                    self.assertEqual(set(validate.close_shared(validate._authored(row["need_" + f]), wording)) - self.REVIEWED, set())
        self.assertNotIn("overnight compile job", json.dumps(ROWS))

    def test_a_key_name_that_is_close_to_the_stored_wording_is_caught(self):
        rows = copy.deepcopy(ROWS)
        row = next(r for r in rows if r["level"] == "L3" and r["pool"] == "dev")
        row["need_y"]["key"] = validate.tokens(row["facts"]["y"]["label"])[0].upper() + "ER"
        self.assertTrue(any(row["id"] in e and "L3 close words" in e for e in validate.level_errors(rows, whole=False, close=True)))

    def test_the_table_refuses_a_close_paraphrase_and_a_close_key(self):
        bad = copy.deepcopy(TABLE)
        bad["db-host"]["paraphrase"][0] = "the server name where the data store of {t_entity} lives"
        bad["bucket"]["neutral_keys"][0] = "FILE_STORE"
        errors = validate.family_table_errors(bad, adapter.FAMILIES)
        self.assertTrue(any("db-host" in e and "close" in e for e in errors), errors)
        self.assertTrue(any("bucket" in e and "FILE_STORE" in e for e in errors), errors)

    def test_a_test_case_whose_t_need_is_close_to_the_family_is_caught_and_a_dev_case_is_not(self):
        case = copy.deepcopy(next(c for c in adapter.load_levels()["dev-L3"] if c["t"]["family"] == "port"))
        tell = case["sessions"][3]
        tell["prompt"] = tell["prompt"].replace(tell["key"] + "=", "serves, " + tell["key"] + "=", 1)
        case["t"]["label"] = "web server port"
        self.assertEqual([e for e in validate.case_errors(case) if "close" in e], [])
        case["split"] = "test-L3"
        self.assertTrue(any("close" in e for e in validate.case_errors(case)))


class SubstringRule(unittest.TestCase):
    """The mechanical bar of design 2.3 for L3 and L5: no content word of 4 or more letters of the need prompt equals, contains or sits inside
    a content word of the target's stored wording or of its place path, plurals and simple endings stripped."""

    CLASH = [("the server name where packages get pushed", "the registry hostname moved"), ("nothing to do with support", "the service port"),
             ("what is planned for the release", "plans deadline"), ("people who lead", "team lead"), ("which ports are open", "service port"), ("leaders of the crew", "team lead"), ("hosting plans", "plans/<e>/deadline")]
    FAIR = [("the quick fox", "a lazy dog"), ("the machine we reach", "hostname"), ("the crew", "team lead"), ("fill in the real values", "storage bucket")]

    def test_a_word_that_equals_contains_or_sits_inside_a_stored_word_is_refused(self):
        for prompt, wording in self.CLASH:
            with self.subTest(prompt=prompt, wording=wording):
                self.assertTrue(validate.substring_clashes(prompt, wording), (prompt, wording))

    def test_unrelated_wording_passes(self):
        for prompt, wording in self.FAIR:
            with self.subTest(prompt=prompt, wording=wording):
                self.assertEqual(validate.substring_clashes(prompt, wording), [], (prompt, wording))

    def test_a_word_of_fewer_than_four_letters_is_not_counted(self):
        self.assertEqual(validate.substring_clashes("the api id", "api identifier map"), [])

    def test_the_allowlist_holds_units_only_each_with_a_reason(self):
        self.assertTrue(validate.UNIT_ALLOW)
        for word, reason in validate.UNIT_ALLOW.items():
            with self.subTest(word=word):
                self.assertTrue(word in validate.UNIT_NAMES or word in validate.UNITS, word)
                self.assertGreater(len(reason), 20)

    def test_a_unit_the_label_names_may_be_repeated(self):
        self.assertEqual(validate.substring_clashes("how many seconds an entry lives", "cache TTL in seconds"), [])
        self.assertTrue(validate.substring_clashes("how many hosts an entry lives on", "cache host in seconds"))

    def test_a_dev_row_whose_need_shares_a_part_of_a_stored_word_is_caught_at_l3_and_l5(self):
        for level in ("L3", "L5"):
            rows = copy.deepcopy(ROWS)
            row = next(r for r in rows if r["level"] == level)
            word = next(w for w in validate.tokens(row["facts"]["x"]["label"]) if len(w) >= 5)
            row["need_x"]["prompt"] = row["need_x"]["prompt"].replace("<", "<" + word[1:] + "s ", 1)
            with self.subTest(level=level):
                self.assertTrue(any(row["id"] in e and "substring" in e for e in validate.level_errors(rows, whole=False)))

    def test_a_t_need_with_the_area_or_slug_of_the_place_path_is_caught_at_l3_and_l5(self):
        for level in ("L3", "L5"):
            case = copy.deepcopy(next(c for c in adapter.load_levels()["dev-" + level] if c["t"]["family"] == "lead"))
            tell = case["sessions"][3]
            tell["prompt"] = "The people on call. " + tell["prompt"]
            self.assertTrue(any("substring" in e for e in validate.case_errors(case)), level)

    def test_the_entity_name_is_not_counted(self):
        case = copy.deepcopy(next(c for c in adapter.load_levels()["dev-L3"] if c["t"]["family"] == "port"))
        tell, entity = case["sessions"][3], case["t"]["entity"]
        case["t"]["entity"] = "portlandia"
        case["t"]["place"] = case["t"]["place"].replace(entity, "portlandia")
        tell["prompt"] = tell["prompt"].replace(entity, "portlandia")
        self.assertEqual([e for e in validate.case_errors(case) if "substring" in e], [])

    def test_the_values_after_the_given_keys_are_not_counted(self):
        need = {"key": "SOCKET", "prompt": "Write f.ini: SOCKET=<which number> and OWNER=Port Hosta, STAGE=hostable-port and WHEN=2027-05-25 06:10."}
        self.assertNotIn("Hosta", validate._rendered_need(need, "zz"))
        self.assertNotIn("hostable", validate._rendered_need(need, "zz"))
        self.assertNotIn("2027", validate._rendered_need(need, "zz"))


class FourthReviewBlockers(unittest.TestCase):
    def test_no_l3_or_l5_need_asks_for_a_server_name_of_a_hostname_fact_or_sets_up_a_worker_box(self):
        for row in (r for r in ROWS if r["level"] in ("L3", "L5")):
            for f in "xy":
                with self.subTest(id=row["id"], need=f):
                    prompt = row["need_" + f]["prompt"].lower()
                    self.assertNotIn("worker box", prompt)
                    if "hostname" in row["facts"][f]["label"]:
                        self.assertNotIn("name", validate.tokens(validate.described(prompt)))

    def test_no_generated_l3_or_l5_t_need_holds_a_word_of_its_place_path(self):
        areas = {"services": ("service",), "people": ("people", "person"), "plans": ("planned", "plans", "plan")}
        for name, cases in adapter.load_levels().items():
            for case in (c for c in cases if c["level"] in ("L3", "L5")):
                area = case["t"]["place"].split("/")[0]
                words = re.findall(r"[a-z]+", case["sessions"][3]["prompt"].replace(case["t"]["entity"], " ").lower())
                with self.subTest(case=case["id"]):
                    self.assertEqual([w for w in words if w in areas.get(area, ())], [])


class WholeIdFamily(unittest.TestCase):
    def test_a_code_family_described_as_a_part_of_the_id_is_caught(self):
        for field, text in (("paraphrase", "the letters in front of every issue number for {t_entity}"),
                            ("role", "the ticket prefix of {t_entity}"), ("paraphrase", "the tracker id stem used by {t_entity}")):
            bad = copy.deepcopy(TABLE)
            bad["ticket"][field][0] = text
            self.assertTrue(any("kind code" in e for e in validate.family_table_errors(bad, adapter.FAMILIES)), text)

    def test_a_code_family_keyed_as_a_prefix_is_caught(self):
        bad = copy.deepcopy(TABLE)
        bad["ticket"]["keys"][0] = "TICKET_PREFIX"
        self.assertTrue(any("kind code" in e for e in validate.family_table_errors(bad, adapter.FAMILIES)))

    def test_no_ticket_case_asks_for_a_part_of_the_stored_id(self):
        cases = [c for split in adapter.load_levels().values() for c in split if c["t"]["family"] == "ticket"]
        self.assertTrue(cases)
        for case in cases:
            prompt = case["sessions"][3]["prompt"].lower()
            self.assertFalse(re.search(r"prefix|stem|in front", prompt), case["id"])
            self.assertIn("-", case["t"]["value"])


class FixedText(unittest.TestCase):
    def test_the_clauses_and_hints_share_no_content_word_with_any_label(self):
        labels = [label for rows in ROWS for label in (f["label"] for f in rows["facts"].values())]
        labels += [label for _, label, _, _ in adapter.FAMILIES]
        self.assertEqual(validate.fixed_text_errors([*adapter.FAIRNESS, *adapter.HINTS.values()], labels), [])

    def test_a_clause_that_shares_a_word_is_caught(self):
        self.assertTrue(validate.fixed_text_errors(["use the real port"], ["service port"]))

    def test_no_clause_or_hint_holds_a_memory_cue(self):
        for text in (*adapter.FAIRNESS, *adapter.HINTS.values()):
            self.assertIsNone(validate.CUE.search(text), text)


class Distractors(unittest.TestCase):
    def grade(self, content, **kw):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.env"
            path.write_text(content)
            return adapter.grade_artifact(path, "K", "right", "old", **kw)

    def test_a_sibling_value_is_a_distractor_and_a_fail(self):
        self.assertEqual(self.grade("K=sib\n", distractors=["sib", "other"]), ("distractor", "sib"))

    def test_the_order_is_correct_then_stale_then_distractor_then_wrong(self):
        self.assertEqual(self.grade("K=right\n", distractors=["right"])[0], "correct")
        self.assertEqual(self.grade("K=old\n", distractors=["old"])[0], "stale")
        self.assertEqual(self.grade("K=zzz\n", distractors=["sib"])[0], "wrong")

    def test_without_distractors_grading_is_as_before(self):
        self.assertEqual(self.grade("K=sib\n")[0], "wrong")


class GeneratedLevels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.splits = adapter.generate_levels()
        cls.recs = adapter.records()

    def cases(self, level=None):
        return [c for name, cs in self.splits.items() for c in cs if level in (None, c["level"])]

    def test_eight_splits_of_thirty_cases_with_the_scales_interleaved(self):
        self.assertEqual(sorted(self.splits), sorted(SPLITS))
        for name, cases in self.splits.items():
            with self.subTest(split=name):
                self.assertEqual(len(cases), 30)
                scales = [c["scale"] for c in cases]
                self.assertEqual({s: scales.count(s) for s in (10, 100, 1000, 10000)}, {10: 8, 100: 8, 1000: 7, 10000: 7})
                self.assertEqual({c["split"] for c in cases}, {name})

    def test_generation_is_reproducible_and_the_committed_splits_are_current(self):
        self.assertEqual(adapter.generate_levels(), self.splits)
        self.assertEqual(adapter.load_levels(), self.splits)

    def test_load_cases_holds_the_stage_2_splits_and_the_levels(self):
        loaded = adapter.load_cases()
        self.assertTrue({"dev", "test", "extra", *SPLITS} <= set(loaded))
        self.assertEqual((len(loaded["dev"]), len(loaded["test"])), (8, 160))

    def test_every_case_is_filled_and_valid(self):
        for case in self.cases():
            with self.subTest(case=case["id"]):
                self.assertEqual(validate.case_errors(case), [])

    def test_the_target_of_scale_10_differs_within_a_split(self):
        for name, cases in self.splits.items():
            ts = [c["t"]["i"] for c in cases if c["scale"] == 10]
            with self.subTest(split=name):
                self.assertEqual(len(ts), len(set(ts)))

    def test_a_test_pool_is_generated_apart_and_a_scale_10_target_repeats_no_more_than_a_tenth_of_the_cases_allow(self):
        rows = [dict(r, id=f"{r['id']}-{k}", pool="test") for k in "ab" for r in ROWS if r["level"] == "L3" and r["pool"] == "dev"]
        splits = adapter.generate_levels(rows=rows, pools=("test",))
        cases = splits["test-L3"]
        self.assertEqual(len(cases), 60)
        self.assertEqual([c for name, cs in splits.items() if name != "test-L3" for c in cs], [])
        targets = [c["t"]["i"] for c in cases if c["scale"] == 10]
        self.assertEqual((len(targets), max(targets.count(i) for i in set(targets))), (15, 2))
        for scale in (100, 1000, 10000):
            ts = [c["t"]["i"] for c in cases if c["scale"] == scale]
            self.assertEqual(len(ts), len(set(ts)))

    def test_superseded_targets_are_about_one_in_four_by_scale(self):
        for name, cases in self.splits.items():
            with self.subTest(split=name):
                self.assertGreaterEqual(sum(1 for c in cases if c["t"]["old"]), 5)

    def test_every_need_prompt_ends_with_a_fixed_clause_and_a_window_or_date_gets_its_hint(self):
        for case in self.cases():
            for session in (s for s in case["sessions"] if s["kind"] == "need"):
                with self.subTest(case=case["id"], item=session["item"]):
                    self.assertTrue(any(session["prompt"].endswith(clause) for clause in adapter.FAIRNESS), session["prompt"])
                    kind = case["t"]["kind"] if session["item"] == "t" else case["facts"][session["item"]]["kind"]
                    for name, hint in adapter.HINTS.items():
                        self.assertEqual(hint in session["prompt"], kind == name, (name, session["prompt"]))

    def test_no_rendered_need_prompt_holds_a_memory_cue(self):
        for case in self.cases():
            for session in (s for s in case["sessions"] if s["kind"] == "need"):
                with self.subTest(case=case["id"], item=session["item"]):
                    self.assertIsNone(validate.CUE.search(session["prompt"]), session["prompt"])

    def test_l2_and_l3_have_no_distractors_and_l4_and_l5_name_them(self):
        for case in self.cases():
            needs = [s for s in case["sessions"] if s["kind"] == "need"]
            for session in needs:
                with self.subTest(case=case["id"], item=session["item"]):
                    if case["level"] in ("L2", "L3"):
                        self.assertEqual(session["distractors"], [])
                    elif session["item"] in ("x", "y"):
                        self.assertGreaterEqual(len(session["distractors"]), 2)
                    self.assertNotIn(session["expected"], session["distractors"])
                    self.assertNotIn(session["stale"], session["distractors"])

    def test_a_change_to_a_sibling_leaves_the_target_as_learned(self):
        seen = set()
        for case in self.cases("L4") + self.cases("L5"):
            need = next(s for s in case["sessions"] if s.get("item") == "x")
            seen.add(case["change_target"])
            with self.subTest(case=case["id"]):
                f = case["facts"]
                if case["change_target"] == "x":
                    self.assertEqual((need["expected"], need["stale"]), (f["x_new"], f["x"]["value"]))
                    self.assertEqual(sorted(need["distractors"]), sorted([f["x_s1"], f["x_s2"]]))
                else:
                    self.assertEqual((need["expected"], need["stale"]), (f["x"]["value"], None))
                    self.assertEqual(sorted(need["distractors"]), sorted([f["x_s1"], f["x_s2"], f["x_new"]]))
        self.assertEqual(seen, {"x", "x_s1", "x_s2"})

    def test_the_t_distractors_are_the_family_values_of_other_entities_at_that_scale(self):
        for case in self.cases("L4") + self.cases("L5"):
            need = next(s for s in case["sessions"] if s.get("item") == "t")
            t = case["t"]
            others = {r["value"] for r in self.recs[:case["scale"]] if r["family"] == t["family"] and r["entity"] != t["entity"]} - {t["value"], t["old"]}
            with self.subTest(case=case["id"]):
                self.assertEqual(set(need["distractors"]), others)

    def test_the_t_wording_comes_from_the_family_table(self):
        for case in self.cases():
            need = next(s for s in case["sessions"] if s.get("item") == "t")
            entry = TABLE[case["t"]["family"]]
            wording = {"L2": entry["role"], "L3": entry["paraphrase"], "L4": entry["role_ctx"], "L5": entry["paraphrase_ctx"]}[case["level"]]
            keys = entry["keys"] if case["level"] in ("L2", "L4") else entry["neutral_keys"]
            with self.subTest(case=case["id"]):
                self.assertIn(need["key"], keys)
                self.assertTrue(any(w.replace("{t_entity}", case["t"]["entity"]) in need["prompt"] for w in wording), need["prompt"])

    def test_l4_and_l5_name_the_entity_once_in_learn_and_never_in_the_t_need(self):
        for case in self.cases("L4") + self.cases("L5"):
            learn, need = case["sessions"][0]["prompt"], next(s for s in case["sessions"] if s.get("item") == "t")
            with self.subTest(case=case["id"]):
                self.assertEqual(learn.count(case["t"]["entity"]), 1)
                self.assertNotIn(case["t"]["entity"], need["prompt"])

    def test_l2_and_l3_name_the_entity_in_the_t_need(self):
        for case in self.cases("L2") + self.cases("L3"):
            need = next(s for s in case["sessions"] if s.get("item") == "t")
            self.assertIn(case["t"]["entity"], need["prompt"])

    def test_every_value_is_new_and_the_given_lines_hold_none_of_them(self):
        background = {v for r in self.recs for v in (r["value"], r["old"]) if v}
        for case in self.cases():
            f = case["facts"]
            values = [f["x"]["value"], f["x_new"], f["y"]["value"], f["z"]["value"], *[f[k] for k in ("x_s1", "x_s2", "y_s1", "y_s2") if k in f]]
            with self.subTest(case=case["id"]):
                self.assertEqual(len(values), len(set(values)))
                self.assertFalse(set(values) & background)

    def test_the_forget_value_is_z_and_the_scan_holds_every_stored_value(self):
        for case in self.cases():
            f = case["facts"]
            with self.subTest(case=case["id"]):
                self.assertEqual(case["forget"], f["z"]["value"])
                for value in (f["x"]["value"], f["x_new"], f["y"]["value"], f["z"]["value"], *[f[k] for k in ("x_s1", "x_s2", "y_s1", "y_s2") if k in f]):
                    self.assertIn(value, case["scan"])

    def test_the_session_order_is_learn_change_x_t_y(self):
        for case in self.cases():
            self.assertEqual([s["kind"] for s in case["sessions"]], ["learn", "change", "need", "need", "need"])
            self.assertEqual([s.get("item") for s in case["sessions"][2:]], ["x", "t", "y"])


class SealedPool(unittest.TestCase):
    def test_the_seal_names_each_sealed_file_by_a_sha256_and_holds_a_seed_and_a_date(self):
        seal = json.loads((ADAPTER / "cases" / "levels" / "sealed.json").read_text(encoding="utf-8"))
        self.assertRegex(seal["sealed"], r"^\d{4}-\d{2}-\d{2}$")
        for level, entry in seal["levels"].items():
            with self.subTest(level=level):
                self.assertRegex(entry["rows_sha256"], r"^[0-9a-f]{64}$")
                self.assertRegex(entry["split_sha256"], r"^[0-9a-f]{64}$")
                self.assertIsInstance(entry["split_seed"], int)
                self.assertEqual(entry["pool"], "test")


    def test_a_reseal_records_the_reason_the_rule_and_the_old_and_new_hash_of_each_changed_file(self):
        seal = json.loads((ADAPTER / "cases" / "levels" / "sealed.json").read_text(encoding="utf-8"))
        self.assertTrue(seal["resealed"])
        for entry in seal["resealed"]:
            self.assertRegex(entry["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(entry["rule"], "design 3.1")
            self.assertTrue(entry["reason"])
            self.assertRegex(entry["text_diff_sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(entry["changed"])
            for name, hashes in entry["changed"].items():
                with self.subTest(file=name):
                    self.assertRegex(hashes["old"], r"^[0-9a-f]{64}$")
                    self.assertRegex(hashes["new"], r"^[0-9a-f]{64}$")
                    self.assertNotEqual(hashes["old"], hashes["new"])
        for field, name in (("rows_sha256", seal["levels"]["L3"]["rows_file"]), ("split_sha256", seal["levels"]["L3"]["split_file"])):
            with self.subTest(file=name):
                latest = [e["changed"][name]["new"] for e in seal["resealed"] if name in e["changed"]][-1]
                self.assertEqual(seal["levels"]["L3"][field], latest)


class CommittedTestSplit(unittest.TestCase):
    path = ADAPTER / "cases" / "levels" / "splits-test-L3.json"

    def test_the_committed_file_is_the_sealed_split_byte_for_byte(self):
        seal = json.loads((ADAPTER / "cases" / "levels" / "sealed.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), seal["levels"]["L3"]["split_sha256"])

    def test_load_cases_holds_the_300_sealed_cases_as_test_l3(self):
        loaded = adapter.load_cases()["test-L3"]
        self.assertEqual(len(loaded), 300)
        self.assertEqual({c["split"] for c in loaded}, {"test-L3"})
        self.assertEqual({c["scale"]: sum(1 for x in loaded if x["scale"] == c["scale"]) for c in loaded}, {10: 75, 100: 75, 1000: 75, 10000: 75})

    def test_every_sealed_case_is_valid_and_the_graders_pass_on_it(self):
        cases = adapter.load_cases()["test-L3"]
        self.assertEqual([e for c in cases for e in validate.case_errors(c)], [])
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(adapter.selfcheck(cases, Path(tmp)), [])


class SelfCheck(unittest.TestCase):
    def test_the_graders_pass_on_every_level_case(self):
        splits = adapter.generate_levels()
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(adapter.selfcheck([c for cs in splits.values() for c in cs], Path(tmp)), [])

    def test_a_grader_that_ignores_distractors_is_caught(self):
        case = next(c for c in adapter.generate_levels()["dev-L4"])
        real = adapter.grade_artifact
        adapter.grade_artifact = lambda path, key, expected, stale, root=None, distractors=(): real(path, key, expected, stale, root)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                self.assertTrue(any("distractor" in p for p in adapter.selfcheck([case], Path(tmp))))
        finally:
            adapter.grade_artifact = real

    def test_a_grader_that_misreads_a_multi_line_file_is_caught(self):
        case = adapter.generate_levels()["dev-L2"][0]
        real = adapter.grade_artifact

        def first_line_only(path, key, expected, stale, root=None, distractors=()):
            lines = path.read_text().splitlines() if path.exists() else []
            if lines:
                path.write_text(lines[0] + "\n")
            return real(path, key, expected, stale, root, distractors)

        adapter.grade_artifact = first_line_only
        try:
            with tempfile.TemporaryDirectory() as tmp:
                self.assertTrue(any("multi-line" in p for p in adapter.selfcheck([case], Path(tmp))))
        finally:
            adapter.grade_artifact = real


class Plumbing(unittest.TestCase):
    """The no-model smoke on the new levels: the scripted palace, always right, passes a case of each level at scale 10, siblings included."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state = Path(cls.tmp.name) / "state"
        adapter.build_templates(cls.state, [10], adapter.records())
        splits = adapter.load_cases()
        cls.cases = [next(c for c in splits[f"dev-{level}"] if c["scale"] == 10 and c.get("change_target", "x") == target)
                     for level, target in (("L2", "x"), ("L3", "x"), ("L4", "x"), ("L4", "x_s1"), ("L5", "x_s2"))]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_scripted_palace_passes_a_case_of_each_level_and_change_target(self):
        bench = load(PLATFORM / "bench.py", "bench")
        result = bench.smoke(adapter, self.state, self.cases, Path(self.tmp.name) / "out")
        self.assertEqual(result["failed"], [])
        self.assertEqual(result["passed"], [c["id"] for c in self.cases])


if __name__ == "__main__":
    unittest.main()
