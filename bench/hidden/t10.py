import random, time, itertools
from _common import ok
from shopkit.schedule import max_weight_schedule
def brute(jobs):
    best = 0
    for r in range(len(jobs) + 1):
        for c in itertools.combinations(sorted(jobs, key=lambda j: j[0]), r):
            if all(c[i][1] <= c[i + 1][0] for i in range(len(c) - 1)):
                best = max(best, sum(j[2] for j in c))
    return best
rnd = random.Random(7)
for _ in range(150):
    jobs = []
    for _ in range(rnd.randint(0, 9)):
        s = rnd.randint(0, 20); jobs.append((s, s + rnd.randint(1, 8), rnd.randint(1, 30)))
    ok(max_weight_schedule(jobs) == brute(jobs), "wrong answer on %r" % jobs)
big = [(s, s + rnd.randint(1, 1000), rnd.randint(1, 100)) for s in (rnd.randint(0, 10**7) for _ in range(200000))]
t = time.time(); max_weight_schedule(big); dt = time.time() - t
ok(dt < 2.0, "too slow: %.2fs" % dt)
print("PASS")
