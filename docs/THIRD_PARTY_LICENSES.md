# Third-Party Licences

Every third-party library, tool, asset, font and template ONEBE uses is recorded here (CLAUDE.md Rules 4 and 5). Models are recorded in [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

Rules:
- Only licences that allow commercial use at zero cost. Allowed by default: MIT, ISC, BSD-2/3-Clause, Apache-2.0, PSF-2.0, Python-2.0, OFL-1.1, CC0-1.0, public domain.
- Allowed with care: MPL-2.0 (file-level copyleft, used unmodified), and LGPL and GPL components used unmodified **inside ONEBE's internal server-side services, which are never distributed** outside GG Life. GPL obligations attach to distribution, and running software on our own servers is not distribution. Each such component is listed here with how it is used.
- **Distribution trigger.** If ONEBE (or a container image of it) is ever distributed to a third party, or the repo is given an open-source licence (B-001), every GPL and LGPL item below must be reviewed first. Planned mitigations: build PyAV against an LGPL FFmpeg, run FFmpeg only as a CLI, and run Kokoro without the GPL G2P extras (feasibility unverified, ADR 0006).
- **Public repository (B-002).** No third-party binary (wheels, model weights, FFmpeg builds, non-OFL fonts) is committed to this repository while it is public. OFL fonts may be committed, always with their `OFL.txt` and copyright notice. Pinned copies go in a private package or artifact store. Container images go in a private Artifact Registry, never a public registry.
- Not allowed: AGPL in anything we run as a network service, non-commercial (NC) licences, share-alike assets in shipped UI, source-available licences with paid tiers (for example Remotion), and proprietary EULAs.
- A dependency is listed here **in the same PR that adds it**. From the skeleton PR onwards, CI checks dependency licences (E18-S04).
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

## 2. Committed by the ADRs (checked before adoption, not yet installed)

| Component | Licence | Use / notes | ADR |
| --- | --- | --- | --- |
| Python 3.12, uv | PSF-2.0; MIT OR Apache-2.0 | Runtime, packaging | 0002 |
| FastAPI, Pydantic, SQLAlchemy, Alembic | MIT | API, validation, ORM, migrations | 0002, 0003 |
| uvicorn | BSD-3-Clause | ASGI server (repo moved to Kludex/uvicorn) | 0002 |
| psycopg 3 | **LGPL-3.0-only** | Postgres driver, used unmodified | 0003 |
| Authlib | BSD-3-Clause | Google OIDC | 0008 |
| Procrastinate | MIT | Postgres job queue | 0004 |
| React, Vite, React Router, TanStack Query | MIT | Frontend | 0002 |
| Lucide (`lucide-react`) | ISC + MIT (Feather-derived icons) | Primary icons. Keep both notices. | 0002 |
| React Icons | MIT wrapper. Per-set licences. | Gaps only, and only from MIT or Apache sets (Tabler, Phosphor, Heroicons, Radix). **Never** Typicons (CC-BY-SA), Simple Icons (brand logos) or Game Icons. | 0002 |
| Radix UI primitives | MIT | Accessible components (Phase 2) | 0002 |
| Storybook, Vitest | MIT | Component catalogue, unit tests | 0002 |
| Playwright | Apache-2.0 | E2E and visual tests (browser binary licences not verified) | 0002 |
| PostgreSQL 16 | PostgreSQL licence | Database | 0003 |
| fake-gcs-server | BSD-2-Clause | GCS emulator for CI | 0003 |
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
| gitleaks (CLI) | MIT | Secret scan in CI. The `gitleaks-action` is a proprietary EULA and is **not used**. | skeleton |
| osv-scanner, pip-audit | Apache-2.0 | Dependency scans in CI | skeleton |
| ruff, mypy | MIT | Python lint and type-check | skeleton |
| pnpm | MIT | JS package manager | skeleton |

## Fonts and assets

| Asset | Version | Licence | Use | Where |
| --- | --- | --- | --- | --- |
| Archivo (variable, width and weight axes), Omnibus-Type | `@fontsource-variable/archivo` 5.3.1 | **OFL-1.1**. Copyright 2020 The Archivo Project Authors; no Reserved Font Name declared (checked in the package's LICENSE, 2026-12-11) | Brand typeface for UI, slides and video (design/brand/README.md) | Latin woff2 files unmodified, with `OFL.txt`, in `design/brand/fonts/archivo/` |
| ONEBE logo, mark, app icon, favicon | n/a | Original work for GG Life, generated by `design/brand/tools/build_logo.py` | Brand identity | `design/brand/` |

Also confirmed OFL-1.1 on 2026-12-10 and not chosen: Inter and Orbitron (used by GG Life's site, avoided so ONEBE doesn't copy it), IBM Plex Sans ("Plex" is a reserved font name), Space Grotesk, JetBrains Mono, Manrope, Sora.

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
