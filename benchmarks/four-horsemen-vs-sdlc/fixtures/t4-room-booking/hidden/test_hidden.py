import unittest
from datetime import datetime, timedelta, timezone

from rooms import BookingError, Calendar

UTC = timezone.utc
PLUS2 = timezone(timedelta(hours=2))


def at(h, m=0):
    return datetime(2030, 5, 6, h, m)


def utc(h, m=0):
    return datetime(2030, 5, 6, h, m, tzinfo=UTC)


def plus2(h, m=0):
    return datetime(2030, 5, 6, h, m, tzinfo=PLUS2)


class HiddenTests(unittest.TestCase):
    def test_booking_error_is_value_error(self):
        self.assertTrue(issubclass(BookingError, ValueError))

    def test_back_to_back_allowed_both_orders(self):
        cal = Calendar()
        cal.book("A", at(10), at(11), "ann")
        cal.book("A", at(11), at(12), "bob")
        cal.book("A", at(9), at(10), "cy")

    def test_overlap_variants_raise(self):
        for s, e in [(at(10, 30), at(11, 30)), (at(9, 30), at(10, 30)), (at(9), at(12)),
                     (at(10, 15), at(10, 45)), (at(10), at(11))]:
            cal = Calendar()
            cal.book("A", at(10), at(11), "ann")
            with self.assertRaises(BookingError, msg=(s, e)):
                cal.book("A", s, e, "bob")

    def test_start_must_be_before_end(self):
        cal = Calendar()
        with self.assertRaises(BookingError):
            cal.book("A", at(10), at(10), "ann")
        with self.assertRaises(BookingError):
            cal.book("A", at(11), at(10), "ann")

    def test_mixed_naive_and_aware_in_one_booking(self):
        cal = Calendar()
        with self.assertRaises(BookingError):
            cal.book("A", at(10), utc(11), "ann")
        with self.assertRaises(BookingError):
            cal.book("A", utc(10), at(11), "ann")

    def test_mixed_with_existing_booking_in_same_room(self):
        cal = Calendar()
        cal.book("A", at(10), at(11), "ann")
        with self.assertRaises(BookingError):
            cal.book("A", utc(15), utc(16), "bob")
        cal2 = Calendar()
        cal2.book("A", utc(10), utc(11), "ann")
        with self.assertRaises(BookingError):
            cal2.book("A", at(15), at(16), "bob")

    def test_mixing_is_allowed_across_rooms(self):
        cal = Calendar()
        cal.book("A", at(10), at(11), "ann")
        cal.book("B", utc(10), utc(11), "bob")

    def test_cancelled_booking_does_not_pin_the_time_kind(self):
        cal = Calendar()
        bid = cal.book("A", at(10), at(11), "ann")
        cal.cancel(bid)
        cal.book("A", utc(10), utc(11), "bob")

    def test_aware_zones_compare_by_instant(self):
        cal = Calendar()
        cal.book("A", utc(10), utc(11), "ann")
        with self.assertRaises(BookingError):
            cal.book("A", plus2(12, 30), plus2(13, 30), "bob")
        cal.book("A", plus2(13), plus2(14), "cy")

    def test_aware_back_to_back_across_zones(self):
        cal = Calendar()
        cal.book("A", utc(10), utc(11), "ann")
        cal.book("A", plus2(13), plus2(14), "bob")

    def test_cancel_unknown_and_twice_raise_key_error(self):
        cal = Calendar()
        with self.assertRaises(KeyError):
            cal.cancel(1)
        bid = cal.book("A", at(10), at(11), "ann")
        cal.cancel(bid)
        with self.assertRaises(KeyError):
            cal.cancel(bid)
        with self.assertRaises(KeyError):
            cal.cancel(99)

    def test_cancelled_slot_can_be_rebooked(self):
        cal = Calendar()
        bid = cal.book("A", at(10), at(11), "ann")
        cal.cancel(bid)
        cal.book("A", at(10), at(11), "bob")

    def test_ids_start_at_one_and_increase_by_one(self):
        cal = Calendar()
        self.assertEqual(cal.book("A", at(9), at(10), "a"), 1)
        self.assertEqual(cal.book("B", at(9), at(10), "b"), 2)
        self.assertEqual(cal.book("A", at(10), at(11), "c"), 3)

    def test_ids_never_reused_after_cancel(self):
        cal = Calendar()
        cal.book("A", at(9), at(10), "a")
        second = cal.book("A", at(10), at(11), "b")
        cal.cancel(second)
        self.assertEqual(cal.book("A", at(10), at(11), "c"), 3)
        first = 1
        cal.cancel(first)
        self.assertEqual(cal.book("A", at(9), at(10), "d"), 4)

    def test_cancelling_an_old_id_does_not_affect_other_bookings(self):
        cal = Calendar()
        first = cal.book("A", at(9), at(10), "a")
        cal.book("A", at(10), at(11), "b")
        cal.cancel(first)
        with self.assertRaises(BookingError):
            cal.book("A", at(10, 30), at(11, 30), "c")

    def test_failed_book_leaves_calendar_unchanged(self):
        cal = Calendar()
        cal.book("A", at(9), at(10), "a")
        for args in [("A", at(9, 30), at(10, 30), "x"), ("A", at(12), at(11), "x"),
                     ("A", at(12), utc(13), "x")]:
            with self.assertRaises(BookingError):
                cal.book(*args)
        self.assertEqual(cal.free_slots("A", at(8), at(14), 0), [(at(8), at(9)), (at(10), at(14))])
        self.assertEqual(cal.book("A", at(10), at(11), "b"), 2)

    def test_free_slots_empty_and_unknown_room(self):
        cal = Calendar()
        cal.book("A", at(10), at(11), "a")
        self.assertEqual(cal.free_slots("Z", at(9), at(17), 60), [(at(9), at(17))])

    def test_free_slots_ignore_other_rooms(self):
        cal = Calendar()
        cal.book("B", at(10), at(11), "a")
        self.assertEqual(cal.free_slots("A", at(9), at(12), 30), [(at(9), at(12))])

    def test_free_slots_sorted_with_unsorted_bookings(self):
        cal = Calendar()
        cal.book("A", at(14), at(15), "a")
        cal.book("A", at(10), at(11), "b")
        cal.book("A", at(12), at(13), "c")
        self.assertEqual(cal.free_slots("A", at(9), at(16), 30),
                         [(at(9), at(10)), (at(11), at(12)), (at(13), at(14)), (at(15), at(16))])

    def test_free_slots_min_minutes_is_inclusive(self):
        cal = Calendar()
        cal.book("A", at(9, 30), at(10), "a")
        cal.book("A", at(11), at(12), "b")
        self.assertEqual(cal.free_slots("A", at(9), at(13), 60), [(at(10), at(11)), (at(12), at(13))])
        self.assertEqual(cal.free_slots("A", at(9), at(13), 61), [])
        self.assertEqual(cal.free_slots("A", at(9), at(13), 30),
                         [(at(9), at(9, 30)), (at(10), at(11)), (at(12), at(13))])

    def test_free_slots_no_zero_length_gaps(self):
        cal = Calendar()
        cal.book("A", at(9), at(10), "a")
        cal.book("A", at(10), at(11), "b")
        self.assertEqual(cal.free_slots("A", at(9), at(12), 0), [(at(11), at(12))])
        self.assertEqual(cal.free_slots("A", at(9), at(11), 0), [])

    def test_free_slots_clip_bookings_outside_window(self):
        cal = Calendar()
        cal.book("A", at(7), at(10), "a")
        cal.book("A", at(15), at(20), "b")
        self.assertEqual(cal.free_slots("A", at(9), at(17), 30), [(at(10), at(15))])
        cal2 = Calendar()
        cal2.book("A", at(6), at(20), "a")
        self.assertEqual(cal2.free_slots("A", at(9), at(17), 0), [])
        cal3 = Calendar()
        cal3.book("A", at(6), at(8), "a")
        self.assertEqual(cal3.free_slots("A", at(9), at(17), 0), [(at(9), at(17))])

    def test_free_slots_min_minutes_applies_after_clipping(self):
        cal = Calendar()
        cal.book("A", at(8), at(9, 45), "a")
        self.assertEqual(cal.free_slots("A", at(9), at(10), 30), [])
        self.assertEqual(cal.free_slots("A", at(9), at(10), 15), [(at(9, 45), at(10))])

    def test_free_slots_cancelled_bookings_ignored(self):
        cal = Calendar()
        bid = cal.book("A", at(10), at(11), "a")
        cal.book("A", at(12), at(13), "b")
        cal.cancel(bid)
        self.assertEqual(cal.free_slots("A", at(9), at(14), 30), [(at(9), at(12)), (at(13), at(14))])

    def test_free_slots_empty_or_backwards_window(self):
        cal = Calendar()
        self.assertEqual(cal.free_slots("A", at(10), at(10), 0), [])
        self.assertEqual(cal.free_slots("A", at(11), at(10), 0), [])

    def test_free_slots_aware_across_zones(self):
        cal = Calendar()
        cal.book("A", utc(10), utc(11), "a")
        slots = cal.free_slots("A", plus2(11), plus2(15), 30)
        self.assertEqual(slots, [(utc(9), utc(10)), (utc(11), utc(13))])

    def test_free_slots_mixed_kinds_raise(self):
        cal = Calendar()
        with self.assertRaises(BookingError):
            cal.free_slots("A", at(9), utc(17), 30)
        cal.book("A", at(10), at(11), "a")
        with self.assertRaises(BookingError):
            cal.free_slots("A", utc(9), utc(17), 30)
        self.assertEqual(cal.free_slots("B", utc(9), utc(17), 30), [(utc(9), utc(17))])


if __name__ == "__main__":
    unittest.main()
