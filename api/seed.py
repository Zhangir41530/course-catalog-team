"""Demo data (FR-08). Safe to run on every start: nothing is duplicated.

In development: 12 courses, 8 students, an administrator and 3 student
accounts with enrollments. In production (ENV=production) only the
administrator from ADMIN_EMAIL / ADMIN_PASSWORD is created (SEC-11).
"""

import asyncio
import shutil
import sys
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app import storage
from app.config import settings
from app.db import SessionLocal, engine
from app.models import Course, Enrollment, Lesson, LessonProgress, Student, User
from app.security import PASSWORD_MAX, PASSWORD_MIN, hash_password

COURSES = [
    # id, title, level, credits, elective, description
    (
        "html-css-basics",
        "HTML and CSS from Zero",
        "beginner",
        3,
        False,
        "Semantic markup, the box model, flexbox and grid. You build a small responsive site.",
    ),
    (
        "javascript-core",
        "JavaScript Core",
        "beginner",
        4,
        False,
        "Values, functions, closures, arrays and objects, modules, promises and async/await.",
    ),
    (
        "typescript-practice",
        "TypeScript in Practice",
        "intermediate",
        3,
        False,
        "Types for real code: unions, generics, narrowing and strict mode in a team project.",
    ),
    (
        "react-interfaces",
        "Building Interfaces with React",
        "intermediate",
        4,
        False,
        "Components, props and state, effects, forms and lists. Server and client components.",
    ),
    (
        "nextjs-fullstack",
        "Full-Stack Next.js",
        "advanced",
        5,
        False,
        "App Router, Server Actions, Route Handlers, caching and sessions with httpOnly cookies.",
    ),
    (
        "python-for-web",
        "Python for Web Developers",
        "beginner",
        3,
        False,
        "The language from the ground up, with the standard library and virtual environments.",
    ),
    (
        "fastapi-services",
        "API Services with FastAPI",
        "intermediate",
        4,
        False,
        "Routes, Pydantic models, dependencies, errors in Problem Details and OpenAPI docs.",
    ),
    (
        "sql-postgres",
        "SQL and PostgreSQL",
        "intermediate",
        4,
        False,
        "Queries, joins, aggregates, indexes, constraints and transactions in PostgreSQL.",
    ),
    (
        "web-security",
        "Web Application Security",
        "advanced",
        3,
        True,
        "The OWASP Top 10 in practice: injection, XSS, CSRF, access control and secrets.",
    ),
    (
        "devops-docker",
        "Docker and Delivery",
        "intermediate",
        3,
        True,
        "Images, multi-stage builds, Compose, volumes, health checks and CI on GitHub Actions.",
    ),
    (
        "ui-design-basics",
        "UI Design Basics",
        "beginner",
        2,
        True,
        "Layout, typography, color and accessibility for developers who design their own screens.",
    ),
    (
        "ml-intro",
        "Introduction to Machine Learning",
        "advanced",
        5,
        True,
        "Data, features, training and evaluation; embeddings and how semantic search works.",
    ),
]

STUDENTS = [
    # name, email
    ("Aruzhan Bekova", "aruzhan@studium.test"),
    ("Daniyar Sadykov", "daniyar@studium.test"),
    ("Madina Omarova", "madina@studium.test"),
    ("Timur Akhmetov", "timur@studium.test"),
    ("Zarina Nurlanova", "zarina@studium.test"),
    ("Yerlan Kassymov", "yerlan@studium.test"),
    ("Dana Serikova", "dana@studium.test"),
    ("Askar Zhumabayev", "askar@studium.test"),
]

# The first three students get accounts. Demo passwords are documented in
# README.md and work only in development (they are never created in production).
DEMO_ADMIN = ("admin@studium.test", "studium-admin-demo-pass")
DEMO_ACCOUNTS = {
    "aruzhan@studium.test": "aruzhan-demo-password",
    "daniyar@studium.test": "daniyar-demo-password",
    "madina@studium.test": "madina-demo-password",
}

ENROLLMENTS = [
    ("aruzhan@studium.test", "javascript-core"),
    ("aruzhan@studium.test", "react-interfaces"),
    ("aruzhan@studium.test", "web-security"),
    ("daniyar@studium.test", "python-for-web"),
    ("daniyar@studium.test", "fastapi-services"),
    ("timur@studium.test", "html-css-basics"),
    ("zarina@studium.test", "sql-postgres"),
]


# FR-08: four courses with 3-5 video lessons each; the first lesson of each is a preview.
# Every demo lesson uses a copy of seed/sample.mp4 (a 5-second test clip).
LESSONS = {
    "javascript-core": [
        ("Welcome and setup", 240, "What the course covers and how to set up Node.js and VS Code."),
        ("Values and types", 540, "Numbers, strings, booleans, null and undefined; typeof."),
        ("Functions and closures", 660, "Declarations, arrow functions, scope and closures."),
        ("Arrays and objects", 600, "Creating, reading and changing collections; spread."),
        ("Promises and async/await", 720, "Waiting for the network without blocking the page."),
    ],
    "react-interfaces": [
        ("Why components", 300, "Splitting a page into small pieces with props."),
        ("State and events", 600, "useState, event handlers and re-rendering."),
        ("Lists and keys", 480, "Rendering arrays and why keys matter."),
        ("Forms", 660, "Controlled inputs, validation and submit."),
    ],
    "python-for-web": [
        ("Installing Python", 300, "Python 3.13, the terminal and a virtual environment."),
        ("Variables and control flow", 540, "if, for, while and functions."),
        ("Working with files and JSON", 600, "Reading and writing data with the standard library."),
    ],
    "fastapi-services": [
        ("Your first endpoint", 360, "A route, a response model and the /docs page."),
        ("Pydantic models", 600, "Validation, aliases and error messages."),
        ("Dependencies", 540, "Database sessions and the current user as dependencies."),
        ("Errors as Problem Details", 480, "One error format for every route."),
    ],
}

# Aruzhan is enrolled in javascript-core and has finished two of its five lessons.
PROGRESS = {("aruzhan@studium.test", "javascript-core"): 2}

SAMPLE = Path(__file__).parent / "seed" / "sample.mp4"
DEMO_NAMESPACE = uuid.UUID("6f1d3c52-8a0b-4b7e-9d2f-3c1a5e7b9d00")


def demo_key(course_id: str, position: int) -> str:
    # a UUID name like any upload, but the same on every start: nothing is duplicated
    return f"{uuid.uuid5(DEMO_NAMESPACE, f'{course_id}/{position}').hex}.mp4"


async def seed_lessons(db, ids: dict[str, int]) -> None:
    size = SAMPLE.stat().st_size
    directory = storage.video_dir()
    for course_id, lessons in LESSONS.items():
        existing = set(await db.scalars(select(Lesson.title).where(Lesson.course_id == course_id)))
        for position, (title, duration, description) in enumerate(lessons, start=1):
            key = demo_key(course_id, position)
            target = directory / key
            if not target.exists():
                shutil.copyfile(SAMPLE, target)
            if title in existing:
                continue
            db.add(
                Lesson(
                    course_id=course_id,
                    position=position,
                    title=title,
                    description=description,
                    duration_seconds=duration,
                    is_preview=position == 1,
                    video_key=key,
                    video_type="mp4",
                    video_size=size,
                )
            )
    await db.flush()
    for (email, course_id), done in PROGRESS.items():
        first = await db.scalars(
            select(Lesson.id).where(Lesson.course_id == course_id).order_by(Lesson.position, Lesson.id).limit(done)
        )
        rows = [{"student_id": ids[email], "lesson_id": lesson_id} for lesson_id in first]
        if rows:
            await db.execute(insert(LessonProgress).values(rows).on_conflict_do_nothing())


async def upsert_user(db, email: str, password: str, role: str, student_id: int | None) -> None:
    exists = await db.scalar(select(User.id).where(User.email == email))
    if exists:
        return
    db.add(User(email=email, password_hash=hash_password(password), role=role, student_id=student_id))
    await db.flush()


async def seed_development(db) -> None:
    await db.execute(
        insert(Course)
        .values(
            [
                {"id": cid, "title": t, "level": lvl, "credits": cr, "is_elective": el, "description": d}
                for cid, t, lvl, cr, el, d in COURSES
            ]
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await db.execute(
        insert(Student)
        .values([{"name": n, "email": e} for n, e in STUDENTS])
        .on_conflict_do_nothing(index_elements=["email"])
    )
    ids = {e: i for i, e in (await db.execute(select(Student.id, Student.email))).all()}

    await upsert_user(db, DEMO_ADMIN[0], DEMO_ADMIN[1], "admin", None)
    for email, password in DEMO_ACCOUNTS.items():
        await upsert_user(db, email, password, "student", ids[email])

    await db.execute(
        insert(Enrollment)
        .values([{"student_id": ids[e], "course_id": c} for e, c in ENROLLMENTS])
        .on_conflict_do_nothing(index_elements=["student_id", "course_id"])
    )
    await seed_lessons(db, ids)


async def seed_production(db) -> None:
    email, password = settings.admin_email, settings.admin_password
    if not email or not password:
        print("seed: ADMIN_EMAIL and ADMIN_PASSWORD are required in production", file=sys.stderr)
        raise SystemExit(1)
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        print(f"seed: ADMIN_PASSWORD must be {PASSWORD_MIN}-{PASSWORD_MAX} characters", file=sys.stderr)
        raise SystemExit(1)
    await upsert_user(db, email, password, "admin", None)


async def main() -> None:
    async with SessionLocal() as db:
        if settings.is_production:
            await seed_production(db)
        else:
            await seed_development(db)
        await db.commit()
    await engine.dispose()
    print(f"seed: done ({settings.env})")


if __name__ == "__main__":
    asyncio.run(main())
