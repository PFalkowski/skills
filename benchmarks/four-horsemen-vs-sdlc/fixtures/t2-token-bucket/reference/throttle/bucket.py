import threading
import time


class TokenBucket:
    def __init__(self, capacity, refill_per_second, clock=time.monotonic):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        if refill_per_second < 0:
            raise ValueError("refill_per_second must not be negative")
        self.capacity = capacity
        self.refill_per_second = refill_per_second
        self._clock = clock
        self._lock = threading.Lock()
        self._tokens = float(capacity)
        self._last = clock()

    def _refill(self):
        now = self._clock()
        if now > self._last:
            gained = (now - self._last) * self.refill_per_second
            self._tokens = min(float(self.capacity), self._tokens + gained)
        self._last = now

    def try_acquire(self, tokens=1):
        if tokens <= 0:
            raise ValueError("tokens must be positive")
        with self._lock:
            self._refill()
            if tokens > self._tokens:
                return False
            self._tokens -= tokens
            return True

    def available(self):
        with self._lock:
            self._refill()
            return self._tokens
