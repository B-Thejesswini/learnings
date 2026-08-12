"""
Token bucket rate limiter, implemented from scratch (no library).

Rule: 5 requests / 10 seconds, per client IP.

How the bucket works:
- Each client gets a bucket that holds up to CAPACITY tokens.
- Tokens refill continuously at REFILL_RATE tokens/sec
  (CAPACITY / WINDOW_SECONDS), not in one lump sum every 10s.
- Every request costs 1 token. If a bucket has < 1 token, the
  request is rejected with 429.
- We lazily "top up" a bucket's tokens based on elapsed time
  whenever a request arrives — no background thread needed.
"""

import time
import threading
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

CAPACITY = 5              # max tokens (= max burst size)
WINDOW_SECONDS = 10        # window over which CAPACITY tokens refill
REFILL_RATE = CAPACITY / WINDOW_SECONDS  # tokens added per second


class TokenBucket:
    """One bucket per client."""

    def __init__(self, capacity: int = CAPACITY):
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_refill = time.monotonic()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self.last_refill
        refilled = elapsed * REFILL_RATE
        if refilled > 0:
            self.tokens = min(self.capacity, self.tokens + refilled)
            self.last_refill = now

    def try_consume(self, amount: float = 1.0) -> bool:
        self._refill()
        if self.tokens >= amount:
            self.tokens -= amount
            return True
        return False

    def seconds_until_next_token(self) -> float:
        self._refill()
        if self.tokens >= 1:
            return 0.0
        missing = 1.0 - self.tokens
        return missing / REFILL_RATE

    def seconds_until_full(self) -> float:
        self._refill()
        missing = self.capacity - self.tokens
        if missing <= 0:
            return 0.0
        return missing / REFILL_RATE


class RateLimiterMiddleware(BaseHTTPMiddleware):
    """
    Applies a token bucket per client IP to every request that passes
    through it. Attaches rate-limit headers to every response, and
    short-circuits with 429 when a client is out of tokens.
    """

    def __init__(self, app):
        super().__init__(app)
        self._buckets: dict[str, TokenBucket] = {}
        self._lock = threading.Lock()

    def _get_bucket(self, client_id: str) -> TokenBucket:
        with self._lock:
            bucket = self._buckets.get(client_id)
            if bucket is None:
                bucket = TokenBucket()
                self._buckets[client_id] = bucket
            return bucket

    @staticmethod
    def _client_id(request: Request) -> str:
        # Real IP if behind a proxy that sets it, else the socket peer.
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def dispatch(self, request: Request, call_next):
        client_id = self._client_id(request)
        bucket = self._get_bucket(client_id)

        allowed = bucket.try_consume(1.0)
        remaining = int(bucket.tokens)  # floor, so header never overstates
        reset_in = round(bucket.seconds_until_full(), 2)

        if not allowed:
            retry_after = round(bucket.seconds_until_next_token(), 2)
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Try again shortly.",
                },
            )
            response.headers["Retry-After"] = str(retry_after)
            response.headers["X-RateLimit-Limit"] = str(CAPACITY)
            response.headers["X-RateLimit-Remaining"] = "0"
            response.headers["X-RateLimit-Reset"] = str(reset_in)
            return response

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(CAPACITY)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        response.headers["X-RateLimit-Reset"] = str(reset_in)
        return response
