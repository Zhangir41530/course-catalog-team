"""python search_probe.py: the scores behind SEARCH_MIN_SCORE (AI-06).

Prints the top 3 courses and their cosine similarity for a few fixed queries,
with no threshold, in the current AI_MODE. Run it again after switching to live
to choose the threshold for the real embedding model (docs/ARCHITECTURE.md).
"""

import asyncio

from app import assistant
from app.config import settings
from app.db import SessionLocal, engine

QUERIES = [
    "build websites with react components",
    "python web backend",
    "machine learning neural networks",
    "javascript for beginners",
    "cooking pasta recipes",  # nothing in the catalog: everything should fall below the threshold
]


async def main() -> None:
    object.__setattr__(settings, "search_min_score", 0.0)  # show everything, this run only
    async with SessionLocal() as db:
        for q in QUERIES:
            found = await assistant.nearest(db, q, 3)
            print(f"{q!r:42} " + ", ".join(f"{f['course'].id} {f['score']:.3f}" for f in found))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
