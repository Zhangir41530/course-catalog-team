"""AI features: recommendations, search by meaning and answers from the catalog.

Every rule about what the model may see and what it may return lives here, in
code, not in the prompt: the prompt asks, the server checks (AI-02, AI-03, AI-07).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app import ai
from app.config import settings
from app.deps import Actor
from app.errors import BadGateway, RateLimited
from app.models import Course, CourseEmbedding, Enrollment
from app.ratelimit import ai_requests
from app.services import require_signed_in

log = logging.getLogger("catalog.ai")

NO_MATCH_ANSWER = "There are no suitable courses in the catalog"
MAX_CATALOG = 40  # courses sent to the model for one recommendation
ASK_SOURCES = 4


# ---------------------------------------------------------------- limits


def take_ai_turn(actor: Actor | None) -> Actor:
    """AI-04: 10 requests a minute per user for /ai/recommend, /ai/ask and /search together."""
    actor = require_signed_in(actor)
    key = f"user:{actor.user_id}"
    wait = ai_requests.retry_after(key)
    if wait is not None:
        raise RateLimited(wait, "Too many AI requests, try again in a minute")
    ai_requests.hit(key)
    return actor


# ---------------------------------------------------------------- embeddings (AI-05)


def course_text(course: Course) -> str:
    return f"{course.title}\n{course.description}\nLevel: {course.level}"


def content_hash(course: Course) -> str:
    return hashlib.sha256(course_text(course).encode()).hexdigest()


async def refresh_embeddings(db: AsyncSession, courses: list[Course], *, force: bool = False) -> int:
    """Compute the vectors that are missing or outdated (another text or another model)."""
    model = ai.embedding_model()
    stored = {
        row.course_id: row
        for row in (
            await db.scalars(select(CourseEmbedding).where(CourseEmbedding.course_id.in_([c.id for c in courses])))
        )
    }
    todo = [
        c
        for c in courses
        if force or c.id not in stored or stored[c.id].model != model or stored[c.id].content_hash != content_hash(c)
    ]
    if not todo:
        return 0
    vectors = await ai.embed([course_text(c) for c in todo])
    for course, vector in zip(todo, vectors, strict=True):
        stmt = pg_insert(CourseEmbedding).values(
            course_id=course.id, model=model, content_hash=content_hash(course), embedding=vector
        )
        await db.execute(
            stmt.on_conflict_do_update(
                index_elements=["course_id"],
                set_={"model": model, "content_hash": stmt.excluded.content_hash, "embedding": vector},
            )
        )
    await db.commit()
    return len(todo)


async def refresh_course_quietly(db: AsyncSession, course_id: str) -> None:
    """After a course is saved: a failed computation must not cancel the save (AI-05)."""
    try:
        course = await db.get(Course, course_id)
        if course is not None:
            await refresh_embeddings(db, [course])
    except Exception:
        await db.rollback()
        log.warning("embedding not updated course=%s (reindex.py will retry)", course_id)


async def nearest(db: AsyncSession, text: str, limit: int, exclude: set[str] = frozenset()) -> list[dict[str, Any]]:
    """Courses by cosine similarity, best first, above SEARCH_MIN_SCORE. No chat model involved."""
    [vector] = await ai.embed([text])
    distance = CourseEmbedding.embedding.cosine_distance(vector)
    stmt = (
        select(Course, (1 - distance).label("score"))
        .join(CourseEmbedding, CourseEmbedding.course_id == Course.id)
        .where(CourseEmbedding.model == ai.embedding_model())
        .order_by(distance, Course.id)
        .limit(limit + len(exclude))
    )
    out = []
    for course, score in (await db.execute(stmt)).all():
        if course.id in exclude or score < settings.search_min_score:
            continue
        out.append({"course": course, "score": round(float(score), 4)})
    return out[:limit]


async def search(db: AsyncSession, actor: Actor | None, q: str, limit: int) -> list[dict[str, Any]]:
    take_ai_turn(actor)
    found = await nearest(db, q, limit)
    return [{"course_id": f["course"].id, "title": f["course"].title, "score": f["score"]} for f in found]


# ---------------------------------------------------------------- recommendations (AI-02, AI-03)


def public_course(c: Course) -> dict[str, Any]:
    """AI-03: only the public fields go to the model: no names, no e-mail, no tokens."""
    return {"id": c.id, "title": c.title, "description": c.description, "credits": c.credits, "level": c.level}


class _Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="ignore")


class _Recommendation(_Camel):
    course_id: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=1, max_length=300)


class _Recommendations(_Camel):
    recommendations: list[_Recommendation] = Field(min_length=1, max_length=5)


class _Answer(_Camel):
    answer: str = Field(min_length=1, max_length=1500)
    course_ids: list[str] = Field(default_factory=list, max_length=10)


def _mock_recommendations(interests: str, catalog: list[Course]) -> dict[str, Any]:
    """What a sensible model would say, computed from shared words."""
    wanted = ai.mock_vector(interests, settings.embedding_dimensions)
    asked = set(ai.words(interests))
    ranked = sorted(
        catalog,
        key=lambda c: (
            -ai.cosine(wanted, ai.mock_vector(course_text(c), settings.embedding_dimensions)),
            -c.likes,
            c.id,
        ),
    )
    items = []
    for course in ranked[:3]:
        # the course's own words that share a stem with the interests, as written in the course
        shared = list(
            dict.fromkeys(
                w for w in re.findall(r"[^\W\d_]{2,}", course_text(course)) if ai.words(w) and ai.words(w)[0] in asked
            )
        )
        reason = (
            f"It covers {', '.join(shared[:3])}, which matches what you are looking for."
            if shared
            else f"A popular {course.level} course in the catalog that is a good next step."
        )
        items.append({"courseId": course.id, "reason": reason[:300]})
    return {"recommendations": items}


def _parse(model: type[BaseModel], text: str) -> BaseModel | None:
    try:
        return model.model_validate(json.loads(text))
    except (ValueError, ValidationError):
        return None


async def recommend(db: AsyncSession, actor: Actor | None, interests: str) -> dict[str, Any]:
    actor = take_ai_turn(actor)
    enrolled: set[str] = set()
    if actor.student_id is not None:
        enrolled = set(await db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == actor.student_id)))
    # the closest courses go to the model; courses the student already has never do
    closest = [f["course"] for f in await nearest(db, interests, MAX_CATALOG, exclude=enrolled)]
    rest = (
        await db.scalars(
            select(Course)
            .where(Course.id.not_in(enrolled | {c.id for c in closest}))
            .order_by(Course.likes.desc(), Course.id)
        )
    ).all()
    catalog = (closest + list(rest))[:MAX_CATALOG]
    if not catalog:
        return {"recommendations": [], "mode": settings.ai_mode, "model": ai.chat_model()}
    allowed = {c.id: c for c in catalog}

    for attempt in (1, 2):  # an invalid answer: one repeated request, then 502
        result = await ai.chat(
            "recommend",
            ai.prompt("advisor"),
            [{"catalog": [public_course(c) for c in catalog]}, {"interests": interests}],
            _mock_recommendations(interests, catalog),
        )
        parsed = _parse(_Recommendations, result.text)
        if parsed is not None:
            ids = [r.course_id for r in parsed.recommendations]
            if len(set(ids)) == len(ids) and all(i in allowed for i in ids):
                return {
                    "recommendations": [
                        {"course_id": r.course_id, "title": allowed[r.course_id].title, "reason": r.reason}
                        for r in parsed.recommendations
                    ],
                    "mode": settings.ai_mode,
                    "model": result.model,
                }
        log.warning("ai bad response kind=recommend attempt=%d", attempt)
    raise BadGateway("ai-bad-response", "The AI assistant gave an answer we could not use. Try again.")


# ---------------------------------------------------------------- answers from the catalog (AI-07)


def _mock_answer(sources: list[Course]) -> dict[str, Any]:
    parts = []
    for c in sources[:2]:
        first = c.description.split(".")[0].strip() or c.title
        parts.append(f"{c.title} ({c.level}, {c.credits} credits): {first}.")
    return {"answer": "From the catalog: " + " ".join(parts), "courseIds": [c.id for c in sources[:2]]}


async def ask(db: AsyncSession, actor: Actor | None, question: str) -> dict[str, Any]:
    take_ai_turn(actor)
    found = await nearest(db, question, ASK_SOURCES)
    if not found:
        # no suitable course: a fixed answer, and the model is not called at all
        return {"answer": NO_MATCH_ANSWER, "sources": [], "mode": settings.ai_mode, "model": None}
    by_id = {f["course"].id: f for f in found}
    courses = [f["course"] for f in found]

    for attempt in (1, 2):
        result = await ai.chat(
            "ask",
            ai.prompt("answer"),
            [{"sources": [public_course(c) for c in courses]}, {"question": question}],
            _mock_answer(courses),
        )
        parsed = _parse(_Answer, result.text)
        if parsed is not None:
            # references to courses that were not found are dropped by the server
            used = [i for i in dict.fromkeys(parsed.course_ids) if i in by_id] or list(by_id)
            return {
                "answer": parsed.answer,
                "sources": [
                    {"course_id": i, "title": by_id[i]["course"].title, "score": by_id[i]["score"]} for i in used
                ],
                "mode": settings.ai_mode,
                "model": result.model,
            }
        log.warning("ai bad response kind=ask attempt=%d", attempt)
    raise BadGateway("ai-bad-response", "The AI assistant gave an answer we could not use. Try again.")
