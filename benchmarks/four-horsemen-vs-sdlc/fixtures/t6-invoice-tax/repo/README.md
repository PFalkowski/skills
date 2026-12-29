# invoicing

`invoicing.invoice_totals(lines, currency)` returns the totals of an invoice as `Totals(net, tax, gross)`.

```python
Line(description, unit_price: Decimal, quantity: int, tax_rate: Decimal, discount_pct: Decimal = Decimal(0))
invoice_totals(lines, currency) -> Totals(net, tax, gross)
class InvoiceError(ValueError)
```

`Line` is a plain record: building one never raises. All checking happens in `invoice_totals`.
`tax_rate` is a fraction (`Decimal("0.2")` is 20 percent). `discount_pct` is a percentage
(`Decimal("12.5")` is 12.5 percent off). The module holds a `CURRENCIES` table giving each
supported currency code its number of minor-unit digits: `USD` 2, `EUR` 2, `JPY` 0, `BHD` 3.

## Specification

1. Money maths uses `Decimal` throughout. `unit_price`, `tax_rate` and `discount_pct` of every
   line must be `Decimal` instances; a `float`, `int` or `str` in any of them raises
   `InvoiceError`. A `Decimal` that is not finite (`NaN`, `Infinity`) raises `InvoiceError`.
2. `unit_price` and `tax_rate` must not be negative; a negative one raises `InvoiceError`.
3. `quantity` must be a positive `int`. Zero, a negative number, a `bool`, a `float` or any other
   type raises `InvoiceError`.
4. `discount_pct` must be between 0 and 100, both ends allowed. Anything outside raises
   `InvoiceError`. `Decimal(100)` makes the line free.
5. An unknown currency code raises `InvoiceError`. Codes are case-sensitive (`"usd"` is unknown).
6. The discount is applied before tax. For each line the exact net is
   `unit_price * quantity * (100 - discount_pct) / 100`.
7. Rounding is per line, to the currency's minor unit, with ROUND_HALF_UP (halves go away from
   zero: `0.125` becomes `0.13`, not the `0.12` that banker's rounding gives):
   - the line net is the exact net rounded;
   - the line tax is the rounded line net multiplied by `tax_rate`, rounded again.
8. `Totals.net` is the sum of the rounded line nets and `Totals.tax` is the sum of the rounded
   line taxes. Totals are never recomputed from unrounded values, so rounding is never done on
   the invoice as a whole.
9. `Totals.gross` is exactly `net + tax`.
10. Every total is a `Decimal` quantized to the currency's minor unit: `str(Totals.net)` is
    `"8.75"` for USD, `"1000"` for JPY and `"8.750"` for BHD.
11. An empty invoice returns zeros quantized to the currency's minor unit (`Decimal("0.00")` for
    USD, `Decimal("0")` for JPY, `Decimal("0.000")` for BHD). An unknown currency still raises.
12. Every line is checked before any total is returned: one bad line anywhere raises
    `InvoiceError`, whatever the other lines are.
13. `InvoiceError` is a subclass of `ValueError`.
14. `invoice_totals` does not modify the lines or the list it is given.
