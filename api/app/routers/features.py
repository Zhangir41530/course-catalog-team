"""Routes of the extra features (FX-01): favorites and the resume position."""

from fastapi import APIRouter, Response

from app import services
from app.deps import Db, SignedIn
from app.schemas import CourseOut, PositionIn, problem_responses

router = APIRouter(tags=["extra features"])


@router.put(
    "/courses/{course_id}/favorite",
    status_code=204,
    summary="Add a course to your favorites (students)",
    responses=problem_responses(401, 403, 404),
)
async def add_favorite(course_id: str, actor: SignedIn, db: Db) -> Response:
    await services.add_favorite(db, actor, course_id)
    return Response(status_code=204)


@router.delete(
    "/courses/{course_id}/favorite",
    status_code=204,
    summary="Remove a course from your favorites (students)",
    responses=problem_responses(401, 403, 404),
)
async def remove_favorite(course_id: str, actor: SignedIn, db: Db) -> Response:
    await services.remove_favorite(db, actor, course_id)
    return Response(status_code=204)


@router.get(
    "/me/favorites",
    response_model=list[CourseOut],
    summary="Your own favorite courses",
    responses=problem_responses(401),
)
async def my_favorites(actor: SignedIn, db: Db) -> list[dict]:
    return await services.my_favorites(db, actor)


@router.put(
    "/lessons/{lesson_id}/position",
    status_code=204,
    summary="Save where you stopped watching (the same access as the lesson)",
    responses=problem_responses(401, 403, 404, 422),
)
async def save_position(lesson_id: int, body: PositionIn, actor: SignedIn, db: Db) -> Response:
    await services.save_position(db, actor, lesson_id, body.position_seconds)
    return Response(status_code=204)
