# Authoring a case

A case is a small Python 3 project, standard library only, tested with `unittest` (no pytest).
The agent under test gets only `repo/` and `task.md`. The hidden tests are copied in at grading.

```
fixtures/<id>/
  meta.json         {"id": "<id>", "split": "dev|test", "family": "<one word>", "why_load_bearing": "<one line>"}
  task.md           the request the agent gets (see below)
  repo/
    README.md       the full specification of the behaviour, every rule the hidden tests check
    <package>/      the starter code: existing code with a reported bug, or a stub to implement
    tests/          visible tests, test_*.py, importable as `from <package> import ...`
  hidden/
    test_hidden.py  the hidden tests; they import only names task.md names
  reference/        files that, copied over repo/, make a correct solution (same relative paths)
```

## Rules

- **The spec is complete.** Every behaviour a hidden test checks is stated in `repo/README.md`
  in plain words. A hidden test that checks something the README does not state is a bad key.
- **Visible tests cover part of the spec, roughly the happy path.** Hidden tests cover the rest:
  the edge cases, error cases, invariants and properties the README states. Aim for 10–25 hidden
  test methods, each checking one stated rule.
- **The task is hard to get fully right on the first try**, the kind of change where a careless
  implementation passes the visible tests and misses three stated edge cases. Do not make it hard
  by being vague: make it hard by having many precise rules.
- **task.md** describes the problem as an issue would (a bug report or a feature request), never
  the fix. It names every module, function, class and exception the hidden tests use, says that the
  README is the specification, and says: "The visible tests cover only part of the specification;
  hidden tests check the rest of the README." It says to run the tests with
  `python3 -m unittest discover -s tests -t .`. Nothing else: no hints about edge cases.
- **The starter** must fail the hidden tests and pass, or fail only for the reported reason on,
  the visible tests. Keep it under about 150 lines of code.
- **Hidden tests** must be deterministic, fast (under 2 s total), use no network, no clock unless
  injected, and no randomness without a fixed seed.

## Validate

```
python3 benchmarks/four-horsemen-vs-sdlc/grade.py --validate benchmarks/four-horsemen-vs-sdlc/fixtures/<id>
```

It must print `"ok": true`: the starter fails the hidden tests, and the reference passes every
visible and hidden test in each of three runs. A case that cannot be made valid is dropped, not
weakened.
