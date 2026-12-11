# Third-Party Licences

Every third-party library, tool, asset, font and template ONEBE uses is recorded here (CLAUDE.md Rules 4 and 5). Models are recorded in [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

Rules:
- Only licences that allow commercial use at zero cost. Allowed by default: MIT, ISC, BSD-2/3-Clause, Apache-2.0, PSF-2.0, Python-2.0, BlueOak-1.0.0, 0BSD, Zlib, Unlicense, OFL-1.1, CC0-1.0, public domain.
- Allowed with care: MPL-2.0 (file-level copyleft, used unmodified), and LGPL and GPL components used unmodified **inside ONEBE's internal server-side services, which are never distributed** outside GG Life. GPL obligations attach to distribution, and running software on our own servers is not distribution. Each such component is listed here with how it is used.
- **Distribution trigger.** If ONEBE (or a container image of it) is ever distributed to a third party, or the repo is given an open-source licence (B-001), every GPL and LGPL item below must be reviewed first. Planned mitigations: build PyAV against an LGPL FFmpeg, run FFmpeg only as a CLI, and run Kokoro without the GPL G2P extras (feasibility unverified, ADR 0006).
- **Public repository (B-002).** No third-party binary (wheels, model weights, FFmpeg builds, non-OFL fonts) is committed to this repository while it is public. OFL fonts may be committed, always with their `OFL.txt` and copyright notice. Pinned copies go in a private package or artifact store. Container images go in a private Artifact Registry, never a public registry.
- Not allowed: AGPL in anything we run as a network service, non-commercial (NC) licences, share-alike assets in shipped UI, source-available licences with paid tiers (for example Remotion), and proprietary EULAs.
- A dependency is listed here **in the same PR that adds it**. CI enforces these rules on every installed package (`scripts/check_licences.py`, E18-S04). Allow-listed licences pass. Anything copyleft, restricted, unknown or unrecognised fails unless that script names an exception matching its exact licence string. Current exceptions: psycopg and psycopg-binary (LGPL-3.0-only), and caniuse-lite (CC-BY-4.0, build-time data). A dual licence (`X OR Y`) passes when at least one option is allow-listed, and ONEBE uses it under that option. Every part of an `AND` must pass, and `X WITH exception` passes only for a recognised SPDX exception.
- Licences were verified on 2026-12-10 from each project's LICENSE file or its package metadata.

**Section 1** lists what is in the repository today. **Section 2** lists what the ADRs commit to and records the licence check made before adoption. Each item moves to section 1 in the PR that adds it.

## 1. In the repository

### contracts/ (dev and test only: `contracts/uv.lock`)
Generated with `pip-licenses` from the locked environment.

| Package | Version | Licence |
| --- | --- | --- |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| referencing | 0.37.0 | MIT |
| rpds-py | 2026.9.1 | MIT |
| attrs | 26.1.0 | MIT |
| openapi-spec-validator | 0.9.0 | Apache-2.0 |
| openapi-schema-validator | 0.9.0 | BSD-3-Clause |
| jsonschema-path | 0.5.0 | Apache-2.0 |
| pathable | 0.6.0 | Apache-2.0 |
| lazy-object-proxy | 1.13.1 | BSD-2-Clause |
| PyYAML | 6.0.4 | MIT |
| pytest | 9.2.0 | MIT |
| pluggy | 1.7.0 | MIT |
| iniconfig | 2.3.1 | MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| Pygments | 2.21.0 | BSD-2-Clause |
| pydantic / pydantic_core / pydantic-settings | 2.14.4 / 2.50.5 / 2.16.4 | MIT |
| annotated-types / typing-inspection | 0.8.0 / 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| colorama | 0.4.6 | BSD-3-Clause (pytest dependency on Windows) |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| Format checkers (`jsonschema[format-nongpl]`): rfc3339-validator, rfc3986-validator, rfc3987-syntax, lark, uri-template, jsonpointer, isoduration, arrow, python-dateutil, six, tzdata, idna, webcolors | various | MIT / BSD-3-Clause / ISC / Apache-2.0 |
| fqdn | 1.6.0 | **MPL-2.0** (used unmodified, transitive via the format checkers) |

### apps/api (`apps/api/uv.lock`)
Direct dependencies. Transitive packages are covered by the CI licence gate.

| Package | Version | Licence | Use |
| --- | --- | --- | --- |
| FastAPI | 0.166.0 | MIT | HTTP API (ADR 0002) |
| Starlette | 1.10.0 | BSD-3-Clause | ASGI toolkit under FastAPI |
| uvicorn[standard] (with uvloop, httptools, watchfiles, websockets) | 0.56.0 | BSD-3-Clause (uvloop MIT OR Apache-2.0; others MIT / BSD-3-Clause) | ASGI server |
| Pydantic, pydantic-settings | 2.14.4, 2.16.4 | MIT | Validation, settings |
| SQLAlchemy | 2.1.10 | MIT | Database access (ADR 0003) |
| psycopg, psycopg-binary | 3.3.10 | **LGPL-3.0-only** | PostgreSQL driver, used unmodified in an internal service (ADR 0003). Gate exception. |
| pytest, pytest-cov, coverage | 9.2.0, 7.1.0, 7.18.0 | MIT, MIT, Apache-2.0 | Tests (dev) |
| httpx2 | 2.18.1 | BSD-3-Clause | Test client transport; Starlette 1.10 deprecates `httpx` for this (dev) |
| ruff, mypy | 0.17.6, 2.4.1 | MIT | Lint, format, type-check (dev) |
| certifi | 2026.11.20 | **MPL-2.0** | CA bundle for the test client transport, used unmodified (dev, transitive via httpx2) |
| pathspec | 1.1.1 | **MPL-2.0** | Path matching for mypy, used unmodified (dev, transitive) |
| jsonschema, referencing, PyYAML, types-jsonschema, types-PyYAML | see contracts/ | MIT / Apache-2.0 | Contract tests, type stubs (dev) |
| pip-audit, pip-licenses | 2.10.1, 6.0.1 | Apache-2.0, MIT | Vulnerability and licence checks (dev; pip-licenses also in contracts/) |

### apps/web (`pnpm-lock.yaml`)
Direct dependencies. Transitive packages are covered by the CI licence gate.

| Package | Version | Licence | Use |
| --- | --- | --- | --- |
| react, react-dom | 19.3.1 | MIT | UI (ADR 0002) |
| react-router | 8.5.4 | MIT | Routing |
| @tanstack/react-query | 5.108.7 | MIT | Server state |
| lucide-react | 1.89.0 | ISC (icons partly Feather-derived, MIT) | Primary icon set (CLAUDE.md Rule 3). Keep both notices. |
| @fontsource-variable/archivo | 5.3.1 | **OFL-1.1** | Brand typeface (Archivo variable), self-hosted woff2, unmodified |
| vite, @vitejs/plugin-react | 8.4.2, 6.3.1 | MIT | Dev server and build |
| typescript | 6.0.3 | Apache-2.0 | Type-check. Pinned to 6.x because typescript-eslint 8.75 does not support TypeScript 7 (ADR 0011). |
| eslint, typescript-eslint, eslint-plugin-jsx-a11y, eslint-plugin-react-hooks, eslint-plugin-react-refresh, globals | 10.16.0, 8.75.0, 6.10.2, 7.1.1, 0.5.8, 17.15.0 | MIT | Lint, including accessibility rules |
| vitest, jsdom, @testing-library/react, user-event, jest-dom | 5.1.2, 31.1.0, 16.3.3, 14.6.15, 8.0.0 | MIT | Unit tests |
| @playwright/test | 1.65.2 | Apache-2.0 | End-to-end tests. Browser binaries are downloaded in CI, never committed or shipped. |
| storybook, @storybook/react-vite | 11.0.4 | MIT ([github.com/storybookjs/storybook](https://github.com/storybookjs/storybook)) | Component catalogue (dev only, ADR 0013). Brings in @storybook/react, @storybook/builder-vite and @storybook/global (MIT), esbuild 0.28 (MIT), oxc-parser / oxc-resolver (MIT), the wasm runtime packages @emnapi/core, @emnapi/runtime, @emnapi/wasi-threads, @napi-rs/wasm-runtime, @tybys/wasm-util and @oxc-resolver/binding-wasm32-wasi (all MIT), and tslib 2.9.1 (0BSD, a public-domain-equivalent licence that allows commercial use). Telemetry is turned off. Not part of the app bundle. |
| @axe-core/playwright, axe-core | 4.14.1 | **MPL-2.0** | Accessibility checks in e2e, used unmodified (dev only) |
| lightningcss (transitive, via Vite) | 1.33.0 | **MPL-2.0** | CSS processing at build time, used unmodified |
| caniuse-lite (transitive) | 1.0.30001832 | CC-BY-4.0 | Browser-support data read at build time, not shipped. Gate exception. |

### Tooling, CI and container images

| Component | Version | Licence | Use |
| --- | --- | --- | --- |
| Python | 3.12 | PSF-2.0 | Runtime (`python:3.12-slim` image) |
| uv | 0.11.26 | MIT OR Apache-2.0 | Python packaging (`ghcr.io/astral-sh/uv` image, CI) |
| Node.js | 22 | MIT | Web tooling (`node:22-alpine` image) |
| pnpm | 10.15.1 | MIT | JS package manager |
| PostgreSQL | 16 (`postgres:16-alpine`) | PostgreSQL licence | Local and CI database (ADR 0003) |
| fake-gcs-server | 1.56.1 | BSD-2-Clause | Optional local GCS emulator (`storage` compose profile) |
| gitleaks (CLI binary, checksum-verified in CI) | 8.30.1 | MIT | Secret scan. `gitleaks-action` has a proprietary EULA and is **not used**. |
| OSV-Scanner (binary, checksum-verified in CI) | 2.7.1 | Apache-2.0 | Lockfile vulnerability scan |
| zizmor | 1.33.1 | MIT | GitHub Actions security lint |
| GitHub Actions: actions/checkout, actions/setup-node, actions/upload-artifact, astral-sh/setup-uv, pnpm/action-setup | pinned by commit SHA | MIT | CI |

## 2. Committed by the ADRs (checked before adoption, not yet installed)

| Component | Licence | Use / notes | ADR |
| --- | --- | --- | --- |
| Alembic | MIT | Migrations (FastAPI, Pydantic and SQLAlchemy are installed: section 1) | 0003 |
| Authlib | BSD-3-Clause | Google OIDC | 0008 |
| Procrastinate | MIT | Postgres job queue | 0004 |
| React Icons | MIT wrapper. Per-set licences. | Gaps only, and only from MIT or Apache sets (Tabler, Phosphor, Heroicons, Radix). **Never** Typicons (CC-BY-SA), Simple Icons (brand logos) or Game Icons. | 0002 |
| Radix UI primitives | MIT | Accessible components (Phase 2) | 0002 |
| Storybook | MIT (tslib dependency 0BSD) | Component catalogue (Phase 2). Vitest is installed: section 1. | 0002 |
| vLLM | Apache-2.0 | Model server | 0005 |
| llama.cpp / Ollama | MIT | Optional local model runner | 0005 |
| Manim Community Edition | MIT | Scene renderer | 0007 |
| PyAV (`av`, required by Manim) | BSD-3-Clause. **Its PyPI wheels bundle an FFmpeg built with libx264 and libx265, so the bundled FFmpeg is GPL** (inferred from FFmpeg's licence rules; verify at runtime). | In-process in the internal render worker. Never distributed. | 0007 |
| ManimPango | MIT | Text rendering for Manim (wraps Pango, LGPL) | 0007 |
| pycairo | LGPL-2.1-only OR MPL-1.1 (PyPI metadata) | Drawing backend for Manim, used unmodified | 0007 |
| Pillow | MIT-CMU (PyPI metadata) | Image handling | 0007 |
| Kokoro (`kokoro`, `misaki`) | Apache-2.0 | TTS. Model licence in MODEL_EVALUATION. | 0006 |
| `phonemizer-fork`, `espeakng-loader` (via `misaki[en]`) | **GPL-3.0-or-later** / bundles libespeak-ng (GPL-3.0) | In-process G2P fallback in the internal media worker. Never distributed. | 0006 |
| FFmpeg (with libx264) | **GPL-2.0-or-later** build | CLI subprocess on our servers, never distributed. H.264 patent note: B-008. | 0007 |
| WeasyPrint | BSD-3-Clause | PDF handouts (Phase 5) | — |
| python-pptx | MIT | PPTX slides (Phase 5). Upstream stale, so pin it. | — |
| ReportLab (toolkit only) | BSD-3-Clause | Only if needed. Never the paid "ReportLab Plus" (RML, PageCatcher) or pyRXP (GPL). | — |

## Fonts and assets

| Asset | Version | Licence | Use | Where |
| --- | --- | --- | --- | --- |
| Archivo (variable, width and weight axes), Omnibus-Type | `@fontsource-variable/archivo` 5.3.1 | **OFL-1.1**. Copyright 2020 The Archivo Project Authors; no Reserved Font Name declared (checked in the package's LICENSE, 2026-12-11) | Brand typeface for UI, slides and video (design/brand/README.md) | Latin woff2 files unmodified, with `OFL.txt`, in `design/brand/fonts/archivo/` |
| ONEBE logo, mark, app icon, favicon | n/a | Original work for GG Life, generated by `design/brand/tools/build_logo.py` | Brand identity | `design/brand/` |

Confirmed OFL-1.1 on 2026-12-10 and not chosen: Inter, IBM Plex Sans ("Plex" is a reserved font name), Space Grotesk, JetBrains Mono, Manrope, Sora. Inter and Orbitron are avoided because GG Life's site uses them (Orbitron's licence was not checked, as it is not used).

## Rejected (and why)

| Component | Reason |
| --- | --- |
| Remotion | Source-available. Company licence required for for-profits with more than 3 employees. |
| gitleaks-action | Proprietary EULA |
| MinIO | AGPL-3.0, community repo archived |
| HF Text Generation Inference | Archived. Past non-OSI licence period. |
| LangGraph server packages (`langgraph-api`) | Elastic-2.0 (source-available) |
| Motion Canvas | MIT, but dormant since 2024 (see ADR 0007) |
| Trivy GitHub Action | Supply-chain compromise in March 2026. If Trivy is ever used, pin it by SHA or digest and avoid v0.69.4–0.69.6. |
