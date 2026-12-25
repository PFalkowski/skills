# rooms

A small in-memory room calendar.

```python
from rooms import Calendar, BookingError
```

## API

- `Calendar()` creates an empty calendar.
- `book(room, start, end, who) -> int` books `room` from `start` to `end` for `who` and returns the booking id.
- `cancel(booking_id) -> None` cancels a booking.
- `free_slots(room, day_start, day_end, min_minutes) -> list[tuple[datetime, datetime]]` lists the free gaps in a room.
- `BookingError` is a subclass of `ValueError`.

## Rules

### Intervals

1. A booking covers the half-open interval `[start, end)`: it includes `start` and excludes `end`. Two bookings in the same room that only touch (one ends exactly when the next starts) do not overlap and are both allowed.
2. `start` must be strictly before `end`. Otherwise `book` raises `BookingError`.
3. A booking that overlaps an active booking in the same room raises `BookingError`. Bookings in different rooms never affect each other. A cancelled booking is not active.

### Time zones

4. `start` and `end` must both be naive or both be timezone-aware. Otherwise `book` raises `BookingError`.
5. A new booking must also match the active bookings in the same room: booking a naive interval in a room that has an active aware booking, or an aware interval in a room that has an active naive booking, raises `BookingError`. Other rooms are not affected.
6. Aware datetimes are compared by the instant they denote, whatever their zone. A booking 10:00-11:00 UTC overlaps a booking 12:30-13:30 at UTC+2 (which is 10:30-11:30 UTC).

### Ids and cancelling

7. The first successful booking gets id 1. Each later successful booking gets the previous id plus one. Ids are unique and are never reused, not even after the booking with that id is cancelled.
8. `cancel` with an id that was never issued, or that is already cancelled, raises `KeyError`.
9. After a booking is cancelled, its time can be booked again.
10. A `book` call that raises leaves the calendar unchanged: it does not store anything and does not use up an id. The next successful booking gets the id it would have got had the failed call not happened.

### Free slots

11. `free_slots` returns the gaps in `room` inside the window `[day_start, day_end)`, as `(gap_start, gap_end)` tuples sorted by start.
12. A gap is the time in the window not covered by an active booking in that room. Bookings in other rooms are ignored. A room with no bookings (or an unknown room) has the whole window as one gap.
13. A booking that starts before `day_start` or ends after `day_end` is clipped to the window: gaps never extend outside the window.
14. Only gaps that last at least `min_minutes` minutes are returned; a gap of exactly `min_minutes` minutes is returned. Gaps of zero length are never returned, even when `min_minutes` is 0.
15. If `day_end` is not after `day_start`, the result is an empty list.
16. `day_start` and `day_end` must both be naive or both be aware, and must match the active bookings in that room (as in rules 4 and 5); otherwise `free_slots` raises `BookingError`.
