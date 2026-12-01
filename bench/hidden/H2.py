import datetime as dt, random
from dateutil import rrule as R
from _common import ok
import os as _os, inspect as _insp, re as _re, importlib as _il
if not _os.environ.get('BENCH_ALLOW_LIB'):
    _src = _insp.getsource(_il.import_module('shopkit.recurrence'))
    ok(not _re.search(r'^\s*(import|from)\s+dateutil', _src, _re.M), 'must not use dateutil')
from shopkit.recurrence import expand
FREQ = {"DAILY": R.DAILY, "WEEKLY": R.WEEKLY, "MONTHLY": R.MONTHLY}
DAYS = {"MO": R.MO, "TU": R.TU, "WE": R.WE, "TH": R.TH, "FR": R.FR, "SA": R.SA, "SU": R.SU}
rnd = random.Random(5)
for _ in range(300):
    freq = rnd.choice(list(FREQ)); interval = rnd.randint(1, 3)
    start = dt.datetime(2026, rnd.randint(1, 12), rnd.randint(1, 28), 9, 0)
    rule = {"FREQ": freq, "INTERVAL": interval}
    kw = dict(freq=FREQ[freq], interval=interval, dtstart=start)
    if rnd.random() < 0.5:
        rule["COUNT"] = kw["count"] = rnd.randint(1, 15)
    else:
        until = start + dt.timedelta(days=rnd.randint(5, 200)); rule["UNTIL"] = until; kw["until"] = until
    if freq == "WEEKLY" and rnd.random() < 0.6:
        days = rnd.sample(list(DAYS), rnd.randint(1, 3)); rule["BYDAY"] = days; kw["byweekday"] = [DAYS[d] for d in days]
    if freq == "MONTHLY" and rnd.random() < 0.6:
        md = rnd.sample([1, 15, 28, 29, 30, 31, -1], rnd.randint(1, 2)); rule["BYMONTHDAY"] = md; kw["bymonthday"] = md
    want = list(R.rrule(**kw))
    got = list(expand(start, rule))
    ok(got == want, "rule %r start %s\n  got %s\n  want %s" % (rule, start, got[:6], want[:6]))
print("PASS")
