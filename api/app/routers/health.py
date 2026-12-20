from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.db import SessionLocal
from app.schemas import HealthOut, problem_responses

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthOut,
    summary="Is the API alive and can it reach the database",
    responses=problem_responses(503),
)
async def health() -> object:
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            {
                "type": "https://example.com/problems/service-unavailable",
                "title": "Service Unavailable",
                "status": 503,
                "detail": "The database is unavailable",
            },
            status_code=503,
            media_type="application/problem+json",
        )
    return {"status": "ok"}
