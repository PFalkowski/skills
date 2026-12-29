import unittest

from semverlite import InvalidVersion, satisfies


class HiddenTests(unittest.TestCase):
    def test_returns_bool_and_invalid_is_value_error(self):
        self.assertIs(satisfies("1.2.3", "1.2.3"), True)
        self.assertIs(satisfies("1.2.3", "1.2.4"), False)
        self.assertTrue(issubclass(InvalidVersion, ValueError))

    def test_each_operator_at_the_boundary(self):
        cases = [
            (">", "1.2.3", False), (">", "1.2.4", True), (">", "1.2.2", False),
            (">=", "1.2.3", True), (">=", "1.2.2", False),
            ("<", "1.2.3", False), ("<", "1.2.2", True), ("<", "1.2.4", False),
            ("<=", "1.2.3", True), ("<=", "1.2.4", False),
            ("=", "1.2.3", True), ("=", "1.2.4", False),
        ]
        for op, version, expected in cases:
            with self.subTest(op=op, version=version):
                self.assertIs(satisfies(version, op + "1.2.3"), expected)

    def test_comparison_is_numeric_per_part(self):
        self.assertTrue(satisfies("1.10.0", ">1.9.9"))
        self.assertTrue(satisfies("10.0.0", ">=9.0.0"))
        self.assertFalse(satisfies("1.2.10", "<1.2.9"))

    def test_caret_ranges(self):
        cases = [
            ("1.2.3", "^1.2.3", True), ("1.2.2", "^1.2.3", False), ("1.99.0", "^1.2.3", True),
            ("2.0.0", "^1.2.3", False),
            ("0.2.3", "^0.2.3", True), ("0.2.9", "^0.2.3", True), ("0.3.0", "^0.2.3", False),
            ("0.2.2", "^0.2.3", False), ("1.0.0", "^0.2.3", False),
            ("0.0.3", "^0.0.3", True), ("0.0.4", "^0.0.3", False), ("0.0.2", "^0.0.3", False),
            ("0.1.0", "^0.0.3", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, rng=rng):
                self.assertIs(satisfies(version, rng), expected)

    def test_tilde_ranges(self):
        cases = [
            ("1.2.3", "~1.2.3", True), ("1.2.99", "~1.2.3", True), ("1.3.0", "~1.2.3", False),
            ("1.2.2", "~1.2.3", False), ("0.2.5", "~0.2.3", True), ("0.3.0", "~0.2.3", False),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, rng=rng):
                self.assertIs(satisfies(version, rng), expected)

    def test_x_ranges(self):
        cases = [
            ("1.2.0", "1.2.x", True), ("1.2.9", "1.2.X", True), ("1.2.9", "1.2.*", True),
            ("1.3.0", "1.2.x", False), ("1.1.9", "1.2.x", False),
            ("1.0.0", "1.x", True), ("1.99.1", "1.x", True), ("2.0.0", "1.x", False),
            ("0.9.9", "1.x", False), ("1.5.0", "1.*", True),
            ("0.0.0", "*", True), ("123.4.5", "*", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, rng=rng):
                self.assertIs(satisfies(version, rng), expected)

    def test_and_or_and_whitespace(self):
        self.assertTrue(satisfies("1.5.0", "  >=1.0.0    <2.0.0  "))
        self.assertTrue(satisfies("3.0.0", ">=1.0.0 <2.0.0||3.0.0"))
        self.assertTrue(satisfies("3.0.0", ">=1.0.0 <2.0.0   ||   >=3.0.0 <4.0.0"))
        self.assertFalse(satisfies("2.5.0", ">=1.0.0 <2.0.0 || >=3.0.0 <4.0.0"))
        self.assertFalse(satisfies("1.5.0", ">=1.0.0 <2.0.0 >1.6.0"))
        self.assertTrue(satisfies("0.5.0", "^1.0.0 || ~0.5.0 || 9.9.9"))

    def test_prerelease_is_lower_than_release(self):
        self.assertTrue(satisfies("1.2.3-beta.1", ">=1.2.3-alpha <1.2.3"))
        self.assertFalse(satisfies("1.2.3", "<=1.2.3-rc.1"))
        self.assertTrue(satisfies("1.2.3", ">1.2.3-rc.1"))
        self.assertFalse(satisfies("1.2.3-beta.1", ">=1.2.3-beta.1 <=1.2.3-alpha"))

    def test_prerelease_identifier_ordering(self):
        cases = [
            ("1.0.0-alpha.2", ">1.0.0-alpha.1 <1.0.0-alpha.10", True),
            ("1.0.0-alpha.10", ">1.0.0-alpha.2 <1.0.0-alpha.11", True),
            ("1.0.0-alpha.10", "<1.0.0-alpha.9", False),
            ("1.0.0-alpha", ">1.0.0-1 <1.0.0-beta", True),
            ("1.0.0-1", "<1.0.0-alpha", True),
            ("1.0.0-alpha.1", ">1.0.0-alpha <1.0.0-alpha.beta", True),
            ("1.0.0-alpha", ">1.0.0-alpha.1", False),
            ("1.0.0-alpha.beta", ">1.0.0-alpha.1", True),
            ("1.0.0-Beta", "<1.0.0-alpha", True),
            ("1.0.0-rc.1", ">1.0.0-beta.11 <1.0.0", True),
            ("1.0.0-beta.2", "<1.0.0-beta.11", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, rng=rng):
                self.assertIs(satisfies(version, rng), expected)

    def test_prerelease_equality(self):
        self.assertTrue(satisfies("1.2.3-beta.1", "1.2.3-beta.1"))
        self.assertTrue(satisfies("1.2.3-beta.1", "=1.2.3-beta.1"))
        self.assertFalse(satisfies("1.2.3-beta.1", "1.2.3-beta.2"))
        self.assertFalse(satisfies("1.2.3-beta.1", "1.2.3"))
        self.assertFalse(satisfies("1.2.3", "1.2.3-beta.1"))

    def test_prerelease_needs_a_prerelease_comparator_on_the_same_tuple(self):
        cases = [
            ("1.2.4-beta", ">=1.0.0", False),
            ("1.2.4-beta", "^1.2.3", False),
            ("1.2.3-beta", ">=1.0.0 <2.0.0", False),
            ("1.2.3-beta", "*", False),
            ("1.2.3-beta", "1.x", False),
            ("1.2.3-beta", "~1.2.0", False),
            ("1.2.3-beta.2", ">=1.2.3-beta.1 <2.0.0", True),
            ("1.2.4-beta.2", ">=1.2.3-beta.1 <2.0.0", False),
            ("1.2.3-beta.2", "^1.2.3-beta.1", True),
            ("1.2.3-beta.2", "~1.2.3-beta.1", True),
            ("1.2.4-beta", "^1.2.3-alpha", False),
            ("2.0.0-alpha", "^1.2.3", False),
            ("2.0.0-alpha", "<2.0.0", False),
            ("2.0.0-alpha", "<2.0.0 >=1.0.0-0", False),
            ("1.2.3-beta", ">=1.2.3-alpha <1.2.3", True),
        ]
        for version, rng, expected in cases:
            with self.subTest(version=version, rng=rng):
                self.assertIs(satisfies(version, rng), expected)

    def test_prerelease_rule_is_judged_per_alternative(self):
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.3-alpha <1.2.3-beta || <2.0.0"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.3-gamma || >=1.0.0 <2.0.0"))
        self.assertTrue(satisfies("1.2.3-beta", ">=1.0.0 <2.0.0 || >=1.2.3-alpha <1.2.3-gamma"))
        self.assertFalse(satisfies("1.2.3-beta", ">=1.2.3-alpha <1.2.3-beta 1.x"))

    def test_invalid_versions_raise(self):
        bad = ["", "1", "1.2", "1.2.3.4", "v1.2.3", "1.2.3+build", " 1.2.3", "1.2.3 ", "01.2.3",
               "1.02.3", "1.2.03", "a.b.c", "1.2.3-", "1.2.3-01", "1.2.3-a..b", "1.2.3-a.", "1.2.x",
               "*", "1.2.-3", "1.2.3-beta_1"]
        for version in bad:
            with self.subTest(version=version), self.assertRaises(InvalidVersion):
                satisfies(version, "*")

    def test_invalid_ranges_raise(self):
        bad = ["", "   ", "||", "1.0.0 ||", "|| 1.0.0", "1.0.0 || || 2.0.0", "1", "1.2", "^1", "~1.2",
               "1.x.3", "> 1.2.3", ">=", ">=1.x", "<1.2.x", "=1.*", "1.2.3 - 2.0.0", "!1.2.3",
               "==1.2.3", "^", "~", "^1.2.x", "^v1.2.3", "v1.2.3", "1.2.3+build", ">=01.2.3",
               "latest", "1.2.3 abc", "x.1", "1.2.3-", "*.*", "^*", ">*"]
        for rng in bad:
            with self.subTest(rng=rng), self.assertRaises(InvalidVersion):
                satisfies("1.2.3", rng)

    def test_invalid_part_raises_even_when_an_earlier_alternative_matches(self):
        for rng in ("1.2.3 || nonsense", "*  || 1.2", "^1.0.0 || >= 1.0.0", "1.2.3 || "):
            with self.subTest(rng=rng), self.assertRaises(InvalidVersion):
                satisfies("1.2.3", rng)

    def test_invalid_version_raises_whatever_the_range(self):
        with self.assertRaises(InvalidVersion):
            satisfies("1.2", "^1.0.0")
        with self.assertRaises(InvalidVersion):
            satisfies("1.2", "garbage")


if __name__ == "__main__":
    unittest.main()
