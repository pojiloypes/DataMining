import time, random

class RateLimiter:
    """Token bucket: `rate` запросов в секунду, всплеск до `burst` запросов."""

    def __init__(self, rate: float, burst: int=1, jitter: float=0.25):
        self.rate, self.burst, self.jitter = (rate, burst, jitter)
        self.tokens = float(burst)
        self.updated = time.monotonic()

    def acquire(self):
        while True:
            now = time.monotonic()
            self.tokens = min(self.burst, self.tokens + (now - self.updated) * self.rate)
            self.updated = now
            if self.tokens >= 1:
                self.tokens -= 1
                if self.jitter:
                    time.sleep(random.uniform(0, self.jitter / self.rate))
                return
            time.sleep((1 - self.tokens) / self.rate)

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
