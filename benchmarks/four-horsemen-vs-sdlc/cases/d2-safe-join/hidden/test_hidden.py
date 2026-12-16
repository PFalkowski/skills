import unittest

from uploads import UnsafePathError, safe_join

ROOT = "/data/upload"


class HiddenTests(unittest.TestCase):
    def test_dotdot_in_the_middle_that_escapes_raises(self):
        for p in ("a/../../x", "a/b/../../../x", "a/../..", "a/./../../x"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_dotdot_that_stays_inside_is_normalized(self):
        self.assertEqual(safe_join(ROOT, "a/../b"), "/data/upload/b")
        self.assertEqual(safe_join(ROOT, "a/b/../c/d"), "/data/upload/a/c/d")
        self.assertEqual(safe_join(ROOT, "a/b/../../c"), "/data/upload/c")

    def test_escape_then_return_still_raises(self):
        with self.assertRaises(UnsafePathError):
            safe_join(ROOT, "../upload/x")
        with self.assertRaises(UnsafePathError):
            safe_join(ROOT, "a/../../upload/x")

    def test_sibling_with_shared_prefix_is_not_inside(self):
        for p in ("../upload/x", "../upload", "../upload2/x"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join("/data/up", p)

    def test_absolute_path_raises(self):
        for p in ("/etc/passwd", "//etc/passwd", "/data/upload/a.txt", "/"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_backslash_absolute_path_raises(self):
        for p in ("\\etc\\passwd", "\\\\server\\share"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_empty_path_raises(self):
        with self.assertRaises(UnsafePathError):
            safe_join(ROOT, "")

    def test_path_resolving_to_root_raises(self):
        for p in (".", "./", "a/..", "a/../", "a/b/../..", "./.", "\\", ".\\"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_nul_byte_raises(self):
        for p in ("a\0b", "\0", "ok/file.txt\0.png", "a/../b\0"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_backslashes_are_separators(self):
        self.assertEqual(safe_join(ROOT, "a\\b\\c.txt"), "/data/upload/a/b/c.txt")
        self.assertEqual(safe_join(ROOT, "a\\b/c"), "/data/upload/a/b/c")

    def test_backslash_dotdot_escape_raises(self):
        for p in ("..\\x", "a\\..\\..\\x", "a/..\\../x"):
            with self.subTest(p=p), self.assertRaises(UnsafePathError):
                safe_join(ROOT, p)

    def test_backslash_dotdot_inside_is_normalized(self):
        self.assertEqual(safe_join(ROOT, "a\\..\\b"), "/data/upload/b")

    def test_root_with_and_without_trailing_slash_agree(self):
        for p in ("a.txt", "a/../b", "x//y/./z"):
            with self.subTest(p=p):
                self.assertEqual(safe_join("/data/upload", p), safe_join("/data/upload/", p))
        for p in ("../x", "/x", ""):
            with self.subTest(p=p):
                with self.assertRaises(UnsafePathError):
                    safe_join("/data/upload/", p)

    def test_dot_and_empty_segments_are_removed(self):
        self.assertEqual(safe_join(ROOT, "a//b/./c"), "/data/upload/a/b/c")
        self.assertEqual(safe_join(ROOT, "./a"), "/data/upload/a")

    def test_result_has_no_trailing_slash(self):
        self.assertEqual(safe_join(ROOT, "a/b/"), "/data/upload/a/b")
        self.assertEqual(safe_join(ROOT, "a\\b\\"), "/data/upload/a/b")

    def test_names_that_only_look_like_dotdot_are_allowed(self):
        self.assertEqual(safe_join(ROOT, "..foo"), "/data/upload/..foo")
        self.assertEqual(safe_join(ROOT, "..."), "/data/upload/...")
        self.assertEqual(safe_join(ROOT, "a..b/c"), "/data/upload/a..b/c")
        self.assertEqual(safe_join(ROOT, "x/..bar/y"), "/data/upload/x/..bar/y")

    def test_error_is_value_error_and_result_is_str(self):
        self.assertTrue(issubclass(UnsafePathError, ValueError))
        self.assertIsInstance(safe_join(ROOT, "a"), str)


if __name__ == "__main__":
    unittest.main()
