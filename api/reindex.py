"""python reindex.py: compute the missing and outdated course vectors (AI-05).

Outdated means another text (content_hash) or another model or dimension.
`python reindex.py --all` recomputes every course. A failure (for example AI_MODE=live
without a key) is reported and the exit code is still 0, so the container starts:
search then finds nothing new until the next run.
"""

import asyncio
import sys

from sqlalchemy import select

from app import ai
from app.assistant import refresh_embeddings
from app.db import SessionLocal, engine
from app.errors import ServiceError
from app.models import Course


async def main(force: bool) -> int:
    async with SessionLocal() as db:
        courses = list(await db.scalars(select(Course).order_by(Course.id)))
        try:
            done = await refresh_embeddings(db, courses, force=force)
        except ServiceError as exc:
            print(f"reindex: skipped, {exc.detail}", file=sys.stderr)
            return 0
    await engine.dispose()
    print(f"reindex: {done} of {len(courses)} courses updated ({ai.embedding_model()})")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main("--all" in sys.argv)))
