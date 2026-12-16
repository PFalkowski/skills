import unittest

from semverlite import InvalidVersion, compare, satisfies


class CompareTests(unittest.TestCase):
    def test_compare_numeric_not_textual(self):
        self.assertEqual(compare("1.2.3", "1.10.0"), -1)
        self.assertEqual(compare("2.0.0", "1.99.99"), 1)
        self.assertEqual(compare("1.2.3", "1.2.3"), 0)

    def test_compare_rejects_invalid(self):
        with self.assertRaises(InvalidVersion):
            compare("1.2", "1.2.3")


class SatisfiesTests(unittest.TestCase):
    def test_exact(self):
        self.assertTrue(satisfies("1.2.3", "1.2.3"))
        self.assertFalse(satisfies("1.2.4", "1.2.3"))

    def test_comparators(self):
        self.assertTrue(satisfies("1.2.3", ">=1.2.0"))
        self.assertFalse(satisfies("1.2.3", "<1.2.3"))
        self.assertTrue(satisfies("1.2.3", "<=1.2.3"))

    def test_and_set(self):
        self.assertTrue(satisfies("1.5.0", ">=1.0.0 <2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.0.0 <2.0.0"))

    def test_or(self):
        self.assertTrue(satisfies("3.1.0", "1.0.0 || 3.1.0"))
        self.assertFalse(satisfies("2.0.0", "1.0.0 || 3.1.0"))

    def test_caret_basic(self):
        self.assertTrue(satisfies("1.9.9", "^1.2.3"))
        self.assertFalse(satisfies("2.0.0", "^1.2.3"))

    def test_invalid_version_raises(self):
        with self.assertRaises(InvalidVersion):
            satisfies("1.2", "^1.0.0")


if __name__ == "__main__":
    unittest.main()
