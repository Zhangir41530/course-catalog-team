"""GraphQL schema (Strawberry) over the same services as REST.

* business errors (404, 409, 422) come back in userErrors with the REST codes;
* a permission refusal is a GraphQL error with extensions.code;
* unexpected errors are masked; depth <= 5, aliases <= 10 (SEC-09).
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.types import Info

from app import services
from app.config import settings
from app.db import get_db
from app.deps import Actor, optional_actor
from app.errors import Forbidden, Invalid, ServiceError, Unauthorized
from app.gql.loaders import Loaders, make_loaders
from app.models import Enrollment, Student

log = logging.getLogger("catalog")


class AccessError(GraphQLError):
    """A refusal the client is allowed to see (not masked)."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message, extensions={"code": code})


def access_error(exc: Unauthorized | Forbidden) -> AccessError:
    if isinstance(exc, Unauthorized):
        return AccessError(exc.detail, "UNAUTHENTICATED")
    return AccessError(exc.detail, "FORBIDDEN")


class SerialSession:
    """GraphQL resolves sibling fields concurrently, but one AsyncSession must not
    run two statements at the same time. This wrapper lets them take turns."""

    _ASYNC = {"execute", "scalar", "scalars", "get", "commit", "rollback", "delete", "flush", "refresh"}

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._lock = asyncio.Lock()

    def __getattr__(self, name: str) -> Any:
        attr = getattr(self._session, name)
        if name not in self._ASYNC:
            return attr

        async def locked(*args: Any, **kwargs: Any) -> Any:
            async with self._lock:
                return await attr(*args, **kwargs)

        return locked


class Context(BaseContext):
    def __init__(self, db: AsyncSession, actor: Actor | None) -> None:
        super().__init__()
        db = SerialSession(db)  # type: ignore[assignment]
        self.db = db
        self.actor = actor
        self.loaders: Loaders = make_loaders(db)


async def get_context(
    db: AsyncSession = Depends(get_db),  # noqa: B008
    actor: Actor | None = Depends(optional_actor),  # noqa: B008
) -> Context:
    return Context(db, actor)


def check_limit(limit: int) -> None:
    if not 1 <= limit <= 100:
        raise AccessError("limit must be between 1 and 100", "BAD_USER_INPUT")


def need_signed_in(info: Info) -> Actor:
    try:
        return services.require_signed_in(info.context.actor)
    except Unauthorized as exc:
        raise access_error(exc) from None


def need_admin(info: Info) -> Actor:
    try:
        return services.require_admin(info.context.actor)
    except (Unauthorized, Forbidden) as exc:
        raise access_error(exc) from None


def need_student_access(info: Info, student_id: int) -> None:
    need_signed_in(info)
    if not services.can_access_student(info.context.actor, student_id):
        raise AccessError("You can only see your own data", "FORBIDDEN")


# ------------------------------------------------------------------ types


@strawberry.type
class UserError:
    code: str
    message: str
    field: str | None = None


def user_error(exc: ServiceError) -> UserError:
    return UserError(code=exc.code, message=exc.detail, field=getattr(exc, "field", None))


@strawberry.type
class LessonType:
    """The public fields of a lesson, as in the REST list."""

    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    level: str
    is_elective: bool
    likes: int
    enrolled_count: int
    lessons_count: int
    duration_seconds: int

    @strawberry.field(description="Lessons with a video, in order (open to all)")
    async def lessons(self, info: Info) -> list[LessonType]:
        rows = await info.context.loaders.public_lessons_by_course.load(str(self.id))
        return [
            LessonType(
                id=strawberry.ID(str(lesson.id)),
                position=lesson.position,
                title=lesson.title,
                duration_seconds=lesson.duration_seconds,
                is_preview=lesson.is_preview,
            )
            for lesson in rows
        ]

    @strawberry.field(description="Enrolled students: personal data, admin only")
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        need_admin(info)
        rows = await info.context.loaders.enrollments_by_course.load(str(self.id))
        return [EnrollmentType.from_model(e) for e in rows]

    @staticmethod
    def from_view(view: dict[str, Any]) -> "CourseType":
        return CourseType(**view)


@strawberry.type
class StudentType:
    id: strawberry.ID
    name: str
    _email: strawberry.Private[str]

    @strawberry.field(description="Owner or admin; null with an error for anyone else")
    def email(self, info: Info) -> str | None:
        need_student_access(info, int(self.id))
        return self._email

    @strawberry.field(description="Owner or admin")
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        need_student_access(info, int(self.id))
        rows = await info.context.loaders.enrollments_by_student.load(int(self.id))
        return [EnrollmentType.from_model(e) for e in rows]

    @staticmethod
    def from_model(student: Student) -> "StudentType":
        return StudentType(id=strawberry.ID(str(student.id)), name=student.name, _email=student.email)


@strawberry.type
class NextLesson:
    id: strawberry.ID
    position: int
    title: str


@strawberry.type
class ProgressType:
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None
    next_lesson: NextLesson | None


@strawberry.type
class EnrollmentType:
    id: strawberry.ID
    created_at: datetime
    course_id: strawberry.ID
    student_id: strawberry.ID

    @strawberry.field
    async def course(self, info: Info) -> CourseType | None:
        view = await info.context.loaders.course.load(str(self.course_id))
        return CourseType.from_view(view) if view else None

    @strawberry.field(description="Lessons completed, total, percent and the next lesson (owner, admin)")
    async def progress(self, info: Info) -> ProgressType:
        need_student_access(info, int(self.student_id))
        view = await info.context.loaders.progress.load((int(self.student_id), str(self.course_id)))
        nxt = view["next_lesson"]
        return ProgressType(
            completed_lessons=view["completed_lessons"],
            total_lessons=view["total_lessons"],
            percent=view["percent"],
            next_lesson_id=strawberry.ID(str(view["next_lesson_id"])) if view["next_lesson_id"] else None,
            next_lesson=NextLesson(id=strawberry.ID(str(nxt[0])), position=nxt[1], title=nxt[2]) if nxt else None,
        )

    @strawberry.field
    async def student(self, info: Info) -> StudentType | None:
        need_student_access(info, int(self.student_id))
        student = await info.context.loaders.student.load(int(self.student_id))
        return StudentType.from_model(student) if student else None

    @staticmethod
    def from_model(e: Enrollment) -> "EnrollmentType":
        return EnrollmentType(
            id=strawberry.ID(str(e.id)),
            created_at=e.created_at,
            course_id=strawberry.ID(e.course_id),
            student_id=strawberry.ID(str(e.student_id)),
        )


@strawberry.type
class UserType:
    id: strawberry.ID
    email: str
    role: str
    student_id: strawberry.ID | None

    @strawberry.field
    async def student(self, info: Info) -> StudentType | None:
        if self.student_id is None:
            return None
        student = await info.context.loaders.student.load(int(self.student_id))
        return StudentType.from_model(student) if student else None


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class CancelPayload:
    ok: bool = False
    user_errors: list[UserError] = strawberry.field(default_factory=list)


# ------------------------------------------------------------------ root


@strawberry.type
class Query:
    @strawberry.field(description="The catalog (open to everyone)")
    async def courses(
        self,
        info: Info,
        level: str | None = None,
        is_elective: bool | None = None,
        sort: str = "title",
        limit: int = 20,
        offset: int = 0,
    ) -> list[CourseType]:
        check_limit(limit)
        if level is not None and level not in ("beginner", "intermediate", "advanced"):
            raise AccessError("level must be beginner, intermediate or advanced", "BAD_USER_INPUT")
        if sort not in services.COURSE_ORDER:
            raise AccessError("sort must be popular or title", "BAD_USER_INPUT")
        if offset < 0:
            raise AccessError("offset must not be negative", "BAD_USER_INPUT")
        items, _ = await services.list_courses(
            info.context.db, level=level, is_elective=is_elective, sort=sort, offset=offset, limit=limit
        )
        return [CourseType.from_view(v) for v in items]

    @strawberry.field
    async def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        view = await info.context.loaders.course.load(str(id))
        return CourseType.from_view(view) if view else None

    @strawberry.field(description="The signed-in user")
    async def me(self, info: Info) -> UserType:
        actor = need_signed_in(info)
        return UserType(
            id=strawberry.ID(str(actor.user_id)),
            email=actor.email,
            role=actor.role,
            student_id=strawberry.ID(str(actor.student_id)) if actor.student_id else None,
        )

    @strawberry.field(description="Admin only")
    async def students(self, info: Info, limit: int = 20, offset: int = 0) -> list[StudentType]:
        need_admin(info)
        check_limit(limit)
        rows = await services.list_students(info.context.db, info.context.actor, offset=max(offset, 0), limit=limit)
        return [StudentType.from_model(s) for s in rows]

    @strawberry.field(description="Owner or admin; someone else's is an access error")
    async def student(self, info: Info, id: strawberry.ID) -> StudentType | None:
        need_student_access(info, int(id))
        student = await info.context.loaders.student.load(int(id))
        return StudentType.from_model(student) if student else None

    @strawberry.field(description="Admin only")
    async def enrollments(self, info: Info, limit: int = 20, offset: int = 0) -> list[EnrollmentType]:
        need_admin(info)
        check_limit(limit)
        rows, _ = await services.list_enrollments(
            info.context.db, info.context.actor, offset=max(offset, 0), limit=limit
        )
        return [EnrollmentType.from_model(e) for e in rows]


@strawberry.type
class Mutation:
    @strawberry.mutation(description="The same rule as REST POST /enrollments")
    async def enroll(
        self, info: Info, course_id: strawberry.ID, student_id: strawberry.ID | None = None
    ) -> EnrollPayload:
        need_signed_in(info)
        try:
            sid = int(student_id) if student_id is not None else None
        except ValueError:
            return EnrollPayload(
                user_errors=[UserError(code="validation-error", message="Bad studentId", field="studentId")]
            )
        if sid is not None and not services.can_access_student(info.context.actor, sid):
            raise AccessError("You can only enroll yourself", "FORBIDDEN")
        try:
            enrollment = await services.enroll(
                info.context.db, info.context.actor, course_id=str(course_id), student_id=sid
            )
        except (Unauthorized, Forbidden) as exc:
            raise access_error(exc) from None
        except ServiceError as exc:
            return EnrollPayload(user_errors=[user_error(exc)])
        return EnrollPayload(enrollment=EnrollmentType.from_model(enrollment))

    @strawberry.mutation
    async def like_course(self, info: Info, course_id: strawberry.ID) -> LikePayload:
        need_signed_in(info)
        try:
            await services.like_course(info.context.db, info.context.actor, str(course_id))
            view = await services.get_course(info.context.db, str(course_id))
        except ServiceError as exc:
            return LikePayload(user_errors=[user_error(exc)])
        return LikePayload(course=CourseType.from_view(view))

    @strawberry.mutation(description="The same rule as REST DELETE /enrollments/{id}")
    async def cancel_enrollment(self, info: Info, id: strawberry.ID) -> CancelPayload:
        need_signed_in(info)
        try:
            await services.cancel_enrollment(info.context.db, info.context.actor, int(id))
        except (ValueError, Invalid):
            return CancelPayload(user_errors=[UserError(code="enrollment-not-found", message="No such enrollment")])
        except ServiceError as exc:
            return CancelPayload(user_errors=[user_error(exc)])
        return CancelPayload(ok=True)


def _should_mask(error: GraphQLError) -> bool:
    # validation errors and our own refusals are shown; anything else is masked
    original = error.original_error
    if original is None:
        return False
    return not isinstance(original, AccessError)


extensions: list = [
    lambda: QueryDepthLimiter(max_depth=5),
    lambda: MaxAliasesLimiter(max_alias_count=10),
    lambda: MaskErrors(should_mask_error=_should_mask, error_message="Unexpected error."),
]
if not settings.graphql_introspection:
    extensions.append(DisableIntrospection)


class CatalogSchema(strawberry.Schema):
    """One short log line per error instead of a traceback (SEC-12)."""

    def process_errors(self, errors: list[GraphQLError], execution_context: Any = None) -> None:
        context = getattr(execution_context, "context", None)
        actor = getattr(context, "actor", None)
        user = actor.user_id if actor else "-"
        for error in errors:
            original = error.original_error
            if original is None:
                log.info("graphql rejected user=%s reason=%s", user, error.message)
            elif isinstance(original, AccessError):
                log.warning(
                    "graphql refused user=%s code=%s path=%s", user, original.extensions.get("code"), error.path
                )
            else:
                log.error("graphql unexpected error user=%s kind=%s path=%s", user, type(original).__name__, error.path)


schema = CatalogSchema(query=Query, mutation=Mutation, extensions=extensions)

graphql_router = GraphQLRouter(
    schema,
    context_getter=get_context,
    graphql_ide="graphiql" if not settings.is_production else None,
)
