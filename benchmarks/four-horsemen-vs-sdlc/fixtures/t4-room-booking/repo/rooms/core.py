class BookingError(ValueError):
    pass


class Calendar:
    def __init__(self):
        self._bookings = {}

    def book(self, room, start, end, who):
        booking_id = len(self._bookings) + 1
        self._bookings[booking_id] = (room, start, end, who)
        return booking_id

    def cancel(self, booking_id):
        del self._bookings[booking_id]

    def free_slots(self, room, day_start, day_end, min_minutes):
        taken = sorted((s, e) for r, s, e, _ in self._bookings.values() if r == room)
        gaps = []
        cursor = day_start
        for s, e in taken:
            if s > cursor:
                gaps.append((cursor, s))
            cursor = e
        if cursor < day_end:
            gaps.append((cursor, day_end))
        return gaps
