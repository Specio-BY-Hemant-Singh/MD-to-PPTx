"""
utils/rate_limiter.py — Simple token-bucket rate limiter for the NVIDIA NIM free tier.
Hard cap: 40 RPM across all models.
"""
from __future__ import annotations

import time
import threading
from config import NVIDIA_MAX_RPM


class RateLimiter:
    """Thread-safe token bucket for NVIDIA_MAX_RPM requests per minute."""

    def __init__(self, rpm: int = NVIDIA_MAX_RPM):
        self._rpm      = rpm
        self._interval = 60.0 / rpm   # seconds between tokens
        self._lock     = threading.Lock()
        self._last     = 0.0

    def wait(self) -> None:
        """Block until the next request slot is available."""
        with self._lock:
            now  = time.monotonic()
            wait = self._last + self._interval - now
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()


# Module-level singleton shared across all specialist calls
_limiter = RateLimiter()


def throttle() -> None:
    """Call before every NVIDIA NIM API request."""
    _limiter.wait()
