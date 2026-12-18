import sys
import threading
import time
import unittest

from throttle import TokenBucket


class FakeClock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


class SlowFixedClock:
    def __call__(self):
        time.sleep(0.0002)
        return 100.0


class RendezvousClock:
    def __init__(self, parties):
        self.barrier = threading.Barrier(parties)

    def __call__(self):
        try:
            self.barrier.wait(timeout=0.05)
        except threading.BrokenBarrierError:
            pass
        return 100.0


class HiddenTests(unittest.TestCase):
    def test_refill_is_continuous(self):
        clock = FakeClock()
        bucket = TokenBucket(10, 2.0, clock=clock)
        bucket.try_acquire(10)
        clock.now = 0.5
        self.assertAlmostEqual(bucket.available(), 1.0)
        clock.now = 1.25
        self.assertAlmostEqual(bucket.available(), 2.5)

    def test_start_time_is_construction_time(self):
        clock = FakeClock(1000.0)
        bucket = TokenBucket(4, 1.0, clock=clock)
        bucket.try_acquire(4)
        clock.now = 1001.0
        self.assertAlmostEqual(bucket.available(), 1.0)

    def test_never_exceeds_capacity(self):
        clock = FakeClock()
        bucket = TokenBucket(5, 3.0, clock=clock)
        bucket.try_acquire(1)
        clock.now = 10_000.0
        self.assertEqual(bucket.available(), 5.0)
        self.assertTrue(bucket.try_acquire(5))
        self.assertFalse(bucket.try_acquire(1))

    def test_fractions_accumulate(self):
        clock = FakeClock()
        bucket = TokenBucket(3, 1.0, clock=clock)
        bucket.try_acquire(3)
        for step in range(1, 4):
            clock.now = step * 0.25
            self.assertFalse(bucket.try_acquire())
        clock.now = 1.0
        self.assertTrue(bucket.try_acquire())

    def test_available_is_float_with_fraction(self):
        clock = FakeClock()
        bucket = TokenBucket(3, 1.0, clock=clock)
        bucket.try_acquire(3)
        clock.now = 0.4
        value = bucket.available()
        self.assertIsInstance(value, float)
        self.assertAlmostEqual(value, 0.4)

    def test_fractional_acquire(self):
        bucket = TokenBucket(2, 0.0, clock=FakeClock())
        self.assertTrue(bucket.try_acquire(0.5))
        self.assertAlmostEqual(bucket.available(), 1.5)

    def test_exactly_enough_succeeds(self):
        bucket = TokenBucket(3, 0.0, clock=FakeClock())
        self.assertTrue(bucket.try_acquire(3))
        self.assertEqual(bucket.available(), 0.0)

    def test_failed_acquire_consumes_nothing(self):
        bucket = TokenBucket(5, 0.0, clock=FakeClock())
        bucket.try_acquire(3)
        self.assertFalse(bucket.try_acquire(4))
        self.assertAlmostEqual(bucket.available(), 2.0)
        self.assertTrue(bucket.try_acquire(2))

    def test_more_than_capacity_always_fails(self):
        clock = FakeClock()
        bucket = TokenBucket(5, 1.0, clock=clock)
        self.assertFalse(bucket.try_acquire(5.5))
        self.assertFalse(bucket.try_acquire(6))
        clock.now = 1_000_000.0
        self.assertFalse(bucket.try_acquire(6))
        self.assertEqual(bucket.available(), 5.0)

    def test_backwards_clock_adds_and_removes_nothing(self):
        clock = FakeClock(10.0)
        bucket = TokenBucket(10, 1.0, clock=clock)
        bucket.try_acquire(10)
        clock.now = 5.0
        self.assertEqual(bucket.available(), 0.0)
        self.assertFalse(bucket.try_acquire())
        self.assertEqual(bucket.available(), 0.0)

    def test_backwards_clock_does_not_remove_tokens(self):
        clock = FakeClock(10.0)
        bucket = TokenBucket(10, 1.0, clock=clock)
        bucket.try_acquire(4)
        clock.now = 0.0
        self.assertEqual(bucket.available(), 6.0)

    def test_refill_counts_from_latest_seen_time_not_max(self):
        clock = FakeClock(10.0)
        bucket = TokenBucket(10, 1.0, clock=clock)
        bucket.try_acquire(10)
        clock.now = 5.0
        bucket.available()
        clock.now = 7.0
        self.assertAlmostEqual(bucket.available(), 2.0)

    def test_constructor_rejects_bad_capacity(self):
        for bad in (0, -1, -0.5):
            with self.assertRaises(ValueError):
                TokenBucket(bad, 1.0, clock=FakeClock())

    def test_constructor_rejects_negative_rate(self):
        with self.assertRaises(ValueError):
            TokenBucket(5, -0.1, clock=FakeClock())

    def test_try_acquire_rejects_non_positive_tokens(self):
        bucket = TokenBucket(5, 1.0, clock=FakeClock())
        for bad in (0, -1, -0.5):
            with self.assertRaises(ValueError):
                bucket.try_acquire(bad)
        self.assertEqual(bucket.available(), 5.0)

    def test_zero_refill_is_fixed_allowance(self):
        clock = FakeClock()
        bucket = TokenBucket(3, 0, clock=clock)
        self.assertTrue(bucket.try_acquire(3))
        clock.now = 1e6
        self.assertFalse(bucket.try_acquire())
        self.assertEqual(bucket.available(), 0.0)

    def test_threads_never_over_grant(self):
        old = sys.getswitchinterval()
        sys.setswitchinterval(1e-6)
        try:
            bucket = TokenBucket(100, 0, clock=SlowFixedClock())
            granted = []
            start = threading.Barrier(16)

            def worker():
                count = 0
                start.wait()
                for _ in range(20):
                    if bucket.try_acquire():
                        count += 1
                granted.append(count)

            threads = [threading.Thread(target=worker) for _ in range(16)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        finally:
            sys.setswitchinterval(old)
        self.assertEqual(sum(granted), 100)
        self.assertEqual(bucket.available(), 0.0)

    def test_threads_with_multi_token_calls(self):
        bucket = TokenBucket(30, 0, clock=SlowFixedClock())
        granted = []
        start = threading.Barrier(8)

        def worker():
            count = 0
            start.wait()
            for _ in range(10):
                if bucket.try_acquire(3):
                    count += 1
            granted.append(count)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sum(granted), 10)

    def test_simultaneous_callers_share_one_token(self):
        bucket = TokenBucket(1, 0, clock=RendezvousClock(8))
        granted = []
        lock = threading.Lock()

        def worker():
            result = bucket.try_acquire()
            with lock:
                granted.append(result)

        threads = [threading.Thread(target=worker) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(granted.count(True), 1)


if __name__ == "__main__":
    unittest.main()
