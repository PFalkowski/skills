import unittest
from decimal import Decimal

from invoicing import InvoiceError, Line, invoice_totals

D = Decimal


class TotalsTests(unittest.TestCase):
    def test_single_line(self):
        t = invoice_totals([Line("widget", D("10.00"), 2, D("0.2"))], "USD")
        self.assertEqual((t.net, t.tax, t.gross), (D("20.00"), D("4.00"), D("24.00")))

    def test_two_lines_are_summed(self):
        lines = [Line("a", D("1.50"), 2, D("0.1")), Line("b", D("4.00"), 1, D("0.1"))]
        t = invoice_totals(lines, "EUR")
        self.assertEqual((t.net, t.tax, t.gross), (D("7.00"), D("0.70"), D("7.70")))

    def test_invoice_error_is_a_value_error(self):
        self.assertTrue(issubclass(InvoiceError, ValueError))

    def test_discount_is_taken_off_before_tax(self):
        t = invoice_totals([Line("a", D("10.00"), 1, D("0.2"), D("10"))], "USD")
        self.assertEqual((t.net, t.tax, t.gross), (D("9.00"), D("1.80"), D("10.80")))


if __name__ == "__main__":
    unittest.main()
