# Studium: course catalog

![CI](https://github.com/Zhangir41530/course-catalog-team/actions/workflows/ci.yml/badge.svg)

Studium is a catalog of video courses. A guest browses courses, a student registers, enrolls and
follows the lessons, an administrator manages the catalog. Frontend: Next.js 16; backend: FastAPI
with REST and GraphQL; database: PostgreSQL 18.

## Start (three commands)

```bash
git clone <repository URL>
cp .env.example .env          # Windows PowerShell: copy .env.example .env
docker compose up --build
```

Before the first start, open `.env` and put your own random string of at least 32 characters into
`SECRET_KEY` (for example the output of `python -c "import secrets; print(secrets.token_urlsafe(48))"`).

Migrations and demo data are applied by themselves on the first start.

| What | Address |
| --- | --- |
| Frontend | http://localhost:3000 |
| API documentation (Swagger) | http://localhost:8000/docs |
| GraphQL (GraphiQL) | http://localhost:8000/graphql |
| Health | http://localhost:8000/health |

Stop: `docker compose down` (the database and the videos stay). Start from a clean database and
a video folder with only the demo clips: `docker compose down -v`.

Students watch lessons at `/courses/<id>/lessons/<lessonId>` (seeking, the "Completed" toggle,
resume from where they stopped), see their progress in My courses and keep Favorites. The like
and enrollment counters on a course page update live over WebSocket for signed-in users.

The Assistant page (`/assistant`, signed-in users) recommends courses, searches by meaning and
answers questions from the catalog. By default `AI_MODE=mock`: no key, no network, the same
answers every time. To use OpenAI, put `AI_MODE=live` and your `OPENAI_API_KEY` in `.env`
(never in git) and restart; the vectors are rebuilt at start (`python reindex.py`).

Administrator pages: http://localhost:3000/admin/courses (courses) and, from there, the lessons
of each course with video upload (MP4 or WebM, up to `MAX_VIDEO_MB`, 50 MB by default).

## Demo accounts (local only)

They exist only when `ENV=development`. In production only the administrator from
`ADMIN_EMAIL` / `ADMIN_PASSWORD` is created.

| Role | E-mail | Password |
| --- | --- | --- |
| Administrator | admin@studium.test | studium-admin-demo-pass |
| Student (3 enrollments, 2 of 5 lessons done in JavaScript Core) | aruzhan@studium.test | aruzhan-demo-password |
| Student (2 enrollments) | daniyar@studium.test | daniyar-demo-password |
| Student (no enrollments) | madina@studium.test | madina-demo-password |

## Checks

With the stack running:

```bash
pip install httpx==0.29.0 websockets==17.4
python check_all.py
```

The last line is `N of N as expected`; the exit code is 0 only if every check passed.
Variables: `API_URL` (default http://localhost:8000), `WEB_URL` (default http://localhost:3000),
`MAX_VIDEO_MB` (default 50, must match the API; CI uses 2).

Other checks: `ruff check api`, `cd web && npm run lint && npm run build`,
`docker compose exec api alembic check`.

## Repository

| Folder | What is inside |
| --- | --- |
| `web/` | Next.js: pages (`app/`), components, session and API helpers (`lib/`), `proxy.ts` |
| `api/` | FastAPI: `app/` (routes, services, GraphQL, models, video storage), `alembic/` migrations, `seed.py`, `seed/sample.mp4` |
| `docs/` | proposal, architecture, team, AI use, Windows guide |
| `check_all.py` | the check script |

## Public deployment

_The address will be added in week 15 (DEP-05)._

## Work rules

Every change reaches `main` through a pull request approved by another team member (GIT-01).
Commit and pull request titles name the requirement, for example `SEC-03: login attempt limit`.
