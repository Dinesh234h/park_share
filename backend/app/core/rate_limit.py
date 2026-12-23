"""Thread-safe rolling-window limiter for the local single-process prototype."""
from collections import deque
from threading import Lock
from time import monotonic
from fastapi import HTTPException


class LoginLimiter:
    def __init__(self, limit, window):
        self.limit, self.window = limit, window
        self.attempts = {}
        self.lock = Lock()

    def check(self, keys):
        now = monotonic()
        with self.lock:
            # Keep the dictionary bounded by pruning expired entries.
            for key in list(self.attempts):
                queue = self.attempts[key]
                while queue and now - queue[0] >= self.window:
                    queue.popleft()
                if not queue:
                    del self.attempts[key]
            for key, limit in keys:
                if len(self.attempts.get(key, ())) >= limit:
                    raise HTTPException(429, "Too many sign-in attempts. Try again later.", headers={"Retry-After": str(self.window)})
            for key, _ in keys:
                self.attempts.setdefault(key, deque()).append(now)

    def clear(self, key):
        with self.lock:
            self.attempts.pop(key, None)
