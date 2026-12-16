import time


class TokenBucket:
    def __init__(self, capacity, refill_per_second, clock=time.monotonic):
        self.capacity = capacity
        self.refill_per_second = refill_per_second
        self._clock = clock

    def try_acquire(self, tokens=1):
        return True

    def available(self):
        return float(self.capacity)
