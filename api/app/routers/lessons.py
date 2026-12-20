import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Header, Request, Response
from fastapi.responses import StreamingResponse

from app import services, storage
from app.deps import AdminOnly, Db, MaybeActor, SignedIn
from app.schemas import (
    LessonAdmin,
    LessonCreate,
    LessonDetail,
    LessonPublic,
    LessonUpdate,
    ProgressIn,
    ProgressOut,
    problem_responses,
)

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


# ---------------------------------------------------------------- video delivery (VID-04)

_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")
_CHUNK = 64 * 1024


class BadRange(Exception):
    pass


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """None: the whole file. Otherwise (first, last) byte, both included. Raises BadRange."""
    if header is None:
        return None
    match = _RANGE.match(header.strip())
    if not match or size == 0:
        raise BadRange
    first, last = match.groups()
    if first == "" and last == "":
        raise BadRange
    if first == "":  # bytes=-n: the last n bytes
        n = int(last)
        if n == 0:
            raise BadRange
        return max(size - n, 0), size - 1
    start = int(first)
    end = int(last) if last else size - 1
    if start >= size or end < start:
        raise BadRange
    return start, min(end, size - 1)


def _file_chunks(path: Path, start: int, length: int) -> Iterator[bytes]:
    with path.open("rb") as f:
        f.seek(start)
        left = length
        while left > 0:
            data = f.read(min(_CHUNK, left))
            if not data:
                break
            left -= len(data)
            yield data


@router.get(
    "/lessons/{lesson_id}/video",
    summary="The lesson's video, with HTTP Range (206) for seeking",
    responses=problem_responses(401, 403, 404, 416, 422)
    | {200: {"content": {"video/mp4": {}, "video/webm": {}}}, 206: {"description": "Partial content"}},
    response_class=Response,
)
async def get_video(
    lesson_id: int,
    actor: SignedIn,
    db: Db,
    range_header: Annotated[str | None, Header(alias="Range")] = None,
) -> Response:
    lesson = await services.video_for_viewing(db, actor, lesson_id)
    path = storage.path_for(lesson.video_key or "")
    size = path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private",
    }
    try:
        part = parse_range(range_header, size)
    except BadRange:
        return Response(
            content=json.dumps(
                {
                    "type": "https://example.com/problems/range-not-satisfiable",
                    "title": "Range Not Satisfiable",
                    "status": 416,
                    "detail": "The requested range is outside the file",
                }
            ),
            status_code=416,
            media_type="application/problem+json",
            headers=headers | {"Content-Range": f"bytes */{size}"},
        )
    media_type = f"video/{lesson.video_type}"
    if part is None:
        return StreamingResponse(
            _file_chunks(path, 0, size),
            media_type=media_type,
            headers=headers | {"Content-Length": str(size)},
        )
    start, end = part
    length = end - start + 1
    return StreamingResponse(
        _file_chunks(path, start, length),
        status_code=206,
        media_type=media_type,
        headers=headers | {"Content-Length": str(length), "Content-Range": f"bytes {start}-{end}/{size}"},
    )


# ---------------------------------------------------------------- progress (VID-05)


@router.put(
    "/lessons/{lesson_id}/progress",
    response_model=ProgressOut,
    summary="Mark a lesson as completed (true) or not (false); enrolled students only",
    responses=problem_responses(401, 403, 404, 422),
)
async def put_progress(lesson_id: int, body: ProgressIn, actor: SignedIn, db: Db) -> dict:
    return await services.set_progress(db, actor, lesson_id, body.completed)


@router.get(
    "/courses/{course_id}/progress",
    response_model=ProgressOut,
    summary="Your progress in a course (zeros if you are not enrolled)",
    responses=problem_responses(401, 404),
)
async def get_progress(course_id: str, actor: SignedIn, db: Db) -> dict:
    return await services.course_progress(db, actor, course_id)
