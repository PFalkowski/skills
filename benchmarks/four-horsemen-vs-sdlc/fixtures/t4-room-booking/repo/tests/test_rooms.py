import unittest
from datetime import datetime

from rooms import BookingError, Calendar


def at(h, m=0):
    return datetime(2030, 5, 6, h, m)


class VisibleTests(unittest.TestCase):
    def test_book_returns_distinct_ids(self):
        cal = Calendar()
        a = cal.book("A", at(9), at(10), "ann")
        b = cal.book("A", at(10), at(11), "bob")
        self.assertIsInstance(a, int)
        self.assertNotEqual(a, b)

    def test_overlap_raises(self):
        cal = Calendar()
        cal.book("A", at(9), at(11), "ann")
        with self.assertRaises(BookingError):
            cal.book("A", at(10), at(12), "bob")

    def test_other_room_is_independent(self):
        cal = Calendar()
        cal.book("A", at(9), at(11), "ann")
        cal.book("B", at(9), at(11), "bob")

    def test_free_slots_one_booking(self):
        cal = Calendar()
        cal.book("A", at(10), at(11), "ann")
        self.assertEqual(cal.free_slots("A", at(9), at(12), 30),
                         [(at(9), at(10)), (at(11), at(12))])

    def test_cancel_frees_the_slot(self):
        cal = Calendar()
        bid = cal.book("A", at(10), at(11), "ann")
        cal.cancel(bid)
        self.assertEqual(cal.free_slots("A", at(9), at(12), 30), [(at(9), at(12))])
