# Project proposal (stage 2)

Team: Zhangir (Zhangir41530), Yerkozha (Yerkozha31) · Studium, a catalog of video courses.

## Extra features (FX-01)

A team of three needs 2 points. We choose two basic features (1 point each). Both build on what
the core already has (enrollments, lessons, the player) and both can be checked by the script.

| Feature | Why |
| --- | --- |
| **Favorites** | Students save courses for later without enrolling; it touches the catalog, the course page and a new page, and is a clean exercise in "owner only" permissions. |
| **Resume where you left off** | Lessons are videos; coming back to the exact second is the thing students miss most. It extends the player, progress and My courses. |

If the team has four members, we add **Tags and filter** (1 point) for a total of 3.

## Data (ER diagram with the lesson and feature tables)

```mermaid
erDiagram
    students ||--o| users : "has an account"
    students ||--o{ enrollments : enrolls
    courses ||--o{ enrollments : has
    courses ||--o{ lessons : contains
    lessons ||--o{ lesson_progress : "completed by"
    students ||--o{ lesson_progress : completes
    students ||--o{ favorites : saves
    courses ||--o{ favorites : "saved in"
    students ||--o{ lesson_positions : watches
    lessons ||--o{ lesson_positions : "watched at"
    lessons { int id PK; string course_id FK; int position; string title; int duration_seconds; bool is_preview; string video_key UK; string video_type; bigint video_size }
    lesson_progress { int student_id PK,FK; int lesson_id PK,FK; timestamptz completed_at }
    favorites { int student_id PK,FK; string course_id PK,FK; timestamptz created_at }
    lesson_positions { int student_id PK,FK; int lesson_id PK,FK; int position_seconds; timestamptz updated_at }
```

`favorites`: primary key (student_id, course_id) is the "one pair" rule; both foreign keys
`ON DELETE CASCADE`; index on `course_id`. `lesson_positions`: primary key (student_id,
lesson_id); `CHECK (position_seconds >= 0)`; the upper bound (the lesson's duration) is checked
in the service because a CHECK cannot read another table.

## Architecture

```mermaid
flowchart LR
    B[Browser] -- pages, Server Actions --> W[Next.js :3000]
    B -- "video upload/playback: /api/lessons/[id]/video" --> W
    B -- public reads, WebSocket --> A[FastAPI :8000]
    W -- REST/GraphQL + Bearer --> A
    A --> D[(PostgreSQL 18 + pgvector)]
    A --> V[(volume: videos)]
```

## Pages and routes of the features

| Route or page | Access | Answers |
| --- | --- | --- |
| `PUT /courses/{id}/favorite` | signed-in (a student) | 204; 404 course-not-found; 403 for admin |
| `DELETE /courses/{id}/favorite` | signed-in (a student) | 204; 404 favorite-not-found |
| `GET /me/favorites` | signed-in | 200, only your own list |
| GraphQL `Course.isFavorite` | all (false for a guest) | without N+1 |
| `/favorites` page | signed-in | guest: to `/login?next=/favorites` |
| `PUT /lessons/{id}/position` `{positionSeconds}` | the same as `GET /lessons/{id}` | 204; 404; 422 if past the lesson's duration |
| `GET /lessons/{id}` gets `positionSeconds` | owner only | other people's positions are never returned |
| GraphQL `Enrollment.progress.resume` `{lessonId, positionSeconds}` | owner, admin | "Continue" in My courses |

The player sends the position on `timeupdate` at most once per 15 seconds, and on `pause`.

Negative checks in `check_all.py`: someone else's favorites are not reachable (`GET /me/favorites`
only shows your own), a favorite for a missing course gives 404, a position past the duration
gives 422, a position for a lesson without access gives 403.

## Risks

| Risk | What we do |
| --- | --- |
| Big video files and Next.js limits (1 MB for Server Actions, 10 MB through proxy.ts) | upload through a Route Handler that streams the body; `/api/*` is outside the proxy matcher |
| Range requests through Next.js break seeking | test seeking in Chrome and Firefox early (week 12) |
| The OpenAI key leaks or costs money | mock mode by default, the key only in `.env` |
| One member blocks the others | small pull requests, one task each, reviewed within a day |
| Hosting without a persistent disk | pick a platform with volumes (a VPS with Compose) in week 14 |

## Who does what, week by week

| Week | Frontend | Backend | Data and Security / DevOps |
| --- | --- | --- | --- |
| 11 | admin pages for courses and lessons, upload form | lessons API, upload, file checks | migrations, seed with videos, Compose, CI |
| 12 | lesson page with the player, live counters | video delivery with Range, WebSocket | progress, extra-feature tables and one route each |
| 13 | assistant page (recommendations), favorites page | AI recommendations, favorites API | resume position API, AI checks in check_all.py |
| 14 | search and questions UI, accessibility | search and RAG | embeddings, docs, pip-audit and npm audit |
| 15 | demo script | bug fixes | public deployment |
