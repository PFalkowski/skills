# Feature request: real invoice totals with discounts, currencies and validation

The `invoicing` package has a module `invoicing/totals.py` that only adds lines up naively: it
multiplies and sums with no discounts, no rounding to the currency's minor unit, and no input
checks. We need it to compute proper invoice totals.

The names involved are all in `invoicing` (`invoicing/totals.py`): the dataclass `Line`
(now with an optional `discount_pct` field), the function `invoice_totals(lines, currency)`, the
result type `Totals` with attributes `net`, `tax` and `gross`, and the exception `InvoiceError`.
`README.md` is the specification.

The visible tests cover only part of the specification; hidden tests check the rest of the README.
Run the tests with `python3 -m unittest discover -s tests -t .`.
