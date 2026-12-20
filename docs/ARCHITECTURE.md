# Architecture

## Diagram

```mermaid
flowchart LR
    B[Browser] -- pages, Server Actions --> W[Next.js web :3000]
    B -- public reads: GET /courses (CORS) --> A[FastAPI api :8000]
    W -- REST / GraphQL with Authorization: Bearer --> A
    A -- SQLAlchemy 2 + psycopg 3 --> D[(PostgreSQL 18)]
```

The JWT lives only in an httpOnly cookie that the Next.js server reads. The browser talks to
the API directly only for public reads of the catalog.

## Data (ER diagram)

```mermaid
erDiagram
    students ||--o| users : "has an account"
    students ||--o{ enrollments : enrolls
    courses ||--o{ enrollments : has
    courses ||--o{ lessons : contains
    lessons ||--o{ lesson_progress : "completed by"
    students ||--o{ lesson_progress : completes
    students { int id PK; string name; string email UK }
    users { int id PK; string email UK; string password_hash; string role; int student_id FK,UK }
    courses { string id PK "slug"; string title; text description; int credits; string level; bool is_elective; int likes }
    enrollments { int id PK; int student_id FK; string course_id FK; timestamptz created_at }
    lessons { int id PK; string course_id FK; int position; string title; text description; int duration_seconds; bool is_preview; string video_key UK; string video_type; bigint video_size }
    lesson_progress { int student_id PK,FK; int lesson_id PK,FK; timestamptz completed_at }
```

Constraints live in the database (API-06): `CHECK` on level, credits, slug, title length,
lower-case e-mail; `UNIQUE(student_id, course_id)`; `enrollments.course_id` is `ON DELETE
RESTRICT` (a course with enrollments cannot be deleted), `student_id` is `ON DELETE CASCADE`.
Indexes on every foreign key and on `level`, `is_elective`, `likes`, `title`.
`lessons`: `course_id ON DELETE CASCADE`; `position >= 1`; title 3–120; description up to 2000;
`duration_seconds` 1–21600; the three video columns are all set or all empty (one CHECK);
index `(course_id, position, id)` gives the lesson order. `lesson_progress`: primary key
(student_id, lesson_id), both foreign keys `ON DELETE CASCADE`, index on `lesson_id`. Constraint names
come from the naming convention in `api/app/db.py`, for example `courses_pkey`,
`enrollments_course_id_fkey`.

## Permissions (routes that exist now)

| Route | Access |
| --- | --- |
| GET /health, POST /auth/register, POST /auth/login | all |
| GET /courses, GET /courses/{id}, GET /stats/courses | all |
| GET /me, POST /courses/{id}/like | signed-in |
| POST /courses, PUT /courses/{id}, DELETE /courses/{id} | admin |
| POST /enrollments, DELETE /enrollments/{id} | owner, admin |
| GET /students/{id}, GET /students/{id}/enrollments | owner, admin |
| POST /students, GET /enrollments | admin |
| GET /courses/{id}/lessons | all (public fields; admin also sees drafts and file details) |
| POST /courses/{id}/lessons, PUT/DELETE /lessons/{id}, PUT /lessons/{id}/video | admin |
| GET /lessons/{id} | enrolled, admin; a preview: signed-in |
| /graphql | per operation, see table 5.1 of the specification |

Frontend Route Handler: `PUT /api/lessons/{id}/video` (admin session, Origin must be
`FRONTEND_ORIGIN`, otherwise 403; without a session 401, never a redirect).

`check_all.py` checks every route of `/openapi.json` that is not in its `PUBLIC` list for 401
without a token (QA-03), and the rows above under each role.

## Decisions

1. **Someone else's object: 404, not 403.** For the "owner, admin" rows (`GET /students/{id}`,
   `/students/{id}/enrollments`, `POST /enrollments` with another `studentId`, `DELETE
   /enrollments/{id}`) a stranger gets the same 404 as for a missing object. Why: a 403 would
   confirm that student 17 or enrollment 42 exists, and ids are sequential. Rejected: 403, which
   is easier to debug but leaks existence. In GraphQL the specification asks for an access error
   instead, so `student(id)` of someone else is an error with `extensions.code = FORBIDDEN`.
2. **Sign-in attempt counter in the API process memory.** A sliding window of 5 failures per 15
   minutes per e-mail (`api/app/ratelimit.py`). Why: no extra service for one instance. With two
   API instances each has its own counter, so an attacker gets 5 tries per instance; the fix is
   a shared store (Redis, or a table in PostgreSQL). Limiting by e-mail alone has two problems: an
   attacker can lock a real user out on purpose, and one password tried against many e-mails is
   not limited at all; a per-IP limit next to it helps with the second.
3. **The session cookie lives longer than the token.** The token lives 15 minutes, the cookie 12
   hours. Why: when the token has expired we still see the cookie and can show "Session
   expired" with a way back (`/login?next=…&reason=expired`). `proxy.ts` reads `exp` without
   checking the signature, only for an early redirect; the real check is the API's answer to
   `GET /me` in `verifySession()`. Rejected: cookie lifetime = token lifetime (the cookie
   silently disappears and the user just lands on a sign-in page).
4. **A service layer that knows nothing about HTTP.** `api/app/services.py` raises errors from
   `errors.py` (`NotFound`, `Conflict`, `Forbidden`…); REST turns them into Problem Details,
   GraphQL into `userErrors` or access errors. Both call the same `can_access_student()`.
   Rejected: checks in each route, which drift apart between REST and GraphQL.
5. **Async SQLAlchemy, with turns for GraphQL.** Strawberry resolves sibling fields at the
   same time, and one `AsyncSession` must not run two statements at once. `SerialSession` in
   `gql/schema.py` lets them take turns; DataLoaders keep the number of queries constant
   (My courses: 4 queries for any number of enrollments). Rejected: a session per field (more
   connections, no shared identity map).
6. **CSP with a per-request nonce in `proxy.ts`.** `script-src 'self' 'nonce-…' 'strict-dynamic'`
   with no `'unsafe-inline'`; Next.js adds the nonce to its own scripts. The root layout reads the
   headers, so every page is rendered per request. Static headers (`nosniff`, `Referrer-Policy`)
   are in `next.config.ts`. Rejected: a static CSP with `'unsafe-inline'`.
7. **The catalog: the first page on the server, the rest in the browser.** `app/courses/page.tsx`
   (Server Component) renders the first page from the URL; `CatalogBrowser` (Client Component)
   then calls `GET /courses` directly and keeps the filter in the URL. CORS allows exactly
   `FRONTEND_ORIGIN`, without credentials, and exposes `X-Total-Count`.
8. **Our own e-mail check instead of `EmailStr`.** `email-validator` refuses special-use
   domains such as `example.test`, which the check script uses. A simple pattern plus lower
   case is enough because there is no e-mail confirmation in scope.

9. **Video upload: a plain PUT with the file as the body, through a Route Handler.** The browser
   sends the file to `/api/lessons/{id}/video` on our own site; the handler checks Origin, adds the
   Bearer token from the cookie and passes `request.body` on to the API as a stream (`duplex:
   "half"`), so the file is never held in memory and the JWT never reaches the browser. Server
   Actions accept only 1 MB and bodies that pass `proxy.ts` are cut at 10 MB, so `/api/*` is
   outside the proxy matcher. In the API the admin check is a dependency, so it runs before a
   single byte of the body is read (a request without a token gets 401 at once). The body is read
   from `request.stream()` chunk by chunk, counted and written to `.<uuid>.part`; the type comes
   from the first bytes (`ftyp` at 4–7 for MP4, `1A 45 DF A3` for WebM); over `MAX_VIDEO_MB`,
   on a dropped connection or a bad signature the part file is deleted. After the checks it is
   renamed to `<uuid>.mp4|webm`, the row is updated and committed, and only then the old file is
   deleted; if the commit fails, the new file is deleted. Rejected: `multipart/form-data` with
   `UploadFile` (FastAPI parses the whole body before the permission check). Files live in the
   `videos` volume; with two API instances they would need shared storage (a shared volume or
   object storage), which is out of scope.
10. **Loading states with `<Suspense>`, not `loading.tsx`.** A `loading.tsx` above a page starts
    streaming before the page runs, so `notFound()` could only give HTTP 200. Pages read the
    object that may be missing first (the course) and wrap the rest in `<Suspense>`, so
    `/courses/no-such-course` answers 404.

## Known limitations (section 2 of the specification)

No e-mail confirmation, password recovery or two-factor sign-in; no refresh tokens or
revocation (a token lives 15 minutes and still works after sign-out until it expires); one user
can like a course many times; one API instance only.

## Still to write (later stages)

How the WebSocket is authorized and what breaks with two instances; how embeddings are stored
and where the search threshold came from; video delivery with Range (stage 3).
