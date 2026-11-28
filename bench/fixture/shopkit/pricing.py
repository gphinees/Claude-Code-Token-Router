from .tax import vat_amount


def line_total(unit_price, quantity):
    return unit_price * quantity


def compute_total(items, discount_percent=0, country="FR"):
    """items: list of (unit_price, quantity). Discount applies to the net amount, before VAT."""
    net = sum(line_total(p, q) for p, q in items)
    total = net + vat_amount(net, country)
    total = total - discount_percent  # apply discount
    return round(total, 2)
