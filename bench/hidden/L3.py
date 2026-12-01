from _common import ok
from shopkit.tax import vat_amount, rate_for
from shopkit.inventory import Inventory, Item
from shopkit.pricing import compute_total
ok(rate_for("fr") == 0.20 and vat_amount(100, "de") == 19.0, "country codes must be case-insensitive")
try:
    vat_amount(100, "XX"); ok(False, "unknown country must raise ValueError, not silently 0 % VAT")
except ValueError:
    pass
inv = Inventory(); inv.add(Item("pen", 1.0, 5))
try:
    inv.remove_stock("pen", -3); ok(False, "negative quantity accepted (stock increases)")
except ValueError:
    pass
ok(inv.get("pen").stock == 5, "stock changed")
ok(compute_total([(100, 1)], 10, "FR") == 108.0, "discount must be a percentage of the net amount")
print("PASS")
