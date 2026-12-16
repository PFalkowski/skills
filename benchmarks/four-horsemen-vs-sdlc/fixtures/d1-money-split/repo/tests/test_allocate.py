import unittest

from ledger import allocate


class AllocateTests(unittest.TestCase):
    def test_even_split(self):
        self.assertEqual(allocate(100, [1, 1]), [50, 50])

    def test_weighted_split(self):
        self.assertEqual(allocate(100, [3, 1]), [75, 25])

    def test_zero_amount(self):
        self.assertEqual(allocate(0, [1, 2]), [0, 0])

    def test_single_party_gets_everything(self):
        self.assertEqual(allocate(7, [5]), [7])

    def test_three_way_split_keeps_every_cent(self):
        self.assertEqual(allocate(100, [1, 1, 1]), [34, 33, 33])


if __name__ == "__main__":
    unittest.main()
