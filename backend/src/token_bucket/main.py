from fastapi import FastAPI

from src.token_bucket.middleware.rate_limiter import RateLimiterMiddleware
from src.token_bucket.routes.fetch_count import router as fetch_count_router

app = FastAPI(title="Token Bucket Rate Limiter Demo")

# Applies to every request, not just fetch-count.
app.add_middleware(RateLimiterMiddleware)

app.include_router(fetch_count_router)


# Run with: uvicorn main:app --reload
