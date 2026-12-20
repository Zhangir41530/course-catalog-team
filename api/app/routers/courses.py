from typing import Annotated

from fastapi import APIRouter, Query, Response

from app import assistant, services
from app.deps import AdminOnly, Db, SignedIn
from app.routers.pagination import Paging
from app.schemas import (
    CourseCreate,
    CourseOut,
    CourseSort,
    CourseStats,
    CourseUpdate,
    Level,
    LikeOut,
    problem_responses,
)

router = APIRouter(tags=["courses"])


@router.get(
    "/courses",
    response_model=list[CourseOut],
    summary="The catalog: filter, sort and paginate (total in X-Total-Count)",
    responses=problem_responses(422),
)
async def list_courses(
    response: Response,
    db: Db,
    paging: Paging,
    level: Level | None = None,
    is_elective: bool | None = None,
    sort: Annotated[CourseSort, Query(description="popular or title")] = "title",
) -> list[dict]:
    items, total = await services.list_courses(
        db,
        level=level,
        is_elective=is_elective,
        sort=sort,
        offset=paging.offset,
        limit=paging.page_size,
    )
    response.headers["X-Total-Count"] = str(total)
    return items


@router.get(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="One course",
    responses=problem_responses(404, 422),
)
async def get_course(course_id: str, db: Db) -> dict:
    return await services.get_course(db, course_id)


@router.post(
    "/courses/{course_id}/like",
    response_model=LikeOut,
    summary="Like a course (+1)",
    responses=problem_responses(401, 404),
)
async def like_course(course_id: str, actor: SignedIn, db: Db) -> dict:
    return await services.like_course(db, actor, course_id)


@router.post(
    "/courses",
    status_code=201,
    response_model=CourseOut,
    summary="Create a course (admin)",
    responses=problem_responses(401, 403, 409, 422),
)
async def create_course(body: CourseCreate, actor: AdminOnly, db: Db) -> dict:
    course = await services.create_course(db, actor, body.model_dump())
    await assistant.refresh_course_quietly(db, course["id"])  # AI-05, after the commit
    return course


@router.put(
    "/courses/{course_id}",
    response_model=CourseOut,
    summary="Edit a course (admin); the id does not change",
    responses=problem_responses(401, 403, 404, 422),
)
async def update_course(course_id: str, body: CourseUpdate, actor: AdminOnly, db: Db) -> dict:
    course = await services.update_course(db, actor, course_id, body.model_dump())
    await assistant.refresh_course_quietly(db, course_id)  # AI-05, after the commit
    return course


@router.delete(
    "/courses/{course_id}",
    status_code=204,
    summary="Delete a course without enrollments (admin)",
    responses=problem_responses(401, 403, 404, 409),
)
async def delete_course(course_id: str, actor: AdminOnly, db: Db) -> Response:
    await services.delete_course(db, actor, course_id)
    return Response(status_code=204)


@router.get("/stats/courses", response_model=CourseStats, summary="Catalog totals")
async def stats(db: Db) -> dict:
    return await services.course_stats(db)
