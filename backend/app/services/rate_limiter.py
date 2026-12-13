from collections import defaultdict, deque
from math import ceil
from threading import Lock
from time import monotonic

from app.config import settings


class RateLimiter:
    def __init__(self, max_requests: int, window: int):
        self.max_requests = max_requests
        self.window = window

        self.requests: dict[int, deque[float]] = defaultdict(deque)
        self.lock = Lock()

    def check(self, key_id: int) -> int | None:
        with self.lock:
            now = monotonic()

            timestamps = self.requests[key_id]

            while timestamps and timestamps[0] <= now - self.window:
                timestamps.popleft()

            if len(timestamps) >= self.max_requests:
                retry_after = ceil(
                    timestamps[0] + self.window - now
                )

                return max(1, retry_after)

            timestamps.append(now)

            return None


rate_limiter = RateLimiter(
    max_requests=settings.rate_limit_requests,
    window=settings.rate_limit_window,
)
