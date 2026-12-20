"""AI routes (AI-02, AI-06, AI-07). Signed-in users only; 10 requests a minute together."""

from typing import Annotated

from fastapi import APIRouter, Query

from app import assistant
from app.deps import Db, SignedIn
from app.schemas import AskIn, AskOut, RecommendIn, RecommendOut, SearchHit, problem_responses

router = APIRouter(tags=["AI"])
AI_ERRORS = problem_responses(401, 422, 429, 502, 503)


@router.post("/ai/recommend", response_model=RecommendOut, summary="Courses for your interests", responses=AI_ERRORS)
async def recommend(body: RecommendIn, actor: SignedIn, db: Db) -> dict:
    return await assistant.recommend(db, actor, body.interests)


@router.get(
    "/search",
    response_model=list[SearchHit],
    summary="Search by meaning (embeddings only, no chat model)",
    responses=problem_responses(401, 422, 429, 503),
)
async def search(
    actor: SignedIn,
    db: Db,
    q: Annotated[str, Query(min_length=2, max_length=200)],
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
) -> list[dict]:
    return await assistant.search(db, actor, q.strip(), limit)


@router.post("/ai/ask", response_model=AskOut, summary="A question answered from the catalog", responses=AI_ERRORS)
async def ask(body: AskIn, actor: SignedIn, db: Db) -> dict:
    return await assistant.ask(db, actor, body.question)
