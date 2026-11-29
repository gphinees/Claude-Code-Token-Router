from _common import ok
from shopkit.money import Money
from shopkit.pricing import compute_total
from shopkit.tax import vat_amount
m = compute_total([(10, 2)], country="FR", currency="USD")
ok(isinstance(m, Money) and abs(float(m.amount) - 24.0) < 1e-9 and m.currency == "USD", "Money result: %r" % (m,))
d = compute_total([(10, 2)], country="FR")
ok(isinstance(d, Money) and d.currency == "EUR", "default EUR")
try:
    Money(1, "EUR") + Money(1, "USD"); ok(False, "mixed currencies allowed")
except ValueError:
    pass
ok(float((Money(1, "EUR") + Money(2, "EUR")).amount) == 3, "add")
ok(vat_amount(100, "FR") == 20.0, "vat unchanged")
print("PASS")
