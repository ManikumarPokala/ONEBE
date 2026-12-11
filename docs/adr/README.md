# Architecture Decision Records

Big technical choices and disagreements are recorded here (CLAUDE.md). Each ADR compares at least two options on **quality, licence, cost and maintainability**, states the decision, and lists its consequences.

- File name: `NNNN-short-title.md`, numbered in order and never reused.
- Status: `Proposed` → `Accepted` → (later) `Superseded by NNNN` or `Deprecated`. An ADR whose decision still needs evidence (for example a GPU smoke test) stays `Proposed` and says what would make it `Accepted`.
- Decisions that need PO approval (scope, cost increases, unclear-licence models, game IP, paid items) say so, and are not marked `Accepted` until the PO has approved them.
- Facts carry a source and an access date. Estimates are labelled as estimates.

| ADR | Title | Status |
| --- | --- | --- |
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-backend-and-frontend-frameworks.md) | Backend and frontend frameworks | Accepted |
| [0003](0003-database-and-object-storage.md) | Database and object storage | Accepted |
| [0004](0004-workflow-engine.md) | Workflow engine for runtime agents | Accepted |
| [0005](0005-model-serving-and-gpu-hosting.md) | Model serving and scale-to-zero GPU hosting | Accepted (serving stack); GCP resources need PO approval |
| [0006](0006-open-weight-model-selection.md) | Open-weight model candidates (LLM and TTS) | Proposed |
| [0007](0007-video-renderer-and-subtitles.md) | Deterministic video renderer and subtitle timing | Accepted |
| [0008](0008-authentication.md) | Authentication for allow-listed Google accounts | Accepted |
| [0009](0009-cost-model.md) | Monthly cost model | Proposed (needs PO review of assumptions) |
| [0010](0010-contract-conventions.md) | Contract format and conventions | Accepted |
| [0011](0011-monorepo-tooling-and-ci.md) | Monorepo tooling, test stack and CI gates | Accepted |
| [0012](0012-design-tokens-and-brand-font.md) | Design token format, token build and the brand font package | Accepted |
| [0013](0013-component-catalogue-and-visual-regression.md) | Component catalogue (Storybook) and visual regression | Accepted |
| [0014](0014-document-and-slide-toolchain.md) | Document and slide toolchain (PPTX, PDF, stills, font instancing) | Accepted |
| [0015](0015-local-development-model-server.md) | Local development model server and the shared model client | Accepted |
| [0016](0016-game-pack-registry.md) | Game pack registry: loading, failure handling and packaging | Accepted |
| [0017](0017-storyboard-and-tts-pipeline.md) | Storyboard schema boundaries, pluggable TTS provider, and incremental rendering | Accepted (interface; TTS model Proposed via ADR 0006 / B-007) |
