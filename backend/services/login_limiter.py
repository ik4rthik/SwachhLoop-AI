"""
SwachhLoop AI — Login Rate Limiter
====================================
Slows password guessing by counting recent failures per client and email.

Counts live in this process's memory: they reset on restart and are not shared
between workers. Move them to Redis before running more than one worker.
"""

import math
import time
from collections import deque

from backend.core.config import settings

_MAX_TRACKED_KEYS = 10_000


class LoginLimiter:
    def __init__(self, max_failures: int, window_seconds: float) -> None:
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}

    def _recent(self, key: str) -> deque[float]:
        attempts = self._failures.get(key, deque())
        cutoff = time.monotonic() - self.window_seconds
        while attempts and attempts[0] <= cutoff:
            attempts.popleft()
        if not attempts:
            self._failures.pop(key, None)
        return attempts

    def retry_after(self, key: str) -> int:
        """Seconds until another attempt is allowed; 0 when allowed now."""
        attempts = self._recent(key)
        if len(attempts) < self.max_failures:
            return 0
        return max(1, math.ceil(attempts[0] + self.window_seconds - time.monotonic()))

    def record_failure(self, key: str) -> None:
        if len(self._failures) >= _MAX_TRACKED_KEYS:
            for tracked in list(self._failures):
                self._recent(tracked)
            if len(self._failures) >= _MAX_TRACKED_KEYS:
                self._failures.pop(next(iter(self._failures)))
        attempts = self._recent(key)
        attempts.append(time.monotonic())
        self._failures[key] = attempts

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)

    def clear(self) -> None:
        self._failures.clear()


login_limiter = LoginLimiter(
    settings.login_max_failures, settings.login_failure_window_seconds
)
