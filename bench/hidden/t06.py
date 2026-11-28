from _common import ok
from shopkit.orders import Order, parse_orders_csv
txt = "order_id,customer,amount\nA1,alice,10.5\n\nA2,bob,3\n"
r = parse_orders_csv(txt)
ok(len(r) == 2 and isinstance(r[0], Order) and r[0].amount == 10.5 and r[1].customer == "bob", "parse")
for bad, line in (("order_id,customer,amount\nA1,alice,abc\n", 2), ("order_id,customer,amount\nA1,a,1\nA2,b,-4\n", 3)):
    try:
        parse_orders_csv(bad); ok(False, "no error")
    except ValueError as e:
        ok(str(line) in str(e), "line number in error: %s" % e)
print("PASS")
