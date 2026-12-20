"""DataLoaders: one SQL query per kind of object per request, not one per row (N+1)."""

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.dataloader import DataLoader

from app.models import Course, Enrollment, Lesson, LessonProgress, Student
from app.services import LESSON_ORDER, course_columns, course_view, progress_view


@dataclass
class Loaders:
    course: DataLoader[str, dict[str, Any] | None]
    student: DataLoader[int, Student | None]
    enrollments_by_student: DataLoader[int, list[Enrollment]]
    enrollments_by_course: DataLoader[str, list[Enrollment]]
    public_lessons_by_course: DataLoader[str, list[Lesson]]
    progress: DataLoader[tuple[int, str], dict[str, Any]]


def make_loaders(db: AsyncSession) -> Loaders:
    async def load_courses(ids: list[str]) -> list[dict[str, Any] | None]:
        rows = (await db.execute(select(*course_columns()).where(Course.id.in_(ids)))).all()
        found = {row[0].id: course_view(*row) for row in rows}
        return [found.get(i) for i in ids]

    async def load_students(ids: list[int]) -> list[Student | None]:
        rows = await db.scalars(select(Student).where(Student.id.in_(ids)))
        found = {s.id: s for s in rows}
        return [found.get(i) for i in ids]

    async def load_by_student(ids: list[int]) -> list[list[Enrollment]]:
        rows = await db.scalars(
            select(Enrollment)
            .where(Enrollment.student_id.in_(ids))
            .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
        )
        grouped: dict[int, list[Enrollment]] = defaultdict(list)
        for e in rows:
            grouped[e.student_id].append(e)
        return [grouped.get(i, []) for i in ids]

    async def load_by_course(ids: list[str]) -> list[list[Enrollment]]:
        rows = await db.scalars(select(Enrollment).where(Enrollment.course_id.in_(ids)).order_by(Enrollment.id))
        grouped: dict[str, list[Enrollment]] = defaultdict(list)
        for e in rows:
            grouped[e.course_id].append(e)
        return [grouped.get(i, []) for i in ids]

    async def load_lessons(ids: list[str]) -> list[list[Lesson]]:
        # only lessons with a video: drafts do not exist outside the admin panel
        rows = await db.scalars(
            select(Lesson).where(Lesson.course_id.in_(ids), Lesson.video_key.is_not(None)).order_by(*LESSON_ORDER)
        )
        grouped: dict[str, list[Lesson]] = defaultdict(list)
        for lesson in rows:
            grouped[lesson.course_id].append(lesson)
        return [grouped.get(i, []) for i in ids]

    async def load_progress(keys: list[tuple[int, str]]) -> list[dict[str, Any]]:
        """(student, course) -> progress, in ONE query for all enrollments (API-05)."""
        students = {sid for sid, _ in keys}
        courses = {cid for _, cid in keys}
        rows = (
            await db.execute(
                select(Lesson.id, Lesson.position, Lesson.title, Lesson.course_id, LessonProgress.student_id)
                .outerjoin(
                    LessonProgress,
                    (LessonProgress.lesson_id == Lesson.id) & LessonProgress.student_id.in_(students),
                )
                .where(Lesson.course_id.in_(courses), Lesson.video_key.is_not(None))
                .order_by(Lesson.course_id, *LESSON_ORDER)
            )
        ).all()
        lessons: dict[str, dict[int, tuple[int, str]]] = defaultdict(dict)
        done: dict[tuple[int, str], set[int]] = defaultdict(set)
        for lesson_id, position, title, course_id, student_id in rows:
            lessons[course_id][lesson_id] = (position, title)
            if student_id is not None:
                done[(student_id, course_id)].add(lesson_id)
        out = []
        for sid, cid in keys:
            ordered = list(lessons.get(cid, {}).items())
            view = progress_view([(lid, pos) for lid, (pos, _) in ordered], done.get((sid, cid), set()))
            titles = {lid: (pos, title) for lid, (pos, title) in ordered}
            view["next_lesson"] = (
                (view["next_lesson_id"], *titles[view["next_lesson_id"]]) if view["next_lesson_id"] else None
            )
            out.append(view)
        return out

    return Loaders(
        course=DataLoader(load_fn=load_courses),
        student=DataLoader(load_fn=load_students),
        enrollments_by_student=DataLoader(load_fn=load_by_student),
        enrollments_by_course=DataLoader(load_fn=load_by_course),
        public_lessons_by_course=DataLoader(load_fn=load_lessons),
        progress=DataLoader(load_fn=load_progress),
    )
