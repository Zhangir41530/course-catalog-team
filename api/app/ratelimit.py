"""Sliding-window limiter kept in the API process memory.

It is enough for one API instance. With several instances each one would have
its own counter, so the real limit would be multiplied (docs/ARCHITECTURE.md).
"""

import math
import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _trim(self, key: str, now: float) -> deque[float]:
        hits = self._hits[key]
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        return hits

    def retry_after(self, key: str) -> int | None:
        """Seconds to wait if the key is over the limit, otherwise None."""
        now = time.monotonic()
        with self._lock:
            hits = self._trim(key, now)
            if len(hits) < self.limit:
                if not hits:
                    self._hits.pop(key, None)
                return None
            return max(1, math.ceil(hits[0] + self.window - now))

    def hit(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            self._trim(key, now).append(now)

    def reset(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)


# SEC-03: at most 5 failed sign-ins per 15 minutes per e-mail
login_failures = SlidingWindowLimiter(limit=5, window_seconds=15 * 60)

# AI-04: at most 10 AI requests per minute per user (/ai/recommend, /ai/ask and /search together)
ai_requests = SlidingWindowLimiter(limit=10, window_seconds=60)
