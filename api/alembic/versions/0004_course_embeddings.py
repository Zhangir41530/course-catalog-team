"""course embeddings for search by meaning (AI-05)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-20 14:40:00
"""

from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # the pgvector image ships the extension; it only has to be switched on in this database
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "course_embeddings",
        sa.Column("course_id", sa.String(length=64), nullable=False),
        sa.Column("model", sa.String(length=120), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("embedding", pgvector.sqlalchemy.Vector(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("course_embeddings_course_id_fkey"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("course_id", name=op.f("course_embeddings_pkey")),
    )


def downgrade() -> None:
    op.drop_table("course_embeddings")
