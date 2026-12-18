# Feature request: implement the token bucket in `throttle`

The `throttle` package has a `TokenBucket` class, but it is a stub: `try_acquire` always returns
`True`, so nothing is ever rate limited and `available` ignores usage and time. We need a real
token bucket.

The class is `throttle.TokenBucket`, with the constructor
`TokenBucket(capacity, refill_per_second, clock=time.monotonic)` and the methods
`try_acquire(tokens=1)` and `available()`. Callers use it from many threads.

`README.md` in the repository is the specification of the behaviour. The visible tests cover only
part of the specification; hidden tests check the rest of the README.

Run the tests with `python3 -m unittest discover -s tests -t .`.
