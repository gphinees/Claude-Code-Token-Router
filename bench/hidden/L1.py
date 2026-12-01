import datetime as dt
from _common import ok
from shopkit.promo import PromoCode, PromoEngine, PromoError
e = PromoEngine()
e.add(PromoCode("SAVE10", "percent", 10))
e.add(PromoCode("FIVE", "fixed", 5, max_uses=1))
e.add(PromoCode("OLD", "percent", 50, expires=dt.date(2020, 1, 1)))
e.add(PromoCode("BIG", "fixed", 1000))
ok(abs(e.apply("save10", [(100, 1)], "FR") - 108.0) < 0.011, "percent on net before VAT, case-insensitive")
ok(abs(e.apply("FIVE", [(20, 1)], "FR") - 18.0) < 0.011, "fixed discount")
for bad in ("FIVE", "OLD", "NOPE"):
    try:
        e.apply(bad, [(20, 1)], "FR", today=dt.date(2026, 1, 1)); ok(False, "%s should raise PromoError" % bad)
    except PromoError:
        pass
ok(abs(e.apply("BIG", [(20, 1)], "DE")) < 0.011, "net never negative")
print("PASS")
