"""starting point: courses, students, users, enrollments

The tables of the project after lab 9, with constraint names from db.py.

Revision ID: 0001
Revises:
Create Date: 2026-12-20 08:28:43.818961
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "courses",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("level", sa.String(length=16), nullable=False),
        sa.Column("is_elective", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("likes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name=op.f("courses_id_slug_check")),
        sa.CheckConstraint(
            "level IN ('beginner', 'intermediate', 'advanced')", name=op.f("courses_level_allowed_check")
        ),
        sa.CheckConstraint("char_length(description) <= 2000", name=op.f("courses_description_length_check")),
        sa.CheckConstraint("char_length(title) BETWEEN 3 AND 120", name=op.f("courses_title_length_check")),
        sa.CheckConstraint("credits > 0", name=op.f("courses_credits_positive_check")),
        sa.CheckConstraint("likes >= 0", name=op.f("courses_likes_not_negative_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("courses_pkey")),
    )
    op.create_index(op.f("ix_courses_is_elective"), "courses", ["is_elective"], unique=False)
    op.create_index(op.f("ix_courses_level"), "courses", ["level"], unique=False)
    op.create_index(op.f("ix_courses_likes"), "courses", ["likes"], unique=False)
    op.create_index("ix_courses_title", "courses", ["title"], unique=False)
    op.create_table(
        "students",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_length(name) >= 2", name=op.f("students_name_length_check")),
        sa.CheckConstraint("email = lower(email)", name=op.f("students_email_lowercase_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("students_pkey")),
        sa.UniqueConstraint("email", name=op.f("students_email_key")),
    )
    op.create_table(
        "enrollments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("enrollments_course_id_fkey"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], name=op.f("enrollments_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("enrollments_pkey")),
        sa.UniqueConstraint("student_id", "course_id", name=op.f("enrollments_student_id_course_id_key")),
    )
    op.create_index(op.f("ix_enrollments_course_id"), "enrollments", ["course_id"], unique=False)
    op.create_index(op.f("ix_enrollments_student_id"), "enrollments", ["student_id"], unique=False)
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=16), server_default="student", nullable=False),
        sa.Column("student_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("role <> 'student' OR student_id IS NOT NULL", name=op.f("users_student_has_profile_check")),
        sa.CheckConstraint("role IN ('student', 'admin')", name=op.f("users_role_allowed_check")),
        sa.CheckConstraint("email = lower(email)", name=op.f("users_email_lowercase_check")),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], name=op.f("users_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("users_pkey")),
        sa.UniqueConstraint("email", name=op.f("users_email_key")),
        sa.UniqueConstraint("student_id", name=op.f("users_student_id_key")),
    )


def downgrade() -> None:
    op.drop_table("users")
    op.drop_index(op.f("ix_enrollments_student_id"), table_name="enrollments")
    op.drop_index(op.f("ix_enrollments_course_id"), table_name="enrollments")
    op.drop_table("enrollments")
    op.drop_table("students")
    op.drop_index("ix_courses_title", table_name="courses")
    op.drop_index(op.f("ix_courses_likes"), table_name="courses")
    op.drop_index(op.f("ix_courses_level"), table_name="courses")
    op.drop_index(op.f("ix_courses_is_elective"), table_name="courses")
    op.drop_table("courses")
