# ApexFlow Documentation

Controlled document set for ApexFlow release 1.2, at document version 1.2 dated 31 December 2026. All four documents are editable Word files (`.docx`) with matching PDF copies in [`pdf/`](pdf/).

Recorded evidence spans three sessions: the delivered baseline on 24 December 2026; extended automated verification on 28 December 2026 (1,303 backend pytest tests, 207 frontend Vitest tests in 10 files, an 81-check live integration run and a production nginx build/smoke test); and the bug-fix and hardening release verification on 31 December 2026 (1,407 backend pytest tests, 272 frontend Vitest tests in 12 files, 25 Playwright browser E2E tests in Docker, a 117-check scripted live integration run and a production nginx smoke test). The User Guide screenshots were captured on 1 January 2027 from the running release 1.2 Compose stack.

| Document | ID | Word | PDF | Pages | What it covers |
| --- | --- | --- | --- | --- | --- |
| Software Requirements Specification | AF-SRS-001 | [ApexFlow_Software_Requirements_Specification.docx](ApexFlow_Software_Requirements_Specification.docx) | [PDF](pdf/ApexFlow_Software_Requirements_Specification.pdf) | 34 | Scope, user classes, requirements (FR-AUTH/PROJ/TKT/COM/NOTIF/GW/UI/OPS and NFRs), external interfaces, data requirements, acceptance and open issues. |
| System Architecture Document | AF-ARCH-001 | [ApexFlow_System_Architecture.docx](ApexFlow_System_Architecture.docx) | [PDF](pdf/ApexFlow_System_Architecture.pdf) | 56 | Context and containers, frontend and theme, gateway pipeline and rate limiting, Redis versioned cache design, domain services, data model, security, deployment, ADRs, technical debt and full API reference. |
| Test & Deployment Guide | AF-TDG-001 | [ApexFlow_Test_and_Deployment_Guide.docx](ApexFlow_Test_and_Deployment_Guide.docx) | [PDF](pdf/ApexFlow_Test_and_Deployment_Guide.pdf) | 46 | Quick start, health verification, production nginx build, configuration, test strategy, frontend test inventory, manual/integration test matrix, recorded evidence for 24/28/31 December, operations runbook, release checklist and smoke scripts. |
| User Guide (Customer Handbook) | AF-UG-001 | [ApexFlow_User_Guide.docx](ApexFlow_User_Guide.docx) | [PDF](pdf/ApexFlow_User_Guide.pdf) | 39 | Plain-language handbook for customers and end users: creating an account, signing in and resetting a password, the Dashboard, Projects, Sprints, Tickets from creation to closure (types, statuses, board, comments, attachments, delete), notifications, account settings, roles, troubleshooting, glossary and quick reference. |

## Reading order

1. **Customers and end users:** start with the User Guide (AF-UG-001) Chapters 1–3; use Chapter 7 as the reference for day-to-day ticket work and Appendix A as a quick reference.
2. **New to the project:** start with the SRS Sections 1–2, then the Architecture Document Sections 1–2.
3. **Running or demonstrating it:** Test & Deployment Guide Sections 2–3 and Appendix A.
4. **Changing code or architecture:** Architecture Document Sections 3–9 and 11–12, with SRS Section 7 for verification mapping.
5. **Before a shared/production deployment:** SRS Section 5.2 and 7.4, Architecture Section 8.5, and Test & Deployment Guide Sections 4.4, 10 and 11.

## Figures and evidence

- Architecture, cache and ER diagrams are embedded in the SRS and Architecture documents.
- The User Guide is illustrated with 15 screenshots of the running release 1.2 website in light appearance (public pages, dashboard, notifications, projects, sprints, board, new ticket, ticket details and the four Settings tabs), captured on 1 January 2027.
- Earlier delivered UI screenshots (dark-mode landing and login) and light/dark theme preview sheets from `theme/preview/` remain in the SRS and Architecture documents.
- The Test & Deployment Guide clearly separates **Verified 24 Dec 2026**, **Verified 28 Dec 2026** and **Verified 31 Dec 2026** results from **Specified - not executed** and **Design-reviewed** items.

## Status and known gaps

The documents are accurate to ApexFlow release 1.2 at document version 1.2 (31 December 2026), including known limitations.

Verified on 31 December 2026 through the Docker Compose test runners, the Playwright E2E overlay, the base stack and a production nginx image:

- **Backend pytest**: all five suites pass via `docker-compose.test.yml` - 1,407 tests in 35 files (auth-service 462 in 8 files, ticket-service 473 in 9, project-service 240 in 8, notification-service 109 in 4, gateway 123 in 1).
- **Frontend Vitest**: 272 tests pass in 12 files; `tsc --noEmit` is clean and the Vite production build succeeds.
- **Browser E2E (Playwright)**: 25 of 25 tests pass in Docker in 4 files (api 6, app 6, auth 7, marketing 6) in about 4 minutes using `docker-compose.e2e.yml`.
- **Live integration**: a 117-check scripted Python run (`scripts/live_integration.py`) against the base Compose stack passed - public health routes, CORS, 429 rate limiting, auth and refresh rotation/reuse revocation, password reset request/confirm, audit logs, projects/members/roles, sprints and comments through the gateway, tickets with fail-closed membership checks, binary attachments (upload/download/delete and 413), notifications and preferences, and Redis cache MISS/HIT, version bumps, TTL bounds and per-token keys.
- **Production nginx**: `frontend/Dockerfile --target production` builds and serves `/` with the default title `ApexFlow | Homepage`, hashed assets with immutable caching, SPA fallback for `/board`, `/sprints`, `/reset-password` and `/health`, and 404 for missing assets.

Resolved in release 1.2: L-01 project-membership authorization on ticket, comment and attachment routes; L-02 notification JWT authentication and owner scoping; L-04 Sprints UI; L-06 seven-column board; L-07 password reset delivery (SMTP or auth-service log); L-08 real OAuth authorize and code exchange for configured providers; L-09 client-side password validation; L-10 pytest suites aligned; L-13 gateway routes `/sprints` and `/comments`; L-14 strict JWT claim validation. L-03 and L-05 are partially resolved: the notification bell and preferences exist and attachments are real binary uploads with a 10 MB limit, but automatic notification producers/digest delivery, MIME/malware scanning and binary purging are not implemented.

Remaining limitations and residues carried in the documents: no team/member management, project edit/archive/delete or ticket edit UI beyond status; comments editable/deletable only through the API; signup still accepts a role field from API callers; uploads are not purged when an attachment or ticket is deleted; access tokens cannot be revoked before expiry; rate limiting is fixed-window per IP and trusts `X-Forwarded-For` behind a proxy; OAuth has no PKCE or server-side state consumption; SMTP and OAuth provider credentials are not configured in the recorded runs; no TLS, external secret manager or schema migration framework (ADR-09); single-host PostgreSQL and Redis (L-12); no CI pipeline, load, penetration or automated accessibility testing; backup/restore of the uploads volume, timed TTL expiry, Redis outage and upstream-failure injection were not exercised live.

The Word files have populated tables of contents and page fields (`Page X of Y`) updated via Microsoft Word; update fields if you edit them (`Ctrl+A`, `F9` in Word, then save and re-export PDF).

## Repository status

Revision 1.0 of these files is committed in `docs/` on `main` (commit `b6f3ca7`); revision 1.1 (28 December 2026) was committed and pushed on `fulltest` as `f5c84c5`. Revision 1.2 (31 December 2026) updates all four documents - including the new customer-facing User Guide (AF-UG-001) - for the bug-fix and hardening release, the new test suites and E2E service, and the corrected and expanded limitations list; those updates, together with the associated code, test and deployment changes, are currently uncommitted work on the `fulltest` branch and should be merged together when requested.

## Maintenance rule

These documents are part of the definition of done for ApexFlow. Any change to code, API contracts, auth/authorization, data model, Redis cache, UI routes/labels/theme, Docker/deployment configuration, environment variables, tests or known limitations must be reflected here (and in the root `README.md` Documentation section if titles/pages/status change) in the same change. After editing the Word files, update TOC/fields, save and re-export the PDFs. Keep verification status honest: only executed checks are marked Verified.
