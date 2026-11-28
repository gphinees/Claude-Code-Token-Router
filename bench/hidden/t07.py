from _common import ok
from shopkit.ratelimit import RateLimiter, run_parallel
for _ in range(30):
    ok(run_parallel(RateLimiter(10), 60) == 10, "race: more or less than 10 granted")
print("PASS")
