# ApexFlow Documentation

Controlled document set for ApexFlow v1.0 (code baseline `main @ be5e2d6`). All three documents are editable Word files (`.docx`) with matching PDF copies in [`pdf/`](pdf/). Verification evidence and the recorded live checks date from 24 December 2026; the document set was finalised on 27 December 2026.

| Document | ID | Word | PDF | Pages | What it covers |
| --- | --- | --- | --- | --- | --- |
| Software Requirements Specification | AF-SRS-001 | [ApexFlow_Software_Requirements_Specification.docx](ApexFlow_Software_Requirements_Specification.docx) | [PDF](pdf/ApexFlow_Software_Requirements_Specification.pdf) | 31 | Scope, user classes, requirements (FR-AUTH/PROJ/TKT/COM/NOTIF/GW/UI/OPS and NFRs), external interfaces, data requirements, acceptance and open issues. |
| System Architecture Document | AF-ARCH-001 | [ApexFlow_System_Architecture.docx](ApexFlow_System_Architecture.docx) | [PDF](pdf/ApexFlow_System_Architecture.pdf) | 42 | Context and containers, frontend and theme, gateway pipeline, Redis versioned cache design, domain services, data model, security, deployment, ADRs, technical debt and full API reference. |
| Test & Deployment Guide | AF-TDG-001 | [ApexFlow_Test_and_Deployment_Guide.docx](ApexFlow_Test_and_Deployment_Guide.docx) | [PDF](pdf/ApexFlow_Test_and_Deployment_Guide.pdf) | 38 | Quick start, health verification, production nginx build, configuration, test strategy, frontend test inventory, manual/integration test matrix, recorded evidence, operations runbook, release checklist and smoke scripts. |

## Reading order

1. **New to the project:** start with the SRS Sections 1–2, then the Architecture Document Sections 1–2.
2. **Running or demonstrating it:** Test & Deployment Guide Sections 2–3 and Appendix A.
3. **Changing code or architecture:** Architecture Document Sections 3–9 and 11–12, with SRS Section 7 for verification mapping.
4. **Before a shared/production deployment:** SRS Section 5.2 and 7.4, Architecture Section 8.5, and Test & Deployment Guide Sections 4.4 and 11.

## Figures and evidence

- Architecture and cache/ER diagrams are embedded in the SRS and Architecture documents.
- Delivered UI screenshots (dark-mode landing and login) are captured from the running Docker Compose stack.
- Light and dark theme preview sheets come from `theme/preview/`.
- The Test & Deployment Guide clearly separates **Verified 24 Dec 2026** results from **Specified — not executed** and **Design-reviewed** items.

## Status and known gaps

The documents are accurate to the delivered v1.0 baseline, including known limitations. Key open items carried in all three documents:

- Backend pytest suites are out of sync with hardened routes and were not executed in the recorded verification run.
- The production nginx frontend target is defined and reviewed but was not built/smoke-tested in the recorded run.
- Security hardening (project-scoped ticket authorization, notification-service authentication, signup role restriction, secrets, TLS, rate limiting, unpublished DB/Redis ports) is required before any shared or public deployment.

The Word files have populated tables of contents and page fields (`Page X of Y`) updated via Microsoft Word; update fields if you edit them (`Ctrl+A`, `F9` in Word, then save and re-export PDF).

## Repository status

These files are committed in `docs/` on `main` (commit `b6f3ca7`, also reachable from `feature/updates`). Future edits to the document set follow the maintenance rule below and are committed only when requested.

## Maintenance rule

These documents are part of the definition of done for ApexFlow. Any change to code, API contracts, auth/authorization, data model, Redis cache, UI routes/labels/theme, Docker/deployment configuration, environment variables, tests or known limitations must be reflected here (and in the root `README.md` Documentation section if titles/pages/status change) in the same change. After editing the Word files, update TOC/fields, save and re-export the PDFs. Keep verification status honest: only executed checks are marked Verified.