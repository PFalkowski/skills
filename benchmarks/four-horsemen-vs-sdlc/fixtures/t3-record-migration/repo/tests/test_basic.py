import unittest

from records import migrate


class BasicTests(unittest.TestCase):
    def test_simple_record(self):
        result = migrate({"version": 1, "name": "Ada Lovelace", "email": "ada@example.com",
                          "phone": "555-0100", "tags": "vip,beta"})
        self.assertEqual(result, {
            "version": 2,
            "given_name": "Ada",
            "family_name": "Lovelace",
            "contacts": {"email": "ada@example.com", "phone": "555-0100"},
            "tags": ["vip", "beta"],
        })

    def test_phone_is_optional(self):
        result = migrate({"version": 1, "name": "Ada Lovelace", "email": "ada@example.com", "tags": "x"})
        self.assertIsNone(result["contacts"]["phone"])

    def test_old_keys_are_gone(self):
        result = migrate({"version": 1, "name": "Ada Lovelace", "email": "ada@example.com", "tags": "x"})
        for key in ("name", "email", "phone"):
            self.assertNotIn(key, result)


if __name__ == "__main__":
    unittest.main()
