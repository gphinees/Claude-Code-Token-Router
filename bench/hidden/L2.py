import threading
from _common import ok
from shopkit.inventory import Inventory, Item
clock = [0.0]
inv = Inventory(clock=lambda: clock[0])
inv.add(Item("pen", 1.0, 10))
r1 = inv.reserve("pen", 4, ttl=60)
ok(inv.available("pen") == 6, "reserved stock not available")
try:
    inv.reserve("pen", 7, ttl=60); ok(False, "over-reservation allowed")
except ValueError:
    pass
inv.confirm(r1)
ok(inv.get("pen").stock == 6 and inv.available("pen") == 6, "confirm decrements stock")
r2 = inv.reserve("pen", 3, ttl=10); inv.cancel(r2)
ok(inv.available("pen") == 6, "cancel releases")
r3 = inv.reserve("pen", 5, ttl=10); clock[0] = 11
ok(inv.available("pen") == 6, "expired reservation released")
try:
    inv.confirm(r3); ok(False, "confirming expired reservation")
except ValueError:
    pass
inv2 = Inventory(clock=lambda: 0.0); inv2.add(Item("cup", 1.0, 50)); got = []
def w():
    try:
        inv2.reserve("cup", 1, ttl=100); got.append(1)
    except ValueError:
        pass
ts = [threading.Thread(target=w) for _ in range(120)]
[t.start() for t in ts]; [t.join() for t in ts]
ok(len(got) == 50 and inv2.available("cup") == 0, "concurrent reservations: %d granted" % len(got))
inv3 = Inventory(); inv3.add(Item("x", 1.0, 2)); inv3.remove_stock("x", 1)
ok(inv3.get("x").stock == 1, "existing API intact")
print("PASS")
