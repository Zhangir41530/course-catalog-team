from typing import Annotated

from fastapi import APIRouter, Header, Request, Response

from app import services
from app.deps import AdminOnly, Db, MaybeActor, SignedIn
from app.schemas import LessonAdmin, LessonCreate, LessonDetail, LessonPublic, LessonUpdate, problem_responses

router = APIRouter(tags=["lessons"])


@router.get(
    "/courses/{course_id}/lessons",
    response_model=list[LessonAdmin] | list[LessonPublic],
    summary="Lessons of a course: public fields for all, everything (drafts too) for admin",
    responses=problem_responses(404),
)
async def list_lessons(course_id: str, actor: MaybeActor, db: Db) -> list[dict]:
    return await services.list_lessons(db, actor, course_id)


@router.post(
    "/courses/{course_id}/lessons",
    status_code=201,
    response_model=LessonAdmin,
    summary="Create a draft lesson (admin); the video is uploaded separately",
    responses=problem_responses(401, 403, 404, 422),
)
async def create_lesson(course_id: str, body: LessonCreate, actor: AdminOnly, db: Db) -> dict:
    return await services.create_lesson(db, actor, course_id, body.model_dump())


@router.get(
    "/lessons/{lesson_id}",
    response_model=LessonDetail,
    response_model_exclude_none=True,
    summary="One lesson: enrolled students and admin; a preview for anyone signed in",
    responses=problem_responses(401, 403, 404, 422),
)
async def get_lesson(lesson_id: int, actor: SignedIn, db: Db) -> dict:
    return await services.get_lesson(db, actor, lesson_id)


@router.put(
    "/lessons/{lesson_id}",
    response_model=LessonAdmin,
    summary="Edit a lesson (admin)",
    responses=problem_responses(401, 403, 404, 422),
)
async def update_lesson(lesson_id: int, body: LessonUpdate, actor: AdminOnly, db: Db) -> dict:
    return await services.update_lesson(db, actor, lesson_id, body.model_dump())


@router.delete(
    "/lessons/{lesson_id}",
    status_code=204,
    summary="Delete a lesson with its progress marks and its file (admin)",
    responses=problem_responses(401, 403, 404, 422),
)
async def delete_lesson(lesson_id: int, actor: AdminOnly, db: Db) -> Response:
    await services.delete_lesson(db, actor, lesson_id)
    return Response(status_code=204)


@router.put(
    "/lessons/{lesson_id}/video",
    response_model=LessonAdmin,
    summary="Upload or replace the video (admin): the request body is the file itself",
    description=(
        "Send the raw MP4 or WebM bytes as the body (not multipart/form-data). The type is read from the "
        "first bytes of the file; Content-Type and any file name are ignored."
    ),
    responses=problem_responses(401, 403, 404, 413, 415, 422),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def upload_video(
    lesson_id: int,
    request: Request,
    actor: AdminOnly,  # resolved before the body is touched: no token, no reading (SEC-14)
    db: Db,
    content_length: Annotated[int | None, Header()] = None,
) -> dict:
    return await services.upload_video(db, actor, lesson_id, request.stream(), content_length)
