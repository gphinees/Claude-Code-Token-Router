from _common import ok
import inspect
import shopkit.rules as rules
from shopkit.rules import evaluate
src = inspect.getsource(rules)
import re as _re
ok(not _re.search(r"(?<![\w.])(eval|exec|compile)\s*\(", src) and not _re.search(r"^\s*(import ast|from ast)", src, _re.M), "must not use eval/exec/compile/ast")
V = {"price": 12.5, "qty": 4, "vip": True, "discount": 10}
cases = [
    ("1 + 2 * 3", 7), ("(1 + 2) * 3", 9), ("10 / 4", 2.5), ("-3 + 5", 2), ("- (2 + 3) * 2", -10),
    ("2 - 3 - 4", -5), ("100 / 10 / 5", 2.0), ("price * qty", 50.0), ("price * qty - discount", 40.0),
    ("qty > 3", True), ("qty >= 5", False), ("qty == 4 and vip", True), ("not vip or qty < 2", False),
    ("1 < 2 and 2 < 3 or 0 > 1", True), ("price * qty if qty > 3 else 0", 50.0), ("0 if qty > 10 else 1 if vip else 2", 1),
    ("min(3, 1, 2)", 1), ("max(price, qty * 4)", 16), ("round(10 / 3, 2)", 3.33), ("max(1, min(5, qty)) * 2", 8),
    ("price * qty * (1 - discount / 100) if vip else price * qty", 45.0), ("2 * -3", -6), ("not qty == 4", False),
]
for expr, want in cases:
    got = evaluate(expr, V)
    ok(got == want and type(got) is type(want) or (isinstance(want, float) and not isinstance(want, bool) and abs(got - want) < 1e-9), "%s -> %r (want %r)" % (expr, got, want))
for bad, exc in (("1 / 0", ValueError), ("unknown + 1", NameError), ("1 +", SyntaxError), ("(1 + 2", SyntaxError), ("2 ** 3", SyntaxError)):
    try:
        evaluate(bad, V); ok(False, "no error for %s" % bad)
    except exc:
        pass
    except Exception as e:
        ok(False, "%s raised %r, want %s" % (bad, e, exc.__name__))
print("PASS")
