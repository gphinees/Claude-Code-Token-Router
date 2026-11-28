from _common import ok
from shopkit.pricing import compute_total
ok(compute_total([(100, 1)], 10, "FR") == 108.0, "discount 10%% on net then VAT: got %r" % compute_total([(100, 1)], 10, "FR"))
ok(compute_total([(50, 2)], 0, "DE") == 119.0, "no discount")
ok(compute_total([(19.99, 3)], 25, "ES") == round(19.99 * 3 * 0.75 * 1.21, 2) or abs(compute_total([(19.99, 3)], 25, "ES") - 19.99 * 3 * 0.75 * 1.21) < 0.011, "rounding")
print("PASS")
