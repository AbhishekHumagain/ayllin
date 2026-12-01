"""Bounded, process-local protection for a single-owner login endpoint."""

import time
from collections import OrderedDict
from threading import Lock


class LoginRateLimiter:
    def __init__(self, limit: int = 10, window: int = 60, capacity: int = 1024):
        self.limit, self.window, self.capacity = limit, window, capacity
        self._attempts: OrderedDict[str, list[float]] = OrderedDict()
        self._lock = Lock()

    def allowed(self, client: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            attempts = [t for t in self._attempts.pop(client, []) if now - t < self.window]
            allowed = len(attempts) < self.limit
            if allowed:
                attempts.append(now)
            self._attempts[client] = attempts
            while len(self._attempts) > self.capacity:
                self._attempts.popitem(last=False)
            return allowed
