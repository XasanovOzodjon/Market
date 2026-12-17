from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP


def money(value) -> Decimal:
    return Decimal(value).quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def round_up_to(value, step=1000) -> Decimal:
    """Narxni chiroyli qilish: 180 400 -> 181 000."""
    step = Decimal(step)
    return (Decimal(value) / step).to_integral_value(rounding=ROUND_CEILING) * step


def calc_prices(cost, shipping, markup, cashback_pct, partner_pct, round_step=None):
    cost, shipping = Decimal(cost), Decimal(shipping)
    markup = Decimal(markup)
    total_cost = cost + shipping
    sale = total_cost * markup
    if round_step:
        sale = round_up_to(sale, round_step)
    sale = money(sale)
    cashback = money(sale * Decimal(cashback_pct) / Decimal("100"))
    partner = money(sale * Decimal(partner_pct) / Decimal("100"))
    profit = sale - total_cost - cashback - partner
    return {
        "total_cost": money(total_cost),
        "sale_price": sale,
        "cashback": cashback,
        "partner": partner,
        "profit": profit,
        "profit_percent": (profit / sale * Decimal("100")).quantize(Decimal("0.1"))
        if sale
        else Decimal("0"),
    }
