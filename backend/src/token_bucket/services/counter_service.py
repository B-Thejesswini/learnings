"""
Simple in-memory counter service.

Every time fetch-count is hit, we bump a counter and hand back the
current value. No persistence, no fanciness — just enough to prove
the middleware/route/service wiring works end to end.
"""

import threading


class CounterService:
    def __init__(self):
        self._count = 0
        self._lock = threading.Lock()

    def increment_and_get(self) -> int:
        with self._lock:
            self._count += 1
            return self._count

    def get_count(self) -> int:
        with self._lock:
            return self._count


# Single shared instance — imported by the route.
counter_service = CounterService()
