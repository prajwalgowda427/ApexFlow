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
| `db` | 5432 | `${DB_PORT:-5432}` | One PostgreSQL instance, four databases. |
| `db-init` | – | – | One-shot initializer; creates missing databases idempotently and exits. |
| `redis` | 6379 | `${REDIS_PORT:-6379}` | AOF persistence enabled. |

All services on the compose network except the gateway and frontend are
internal-only; the gateway proxies to them over the Docker network.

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
| `/notification/...` or `/notifications/...` | `notification-service:8004/notifications/...` |

The gateway forwards method, body, query string and end-to-end headers, strips
hop-by-hop headers and strips upstream CORS headers (its own `CORSMiddleware`
emits CORS from `CORS_ORIGINS`). Unknown services return `404`. `/sprints/*`
(project-service) and `/comments/*` (ticket-service) are mounted on those services
directly but are not in the gateway registry: call them inside the Compose network
only (comment edits/deletes through the gateway use `/tickets/comments/{id}`).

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
| `/login`, `/register` | Public only | Split-screen auth pages (redirect to `/dashboard` when signed in). |
| `/dashboard` | Protected | Welcome banner, stat cards, quick actions, recent tickets, workflow breakdown. |
| `/board` | Protected | Five-column Kanban board with drag-and-drop and status menu, search/type/priority filters, optional `?project=<id>` filter. |
| `/tickets/new` | Protected | Create ticket form (project, type, status, priority, bug severity, story points, due date). |
| `/tickets/:id` | Protected | Ticket details, status updates, comments, delete confirmation. |
| `/projects` | Protected | Project cards and inline create form (`?new=1` opens/focuses it). |
| `/settings` | Protected | Profile, Security (change password), Notifications, Appearance (theme). |

Legacy paths `/projects/new` → `/projects?new=1`, `/settings/security` →
`/settings`, `/tickets` → `/board`.

### Authentication flow

- `POST /auth/login` uses OAuth2 password form encoding (`username`, `password`).
- `POST /auth/signup` creates the user, then the client logs in and fetches
  `GET /auth/me` with the fresh `Bearer` token.
- JWT payload contains `sub` (email) and `uid` (user id); the token and user
  object are stored under `apexflow_token` / `apexflow_user`.
- Axios attaches the bearer token, and a `401` clears storage and returns to
  `/login`.
- `Settings → Security` calls `POST /auth/change-password` with
  `current_password` and `new_password`.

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
Dashboard, Kanban Board, New Ticket, Projects and Settings, plus sign-out,
theme toggle and user badge. Public marketing pages use `Navbar` + `Footer`;
auth pages use `AuthLayout`.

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
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | `apexflow` / `apexflow_dev` / `apexflow_auth` | PostgreSQL bootstrap credentials. |
| `DB_PORT` / `REDIS_PORT` / `GATEWAY_PORT` / `FRONTEND_PORT` | `5432` / `6379` / `8000` / `5173` | Host port mappings. |
| `REDIS_URL` | `redis://redis:6379/0` | Gateway cache connection. |
| `CACHE_TTL_SECONDS` | `30` | Gateway GET cache TTL (0 disables caching). |
| `SECRET_KEY` / `ALGORITHM` / `ACCESS_TOKEN_EXPIRE_MINUTES` | dev secret / `HS256` / `30` | JWT signing settings (change in production). |
| `AUTH_SERVICE_URL`, `TICKET_SERVICE_URL`, `PROJECT_SERVICE_URL`, `NOTIFICATION_SERVICE_URL` | `http://<service>:8001..8004` | Gateway upstreams. |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000` | Allowed browser origins. |
| `VITE_API_URL` | `http://localhost:8000` | API base URL baked into the frontend. |

## Tests

Frontend tests use Vitest + Testing Library (`frontend/src/__tests__/`); service
tests use pytest (`<service>/tests/`), including in-process gateway tests.
Both run inside Docker through `docker-compose.test.yml`, which builds each
service image and the frontend `dev` stage:

```bash
# Frontend unit/component tests (10 files, 207 tests)
docker compose -f docker-compose.test.yml run --rm --no-deps frontend-test npm run test

# Backend service + gateway tests (1,303 tests total)
docker compose -f docker-compose.test.yml run --rm auth-test
docker compose -f docker-compose.test.yml run --rm ticket-test
docker compose -f docker-compose.test.yml run --rm project-test
docker compose -f docker-compose.test.yml run --rm notification-test
docker compose -f docker-compose.test.yml run --rm gateway-test
```

Test status (verified 28 December 2026):

- **Frontend**: 207 tests pass in 10 files with Vitest; `tsc --noEmit` is clean
  and the Vite production build succeeds. The suites cover Navbar and shell/marketing
  components, Login, Register, Dashboard, Board, ticket detail, new ticket, Projects,
  Settings, AuthContext, ThemeContext, API utilities, Axios interceptors and route
  guards against mocked API modules, including standalone rendering without providers
  or a Router.
- **Backend**: all five pytest suites pass - 1,303 tests (auth-service 434,
  ticket-service 439, project-service 225, notification-service 93, gateway 112).
  Known behaviours are pinned by explicitly named tests (L-02 unauthenticated
  notifications, L-14 empty `sub` claim accepted).
- **Live integration**: an 81-check scripted httpx run against the rebuilt Compose
  stack passed (gateway/CORS, auth lifecycle, projects/members, sprints direct to
  project-service, tickets/comments/attachments, notifications, Redis cache MISS/HIT,
  version bumps, TTL bounds, per-token keys, 401 not cached).
- **Production nginx**: `docker build -f frontend/Dockerfile --target production`
  succeeds and was smoke-tested (root and hashed assets 200 with gzip, immutable
  asset caching, SPA fallback on `/board` and `/health`).

## Documentation

The controlled document set lives in [`docs/`](docs/README.md) as editable Word
files with matching PDF copies (document version 1.1, dated 28 December 2026):

| Document | Word | PDF | Pages |
| --- | --- | --- | --- |
| Software Requirements Specification (AF-SRS-001) | [ApexFlow_Software_Requirements_Specification.docx](docs/ApexFlow_Software_Requirements_Specification.docx) | [PDF](docs/pdf/ApexFlow_Software_Requirements_Specification.pdf) | 32 |
| System Architecture Document (AF-ARCH-001) | [ApexFlow_System_Architecture.docx](docs/ApexFlow_System_Architecture.docx) | [PDF](docs/pdf/ApexFlow_System_Architecture.pdf) | 42 |
| Test & Deployment Guide (AF-TDG-001) | [ApexFlow_Test_and_Deployment_Guide.docx](docs/ApexFlow_Test_and_Deployment_Guide.docx) | [PDF](docs/pdf/ApexFlow_Test_and_Deployment_Guide.pdf) | 40 |

The documents describe the v1.0 baseline at code commit `be5e2d6`. Revision 1.1
records the 24 December 2026 baseline evidence alongside the 28 December 2026
extended verification (1,303 pytest tests, 207 Vitest tests in 10 files, 81-check
live integration run, production nginx smoke test), corrects the OAuth path to
`POST /auth/oauth/login`, marks backend pytest limitation L-10 resolved, and adds
limitations L-13 (gateway does not route `/sprints` or the `/comments` alias) and
L-14 (empty `sub` claim accepted by ticket-service and project-service). Remaining
coverage gaps (browser E2E, load, accessibility, timed TTL expiry, Redis outage,
backup/restore) are marked Specified or Design-reviewed in the guide.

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
├── .dockerignore
└── .env.example
```
