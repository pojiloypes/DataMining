import time
import random

class RateLimiter:
    """Минимальный интервал между последовательными запросами."""

    def __init__(self, rate: float, jitter: float=0.25):
        self.interval = 1 / rate
        self.jitter = jitter
        self.last_request = None

    def acquire(self, min_interval=0):
        wait = 0
        if self.last_request is not None:
            interval = max(self.interval, min_interval)
            wait = max(0, interval - (time.monotonic() - self.last_request))
        wait += random.uniform(0, self.jitter * self.interval)
        if wait > 0:
            time.sleep(wait)
        self.last_request = time.monotonic()

class AdaptiveThrottle:
    """Задержка подстраивается под время ответа сервера."""

    def __init__(self, target_concurrency=1.0, start_delay=0.5, min_delay=0.2, max_delay=10.0):
        self.target = target_concurrency
        self.delay = start_delay
        self.min_delay, self.max_delay = (min_delay, max_delay)

    def observe(self, latency: float, status: int):
        target = latency / self.target
        self.delay = (self.delay + target) / 2
        if status in (429, 503):
            self.delay = min(self.max_delay, max(self.delay * 2, 1.0))
        self.delay = min(self.max_delay, max(self.min_delay, self.delay))
        return self.delay
