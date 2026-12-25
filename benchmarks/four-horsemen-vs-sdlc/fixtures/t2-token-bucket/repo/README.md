# throttle

A thread-safe token bucket rate limiter.

```python
from throttle import TokenBucket

bucket = TokenBucket(capacity=10, refill_per_second=2.0)
if bucket.try_acquire():
    ...                      # allowed
bucket.try_acquire(3)        # take three tokens at once
bucket.available()           # tokens currently in the bucket, as a float
```

## Specification

`TokenBucket(capacity, refill_per_second, clock=time.monotonic)`

`clock` is a function that takes no arguments and returns the current time in seconds as a float.
The bucket never calls anything else for the time. Tests inject a fake clock.

1. **Starts full.** A new bucket holds exactly `capacity` tokens. The bucket reads the clock once
   at construction to record its starting time.
2. **Continuous refill.** Tokens are added at `refill_per_second` for every second the clock has
   advanced, so `available()` after 0.5 seconds at a rate of 2 shows one more token than before.
   Refill is computed from the clock whenever `try_acquire` or `available` is called.
3. **Capped at capacity.** The bucket never holds more than `capacity` tokens, however long it sat idle.
4. **Fractions accumulate.** Partial tokens are kept. Four calls to `available()` spaced 0.25 seconds
   apart at a rate of 1 token per second add up to one whole token, and `try_acquire()` then succeeds.
   `available()` returns a `float` that may have a fractional part.
5. **All or nothing.** `try_acquire(tokens)` returns `True` and removes `tokens` tokens if at least
   `tokens` are available (exactly equal is enough). Otherwise it returns `False` and removes
   nothing: a failed acquire never drains the bucket.
6. **Larger than capacity.** `try_acquire(tokens)` with `tokens` greater than `capacity` always
   returns `False`, no matter how long the bucket has been idle, and removes nothing.
7. **Clock going backwards.** If the clock returns a time earlier than the latest time the bucket
   has seen, no tokens are added and none are removed. The bucket then treats that earlier time as
   the latest time it has seen: later refill counts from it, not from the highest time ever seen.
   Example: the bucket last saw 10.0, the clock now reads 5.0 (nothing changes), and when the clock
   later reads 7.0, two seconds of refill are added.
8. **Argument checks.** The constructor raises `ValueError` if `capacity <= 0` or if
   `refill_per_second < 0`. `try_acquire(tokens)` raises `ValueError` if `tokens <= 0`.
   A raising call changes nothing.
9. **Zero refill is allowed.** `refill_per_second=0` makes a fixed allowance: the bucket never
   refills.
10. **Thread safety.** `try_acquire` and `available` may be called from many threads at once. With
    a clock that does not advance, any number of threads calling `try_acquire` together grant in
    total exactly `floor(available tokens / tokens per call)` successes, never more.
