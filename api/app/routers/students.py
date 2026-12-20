from fastapi import APIRouter, Response

from app import services
from app.deps import AdminOnly, Db, SignedIn
from app.routers.pagination import Paging
from app.schemas import (
    EnrollmentCreate,
    EnrollmentOut,
    EnrollmentWithCourse,
    StudentCreate,
    StudentOut,
    problem_responses,
)

router = APIRouter()


@router.post(
    "/students",
    status_code=201,
    response_model=StudentOut,
    tags=["students"],
    summary="Create a student profile without an account (admin)",
    responses=problem_responses(401, 403, 409, 422),
)
async def create_student(body: StudentCreate, actor: AdminOnly, db: Db) -> object:
    return await services.create_student(db, actor, name=body.name, email=body.email)


@router.get(
    "/students/{student_id}",
    response_model=StudentOut,
    tags=["students"],
    summary="A student profile (owner or admin)",
    responses=problem_responses(401, 404, 422),
)
async def get_student(student_id: int, actor: SignedIn, db: Db) -> object:
    return await services.get_student(db, actor, student_id)


@router.get(
    "/students/{student_id}/enrollments",
    response_model=list[EnrollmentWithCourse],
    tags=["students"],
    summary="A student's enrollments with courses (owner or admin)",
    responses=problem_responses(401, 404, 422),
)
async def get_student_enrollments(student_id: int, actor: SignedIn, db: Db) -> list[dict]:
    rows = await services.student_enrollments(db, actor, student_id)
    return [{**EnrollmentOut.model_validate(enrollment).model_dump(), "course": course} for enrollment, course in rows]


@router.post(
    "/enrollments",
    status_code=201,
    response_model=EnrollmentOut,
    tags=["enrollments"],
    summary="Enroll yourself (or, for admin, any student) in a course",
    responses=problem_responses(401, 404, 409, 422),
)
async def create_enrollment(body: EnrollmentCreate, actor: SignedIn, db: Db) -> object:
    return await services.enroll(db, actor, course_id=body.course_id, student_id=body.student_id)


@router.delete(
    "/enrollments/{enrollment_id}",
    status_code=204,
    tags=["enrollments"],
    summary="Cancel an enrollment (owner or admin)",
    responses=problem_responses(401, 404, 422),
)
async def delete_enrollment(enrollment_id: int, actor: SignedIn, db: Db) -> Response:
    await services.cancel_enrollment(db, actor, enrollment_id)
    return Response(status_code=204)


@router.get(
    "/enrollments",
    response_model=list[EnrollmentOut],
    tags=["enrollments"],
    summary="All enrollments (admin)",
    responses=problem_responses(401, 403, 422),
)
async def list_enrollments(response: Response, paging: Paging, actor: AdminOnly, db: Db) -> object:
    items, total = await services.list_enrollments(db, actor, offset=paging.offset, limit=paging.page_size)
    response.headers["X-Total-Count"] = str(total)
    return items
