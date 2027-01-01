# ApexFlow

ApexFlow is a project, ticket and bug tracking platform for IT, development and
QA teams. It is a Docker-first microservice system: a FastAPI gateway fronts four
FastAPI services, each with its own PostgreSQL database, with Redis providing a
versioned response cache. The frontend is a React 18 + TypeScript + Vite +
Tailwind single-page app with a full light/dark design system stored in
[`theme/`](theme/).

## Quick start

Requirements: Docker Desktop (or Docker Engine + Compose v2). Nothing else needs
to be installed on the host.

```bash
docker compose up --build
```

| URL | What |
| --- | --- |
| http://localhost:5173 | ApexFlow web app |
| http://localhost:8000/health | Gateway health (also reports Redis status) |
| http://localhost:8000/docs | Gateway OpenAPI docs |

1. Open http://localhost:5173 and choose **Try it free**.
2. Create an account (name, email, password ≥ 8 characters).
3. Create a project in **Projects**, then add tickets in **New Ticket**.
4. Drag tickets across the **Kanban Board** or open a ticket to change its
   status, comment or delete it.

Optional configuration: copy `.env.example` to `.env` and adjust ports,
credentials, JWT settings, cache TTL or CORS origins.

```bash
# Stop the stack
docker compose down

# Stop and remove database + Redis volumes (fresh start)
docker compose down -v
```

Schemas are created automatically on service start (`Base.metadata.create_all`).
The one-shot `db-init` service runs the idempotent
`db-init/01-init-databases.sql` on every `docker compose up`, so the
`apexflow_auth`, `apexflow_ticket`, `apexflow_project` and
`apexflow_notification` databases are created even when reusing a PostgreSQL
volume from an older release. Services wait for it to complete before starting.

## Architecture

```
                         ┌──────────────────────────────┐
  Browser  ────────────▶ │  frontend  :5173 (Vite dev)  │
  (React SPA)            └──────────────┬───────────────┘
                                        │ HTTP  VITE_API_URL=http://localhost:8000
                                        ▼
                         ┌──────────────────────────────┐        ┌─────────────────┐
                         │  gateway   :8000 (FastAPI)   │◀──────▶│  redis  :6379   │
                         │  routing + Redis GET cache   │        │  cache + version│
                         └───┬───────┬───────┬───────┬──┘        └─────────────────┘
             /auth/*        │       │       │       │        /notifications/*
          ┌─────────────────┘       │       │       └─────────────────┐
          ▼                 /tickets/*      │ /projects/*               ▼
  ┌───────────────┐   ┌───────────────┐   ┌────────────────┐   ┌──────────────────────┐
  │ auth-service  │   │ ticket-service│   │ project-service│   │ notification-service │
  │   :8001       │   │    :8002      │   │     :8003      │   │        :8004         │
  └───────┬───────┘   └───────┬───────┘   └────────┬───────┘   └──────────┬───────────┘
          │                   │                    │                      │
          ▼                   ▼                    ▼                      ▼
   apexflow_auth       apexflow_ticket      apexflow_project      apexflow_notification
                         └──────────── PostgreSQL 15 :5432 ───────────┘
```

| Container | Internal port | Host port | Notes |
| --- | --- | --- | --- |
| `frontend` | 5173 | `${FRONTEND_PORT:-5173}` | Vite dev server by default; production nginx target also provided. |
| `gateway` | 8000 | `${GATEWAY_PORT:-8000}` | Only public API entrypoint; routes by first path segment. |
| `auth-service` | 8001 | – | `/auth/*`, `/health` |
| `ticket-service` | 8002 | – | `/tickets/*`, `/comments/*`, `/health` |
| `project-service` | 8003 | – | `/projects/*`, `/sprints/*`, `/health` |
| `notification-service` | 8004 | – | `/notifications/*`, `/health` |
| `db` | 5432 | – | One PostgreSQL instance, four databases; no host port is published. |
| `db-init` | – | – | One-shot initializer; creates missing databases idempotently and exits. |
| `redis` | 6379 | – | AOF persistence enabled; cache and rate-limit counters; no host port is published. |

All services on the compose network except the gateway and frontend are
internal-only; the gateway proxies to them over the Docker network. Attachment
files are stored on the named volume `apexflow_uploads` mounted at `/data/uploads`
in `ticket-service`.

`backend/` is an earlier combined/monolithic variant kept for local
experimentation only. It is not part of the compose stack.

### Gateway routing

`gateway/app/main.py` keeps an O(1) dictionary of service prefixes. Singular and
plural segments map to the same upstream, so both older clients and the current
frontend work:

| Public path | Upstream |
| --- | --- |
| `/auth/...` | `auth-service:8001/auth/...` |
| `/ticket/...` or `/tickets/...` | `ticket-service:8002/tickets/...` |
| `/project/...` or `/projects/...` | `project-service:8003/projects/...` |
| `/sprint/...` or `/sprints/...` | `project-service:8003/sprints/...` |
| `/comment/...` or `/comments/...` | `ticket-service:8002/comments/...` |
| `/notification/...` or `/notifications/...` | `notification-service:8004/notifications/...` |

The gateway forwards method, body, query string and end-to-end headers, strips
hop-by-hop headers and strips upstream CORS headers (its own `CORSMiddleware`
emits CORS from `CORS_ORIGINS`). Unknown services return `404`. `/sprints/*` and
`/comments/*` are registered in the gateway, so the Sprints page and the comment
API are reachable through port 8000 like every other route (comment edits/deletes
also remain available under `/tickets/comments/{id}`).

The gateway also enforces per-client-IP fixed-window rate limits (defaults: 60
requests/minute for auth routes, 600/minute for all other routes; `0` disables a
bucket) and returns `429 Too many requests` with `Retry-After: 60`. Counters live
in Redis under `apexflow:ratelimit:*`; rate limiting fails open to per-process
counters if Redis is unavailable.

### Redis response cache

Redis is a real dependency of the request path, not just a sidecar:

- Successful `GET` responses that are JSON, status `200`, and ≤ 1 MB are cached
  for `CACHE_TTL_SECONDS` (default `30`).
- Cache keys are versioned per service:
  `apexflow:cache:<service>:v<version>:<token-hash>:<path>?<query>`.
  The short SHA-256 hash of the `Authorization` header keeps per-user responses
  isolated in the shared cache.
- Cache hits return immediately with `X-Cache: HIT`; misses proxied upstream get
  `X-Cache: MISS`.
- Any successful `POST`/`PUT`/`PATCH`/`DELETE` increments
  `apexflow:version:<service>` (`INCR` + 24 h expiry), invalidating all cached
  reads for that service in **O(1)** without scanning or deleting keys; stale
  entries simply expire via TTL.
- Every Redis operation is wrapped so a Redis outage degrades gracefully to
  direct proxying (the `/health` endpoint reports whether Redis is configured).

## Frontend

Stack: React 18, TypeScript, Vite 5, Tailwind CSS 3, Lucide icons, Axios,
React Router 6.

### Routes

| Route | Access | Description |
| --- | --- | --- |
| `/` | Public | Landing page: hero, stats, features, workflow, testimonials, pricing, CTA. |
| `/features`, `/pricing` | Public | Standalone marketing sections. |
| `/login`, `/register` | Public only | Split-screen auth pages with email/password fields and Google/GitHub/Microsoft buttons (redirect to `/dashboard` when signed in). |
| `/forgot-password`, `/reset-password` | Public only | Request a password-reset link and choose a new password from the emailed (or logged) token link. |
| `/oauth/callback` | Public only | Completes social sign-in from the provider authorization code. |
| `/dashboard` | Protected | Welcome banner, stat cards, quick actions, recent tickets, workflow breakdown. |
| `/board` | Protected | Seven-column Kanban board (To Do, In Progress, In Review, Testing, Done, Blocked, Cancelled) with drag-and-drop, status menus, search/type/priority filters and optional `?project=<id>` filter. |
| `/tickets/new` | Protected | Create ticket form (project, type, status, priority, bug severity, story points, due date). |
| `/tickets/:id` | Protected | Ticket details, status updates, comments, binary attachments (upload/download/delete, 10 MB limit), delete confirmation. |
| `/projects` | Protected | Project cards with Open board / New ticket shortcuts and inline create form (`?new=1` opens/focuses it). |
| `/sprints` | Protected | Project-scoped sprint list with create, status update and delete for project managers/admins. |
| `/settings` | Protected | Profile, Security (change password), Notifications (account-level preferences), Appearance (theme). |

Legacy paths `/projects/new` → `/projects?new=1`, `/settings/security` →
`/settings`, `/tickets` → `/board`. Every route sets its own browser tab title,
such as `ApexFlow | Homepage`, `ApexFlow | Login`, `ApexFlow | Dashboard` and
`ApexFlow | Ticket Details`.

### Authentication flow

- `POST /auth/login` uses OAuth2 password form encoding (`username`, `password`).
- `POST /auth/signup` creates the user, then the client logs in and fetches
  `GET /auth/me` with the fresh `Bearer` token.
- JWT payload contains `sub` (email), `uid` (user id) and `exp`; services reject
  missing, blank or malformed claims. Access and refresh tokens are stored under
  `apexflow_token` / `apexflow_refresh_token`.
- Axios attaches the bearer token. On `401`, one refresh request is shared by
  concurrent callers (`POST /auth/refresh`); refresh tokens are hashed, rotate on
  every use, and reuse of an old token revokes the session family. Sign-out calls
  `POST /auth/logout` and revokes the refresh token on the server.
- Forgot password calls `POST /auth/password-reset/request` (generic response);
  the one-hour single-use link is delivered over SMTP when `SMTP_HOST` is set or
  written to the auth-service log otherwise. `POST /auth/password-reset/confirm`
  sets the new password and revokes existing refresh tokens.
- Social sign-in uses `GET /auth/oauth/{provider}/authorize` and exchanges the
  returned code through `POST /auth/oauth/login`; unconfigured providers return
  `503`. `Settings → Security` calls `POST /auth/change-password` with
  `current_password` and `new_password`; profile edits call `PUT /auth/me`.
- `GET/PUT /notifications/preferences` stores notification choices per user;
  `/notifications/*` requires a bearer token and only exposes the caller's items.

### UI and theme

The design system lives in [`theme/`](theme/) and is shared by the app and the
preview sheets:

- `theme/tokens.css` — RGB colour tokens for light/dark, gradients, radius,
  shadows, fonts; imported by `frontend/src/index.css`.
- `theme/tailwind.config.js` — Tailwind palette (`af-*`), shadows, fonts,
  animations; imported by `frontend/tailwind.config.js` (`darkMode: 'class'`).
- `theme/design.md` — full design documentation.
- `theme/preview.html` — open in a browser (`?mode=dark` for dark mode).
- `theme/preview/apexflow-theme-light.png`, `theme/preview/apexflow-theme-dark.png`
  — rendered review sheets.
- `theme/logo/` — `apex-flow-icon.svg`, `apex-flow-logo-light.svg`,
  `apex-flow-logo-dark.svg`, `apex-flow-logo.svg`, `favicon.svg`.

Theme preference is stored in `localStorage` as `apexflow_theme`
(`light | dark | system`) and applied before first paint by an inline script in
`frontend/index.html`. The toggle appears in the navbar, auth pages, app sidebar
and mobile top bar; Settings → Appearance offers light/dark/system choices.

The app shell (`AppShell`) provides a desktop sidebar and mobile drawer with
Dashboard, Kanban Board, New Ticket, Projects, Sprints and Settings, plus a top
bar with page title, notification bell (unread badge, mark read/mark all read)
and New Ticket button, and a sidebar footer with sign-out, theme toggle and user
badge. Public marketing pages use `Navbar` + `Footer`; auth pages use `AuthLayout`.

### Complexity notes

- Dashboard derives all metrics in one `useMemo` pass over a single
  `GET /tickets/` response (O(N) time, O(N) space, one network call).
- Board uses one `GET /tickets/` call, memoised filtering/column grouping, an
  O(1) status lookup table, and optimistic status updates with rollback.
- Lookup maps (`SERVICES`, `STATUS_META`, `PRIORITY_META`, `TYPE_META`) are
  O(1) per access. DB lookups use indexed primary/foreign keys and
  `selectinload` to avoid N+1 comment queries.

## Frontend production build

The default compose service runs the Vite dev server with bind mounts for live
reload. For a static production bundle, `frontend/Dockerfile` also defines a
`production` nginx target. Its build context **must be the repository root**
because the app imports design tokens from `theme/`:

```bash
docker build -f frontend/Dockerfile --target production \
  --build-arg VITE_API_URL=http://localhost:8000 \
  -t apexflow-frontend:prod .

docker run --rm -p 8080:80 apexflow-frontend:prod
```

The Dockerfile stages are:

- `deps` — install frontend dependencies.
- `dev` (default / used by compose) — Vite dev server on port 5173.
- `build` — copies `frontend/` to `/app` and `theme/` to `/theme`, then runs
  `npm run build`.
- `production` — nginx serving `/usr/share/nginx/html` with SPA fallback and
  long-lived asset caching (`frontend/nginx.conf`).

## Environment variables

See [`.env.example`](.env.example). Main groups:

| Variable | Default | Purpose |
| --- | --- | --- |
| `ENV` | `development` | Set to `production` to enable fail-fast validation of `SECRET_KEY` (must be non-default, at least 32 characters and identical across auth, ticket and project services). |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `apexflow` / `apexflow_dev` / `apexflow_auth` | PostgreSQL bootstrap credentials (internal only; db and redis publish no host ports). |
| `GATEWAY_PORT` / `FRONTEND_PORT` | `8000` / `5173` | Host port mappings for the gateway and Vite frontend. |
| `REDIS_URL` | `redis://redis:6379/0` | Gateway cache and rate-limit counter connection. |
| `CACHE_TTL_SECONDS` | `30` | Gateway GET cache TTL (0 disables caching). |
| `SECRET_KEY` / `ALGORITHM` / `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | dev secret / `HS256` / `30` / `7` | JWT signing and session settings (change in production). |
| `FRONTEND_URL` | `http://localhost:5173` | Public web URL used in password-reset links. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` | empty / `587` / ... | Optional reset-email delivery; without `SMTP_HOST` the reset link is written to the auth-service log. |
| `OAUTH_{GOOGLE,GITHUB,MICROSOFT}_CLIENT_ID`, `_CLIENT_SECRET`, `_REDIRECT_URI` (plus `OAUTH_MICROSOFT_TENANT`) | empty | Optional social sign-in providers; unconfigured providers return 503. Redirect URI must point to `<origin>/oauth/callback`. |
| `AUTH_SERVICE_URL`, `TICKET_SERVICE_URL`, `PROJECT_SERVICE_URL`, `NOTIFICATION_SERVICE_URL` | `http://<service>:8001..8004` | Gateway upstreams. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000` | Allowed browser origins. |
| `RATE_LIMIT_PER_MINUTE` / `AUTH_RATE_LIMIT_PER_MINUTE` | `600` / `60` | Per-IP fixed-window gateway limits per minute (0 disables a bucket). |
| `UPLOAD_DIR` / `MAX_UPLOAD_BYTES` | `/data/uploads` / `10485760` | Attachment storage on the `apexflow_uploads` volume and maximum file size (10 MB; larger uploads return 413). |
| `VITE_API_URL` | `http://localhost:8000` | API base URL baked into the frontend. |

## Tests

Frontend tests use Vitest + Testing Library (`frontend/src/__tests__/`); service
tests use pytest (`<service>/tests/`), including in-process gateway tests.
Both run inside Docker through `docker-compose.test.yml`, which builds each
service image and the frontend `dev` stage:

```bash
# Frontend unit/component tests (12 files, 272 tests)
docker compose -f docker-compose.test.yml run --rm --no-deps frontend-test npm run test

# Backend service + gateway tests (1,407 tests total)
docker compose -f docker-compose.test.yml run --rm auth-test
docker compose -f docker-compose.test.yml run --rm ticket-test
docker compose -f docker-compose.test.yml run --rm project-test
docker compose -f docker-compose.test.yml run --rm notification-test
docker compose -f docker-compose.test.yml run --rm gateway-test

# Browser E2E against the live stack (25 Playwright tests in Docker; opt-in overlay)
docker compose -p apexflow-ft -f docker-compose.yml -f docker-compose.e2e.yml --profile e2e run --rm -T e2e

# Scripted live integration run inside the gateway container (117 checks)
cat scripts/live_integration.py | docker compose exec -T gateway python -
```

Test status (verified 31 December 2026):

- **Frontend**: 272 tests pass in 12 files with Vitest; `tsc --noEmit` is clean
  and the Vite production build succeeds. The suites cover shell/marketing
  components, Login, Register, Forgot/Reset Password and OAuth callback, Dashboard,
  the seven-column Board, ticket detail (status, comments, attachments, delete),
  New Ticket, Projects, Sprints, Settings (profile, password, notification
  preferences, appearance), AuthContext, ThemeContext, API utilities, Axios
  interceptors, route guards and route-specific page titles against mocked API
  modules.
- **Backend**: all five pytest suites pass - 1,407 tests (auth-service 462,
  ticket-service 473, project-service 240, notification-service 109, gateway 123).
  They cover strict JWT claims, refresh-token rotation/reuse revocation and logout,
  password reset delivery and confirmation, OAuth authorize/code exchange, project
  membership and role checks, fail-closed ticket access, binary attachments with the
  10 MB limit, notification ownership and preferences, gateway routing, cache
  semantics, rate limiting, and audit logs.
- **Browser E2E**: 25 of 25 Playwright tests pass in 4 files (api 6, app 6, auth 7,
  marketing 6) in about 4 minutes in Chromium inside Docker against the live stack.
- **Live integration**: a 117-check scripted Python run against the base Compose
  stack passed (gateway/CORS, 429 rate limiting, auth lifecycle and refresh reuse
  revocation, password reset request/confirm, audit logs, OAuth error handling,
  projects/members/roles, sprints and comments through the gateway, tickets with
  membership enforcement, comments, binary attachments and 413, notifications and
  preferences, Redis cache MISS/HIT, version bumps, TTL bounds, per-token keys,
  401 not cached).
- **Production nginx**: `docker build -f frontend/Dockerfile --target production`
  succeeds and was smoke-tested (root and hashed assets 200 with immutable caching,
  SPA fallback on `/board`, `/sprints`, `/reset-password` and `/health`, 404 for
  missing assets). Browser API calls from the nginx origin still need that origin
  added to `CORS_ORIGINS`.

## Documentation

The controlled document set lives in [`docs/`](docs/README.md) as editable Word
files with matching PDF copies (document version 1.2, dated 31 December 2026):

| Document | Word | PDF | Pages |
| --- | --- | --- | --- |
| Software Requirements Specification (AF-SRS-001) | [ApexFlow_Software_Requirements_Specification.docx](docs/ApexFlow_Software_Requirements_Specification.docx) | [PDF](docs/pdf/ApexFlow_Software_Requirements_Specification.pdf) | 34 |
| System Architecture Document (AF-ARCH-001) | [ApexFlow_System_Architecture.docx](docs/ApexFlow_System_Architecture.docx) | [PDF](docs/pdf/ApexFlow_System_Architecture.pdf) | 56 |
| Test & Deployment Guide (AF-TDG-001) | [ApexFlow_Test_and_Deployment_Guide.docx](docs/ApexFlow_Test_and_Deployment_Guide.docx) | [PDF](docs/pdf/ApexFlow_Test_and_Deployment_Guide.pdf) | 46 |
| User Guide / Customer Handbook (AF-UG-001) | [ApexFlow_User_Guide.docx](docs/ApexFlow_User_Guide.docx) | [PDF](docs/pdf/ApexFlow_User_Guide.pdf) | 39 |

The documents describe release 1.2 (31 December 2026) on `main` at commit
`b3251f6`, building on the v1.0 baseline at commit `be5e2d6`. Revision 1.2 records the
24 December 2026 baseline evidence, the 28 December 2026 extended verification
(1,303 pytest tests, 207 Vitest tests in 10 files, 81-check live integration run,
production nginx smoke test) and the 31 December 2026 release verification
(1,407 pytest tests, 272 Vitest tests in 12 files, 25 Playwright E2E tests in
Docker, 117-check live integration run, production nginx smoke test). It resolves
limitations L-01, L-02, L-04, L-06, L-07, L-08, L-09, L-10, L-13 and L-14 and
partially resolves L-03 and L-05, and adds the customer-facing User Guide with 15
screenshots of the running release 1.2 website. Remaining limitations (no
automatic notification producers/digest sender, no MIME/malware scan or binary
purging, no team/project/ticket edit UI beyond status, fixed-window IP rate limit,
no PKCE/server-side OAuth state, no CI, load or automated accessibility testing,
no uploads backup/restore drill, single-host PostgreSQL/Redis and no TLS/secret
manager) are documented in the SRS, Architecture, Test & Deployment Guide and User
Guide Appendix B.2.

## Project structure

```
ApexFlow/
├── auth-service/          # FastAPI auth service (:8001) – JWT, signup/login, profile, password change
├── ticket-service/        # FastAPI tickets + comments (:8002)
├── project-service/       # FastAPI projects + sprints (:8003)
├── notification-service/  # FastAPI notifications (:8004)
├── gateway/               # FastAPI reverse proxy + Redis cache (:8000)
├── backend/               # legacy monolith, not used by compose
├── db-init/               # creates the extra per-service databases
├── frontend/              # React + Vite SPA, Dockerfile, nginx.conf
├── theme/                 # design tokens, Tailwind preset, logos, previews, design.md
├── docker-compose.yml     # full stack
├── docker-compose.test.yml# test runners
├── docker-compose.e2e.yml # optional Playwright E2E overlay (profile e2e)
├── e2e/                   # Playwright tests and Dockerfile
├── scripts/               # live integration and helper scripts
├── docs/                  # SRS, Architecture, Test & Deployment Guide, User Guide (DOCX + PDF)
├── .dockerignore
└── .env.example
```
