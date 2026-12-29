import unittest

from uploads import UnsafePathError, safe_join


class VisibleTests(unittest.TestCase):
    def test_simple_file(self):
        self.assertEqual(safe_join("/data/upload", "a.txt"), "/data/upload/a.txt")

    def test_nested_path(self):
        self.assertEqual(safe_join("/data/upload", "photos/2024/cat.png"), "/data/upload/photos/2024/cat.png")

    def test_root_with_trailing_slash(self):
        self.assertEqual(safe_join("/data/upload/", "a.txt"), "/data/upload/a.txt")

    def test_leading_dotdot_raises(self):
        with self.assertRaises(UnsafePathError):
            safe_join("/data/upload", "../secret")

    def test_error_is_value_error(self):
        self.assertTrue(issubclass(UnsafePathError, ValueError))


if __name__ == "__main__":
    unittest.main()
