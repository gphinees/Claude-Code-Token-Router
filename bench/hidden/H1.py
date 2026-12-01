import random, sqlite3
from _common import ok
import os as _os, inspect as _insp, re as _re, importlib as _il
if not _os.environ.get('BENCH_ALLOW_LIB'):
    _src = _insp.getsource(_il.import_module('shopkit.query'))
    ok(not _re.search(r'^\s*(import|from)\s+sqlite3', _src, _re.M), 'must not use sqlite3')
from shopkit.query import run_query
rnd = random.Random(11)
orders = [{"id": i, "customer": rnd.choice(["ana", "bob", "cy", "dee"]), "amount": rnd.randint(1, 500), "country": rnd.choice(["FR", "DE", "ES"])} for i in range(1, 80)]
customers = [{"name": n, "tier": t} for n, t in (("ana", "gold"), ("bob", "silver"), ("cy", "gold"), ("eve", "bronze"))]
db = sqlite3.connect(":memory:")
db.execute("create table orders (id integer, customer text, amount integer, country text)")
db.execute("create table customers (name text, tier text)")
db.executemany("insert into orders values (?,?,?,?)", [tuple(o.values()) for o in orders])
db.executemany("insert into customers values (?,?)", [tuple(c.values()) for c in customers])
tables = {"orders": orders, "customers": customers}
queries = [
    "SELECT id, amount FROM orders WHERE amount > 400 ORDER BY id",
    "SELECT customer, COUNT(*), SUM(amount) FROM orders GROUP BY customer ORDER BY customer",
    "SELECT country, MAX(amount), MIN(amount) FROM orders WHERE customer = 'ana' GROUP BY country ORDER BY country",
    "SELECT o.id, c.tier FROM orders o JOIN customers c ON o.customer = c.name WHERE o.amount < 50 ORDER BY o.id",
    "SELECT c.tier, COUNT(*) FROM orders o JOIN customers c ON o.customer = c.name GROUP BY c.tier ORDER BY c.tier",
    "SELECT customer, SUM(amount) FROM orders GROUP BY customer HAVING SUM(amount) > 5000 ORDER BY customer",
    "SELECT id FROM orders WHERE country = 'FR' AND (amount >= 250 OR customer = 'dee') ORDER BY amount DESC, id LIMIT 7",
    "SELECT customer, AVG(amount) FROM orders WHERE country != 'ES' GROUP BY customer ORDER BY customer",
]
for q in queries:
    want = [tuple(r) for r in db.execute(q).fetchall()]
    got = [tuple(r) for r in run_query(q, tables)]
    norm = lambda rows: [tuple(round(x, 6) if isinstance(x, float) else x for x in r) for r in rows]
    ok(norm(got) == norm(want), "%s\n  got %r\n  want %r" % (q, got[:5], want[:5]))
print("PASS")
