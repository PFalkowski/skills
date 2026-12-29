import random
import unittest

from ledger import allocate


class HiddenAllocateTests(unittest.TestCase):
    def test_parts_sum_to_amount_hard_cases(self):
        for amount, ratios in [(100, [1, 1, 1]), (1, [1, 1, 1]), (10, [1, 1, 1, 1, 1, 1, 1]),
                               (99, [1, 2, 4, 8]), (5, [1] * 11), (1000, [7, 11, 13])]:
            with self.subTest(amount=amount, ratios=ratios):
                self.assertEqual(sum(allocate(amount, ratios)), amount)

    def test_sum_property_over_seeded_random_inputs(self):
        rng = random.Random(1234)
        for _ in range(300):
            ratios = [rng.randint(0, 9) for _ in range(rng.randint(1, 8))]
            if not any(ratios):
                ratios[0] = 1
            amount = rng.randint(-5000, 5000)
            parts = allocate(amount, ratios)
            self.assertEqual(sum(parts), amount, (amount, ratios))
            self.assertEqual(len(parts), len(ratios))

    def test_leftover_goes_to_largest_remainder(self):
        self.assertEqual(allocate(10, [1, 1, 1, 7]), [1, 1, 1, 7])
        self.assertEqual(allocate(10, [3, 3, 4]), [3, 3, 4])
        self.assertEqual(allocate(11, [3, 3, 4]), [3, 3, 5])
        self.assertEqual(allocate(5, [2, 2, 3, 3]), [1, 1, 2, 1])

    def test_leftover_ties_and_many_small_shares(self):
        self.assertEqual(allocate(100, [1, 1, 1, 7, 7, 7]), [5, 4, 4, 29, 29, 29])
        self.assertEqual(allocate(10, [9, 1, 1, 1, 1, 1, 1, 1, 1, 1]), [5, 1, 1, 1, 1, 1, 0, 0, 0, 0])

    def test_remainder_order_beats_index_order(self):
        self.assertEqual(allocate(100, [1, 2, 4]), [14, 29, 57])
        self.assertEqual(allocate(7, [2, 3, 5]), [1, 2, 4])
        self.assertEqual(allocate(8, [5, 3, 3]), [4, 2, 2])
        self.assertEqual(allocate(10, [1, 1, 3]), [2, 2, 6])

    def test_ties_go_to_earlier_index(self):
        self.assertEqual(allocate(1, [1, 1, 1]), [1, 0, 0])
        self.assertEqual(allocate(2, [1, 1, 1]), [1, 1, 0])
        self.assertEqual(allocate(2, [5, 5, 5, 5]), [1, 1, 0, 0])
        self.assertEqual(allocate(1, [2, 2]), [1, 0])

    def test_tie_skips_zero_ratio_party(self):
        self.assertEqual(allocate(1, [0, 1, 1]), [0, 1, 0])
        self.assertEqual(allocate(5, [0, 1, 1]), [0, 3, 2])

    def test_zero_ratios_get_zero(self):
        self.assertEqual(allocate(10, [0, 1, 0, 1]), [0, 5, 0, 5])
        self.assertEqual(allocate(10, [0, 0, 1]), [0, 0, 10])
        self.assertEqual(allocate(-10, [0, 0, 1]), [0, 0, -10])

    def test_small_amount_can_leave_positive_ratio_with_zero(self):
        self.assertEqual(allocate(1, [1, 100]), [0, 1])
        self.assertEqual(allocate(1, [100, 1, 1]), [1, 0, 0])

    def test_negative_amount_mirrors_positive(self):
        for amount, ratios in [(100, [1, 1, 1]), (7, [2, 3, 5]), (1, [1, 1, 1]), (99, [1, 2, 4, 8])]:
            with self.subTest(amount=amount):
                self.assertEqual(allocate(-amount, ratios), [-p for p in allocate(amount, ratios)])

    def test_negative_amount_tie_goes_to_earlier_index(self):
        self.assertEqual(allocate(-1, [1, 1, 1]), [-1, 0, 0])
        self.assertEqual(allocate(-100, [1, 1, 1]), [-34, -33, -33])
        self.assertEqual(allocate(-2, [1, 1, 1]), [-1, -1, 0])

    def test_negative_amount_sums_exactly(self):
        self.assertEqual(sum(allocate(-101, [3, 3, 3, 1])), -101)

    def test_zero_amount_returns_zeros_of_right_length(self):
        self.assertEqual(allocate(0, [3, 0, 2, 5]), [0, 0, 0, 0])

    def test_huge_amounts_are_exact(self):
        amount = 10**22
        parts = allocate(amount, [1, 1, 1])
        self.assertEqual(sum(parts), amount)
        self.assertEqual(parts[1], 10**22 // 3)
        self.assertEqual(parts[2], 10**22 // 3)
        self.assertEqual(parts[0], 10**22 // 3 + 1)

    def test_result_is_a_list_of_ints(self):
        parts = allocate(100, [1, 1, 1])
        self.assertIsInstance(parts, list)
        for p in parts:
            self.assertIs(type(p), int)

    def test_empty_ratios_raise(self):
        with self.assertRaises(ValueError):
            allocate(100, [])
        with self.assertRaises(ValueError):
            allocate(0, [])

    def test_negative_ratio_raises(self):
        with self.assertRaises(ValueError):
            allocate(100, [1, -1, 3])
        with self.assertRaises(ValueError):
            allocate(100, [-1, 1])
        with self.assertRaises(ValueError):
            allocate(0, [2, -1])

    def test_all_zero_ratios_raise(self):
        with self.assertRaises(ValueError):
            allocate(100, [0, 0, 0])
        with self.assertRaises(ValueError):
            allocate(0, [0])

    def test_input_list_not_mutated(self):
        ratios = [3, 0, 2, 1]
        allocate(100, ratios)
        self.assertEqual(ratios, [3, 0, 2, 1])

    def test_result_is_not_the_input_list(self):
        ratios = [1, 1]
        self.assertIsNot(allocate(10, ratios), ratios)


if __name__ == "__main__":
    unittest.main()
