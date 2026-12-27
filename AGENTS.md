# ApexFlow Project Instructions

## Documentation must stay in sync (mandatory)

The documents in `docs/` are controlled artifacts of this project. Whenever any change affects them — code, API routes/schemas/validation, auth or authorization rules, data model/indexes, gateway/Redis cache behaviour, UI routes/labels/theme/tokens, dependencies, Docker/Compose/deployment configuration, environment variables, tests/test counts, verification results, known limitations or roadmap items — update the affected documents in the same piece of work:

- `docs/ApexFlow_Software_Requirements_Specification.docx` (AF-SRS-001)
- `docs/ApexFlow_System_Architecture.docx` (AF-ARCH-001)
- `docs/ApexFlow_Test_and_Deployment_Guide.docx` (AF-TDG-001)
- the matching PDFs in `docs/pdf/`
- `docs/README.md` and the Documentation section in root `README.md` when titles, page counts, status or links change

Keep the documents accurate and honest: label only actually executed checks as Verified; mark new/unexecuted behaviour as Specified or Design-reviewed. After editing Word files, update fields/TOC, save, and re-export PDFs.

Do not commit or push these documents or the README change unless the user explicitly asks.