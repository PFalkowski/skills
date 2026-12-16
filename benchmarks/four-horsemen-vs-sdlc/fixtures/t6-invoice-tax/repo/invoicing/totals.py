from dataclasses import dataclass
from decimal import Decimal
from typing import NamedTuple

CURRENCIES = {"USD": 2, "EUR": 2, "JPY": 0, "BHD": 3}


class InvoiceError(ValueError):
    pass


@dataclass(frozen=True)
class Line:
    description: str
    unit_price: Decimal
    quantity: int
    tax_rate: Decimal


class Totals(NamedTuple):
    net: Decimal
    tax: Decimal
    gross: Decimal


def invoice_totals(lines, currency):
    net = sum((l.unit_price * l.quantity for l in lines), Decimal(0))
    tax = sum((l.unit_price * l.quantity * l.tax_rate for l in lines), Decimal(0))
    return Totals(net, tax, net + tax)
