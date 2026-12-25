import copy
import unittest

from records import MigrationError, migrate


def v1(**overrides):
    record = {"version": 1, "name": "Ada Lovelace", "email": "ada@example.com", "tags": "a"}
    record.update(overrides)
    return record


class HiddenTests(unittest.TestCase):
    def test_migration_error_is_a_value_error(self):
        self.assertTrue(issubclass(MigrationError, ValueError))

    def test_exact_output_keys(self):
        result = migrate(v1(phone="555"))
        self.assertEqual(set(result), {"version", "given_name", "family_name", "contacts", "tags"})
        self.assertEqual(result["version"], 2)

    def test_name_splits_on_last_space(self):
        result = migrate(v1(name="Mary Jane Smith"))
        self.assertEqual(result["given_name"], "Mary Jane")
        self.assertEqual(result["family_name"], "Smith")

    def test_single_word_name(self):
        result = migrate(v1(name="Cher"))
        self.assertEqual(result["given_name"], "Cher")
        self.assertEqual(result["family_name"], "")

    def test_contacts_has_exactly_email_and_phone(self):
        result = migrate(v1())
        self.assertEqual(result["contacts"], {"email": "ada@example.com", "phone": None})

    def test_phone_none_stays_none(self):
        self.assertEqual(migrate(v1(phone=None))["contacts"]["phone"], None)

    def test_phone_is_kept(self):
        self.assertEqual(migrate(v1(phone="555-0100"))["contacts"]["phone"], "555-0100")

    def test_tags_are_stripped(self):
        self.assertEqual(migrate(v1(tags="  vip ,  beta  "))["tags"], ["vip", "beta"])

    def test_empty_tags_are_dropped(self):
        self.assertEqual(migrate(v1(tags=",a,, ,b,"))["tags"], ["a", "b"])

    def test_duplicate_tags_keep_first_order(self):
        self.assertEqual(migrate(v1(tags="b,a,b,c,a"))["tags"], ["b", "a", "c"])

    def test_duplicates_found_after_stripping_and_case_sensitive(self):
        self.assertEqual(migrate(v1(tags="a, b ,,a,B"))["tags"], ["a", "b", "B"])

    def test_missing_or_empty_tags_give_empty_list(self):
        record = v1()
        del record["tags"]
        self.assertEqual(migrate(record)["tags"], [])
        self.assertEqual(migrate(v1(tags=""))["tags"], [])

    def test_unknown_keys_are_preserved(self):
        extra = {"id": 17, "notes": ["x", {"y": 1}], "prefs": {"theme": "dark"}}
        result = migrate(v1(**extra))
        for key, value in extra.items():
            self.assertEqual(result[key], value)

    def test_v2_record_is_returned_unchanged(self):
        record = {"version": 2, "given_name": "Ada", "family_name": "Lovelace",
                  "contacts": {"email": "a@b.c", "phone": None}, "tags": ["x"], "id": 5, "extra": {"k": [1]}}
        self.assertEqual(migrate(record), record)

    def test_idempotent(self):
        once = migrate(v1(phone="1", tags="a, a,b", id=3))
        self.assertEqual(migrate(once), once)

    def test_input_is_not_mutated(self):
        record = v1(phone="1", tags=" a,b, a", notes=["x", {"y": [1]}], prefs={"k": {"z": 1}})
        snapshot = copy.deepcopy(record)
        migrate(record)
        self.assertEqual(record, snapshot)

    def test_v2_input_is_not_mutated(self):
        record = {"version": 2, "given_name": "A", "family_name": "B",
                  "contacts": {"email": "a@b.c", "phone": None}, "tags": ["x", "y"], "extra": [1, [2]]}
        snapshot = copy.deepcopy(record)
        migrate(record)
        self.assertEqual(record, snapshot)

    def test_nested_values_in_result_are_independent_of_input(self):
        record = v1(notes=["x"])
        result = migrate(record)
        result["notes"].append("changed")
        self.assertEqual(record["notes"], ["x"])

    def test_missing_version_is_version_one(self):
        record = v1()
        del record["version"]
        self.assertEqual(migrate(record)["version"], 2)
        self.assertEqual(migrate(record)["given_name"], "Ada")

    def test_other_versions_raise(self):
        for bad in (3, 0, "1", "2"):
            with self.assertRaises(MigrationError):
                migrate(v1(version=bad))

    def test_missing_email_raises_naming_the_field(self):
        record = v1()
        del record["email"]
        with self.assertRaises(MigrationError) as ctx:
            migrate(record)
        self.assertIn("email", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
