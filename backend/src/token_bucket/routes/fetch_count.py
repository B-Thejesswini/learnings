from fastapi import APIRouter
from src.token_bucket.services.counter_service import counter_service

router = APIRouter()


@router.get("/fetch-count")
async def fetch_count():
    """Bumps and returns the running request count."""
    count = counter_service.increment_and_get()
    return {"count": count}
