# ApexFlow Documentation

Controlled document set for ApexFlow v1.0 (code baseline `main @ be5e2d6`), at document version 1.1 dated 28 December 2026. All three documents are editable Word files (`.docx`) with matching PDF copies in [`pdf/`](pdf/). Baseline verification evidence and recorded live checks date from 24 December 2026; extended automated verification (1,303 backend pytest tests, 207 frontend Vitest tests in 10 files, an 81-check scripted live integration run) and a production nginx build/smoke test were recorded on 28 December 2026.

| Document | ID | Word | PDF | Pages | What it covers |
| --- | --- | --- | --- | --- | --- |
| Software Requirements Specification | AF-SRS-001 | [ApexFlow_Software_Requirements_Specification.docx](ApexFlow_Software_Requirements_Specification.docx) | [PDF](pdf/ApexFlow_Software_Requirements_Specification.pdf) | 32 | Scope, user classes, requirements (FR-AUTH/PROJ/TKT/COM/NOTIF/GW/UI/OPS and NFRs), external interfaces, data requirements, acceptance and open issues. |
| System Architecture Document | AF-ARCH-001 | [ApexFlow_System_Architecture.docx](ApexFlow_System_Architecture.docx) | [PDF](pdf/ApexFlow_System_Architecture.pdf) | 42 | Context and containers, frontend and theme, gateway pipeline, Redis versioned cache design, domain services, data model, security, deployment, ADRs, technical debt and full API reference. |
| Test & Deployment Guide | AF-TDG-001 | [ApexFlow_Test_and_Deployment_Guide.docx](ApexFlow_Test_and_Deployment_Guide.docx) | [PDF](pdf/ApexFlow_Test_and_Deployment_Guide.pdf) | 40 | Quick start, health verification, production nginx build, configuration, test strategy, frontend test inventory, manual/integration test matrix, recorded evidence, operations runbook, release checklist and smoke scripts. |

## Reading order

1. **New to the project:** start with the SRS Sections 1–2, then the Architecture Document Sections 1–2.
2. **Running or demonstrating it:** Test & Deployment Guide Sections 2–3 and Appendix A.
3. **Changing code or architecture:** Architecture Document Sections 3–9 and 11–12, with SRS Section 7 for verification mapping.
4. **Before a shared/production deployment:** SRS Section 5.2 and 7.4, Architecture Section 8.5, and Test & Deployment Guide Sections 4.4 and 11.

## Figures and evidence

- Architecture and cache/ER diagrams are embedded in the SRS and Architecture documents.
- Delivered UI screenshots (dark-mode landing and login) are captured from the running Docker Compose stack.
- Light and dark theme preview sheets come from `theme/preview/`.
- The Test & Deployment Guide clearly separates **Verified 24 Dec 2026** baseline results and **Verified 28 Dec 2026** / **Verified (Vitest / pytest)** extended results from **Specified - not executed** and **Design-reviewed** items.

## Status and known gaps

The documents are accurate to the delivered v1.0 baseline at document version 1.1 (28 December 2026), including known limitations.

Verified on 28 December 2026:

- **Backend pytest**: all five suites pass via `docker-compose.test.yml` - 1,303 tests (auth 434, ticket 439, project 225, notification 93, gateway 112). Limitation L-10 is resolved.
- **Frontend Vitest**: 207 tests pass in 10 files; `tsc --noEmit` is clean and the Vite production build succeeds.
- **Live integration**: an 81-check scripted httpx run against the rebuilt Compose stack passed (gateway/CORS, auth lifecycle, projects and members, sprints direct to project-service, tickets, comments, attachments, notifications, Redis cache MISS/HIT, version bumps, TTL bounds, per-token keys).
- **Production nginx**: `frontend/Dockerfile --target production` builds and serves `/` and hashed assets with gzip and immutable asset caching, plus SPA fallback on deep links.

Key open items carried in all three documents:

- **L-01 / L-02**: ticket, comment and attachment routes lack project-membership authorization; notification-service routes have no JWT authentication.
- **L-13**: project-service implements `/sprints` and ticket-service mounts a `/comments` alias, but the gateway registry does not route either prefix (`/sprints/...` and `/comments/...` through the gateway return 404 Unknown service); sprints are reachable only directly on `project-service:8003` inside the Compose network.
- **L-14**: ticket-service and project-service reject a JWT only when `sub` is `None`; a signed token with an empty `sub` string is accepted and a missing `uid` defaults to 1.
- **L-03 / L-04 / L-05 / L-06**: notifications, sprints and attachments have no UI wiring; BLOCKED/CANCELLED tickets have no board column.
- **L-07 / L-08 / L-09**: password-reset tokens are never delivered; OAuth login is a deterministic mock; weak-password validation is server-side only.
- **L-11 / L-12**: development secrets, no TLS/rate limiting, published DB/Redis ports and single-host fixed names must be addressed before shared or production use.
- **Coverage gaps**: no Playwright/Cypress browser E2E, load, penetration or axe accessibility tests and no CI pipeline; timed TTL expiry, live Redis outage injection, live upstream stop, port overrides, backup/restore and persisted-volume upgrade were not executed.

The Word files have populated tables of contents and page fields (`Page X of Y`) updated via Microsoft Word; update fields if you edit them (`Ctrl+A`, `F9` in Word, then save and re-export PDF).

## Repository status

Revision 1.0 of these files is committed in `docs/` on `main` (commit `b6f3ca7`). Revision 1.1 (28 December 2026) records the extended verification, corrected statements and new limitations; those updates, together with the associated test-suite changes, are currently uncommitted work on the `fulltest` branch and should be merged together when requested.

## Maintenance rule

These documents are part of the definition of done for ApexFlow. Any change to code, API contracts, auth/authorization, data model, Redis cache, UI routes/labels/theme, Docker/deployment configuration, environment variables, tests or known limitations must be reflected here (and in the root `README.md` Documentation section if titles/pages/status change) in the same change. After editing the Word files, update TOC/fields, save and re-export the PDFs. Keep verification status honest: only executed checks are marked Verified.