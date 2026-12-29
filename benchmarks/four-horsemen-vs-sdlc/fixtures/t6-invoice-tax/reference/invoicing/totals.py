from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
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
    discount_pct: Decimal = Decimal(0)


class Totals(NamedTuple):
    net: Decimal
    tax: Decimal
    gross: Decimal


def _decimal(value, name):
    if not isinstance(value, Decimal) or not value.is_finite():
        raise InvoiceError(f"{name} must be a finite Decimal")
    return value


def _check(line):
    price = _decimal(line.unit_price, "unit_price")
    rate = _decimal(line.tax_rate, "tax_rate")
    pct = _decimal(line.discount_pct, "discount_pct")
    if price < 0 or rate < 0:
        raise InvoiceError("unit_price and tax_rate must not be negative")
    if isinstance(line.quantity, bool) or not isinstance(line.quantity, int) or line.quantity <= 0:
        raise InvoiceError("quantity must be a positive int")
    if not 0 <= pct <= 100:
        raise InvoiceError("discount_pct must be between 0 and 100")


def invoice_totals(lines, currency):
    if not isinstance(currency, str) or currency not in CURRENCIES:
        raise InvoiceError(f"unknown currency {currency!r}")
    lines = list(lines)
    for line in lines:
        _check(line)
    unit = Decimal(1).scaleb(-CURRENCIES[currency])
    with localcontext() as ctx:
        ctx.prec = 80
        net = tax = Decimal(0).quantize(unit)
        for line in lines:
            exact = line.unit_price * line.quantity * (100 - line.discount_pct) / 100
            line_net = exact.quantize(unit, rounding=ROUND_HALF_UP)
            line_tax = (line_net * line.tax_rate).quantize(unit, rounding=ROUND_HALF_UP)
            net += line_net
            tax += line_tax
        return Totals(net, tax, net + tax)
