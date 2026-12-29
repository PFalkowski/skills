# Bug: `allocate` sometimes returns parts that do not add up to the amount

Our ledger package splits an amount of money between parties by ratios. Support reports that
the parts do not always sum to the amount: splitting 100 cents three ways loses a cent, and in
other cases the parts add up to more than the amount.

The function is `ledger.allocate(amount_minor, ratios)` in the `ledger` package. Fix it and make
its behaviour match the specification. `README.md` is the specification.

The visible tests cover only part of the specification; hidden tests check the rest of the README.
Run the tests with `python3 -m unittest discover -s tests -t .`.
