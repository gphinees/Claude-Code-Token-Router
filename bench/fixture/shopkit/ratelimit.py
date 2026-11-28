import threading
import time


class RateLimiter:
    """Allows at most `limit` acquisitions in total (used to cap concurrent API calls per batch)."""

    def __init__(self, limit):
        self.limit = limit
        self.count = 0

    def try_acquire(self):
        if self.count < self.limit:
            current = self.count
            time.sleep(0.0001)  # simulate bookkeeping
            self.count = current + 1
            return True
        return False


def run_parallel(limiter, n_threads=50):
    granted = []
    lock = threading.Lock()

    def worker():
        ok = limiter.try_acquire()
        with lock:
            granted.append(ok)

    threads = [threading.Thread(target=worker) for _ in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return sum(granted)
