"""Application rules (API-04).

REST routers and GraphQL resolvers call these functions instead of repeating
checks. Nothing here knows about HTTP: functions take a database session, the
caller (Actor or None) and plain values, and raise errors from errors.py.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import realtime, storage
from app.config import settings
from app.deps import Actor
from app.errors import (
    Conflict,
    Forbidden,
    Invalid,
    NotFound,
    RateLimited,
    TooLarge,
    Unauthorized,
    UnsupportedType,
)
from app.models import Course, Enrollment, Favorite, Lesson, LessonPosition, LessonProgress, Student, User
from app.ratelimit import login_failures
from app.security import create_access_token, hash_password, verify_password

log = logging.getLogger("catalog")

# allowlist: user input never becomes SQL text (SEC-04)
COURSE_ORDER = {
    "popular": (Course.likes.desc(), Course.id),
    "title": (Course.title, Course.id),
}


def _constraint(exc: IntegrityError) -> str:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", "") or ""


# ---------------------------------------------------------------- permissions


def require_admin(actor: Actor | None) -> Actor:
    if actor is None:
        raise Unauthorized()
    if not actor.is_admin:
        raise Forbidden("Only an administrator can do this")
    return actor


def require_signed_in(actor: Actor | None) -> Actor:
    if actor is None:
        raise Unauthorized()
    return actor


def can_access_student(actor: Actor | None, student_id: int) -> bool:
    """The one rule for "owner, admin" (table 5.1): REST and GraphQL both use it."""
    if actor is None:
        return False
    return actor.is_admin or actor.student_id == student_id


# ---------------------------------------------------------------- accounts


@dataclass
class Account:
    user: User
    student: Student | None


def account_view(account: Account) -> dict[str, Any]:
    return {
        "id": account.user.id,
        "email": account.user.email,
        "role": account.user.role,
        "student_id": account.user.student_id,
        "name": account.student.name if account.student else None,
    }


async def get_account(db: AsyncSession, actor: Actor) -> Account:
    user = await db.get(User, actor.user_id)
    if user is None:
        raise Unauthorized()
    student = await db.get(Student, user.student_id) if user.student_id else None
    return Account(user=user, student=student)


async def register(db: AsyncSession, *, email: str, name: str, password: str) -> Account:
    """Creates a student profile and a user in one transaction (FR-03)."""
    taken = await db.scalar(select(func.count()).select_from(User).where(User.email == email)) or await db.scalar(
        select(func.count()).select_from(Student).where(Student.email == email)
    )
    if taken:
        raise Conflict("email-taken", "This e-mail is already registered")

    student = Student(name=name, email=email)
    user = User(email=email, password_hash=hash_password(password), role="student", student=student)
    db.add_all([student, user])
    try:
        await db.commit()  # both rows or neither: no orphan profile
    except IntegrityError as exc:
        await db.rollback()
        if _constraint(exc) in {"users_email_key", "students_email_key"}:
            raise Conflict("email-taken", "This e-mail is already registered") from None
        raise
    log.info("registered user=%s", user.id)
    return Account(user=user, student=student)


async def login(db: AsyncSession, *, email: str, password: str) -> tuple[str, int]:
    email = email.strip().lower()
    wait = login_failures.retry_after(email)
    if wait is not None:
        log.warning("login blocked email=%s retry_after=%s", email, wait)
        raise RateLimited(wait, "Too many failed sign-in attempts, try again later")

    user = await db.scalar(select(User).where(User.email == email))
    # the same check (and the same time) whether or not the e-mail exists
    ok = verify_password(password, user.password_hash if user else None)
    if not ok or user is None:
        login_failures.hit(email)
        log.warning("login failed email=%s", email)
        raise Unauthorized("Wrong e-mail or password")

    login_failures.reset(email)
    log.info("login ok user=%s", user.id)
    return create_access_token(user.id, user.role)


# ---------------------------------------------------------------- courses


def enrolled_count_column():
    # an aggregate inside the same statement, not a query per course (API-05)
    return (
        select(func.count(Enrollment.id))
        .where(Enrollment.course_id == Course.id)
        .correlate(Course)
        .scalar_subquery()
        .label("enrolled_count")
    )


def lessons_count_column():
    # only lessons with a video count: a draft does not exist for students
    return (
        select(func.count(Lesson.id))
        .where(Lesson.course_id == Course.id, Lesson.video_key.is_not(None))
        .correlate(Course)
        .scalar_subquery()
        .label("lessons_count")
    )


def duration_column():
    return (
        select(func.coalesce(func.sum(Lesson.duration_seconds), 0))
        .where(Lesson.course_id == Course.id, Lesson.video_key.is_not(None))
        .correlate(Course)
        .scalar_subquery()
        .label("duration_seconds")
    )


def course_columns() -> tuple:
    """Course plus its counters, all in one SQL statement (API-05)."""
    return (Course, enrolled_count_column(), lessons_count_column(), duration_column())


async def enrolled_count(db: AsyncSession, course_id: str) -> int:
    return await db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course_id)) or 0


def course_view(course: Course, enrolled_count: int, lessons_count: int, duration: int) -> dict[str, Any]:
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "credits": course.credits,
        "level": course.level,
        "is_elective": course.is_elective,
        "likes": course.likes,
        "enrolled_count": enrolled_count,
        "lessons_count": lessons_count,
        "duration_seconds": duration,
    }


def _filtered(stmt: Select, level: str | None, is_elective: bool | None) -> Select:
    if level is not None:
        stmt = stmt.where(Course.level == level)
    if is_elective is not None:
        stmt = stmt.where(Course.is_elective.is_(is_elective))
    return stmt


async def list_courses(
    db: AsyncSession,
    *,
    level: str | None = None,
    is_elective: bool | None = None,
    sort: str = "title",
    offset: int = 0,
    limit: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    total = await db.scalar(_filtered(select(func.count(Course.id)), level, is_elective)) or 0
    stmt = _filtered(select(*course_columns()), level, is_elective)
    stmt = stmt.order_by(*COURSE_ORDER[sort]).offset(offset).limit(limit)
    rows = (await db.execute(stmt)).all()
    return [course_view(*row) for row in rows], total


async def get_course(db: AsyncSession, course_id: str) -> dict[str, Any]:
    row = (await db.execute(select(*course_columns()).where(Course.id == course_id))).first()
    if row is None:
        raise NotFound("course-not-found", f"Course {course_id!r} does not exist")
    return course_view(*row)


async def like_course(db: AsyncSession, actor: Actor | None, course_id: str) -> dict[str, Any]:
    require_signed_in(actor)
    # one atomic UPDATE: two likes at the same moment both count
    likes = await db.scalar(
        update(Course).where(Course.id == course_id).values(likes=Course.likes + 1).returning(Course.likes)
    )
    if likes is None:
        await db.rollback()
        raise NotFound("course-not-found", f"Course {course_id!r} does not exist")
    await db.commit()
    await realtime.publish("course.liked", courseId=course_id, likes=likes)
    return {"id": course_id, "likes": likes}


async def create_course(db: AsyncSession, actor: Actor | None, data: dict[str, Any]) -> dict[str, Any]:
    require_admin(actor)
    course = Course(**data, likes=0)
    db.add(course)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if _constraint(exc) == "courses_pkey":
            raise Conflict("course-id-taken", f"A course with id {data['id']!r} already exists") from None
        raise
    return course_view(course, 0, 0, 0)


async def update_course(db: AsyncSession, actor: Actor | None, course_id: str, data: dict[str, Any]) -> dict[str, Any]:
    require_admin(actor)
    course = await db.get(Course, course_id)
    if course is None:
        raise NotFound("course-not-found", f"Course {course_id!r} does not exist")
    for key, value in data.items():
        setattr(course, key, value)
    await db.commit()
    await realtime.publish("course.updated", courseId=course_id)
    return await get_course(db, course_id)


async def delete_course(db: AsyncSession, actor: Actor | None, course_id: str) -> None:
    """Deletes a course without enrollments, its lessons (CASCADE) and their files."""
    require_admin(actor)
    keys = list(
        await db.scalars(select(Lesson.video_key).where(Lesson.course_id == course_id, Lesson.video_key.is_not(None)))
    )
    try:
        result = await db.execute(delete(Course).where(Course.id == course_id))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if _constraint(exc) == "enrollments_course_id_fkey":
            raise Conflict("course-has-enrollments", "The course has enrollments and cannot be deleted") from None
        raise
    if result.rowcount == 0:
        raise NotFound("course-not-found", f"Course {course_id!r} does not exist")
    for key in keys:  # only after the commit: a failed delete keeps the files
        storage.delete_file(key)
    await realtime.publish("course.deleted", courseId=course_id)


async def course_stats(db: AsyncSession) -> dict[str, Any]:
    by_level_rows = (await db.execute(select(Course.level, func.count(Course.id)).group_by(Course.level))).all()
    totals = (
        await db.execute(
            select(
                func.count(Course.id),
                func.count(Course.id).filter(Course.is_elective.is_(True)),
                func.coalesce(func.sum(Course.likes), 0),
                select(func.count(Enrollment.id)).scalar_subquery(),
            )
        )
    ).one()
    by_level = {level: 0 for level in ("beginner", "intermediate", "advanced")}
    by_level.update({level: count for level, count in by_level_rows})
    return {
        "total_courses": totals[0],
        "electives": totals[1],
        "by_level": by_level,
        "total_likes": totals[2],
        "total_enrollments": totals[3],
    }


# ---------------------------------------------------------------- students


async def get_student(db: AsyncSession, actor: Actor | None, student_id: int) -> Student:
    require_signed_in(actor)
    # someone else's profile looks exactly like a missing one (404, see ARCHITECTURE.md)
    if not can_access_student(actor, student_id):
        raise NotFound("student-not-found", f"Student {student_id} does not exist")
    student = await db.get(Student, student_id)
    if student is None:
        raise NotFound("student-not-found", f"Student {student_id} does not exist")
    return student


async def create_student(db: AsyncSession, actor: Actor | None, *, name: str, email: str) -> Student:
    require_admin(actor)
    student = Student(name=name, email=email)
    db.add(student)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if _constraint(exc) == "students_email_key":
            raise Conflict("email-taken", "This e-mail is already used by another student") from None
        raise
    return student


async def student_enrollments(
    db: AsyncSession, actor: Actor | None, student_id: int
) -> list[tuple[Enrollment, dict[str, Any]]]:
    await get_student(db, actor, student_id)
    rows = (
        await db.execute(
            select(Enrollment, *course_columns())
            .join(Course, Course.id == Enrollment.course_id)
            .where(Enrollment.student_id == student_id)
            .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
        )
    ).all()
    return [(row[0], course_view(*row[1:])) for row in rows]


# ---------------------------------------------------------------- enrollments


async def enroll(db: AsyncSession, actor: Actor | None, *, course_id: str, student_id: int | None) -> Enrollment:
    actor = require_signed_in(actor)
    if student_id is None:
        if actor.student_id is None:
            raise Invalid("student-required", "An administrator must give studentId", "studentId")
        student_id = actor.student_id
    if not can_access_student(actor, student_id):
        raise NotFound("student-not-found", f"Student {student_id} does not exist")

    enrollment = Enrollment(student_id=student_id, course_id=course_id)
    db.add(enrollment)
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        name = _constraint(exc)
        # the same foreign key that gives 409 on course deletion gives 404 here
        if name == "enrollments_course_id_fkey":
            raise NotFound("course-not-found", f"Course {course_id!r} does not exist") from None
        if name == "enrollments_student_id_fkey":
            raise NotFound("student-not-found", f"Student {student_id} does not exist") from None
        if name == "enrollments_student_id_course_id_key":
            raise Conflict("already-enrolled", "The student is already enrolled in this course") from None
        raise
    await realtime.publish("enrollment.created", courseId=course_id, enrolled=await enrolled_count(db, course_id))
    return enrollment


async def cancel_enrollment(db: AsyncSession, actor: Actor | None, enrollment_id: int) -> str:
    """Deletes an enrollment; returns the course id (for the live counters later)."""
    require_signed_in(actor)
    enrollment = await db.get(Enrollment, enrollment_id)
    if enrollment is None or not can_access_student(actor, enrollment.student_id):
        raise NotFound("enrollment-not-found", f"Enrollment {enrollment_id} does not exist")
    course_id = enrollment.course_id
    await db.delete(enrollment)
    await db.commit()
    await realtime.publish("enrollment.deleted", courseId=course_id, enrolled=await enrolled_count(db, course_id))
    return course_id


async def list_enrollments(
    db: AsyncSession, actor: Actor | None, *, offset: int = 0, limit: int = 20
) -> tuple[list[Enrollment], int]:
    require_admin(actor)
    total = await db.scalar(select(func.count(Enrollment.id))) or 0
    rows = (await db.scalars(select(Enrollment).order_by(Enrollment.id).offset(offset).limit(limit))).all()
    return list(rows), total


async def list_students(db: AsyncSession, actor: Actor | None, *, offset: int = 0, limit: int = 20) -> list[Student]:
    require_admin(actor)
    rows = await db.scalars(select(Student).order_by(Student.id).offset(offset).limit(limit))
    return list(rows)


# ---------------------------------------------------------------- lessons

LESSON_ORDER = (Lesson.position, Lesson.id)


def public_lesson_view(lesson: Lesson) -> dict[str, Any]:
    """What a guest and a student see in a lesson list (table 5.1)."""
    return {
        "id": lesson.id,
        "position": lesson.position,
        "title": lesson.title,
        "duration_seconds": lesson.duration_seconds,
        "is_preview": lesson.is_preview,
    }


def admin_lesson_view(lesson: Lesson) -> dict[str, Any]:
    """Everything except the file name on disk."""
    return public_lesson_view(lesson) | {
        "course_id": lesson.course_id,
        "description": lesson.description,
        "has_video": lesson.has_video,
        "video_type": lesson.video_type,
        "video_size": lesson.video_size,
    }


async def _course_exists(db: AsyncSession, course_id: str) -> None:
    if await db.scalar(select(Course.id).where(Course.id == course_id)) is None:
        raise NotFound("course-not-found", f"Course {course_id!r} does not exist")


async def list_lessons(db: AsyncSession, actor: Actor | None, course_id: str) -> list[dict[str, Any]]:
    await _course_exists(db, course_id)
    stmt = select(Lesson).where(Lesson.course_id == course_id).order_by(*LESSON_ORDER)
    if actor is not None and actor.is_admin:
        return [admin_lesson_view(lesson) for lesson in await db.scalars(stmt)]
    stmt = stmt.where(Lesson.video_key.is_not(None))
    return [public_lesson_view(lesson) for lesson in await db.scalars(stmt)]


async def is_enrolled(db: AsyncSession, actor: Actor, course_id: str) -> bool:
    if actor.student_id is None:
        return False
    found = await db.scalar(
        select(Enrollment.id).where(Enrollment.student_id == actor.student_id, Enrollment.course_id == course_id)
    )
    return found is not None


async def _visible_lesson(db: AsyncSession, actor: Actor | None, lesson_id: int) -> Lesson:
    """A lesson the caller may know about: drafts exist only for admin."""
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or (lesson.video_key is None and not (actor and actor.is_admin)):
        raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
    return lesson


async def lesson_for_viewing(db: AsyncSession, actor: Actor | None, lesson_id: int) -> Lesson:
    """GET /lessons/{id} and its video: admin, an enrolled student, or anyone signed in for a preview."""
    actor = require_signed_in(actor)
    lesson = await _visible_lesson(db, actor, lesson_id)
    if actor.is_admin or lesson.is_preview or await is_enrolled(db, actor, lesson.course_id):
        return lesson
    raise Forbidden("Enroll in the course to open this lesson")


async def get_lesson(db: AsyncSession, actor: Actor | None, lesson_id: int) -> dict[str, Any]:
    lesson = await lesson_for_viewing(db, actor, lesson_id)
    view = admin_lesson_view(lesson)
    if not (actor and actor.is_admin):
        view.pop("video_type")
        view.pop("video_size")
    if actor and actor.student_id is not None:
        # only the owner's own position, never someone else's (FX "Resume")
        view["position_seconds"] = (
            await db.scalar(
                select(LessonPosition.position_seconds).where(
                    LessonPosition.student_id == actor.student_id, LessonPosition.lesson_id == lesson_id
                )
            )
            or 0
        )
    return view


async def create_lesson(db: AsyncSession, actor: Actor | None, course_id: str, data: dict[str, Any]) -> dict[str, Any]:
    require_admin(actor)
    await _course_exists(db, course_id)
    if data.get("position") is None:
        # not set: the lesson goes last
        last = await db.scalar(select(func.max(Lesson.position)).where(Lesson.course_id == course_id))
        data["position"] = (last or 0) + 1
    lesson = Lesson(course_id=course_id, **data)
    db.add(lesson)
    await db.commit()
    return admin_lesson_view(lesson)


async def update_lesson(db: AsyncSession, actor: Actor | None, lesson_id: int, data: dict[str, Any]) -> dict[str, Any]:
    require_admin(actor)
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
    for key, value in data.items():
        if key == "position" and value is None:
            continue  # keep the current place
        setattr(lesson, key, value)
    await db.commit()
    return admin_lesson_view(lesson)


async def delete_lesson(db: AsyncSession, actor: Actor | None, lesson_id: int) -> None:
    """Deletes the lesson, its progress marks (CASCADE) and its file."""
    require_admin(actor)
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
    key = lesson.video_key
    await db.delete(lesson)
    await db.commit()
    storage.delete_file(key)


async def upload_video(
    db: AsyncSession,
    actor: Actor | None,
    lesson_id: int,
    chunks: AsyncIterator[bytes],
    declared_length: int | None,
) -> dict[str, Any]:
    """Stores a new video for a lesson; the old file is removed only after the commit."""
    actor = require_admin(actor)  # before a single byte of the body is read (SEC-14)
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
    limit = settings.max_video_bytes
    too_large = TooLarge("video-too-large", f"The video is larger than {settings.max_video_mb} MB")
    if declared_length is not None and declared_length > limit:
        raise too_large
    # end the read transaction: the upload can take a while
    await db.commit()
    try:
        stored = await storage.save_stream(chunks, limit)
    except storage.VideoTooLarge:
        raise too_large from None
    except storage.UnsupportedVideo:
        raise UnsupportedType("unsupported-video-type", "Only MP4 and WebM videos can be uploaded") from None

    lesson = await db.get(Lesson, lesson_id)
    old_key = lesson.video_key if lesson else None
    try:
        if lesson is None:
            raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
        lesson.video_key, lesson.video_type, lesson.video_size = stored.key, stored.type, stored.size
        await db.commit()
    except BaseException:
        await db.rollback()
        storage.delete_file(stored.key)  # no orphan files
        raise
    storage.delete_file(old_key)
    log.info("video uploaded lesson=%s type=%s size=%s user=%s", lesson_id, stored.type, stored.size, actor.user_id)
    return admin_lesson_view(lesson)


# ---------------------------------------------------------------- video delivery


async def video_for_viewing(db: AsyncSession, actor: Actor | None, lesson_id: int) -> Lesson:
    """The same access as GET /lessons/{id}; then the file must exist (VID-04)."""
    lesson = await lesson_for_viewing(db, actor, lesson_id)
    if lesson.video_key is None:
        raise NotFound("video-not-found", "This lesson has no video yet")
    if not storage.path_for(lesson.video_key).is_file():
        # the DB row is alive but the file is gone: a 404 and a log line, not a 500
        log.error("video file missing on disk lesson=%s", lesson.id)
        raise NotFound("video-not-found", "The video file is not available")
    return lesson


# ---------------------------------------------------------------- progress


def progress_view(lessons: list[tuple[int, int]], done: set[int]) -> dict[str, Any]:
    """lessons: (id, position) of the lessons WITH video, in order; done: completed ids."""
    total = len(lessons)
    completed_ids = [lesson_id for lesson_id, _ in lessons if lesson_id in done]
    next_id = next((lesson_id for lesson_id, _ in lessons if lesson_id not in done), None)
    return {
        "completed_lesson_ids": completed_ids,
        "completed_lessons": len(completed_ids),
        "total_lessons": total,
        "percent": (len(completed_ids) * 100) // total if total else 0,
        "next_lesson_id": next_id,  # the first lesson not completed yet; null when all are done
    }


async def course_progress(db: AsyncSession, actor: Actor | None, course_id: str) -> dict[str, Any]:
    actor = require_signed_in(actor)
    await _course_exists(db, course_id)
    if actor.student_id is None or not await is_enrolled(db, actor, course_id):
        return {
            "completed_lesson_ids": [],
            "completed_lessons": 0,
            "total_lessons": 0,
            "percent": 0,
            "next_lesson_id": None,
        }
    rows = (
        await db.execute(
            select(Lesson.id, Lesson.position, LessonProgress.student_id)
            .outerjoin(
                LessonProgress,
                (LessonProgress.lesson_id == Lesson.id) & (LessonProgress.student_id == actor.student_id),
            )
            .where(Lesson.course_id == course_id, Lesson.video_key.is_not(None))
            .order_by(*LESSON_ORDER)
        )
    ).all()
    lessons = [(lesson_id, position) for lesson_id, position, _ in rows]
    done = {lesson_id for lesson_id, _, student in rows if student is not None}
    return progress_view(lessons, done)


async def set_progress(db: AsyncSession, actor: Actor | None, lesson_id: int, completed: bool) -> dict[str, Any]:
    """Only an enrolled student marks a lesson (admin and strangers get 403, VID-05)."""
    actor = require_signed_in(actor)
    lesson = await _visible_lesson(db, actor, lesson_id)
    if lesson.video_key is None:  # a draft does not exist for marking, even for admin
        raise NotFound("lesson-not-found", f"Lesson {lesson_id} does not exist")
    if actor.is_admin or not await is_enrolled(db, actor, lesson.course_id):
        raise Forbidden("Only a student enrolled in the course can mark lessons")
    if completed:
        # ON CONFLICT DO NOTHING: a repeated mark is not a duplicate and not a 500
        await db.execute(
            pg_insert(LessonProgress).values(student_id=actor.student_id, lesson_id=lesson_id).on_conflict_do_nothing()
        )
    else:
        await db.execute(
            delete(LessonProgress).where(
                LessonProgress.student_id == actor.student_id, LessonProgress.lesson_id == lesson_id
            )
        )
    await db.commit()
    return await course_progress(db, actor, lesson.course_id)


# ---------------------------------------------------------------- extra feature: favorites


def _student_only(actor: Actor | None) -> Actor:
    actor = require_signed_in(actor)
    if actor.student_id is None:
        raise Forbidden("Only student accounts can do this")
    return actor


async def add_favorite(db: AsyncSession, actor: Actor | None, course_id: str) -> None:
    actor = _student_only(actor)
    await _course_exists(db, course_id)
    await db.execute(
        pg_insert(Favorite).values(student_id=actor.student_id, course_id=course_id).on_conflict_do_nothing()
    )
    await db.commit()


async def remove_favorite(db: AsyncSession, actor: Actor | None, course_id: str) -> None:
    actor = _student_only(actor)
    result = await db.execute(
        delete(Favorite).where(Favorite.student_id == actor.student_id, Favorite.course_id == course_id)
    )
    await db.commit()
    if result.rowcount == 0:
        raise NotFound("favorite-not-found", "This course is not in your favorites")


async def my_favorites(db: AsyncSession, actor: Actor | None) -> list[dict[str, Any]]:
    """Only the signed-in student's own list: there is no way to ask for someone else's."""
    actor = require_signed_in(actor)
    if actor.student_id is None:
        return []
    rows = (
        await db.execute(
            select(*course_columns())
            .join(Favorite, Favorite.course_id == Course.id)
            .where(Favorite.student_id == actor.student_id)
            .order_by(Favorite.created_at.desc(), Course.id)
        )
    ).all()
    return [course_view(*row) for row in rows]


# ---------------------------------------------------------------- extra feature: resume position


async def save_position(db: AsyncSession, actor: Actor | None, lesson_id: int, seconds: int) -> None:
    """The player reports where it stopped; the same access as watching the lesson."""
    actor = _student_only(actor)
    lesson = await lesson_for_viewing(db, actor, lesson_id)
    if seconds > lesson.duration_seconds:
        raise Invalid("position-out-of-range", "The position is past the end of the lesson", "positionSeconds")
    stmt = pg_insert(LessonPosition).values(student_id=actor.student_id, lesson_id=lesson_id, position_seconds=seconds)
    await db.execute(
        stmt.on_conflict_do_update(
            index_elements=["student_id", "lesson_id"],
            set_={"position_seconds": seconds, "updated_at": func.now()},
        )
    )
    await db.commit()
