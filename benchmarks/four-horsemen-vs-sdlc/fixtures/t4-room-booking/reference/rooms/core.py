from datetime import timedelta


class BookingError(ValueError):
    pass


def _aware(moment):
    return moment.utcoffset() is not None


class Calendar:
    def __init__(self):
        self._bookings = {}
        self._issued = 0

    def _active(self, room):
        return [(s, e) for r, s, e, _ in self._bookings.values() if r == room]

    def _check_kinds(self, room, first, second):
        if _aware(first) != _aware(second):
            raise BookingError("naive and aware datetimes cannot be mixed")
        for s, _ in self._active(room):
            if _aware(s) != _aware(first):
                raise BookingError("naive and aware datetimes cannot be mixed")

    def book(self, room, start, end, who):
        self._check_kinds(room, start, end)
        if not start < end:
            raise BookingError("start must be before end")
        for s, e in self._active(room):
            if start < e and s < end:
                raise BookingError("overlaps an existing booking")
        self._issued += 1
        self._bookings[self._issued] = (room, start, end, who)
        return self._issued

    def cancel(self, booking_id):
        del self._bookings[booking_id]

    def free_slots(self, room, day_start, day_end, min_minutes):
        self._check_kinds(room, day_start, day_end)
        if not day_start < day_end:
            return []
        minimum = timedelta(minutes=min_minutes)
        gaps = []
        cursor = day_start
        for s, e in sorted(self._active(room), key=lambda p: (p[0], p[1])):
            if s > cursor:
                self._keep(gaps, cursor, min(s, day_end), minimum)
            if e > cursor:
                cursor = e
            if cursor >= day_end:
                break
        if cursor < day_end:
            self._keep(gaps, cursor, day_end, minimum)
        return gaps

    @staticmethod
    def _keep(gaps, start, end, minimum):
        if start < end and end - start >= minimum:
            gaps.append((start, end))
