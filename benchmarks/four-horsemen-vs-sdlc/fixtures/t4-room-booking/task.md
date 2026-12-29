# Calendar accepts any booking

The `rooms` package has a `Calendar` class (in `rooms/core.py`) with `book(room, start, end, who)`, `cancel(booking_id)` and `free_slots(room, day_start, day_end, min_minutes)`. Today it stores whatever it is given: double bookings, backwards intervals and mixed naive and timezone-aware datetimes all go through, and the free-slot search is not reliable. Booking errors are meant to raise `BookingError`.

Make `Calendar` behave as the README specifies. `repo/README.md` is the specification. The names used by the tests are `Calendar`, `BookingError`, `Calendar.book`, `Calendar.cancel` and `Calendar.free_slots`, all importable from `rooms`.

The visible tests cover only part of the specification; hidden tests check the rest of the README.

Run the tests with `python3 -m unittest discover -s tests -t .`.
