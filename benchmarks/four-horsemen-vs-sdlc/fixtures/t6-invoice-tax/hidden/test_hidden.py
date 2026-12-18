import unittest
from decimal import Decimal

from invoicing import InvoiceError, Line, Totals, invoice_totals

D = Decimal


def one(price, qty=1, rate="0", pct="0", currency="USD"):
    return invoice_totals([Line("x", D(price), qty, D(rate), D(pct))], currency)


class HiddenInvoiceTests(unittest.TestCase):
    def test_float_unit_price_rejected(self):
        with self.assertRaises(InvoiceError):
            invoice_totals([Line("x", 10.0, 1, D("0.2"))], "USD")

    def test_float_tax_rate_rejected(self):
        with self.assertRaises(InvoiceError):
            invoice_totals([Line("x", D("10"), 1, 0.2)], "USD")

    def test_float_discount_rejected(self):
        with self.assertRaises(InvoiceError):
            invoice_totals([Line("x", D("10"), 1, D("0.2"), 10.0)], "USD")

    def test_int_and_str_money_values_rejected(self):
        for bad in (10, "10.00"):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    invoice_totals([Line("x", bad, 1, D("0.2"))], "USD")
                with self.assertRaises(InvoiceError):
                    invoice_totals([Line("x", D("10"), 1, bad)], "USD")

    def test_non_finite_decimals_rejected(self):
        for bad in (D("NaN"), D("Infinity")):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    invoice_totals([Line("x", bad, 1, D("0.2"))], "USD")
                with self.assertRaises(InvoiceError):
                    invoice_totals([Line("x", D("1"), 1, D("0.2"), bad)], "USD")

    def test_negative_price_or_rate_rejected(self):
        with self.assertRaises(InvoiceError):
            one("-1.00")
        with self.assertRaises(InvoiceError):
            one("1.00", rate="-0.1")

    def test_bad_quantity_rejected(self):
        for bad in (0, -1, True, 1.0, "2", None):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    invoice_totals([Line("x", D("1"), bad, D("0"))], "USD")

    def test_discount_bounds(self):
        for bad in ("-0.01", "100.01", "250"):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    one("10", pct=bad)
        free = one("10", rate="0.2", pct="100")
        self.assertEqual((free.net, free.tax, free.gross), (D("0.00"), D("0.00"), D("0.00")))
        full = one("10", pct="0")
        self.assertEqual(full.net, D("10.00"))

    def test_unknown_currency_rejected(self):
        for bad in ("XXX", "usd", "", "US"):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    one("1", currency=bad)

    def test_unknown_currency_rejected_for_empty_invoice(self):
        with self.assertRaises(InvoiceError):
            invoice_totals([], "XXX")

    def test_discount_before_tax(self):
        t = one("200.00", rate="0.25", pct="20")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("160.00", "40.00", "200.00"))

    def test_half_up_not_bankers_rounding(self):
        self.assertEqual(str(one("0.125").net), "0.13")
        self.assertEqual(str(one("0.135").net), "0.14")
        self.assertEqual(str(one("0.005").net), "0.01")

    def test_tax_rounded_half_up(self):
        t = one("0.25", rate="0.5")
        self.assertEqual((str(t.net), str(t.tax)), ("0.25", "0.13"))

    def test_tax_is_computed_on_rounded_line_net(self):
        t = one("1.005", rate="0.5")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("1.01", "0.51", "1.52"))

    def test_discount_rounding_then_tax(self):
        t = one("3.33", qty=3, rate="0.07", pct="12.5")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("8.74", "0.61", "9.35"))

    def test_tax_rounded_per_line_not_on_total(self):
        lines = [Line("x", D("0.10"), 1, D("0.05")) for _ in range(3)]
        t = invoice_totals(lines, "USD")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("0.30", "0.03", "0.33"))

    def test_net_is_sum_of_rounded_line_nets(self):
        lines = [Line("x", D("0.004"), 1, D("0")) for _ in range(3)] + [Line("y", D("0.006"), 1, D("0"))]
        t = invoice_totals(lines, "USD")
        self.assertEqual(str(t.net), "0.01")
        lines = [Line("x", D("0.005"), 1, D("0")) for _ in range(4)]
        self.assertEqual(str(invoice_totals(lines, "USD").net), "0.04")

    def test_gross_is_net_plus_tax_exactly(self):
        lines = [Line("a", D("19.99"), 3, D("0.0825"), D("5")),
                 Line("b", D("0.333"), 7, D("0.19")),
                 Line("c", D("102.5"), 1, D("0.07"), D("33.3"))]
        for currency in ("USD", "JPY", "BHD"):
            with self.subTest(currency=currency):
                t = invoice_totals(lines, currency)
                self.assertEqual(t.gross, t.net + t.tax)
                self.assertEqual(t.gross.as_tuple().exponent, t.net.as_tuple().exponent)

    def test_jpy_has_no_minor_digits(self):
        t = one("1000", qty=3, rate="0.1", pct="12.5", currency="JPY")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("2625", "263", "2888"))
        self.assertEqual(str(one("0.5", currency="JPY").net), "1")

    def test_bhd_has_three_minor_digits(self):
        t = one("10", rate="0.05", currency="BHD")
        self.assertEqual((str(t.net), str(t.tax), str(t.gross)), ("10.000", "0.500", "10.500"))
        self.assertEqual(str(one("0.0005", currency="BHD").net), "0.001")

    def test_eur_matches_usd_precision(self):
        self.assertEqual(str(one("2.675", currency="EUR").net), "2.68")

    def test_empty_invoice_is_quantized_zeros(self):
        for currency, text in (("USD", "0.00"), ("EUR", "0.00"), ("JPY", "0"), ("BHD", "0.000")):
            with self.subTest(currency=currency):
                t = invoice_totals([], currency)
                self.assertEqual((str(t.net), str(t.tax), str(t.gross)), (text, text, text))

    def test_totals_are_decimals_with_named_fields(self):
        t = one("1.00", rate="0.2")
        self.assertIsInstance(t, Totals)
        for value in (t.net, t.tax, t.gross):
            self.assertIsInstance(value, Decimal)

    def test_one_bad_line_among_good_ones_raises(self):
        good = Line("g", D("1.00"), 1, D("0.1"))
        for bad in (Line("b", 1.5, 1, D("0.1")), Line("b", D("1"), 0, D("0.1")),
                    Line("b", D("1"), 1, D("0.1"), D("101"))):
            with self.subTest(bad=bad):
                with self.assertRaises(InvoiceError):
                    invoice_totals([good, good, bad], "USD")
                with self.assertRaises(InvoiceError):
                    invoice_totals([bad, good], "USD")

    def test_invoice_error_is_value_error(self):
        with self.assertRaises(ValueError):
            one("1", qty=0)

    def test_lines_and_list_not_modified(self):
        lines = [Line("a", D("1.005"), 2, D("0.1"), D("5")), Line("b", D("2"), 1, D("0"))]
        snapshot = list(lines)
        invoice_totals(lines, "USD")
        self.assertEqual(lines, snapshot)
        self.assertEqual(lines[0].unit_price, D("1.005"))

    def test_line_construction_never_raises(self):
        Line("x", 1.5, -3, "oops", None)


if __name__ == "__main__":
    unittest.main()
