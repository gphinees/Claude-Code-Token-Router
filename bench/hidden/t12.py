from _common import ok
import inspect, threading, time
import shopkit.bqueue as bq
from shopkit.bqueue import BoundedQueue, Closed, Empty, Full
src = inspect.getsource(bq)
import re as _re
ok(not _re.search(r"^\s*(import (queue|multiprocessing)|from (queue|multiprocessing) import)", src, _re.M), "must not use queue/multiprocessing")
q = BoundedQueue(2)
q.put(1); q.put(2)
t = time.time()
try:
    q.put(3, timeout=0.2); ok(False, "put should time out when full")
except Full:
    ok(0.15 < time.time() - t < 1.0, "put timeout duration")
ok(q.get() == 1 and q.get() == 2, "FIFO")
try:
    q.get(timeout=0.1); ok(False, "get should time out when empty")
except Empty:
    pass
# blocked getter is woken by a put
res = []
th = threading.Thread(target=lambda: res.append(q.get(timeout=2))); th.start(); time.sleep(0.1); q.put("x"); th.join(3)
ok(res == ["x"], "blocked get woken by put")
# producers/consumers: every item delivered exactly once
q = BoundedQueue(3); out = []; lock = threading.Lock()
def prod(base):
    for i in range(200): q.put(base + i)
def cons():
    while True:
        try: v = q.get()
        except Closed: return
        with lock: out.append(v)
ps = [threading.Thread(target=prod, args=(k * 1000,)) for k in range(4)]
cs = [threading.Thread(target=cons) for _ in range(3)]
for x in ps + cs: x.start()
for x in ps: x.join(10)
q.close()
for x in cs: x.join(5)
ok(not any(x.is_alive() for x in cs), "consumers not released by close()")
ok(sorted(out) == sorted(k * 1000 + i for k in range(4) for i in range(200)), "items lost or duplicated (%d)" % len(out))
# close semantics: put after close raises, remaining items drain, blocked putter released
q = BoundedQueue(1); q.put("a"); errs = []
def blocked_put():
    try: q.put("b")
    except Closed: errs.append("closed")
th = threading.Thread(target=blocked_put); th.start(); time.sleep(0.1); q.close(); th.join(2)
ok(errs == ["closed"], "blocked put not released with Closed")
ok(q.get() == "a", "drain after close")
try:
    q.get(); ok(False, "get on closed empty queue")
except Closed:
    pass
try:
    q.put("c"); ok(False, "put after close")
except Closed:
    pass
print("PASS")
