"""lessons and lesson progress (VID-01)

A lesson without a video is a draft; the three video columns are all set or all empty.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-20 09:08:42.282655
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "lessons",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.String(length=64), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("is_preview", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("video_key", sa.String(length=64), nullable=True),
        sa.Column("video_type", sa.String(length=8), nullable=True),
        sa.Column("video_size", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "video_type IS NULL OR video_type IN ('mp4', 'webm')", name=op.f("lessons_video_type_allowed_check")
        ),
        sa.CheckConstraint(
            "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR (video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL)",
            name=op.f("lessons_video_all_or_nothing_check"),
        ),
        sa.CheckConstraint("char_length(description) <= 2000", name=op.f("lessons_description_length_check")),
        sa.CheckConstraint("char_length(title) BETWEEN 3 AND 120", name=op.f("lessons_title_length_check")),
        sa.CheckConstraint("duration_seconds BETWEEN 1 AND 21600", name=op.f("lessons_duration_range_check")),
        sa.CheckConstraint("position >= 1", name=op.f("lessons_position_positive_check")),
        sa.CheckConstraint("video_size IS NULL OR video_size > 0", name=op.f("lessons_video_size_positive_check")),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name=op.f("lessons_course_id_fkey"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("lessons_pkey")),
        sa.UniqueConstraint("video_key", name=op.f("lessons_video_key_key")),
    )
    op.create_index("ix_lessons_course_id_position", "lessons", ["course_id", "position", "id"], unique=False)
    op.create_table(
        "lesson_progress",
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["lesson_id"], ["lessons.id"], name=op.f("lesson_progress_lesson_id_fkey"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], name=op.f("lesson_progress_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_id", "lesson_id", name=op.f("lesson_progress_pkey")),
    )
    op.create_index("ix_lesson_progress_lesson_id", "lesson_progress", ["lesson_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_lesson_progress_lesson_id", table_name="lesson_progress")
    op.drop_table("lesson_progress")
    op.drop_index("ix_lessons_course_id_position", table_name="lessons")
    op.drop_table("lessons")
