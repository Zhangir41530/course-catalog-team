"""extra features: favorites and lesson positions (FX-01, FX-02)

The skeleton of the two features chosen in docs/PROPOSAL.md.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-20 12:45:11.216148
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("favorites_course_id_fkey"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], name=op.f("favorites_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_id", "course_id", name=op.f("favorites_pkey")),
    )
    op.create_index("ix_favorites_course_id", "favorites", ["course_id"], unique=False)
    op.create_table(
        "lesson_positions",
        sa.Column("student_id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("position_seconds", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("position_seconds >= 0", name=op.f("lesson_positions_position_not_negative_check")),
        sa.ForeignKeyConstraint(
            ["lesson_id"], ["lessons.id"], name=op.f("lesson_positions_lesson_id_fkey"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["student_id"], ["students.id"], name=op.f("lesson_positions_student_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("student_id", "lesson_id", name=op.f("lesson_positions_pkey")),
    )
    op.create_index("ix_lesson_positions_lesson_id", "lesson_positions", ["lesson_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_lesson_positions_lesson_id", table_name="lesson_positions")
    op.drop_table("lesson_positions")
    op.drop_index("ix_favorites_course_id", table_name="favorites")
    op.drop_table("favorites")
