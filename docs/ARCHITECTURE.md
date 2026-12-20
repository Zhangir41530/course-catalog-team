# Architecture

## Diagram

```mermaid
flowchart LR
    B[Browser] -- pages, Server Actions --> W[Next.js web :3000]
    B -- public reads: GET /courses (CORS) --> A[FastAPI api :8000]
    W -- REST / GraphQL with Authorization: Bearer --> A
    B -- "WebSocket /ws?ticket=… (one-time ticket)" --> A
    W -- "video: Range passed through, streamed" --> A
    A -- SQLAlchemy 2 + psycopg 3 --> D[(PostgreSQL 18)]
    A -- MP4 / WebM files --> V[(volume videos)]
    A -- "AI_MODE=live: chat + embeddings (20 s timeout)" --> O[OpenAI API]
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
    students ||--o{ favorites : stars
    courses ||--o{ favorites : "starred in"
    students ||--o{ lesson_positions : "stopped at"
    lessons ||--o{ lesson_positions : "resumed in"
    courses ||--o| course_embeddings : "has a vector"
    students { int id PK; string name; string email UK }
    users { int id PK; string email UK; string password_hash; string role; int student_id FK,UK }
    courses { string id PK "slug"; string title; text description; int credits; string level; bool is_elective; int likes }
    enrollments { int id PK; int student_id FK; string course_id FK; timestamptz created_at }
    lessons { int id PK; string course_id FK; int position; string title; text description; int duration_seconds; bool is_preview; string video_key UK; string video_type; bigint video_size }
    lesson_progress { int student_id PK,FK; int lesson_id PK,FK; timestamptz completed_at }
    favorites { int student_id PK,FK; string course_id PK,FK; timestamptz created_at }
    lesson_positions { int student_id PK,FK; int lesson_id PK,FK; int position_seconds; timestamptz updated_at }
    course_embeddings { string course_id PK,FK; string model; string content_hash; vector embedding; timestamptz updated_at }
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
| GET /lessons/{id}, GET /lessons/{id}/video | enrolled, admin; a preview: signed-in |
| PUT /lessons/{id}/progress | enrolled (admin 403) |
| GET /courses/{id}/progress | signed-in (own data; zeros without enrollment) |
| POST /ws/ticket, GET /ws (WebSocket) | signed-in (ticket, Origin) |
| PUT, DELETE /courses/{id}/favorite; GET /me/favorites | student, own list only (admin 403) |
| PUT /lessons/{id}/position | as GET /lessons/{id}, students only (admin 403) |
| POST /ai/recommend, POST /ai/ask, GET /search | signed-in; 10 requests a minute per user together (429) |
| /graphql | per operation, see table 5.1 of the specification |

Frontend Route Handlers: `PUT /api/lessons/{id}/video` (admin session, Origin must be
`FRONTEND_ORIGIN`, otherwise 403; without a session 401, never a redirect); `GET
/api/lessons/{id}/video` (session required, 401 without it; Range passed on);
`POST /api/ws-ticket` (Origin check, then `POST /ws/ticket` with the cookie's token).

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

11. **WebSocket: a one-time ticket, not the JWT in the address.** The browser cannot read the
    httpOnly cookie, and browsers cannot set an Authorization header on a WebSocket. So
    `/api/ws-ticket` (Route Handler) calls `POST /ws/ticket` with the token; the ticket is
    `secrets.token_urlsafe(32)`, lives 30 s and is removed on first use. A JWT in the address would
    end up in proxy and server logs and browser history, and would stay valid for 15 minutes.
    The handshake's Origin must equal `FRONTEND_ORIGIN` (Cross-Site WebSocket Hijacking: cookies
    are not involved, but the check stops a foreign page from using a leaked ticket). Rejected: the
    JWT as `?token=`; a cookie on the API domain (it would need the API on the same site).
12. **Broadcasting with one instance; what breaks with two.** The registry of connections is a
    dict in the API process; events go out after `commit()`. With two instances a like handled by
    instance A reaches only A's clients, and tickets issued by A are unknown to B. The fix:
    `LISTEN/NOTIFY` in PostgreSQL (we already have it; `NOTIFY catalog, '{json}'` after commit, a
    listener task in each instance forwards to its own clients) or Redis pub/sub; tickets go to a
    shared table or Redis with a TTL. Rejected for now: section 2 allows one instance.
13. **Video delivery: our own Range code, streamed in 64 KiB pieces.** `GET /lessons/{id}/video`
    parses `bytes=a-b`, `a-` and `-n`; anything else or past the end is 416 with `Content-Range:
    bytes */size`. Permissions are checked before the file is opened. The player's address is the
    Next.js Route Handler `/api/lessons/{id}/video`: it adds the Bearer token, passes Range on and
    returns the API's body as a stream with its status and headers, so seeking works and neither
    the JWT nor the API address reaches the browser. Next.js limits do not apply to a streamed
    response (they apply to Server Action bodies, 1 MB, and to bodies through `proxy.ts`, which
    excludes `/api/*`). Files live in the named volume `videos`; with two instances they would need
    shared storage (an object store or a network disk). Rejected: `FileResponse` (we wanted to
    test every Range case ourselves); serving files from Next.js directly (it would need the volume
    and the permission rules twice).

14. **Embeddings in PostgreSQL with pgvector, one row per course.** `course_embeddings`
    (`course_id` primary key and foreign key `ON DELETE CASCADE`, `model`, `content_hash`,
    `embedding vector`, `updated_at`). The vector is built from title, description and level;
    `content_hash` is SHA-256 of that text and `model` is `"<model>:<EMBEDDING_DIMENSIONS>"`, so a
    changed text, model or dimension makes the row outdated. `reindex.py` (run by `start.sh`)
    fills what is missing or outdated; after `POST`/`PUT /courses` the router recomputes the one
    course after the commit, and a failure is only logged (the course stays saved). Search is
    one SQL query ordered by `embedding <=> :query` (cosine distance), score = 1 − distance. The
    column has no fixed dimension so the same table works in mock and live; with a few dozen
    courses no index is needed (an HNSW index needs a fixed dimension; with thousands of courses
    we would fix it and add the index). Rejected: `real[]` with similarity in Python (every
    search would read every vector); a separate vector database (one more service for 12 rows).
15. **The search threshold `SEARCH_MIN_SCORE=0.2`.** Measured with `python search_probe.py` in
    mock (the top scores for five queries):

    | Query | Best course, score | Next, score |
    | --- | --- | --- |
    | build websites with react components | react-interfaces 0.375 | html-css-basics 0.129 |
    | python web backend | python-for-web 0.333 | web-security 0.154 |
    | machine learning neural networks | ml-intro 0.387 | sql-postgres 0.277 |
    | javascript for beginners | javascript-core 0.426 | python-for-web 0.204 |
    | cooking pasta recipes (not in the catalog) | 0.000 | 0.000 |

    The right course scores 0.33–0.43, unrelated ones 0.13–0.15, a query about something we
    do not teach 0. 0.2 keeps the right course and close neighbours and drops the noise.
    Real embeddings give other numbers: with a key, run the same script in `AI_MODE=live` and
    set the threshold from its output (not done yet: no key during development).
16. **The model proposes, the server decides.** The system prompts are files
    (`api/prompts/advisor.md`, `answer.md`); the user's text and the catalog go as separate
    JSON user messages, as data. Only public course fields are sent (id, title, description,
    credits, level). The answer must be a JSON object that passes a Pydantic schema; the server
    also checks that every courseId is one it sent, with no repeats; enrolled courses are never
    sent. An invalid answer gets one repeated request, then 502 `ai-bad-response`. For
    `/ai/ask`, search picks up to 4 courses above the threshold; with none, the fixed answer
    "There are no suitable courses in the catalog" is returned without calling the model, and
    course ids the model names that were not found are dropped. Mock mode builds the "model
    answer" as JSON text and runs it through the same checks. Timeout 20 s, one retry in the SDK,
    600 completion tokens; any SDK error (network, 429, 5xx, a wrong key) is 503 `ai-unavailable`.
    Logs hold the model, the time and the token counts, never the text. The 10-requests-a-minute
    limit is in process memory, like the sign-in limit (decision 2).

## Known limitations (section 2 of the specification)

No e-mail confirmation, password recovery or two-factor sign-in; no refresh tokens or
revocation (a token lives 15 minutes and still works after sign-out until it expires); one user
can like a course many times; one API instance only.

The search threshold is measured for mock only; with a real key it has to be measured again
(decision 15). Live mode was checked only for its failure paths (no key, unreachable API: 503).
