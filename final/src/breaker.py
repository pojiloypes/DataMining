import time

class CircuitBreaker:

    def __init__(self, fail_threshold=3, reset_after=5.0):
        self.fail_threshold, self.reset_after = (fail_threshold, reset_after)
        self.state, self.failures, self.opened_at = ('closed', 0, 0.0)

    def allow(self) -> bool:
        if self.state == 'open':
            if time.monotonic() - self.opened_at >= self.reset_after:
                self.state = 'half-open'
                return True
            return False
        return True

    def record(self, ok: bool):
        if ok:
            self.state, self.failures = ('closed', 0)
        else:
            self.failures += 1
            if self.state == 'half-open' or self.failures >= self.fail_threshold:
                self.state, self.opened_at = ('open', time.monotonic())
