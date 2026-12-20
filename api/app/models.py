"""ORM models. The schema itself is created only by Alembic migrations (API-03)."""

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

LEVELS = ("beginner", "intermediate", "advanced")
ROLES = ("student", "admin")
SLUG_PATTERN = "^[a-z0-9]+(-[a-z0-9]+)*$"


class Student(Base):
    __tablename__ = "students"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint("char_length(name) >= 2", name="name_length"),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16), default="student", server_default="student")
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), unique=True, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    student: Mapped[Student | None] = relationship(lazy="raise")

    __table_args__ = (
        CheckConstraint("role IN ('student', 'admin')", name="role_allowed"),
        CheckConstraint("email = lower(email)", name="email_lowercase"),
        # a student account must point to a student profile
        CheckConstraint("role <> 'student' OR student_id IS NOT NULL", name="student_has_profile"),
    )


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    credits: Mapped[int] = mapped_column(Integer)
    level: Mapped[str] = mapped_column(String(16), index=True)
    is_elective: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), index=True)
    likes: Mapped[int] = mapped_column(Integer, default=0, server_default="0", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(f"id ~ '{SLUG_PATTERN}'", name="id_slug"),
        CheckConstraint("char_length(title) BETWEEN 3 AND 120", name="title_length"),
        CheckConstraint("char_length(description) <= 2000", name="description_length"),
        CheckConstraint("credits > 0", name="credits_positive"),
        CheckConstraint("likes >= 0", name="likes_not_negative"),
        CheckConstraint("level IN ('beginner', 'intermediate', 'advanced')", name="level_allowed"),
        Index("ix_courses_title", "title"),
    )


class Enrollment(Base):
    __tablename__ = "enrollments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), index=True)
    # RESTRICT: a course with enrollments cannot be deleted (409 course-has-enrollments)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="RESTRICT"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("student_id", "course_id"),)


VIDEO_TYPES = ("mp4", "webm")


class Lesson(Base):
    """A video lesson. Without a video it is a draft that only admin sees (VID-01)."""

    __tablename__ = "lessons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"))
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="", server_default="")
    duration_seconds: Mapped[int] = mapped_column(Integer)
    is_preview: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # the file name on disk (<uuid>.mp4); never sent to a client
    video_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    video_type: Mapped[str | None] = mapped_column(String(8), nullable=True)
    video_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def has_video(self) -> bool:
        return self.video_key is not None

    __table_args__ = (
        CheckConstraint("position >= 1", name="position_positive"),
        CheckConstraint("char_length(title) BETWEEN 3 AND 120", name="title_length"),
        CheckConstraint("char_length(description) <= 2000", name="description_length"),
        CheckConstraint("duration_seconds BETWEEN 1 AND 21600", name="duration_range"),
        CheckConstraint("video_type IS NULL OR video_type IN ('mp4', 'webm')", name="video_type_allowed"),
        CheckConstraint("video_size IS NULL OR video_size > 0", name="video_size_positive"),
        # the three video fields are either all empty or all filled
        CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL)"
            " OR (video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name="video_all_or_nothing",
        ),
        UniqueConstraint("video_key"),
        # lessons of a course in order: position, then id
        Index("ix_lessons_course_id_position", "course_id", "position", "id"),
    )


class LessonProgress(Base):
    """A "completed" mark of one student on one lesson."""

    __tablename__ = "lesson_progress"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_lesson_progress_lesson_id", "lesson_id"),)


class Favorite(Base):
    """Extra feature "Favorites": one row per (student, course)."""

    __tablename__ = "favorites"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (Index("ix_favorites_course_id", "course_id"),)


class LessonPosition(Base):
    """Extra feature "Resume where you left off": the last second watched."""

    __tablename__ = "lesson_positions"

    student_id: Mapped[int] = mapped_column(ForeignKey("students.id", ondelete="CASCADE"), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("lessons.id", ondelete="CASCADE"), primary_key=True)
    position_seconds: Mapped[int] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        # the upper bound (the lesson's duration) lives in another table: checked in services.py
        CheckConstraint("position_seconds >= 0", name="position_not_negative"),
        Index("ix_lesson_positions_lesson_id", "lesson_id"),
    )


class CourseEmbedding(Base):
    """AI-05: one vector per course, built from title, description and level.

    The column has no fixed dimension: EMBEDDING_DIMENSIONS decides it, and `model`
    records "<model>:<dimensions>", so a change of model or dimension makes every
    row outdated and reindex.py rebuilds it.
    """

    __tablename__ = "course_embeddings"

    course_id: Mapped[str] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True)
    model: Mapped[str] = mapped_column(String(120))
    content_hash: Mapped[str] = mapped_column(String(64))
    embedding: Mapped[list[float]] = mapped_column(Vector())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
