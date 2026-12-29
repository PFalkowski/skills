import unittest

from throttle import TokenBucket


class FakeClock:
    def __init__(self, now=0.0):
        self.now = now

    def __call__(self):
        return self.now


class BasicTests(unittest.TestCase):
    def test_starts_full(self):
        bucket = TokenBucket(5, 1.0, clock=FakeClock())
        self.assertEqual(bucket.available(), 5.0)

    def test_acquire_removes_tokens(self):
        bucket = TokenBucket(5, 1.0, clock=FakeClock())
        self.assertTrue(bucket.try_acquire(2))
        self.assertEqual(bucket.available(), 3.0)

    def test_empty_bucket_refuses(self):
        bucket = TokenBucket(2, 1.0, clock=FakeClock())
        self.assertTrue(bucket.try_acquire())
        self.assertTrue(bucket.try_acquire())
        self.assertFalse(bucket.try_acquire())

    def test_refill_after_time(self):
        clock = FakeClock()
        bucket = TokenBucket(2, 1.0, clock=clock)
        bucket.try_acquire(2)
        clock.now = 1.0
        self.assertTrue(bucket.try_acquire())
        self.assertFalse(bucket.try_acquire())

    def test_refill_is_capped(self):
        clock = FakeClock()
        bucket = TokenBucket(3, 1.0, clock=clock)
        bucket.try_acquire(3)
        clock.now = 100.0
        self.assertEqual(bucket.available(), 3.0)


if __name__ == "__main__":
    unittest.main()
