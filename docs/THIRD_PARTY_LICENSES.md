# Third-Party Licences

Every third-party library, tool, asset, font and template ONEBE uses is recorded here (CLAUDE.md Rules 4 and 5). Models are recorded in [MODEL_EVALUATION.md](MODEL_EVALUATION.md).

Rules:
- Only licences that allow commercial use at zero cost. Allowed by default: MIT, ISC, BSD-2/3-Clause, Apache-2.0, PSF-2.0, Python-2.0, BlueOak-1.0.0, 0BSD, Zlib, Unlicense, OFL-1.1, CC0-1.0, public domain.
- Allowed with care: MPL-2.0 (file-level copyleft, used unmodified), and LGPL and GPL components used unmodified **inside ONEBE's internal server-side services, which are never distributed** outside GG Life. GPL obligations attach to distribution, and running software on our own servers is not distribution. Each such component is listed here with how it is used.
- **Deployment assumption (not distributed).** "Never distributed" holds only while **one legal entity** builds the container images, owns the GCP project and its private Artifact Registry, and runs the images there (Cloud Run Jobs). Google is then only a hosting provider (GPLv3 §2 allows conveying "to provide you with facilities for running those works"; GPLv2 is commonly read the same way). If an image, or the binaries in it, pass to **another legal entity** (for example if the builder and the owner of the GCP project are different companies), that is distribution. Confirmed by the PO on 2026-12-11 (`Q-10` in `docs/delivery/BLOCKERS.md`): a single legal entity (GG Life) builds, owns and runs the images internally with no external distribution. See ADR 0014.
- **Distribution trigger.** If ONEBE (or a container image of it) is ever distributed to a third party, or the repo is given an open-source licence (B-001), every GPL and LGPL item below must be reviewed first. That means meeting the source and notice obligations (a GPL source offer for FFmpeg, x264 and x265 in the apt package and the PyAV wheel; LGPL notices and relinking rights for Pango, Cairo, GLib, GnuTLS, libquadmath and the other LGPL libraries, which dynamic linking on Linux makes straightforward), or removing the GPL parts. Planned mitigations: encode H.264 with a permissive encoder (OpenH264, BSD-2-Clause, or a hardware encoder) instead of libx264, build PyAV against an LGPL FFmpeg without x264 and x265, run FFmpeg only as a CLI, and run Kokoro without the GPL G2P extras (feasibility unverified, ADR 0006).
- **Public repository (B-002).** No third-party binary (wheels, model weights, FFmpeg builds, non-OFL fonts) is committed to this repository while it is public. OFL fonts may be committed, always with their `OFL.txt` and copyright notice. Pinned copies go in a private package or artifact store. Container images go in a private Artifact Registry, never a public registry.
- Not allowed: AGPL in anything we run as a network service, non-commercial (NC) licences, share-alike assets in shipped UI, source-available licences with paid tiers (for example Remotion), and proprietary EULAs.
- A dependency is listed here **in the same PR that adds it**. CI enforces these rules on every installed package (`scripts/check_licences.py`, E18-S04). Allow-listed licences pass. Anything copyleft, restricted, unknown or unrecognised fails unless that script names an exception matching its exact licence string. Current exceptions: psycopg, psycopg-binary and psycopg-pool (LGPL-3.0-only), caniuse-lite (CC-BY-4.0, build-time data), and four packages whose metadata is free text the parser cannot judge: pyglet, ReportLab, SciPy and pypdfium2 (services/media, below). An exception matches the exact licence string, or the first line of multi-line metadata. The four free-text exceptions are also **pinned to the reviewed version** (pyglet 2.1.19, ReportLab 5.1.3, SciPy 1.18.1, pypdfium2 5.15.2), because free text can hide a change below its title line: any upgrade fails the gate until its licence files are re-checked and the exception and this file are updated. The SPDX exceptions (psycopg, psycopg-pool, caniuse-lite) are not version-pinned, because a licence change would change their exact string. A dual licence (`X OR Y`) passes when at least one option is allow-listed, and ONEBE uses it under that option. Every part of an `AND` must pass, and `X WITH exception` passes only for a recognised SPDX exception.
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
| Alembic | 1.20.1 | MIT | Database schema migrations (ADR 0003) |
| Authlib | 1.9.11 | BSD-3-Clause | Google OIDC PKCE (`rfc7636`, ADR 0008) |
| joserfc | 1.8.0 | BSD-3-Clause | RS256 OIDC `id_token` verification against Google JWKS (ADR 0008) |
| httpx | 0.29.0 | BSD-3-Clause | HTTP client for Google OIDC discovery and token exchange |
| psycopg, psycopg-binary | 3.3.10 | **LGPL-3.0-only** | PostgreSQL driver, used unmodified in an internal service (ADR 0003). Gate exception. |
| Procrastinate | 3.12.0 | MIT (LICENSE.md checked 2026-12-11) | PostgreSQL job queue for the workflow engine worker (ADR 0004). Its SQL schema is vendored unmodified, with its copyright notice, in `apps/api/alembic/versions/sql/procrastinate_3.12.0_schema.sql` (migration 0002). Supports PostgreSQL 13+ and psycopg 3 (we run PostgreSQL 16 in CI; also tested locally on 15 and 18). Its `sqlalchemy` extra (SQLAlchemy ~=2.0) is not used. |
| psycopg-pool | 3.3.4 | **LGPL-3.0-only** | Connection pool required by Procrastinate (`psycopg[pool]`), used unmodified in internal services (ADR 0004). Gate exception. |
| croniter | 7.0.0 | MIT | Cron parsing for Procrastinate periodic tasks (the engine sweep) |
| asgiref | 3.13.0 | BSD-3-Clause | Runs Procrastinate's synchronous tasks in worker threads |
| attrs, python-dateutil, tzdata, packaging | 26.1.0, 4.0.0, 2026.6, 26.4 | MIT, BSD-3-Clause, Apache-2.0, Apache-2.0 OR BSD-2-Clause | Procrastinate dependencies (some were already present transitively) |
| pytest, pytest-cov, coverage | 9.2.0, 7.1.0, 7.18.0 | MIT, MIT, Apache-2.0 | Tests (dev) |
| httpx2 | 2.18.1 | BSD-3-Clause | Test client transport; Starlette 1.10 deprecates `httpx` for this (dev) |
| ruff, mypy | 0.17.6, 2.4.1 | MIT | Lint, format, type-check (dev) |
| certifi | 2026.11.20 | **MPL-2.0** | CA bundle for TLS verification, used unmodified (runtime via httpx, dev via httpx2) |
| pathspec | 1.1.1 | **MPL-2.0** | Path matching for mypy, used unmodified (dev, transitive) |
| jsonschema[format-nongpl] (with referencing, jsonschema-specifications, rpds-py, attrs) | 4.26.0 | MIT (format checkers include transitive `fqdn` **MPL-2.0**, used unmodified; see contracts/ above) | **Runtime**: validates every model output against its JSON Schema (`onebe_api.llm`, ADR 0015), workflow step outputs (`onebe_api.engine`, ADR 0004, E06-S04), and game packs and contract documents (ADR 0010, E04-S01). Also contract tests (dev). |
| PyYAML, types-jsonschema, types-PyYAML | see contracts/ | MIT / Apache-2.0 | Contract tests, type stubs (dev) |
| pip-audit, pip-licenses | 2.10.1, 6.0.1 | Apache-2.0, MIT | Vulnerability and licence checks (dev; pip-licenses also in contracts/) |
| Pillow | 13.0.0 | MIT-CMU | Multi-scene 1080p PNG frame and thumbnail rendering in `apps/api` (`scene_renderer.py`) |
| onnxruntime | 1.32.0 | MIT | Local CPU neural TTS inference for Kokoro-82M ONNX (`tts.py`, ADR 0006, `B-007` resolved) |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (Linux wheel bundles OpenBLAS + libgfortran under GCC-exception-3.1) | Audio PCM tensor processing, Kokoro-82M style indexing, and procedural ambient music synthesis |
| flatbuffers, protobuf | 26.12.11, 7.37.0 | Apache-2.0, BSD-3-Clause | Transitive dependencies of `onnxruntime` |

System components for `apps/api` runtime (`apps/api/Dockerfile`, CI `API` job):

| Component | Licence | Use |
| --- | --- | --- |
| eSpeak NG (`espeak-ng`) | **GPL-3.0-or-later** | Internal server-side CLI grapheme-to-phoneme (G2P) subprocess for Kokoro-82M IPA phonemization (run strictly as an unmodified external subprocess in internal services per `Q-10`; zero GPL Python packages in `uv.lock`). |
| Kokoro-82M ONNX weights (`kokoro-v1.0.onnx` / `kokoro-v1.0.int8.onnx`, `voices-v1.0.bin`) | **Apache-2.0** (training data attributions: Koniwa CC BY 3.0, SIWIS CC BY 4.0) | Self-hosted neural TTS weights cached outside git (`ONEBE_TTS_MODEL_DIR`, gitignored `.data/models/kokoro/`, never committed to public repo per `B-002`). PO approved `B-007` on 2026-12-12. |

### services/media (`services/media/uv.lock`)
Brand video, slide and handout templates (Phase 2, deliverable 6; ADR 0007 for video, ADR 0014 for documents and slides). Licences were verified on 2026-12-11 from each package's metadata and its bundled LICENSE file in the locked environment, and confirmed by `scripts/check_licences.py`. Transitive packages are covered by the CI licence gate.

| Package | Version | Licence | Use |
| --- | --- | --- | --- |
| manim (Manim Community Edition) | 0.22.1 | MIT (LICENSE and LICENSE.community) | Scene renderer, Cairo backend (ADR 0007) |
| ManimPango | 0.7.1 | MIT. **On macOS and Windows** its wheels bundle Cairo, Pango, GLib, FriBidi, HarfBuzz, fontconfig, FreeType, pixman, Expat, libffi and libpng (listed in its LICENSE.bin). **On Linux there is no wheel** for 0.7.1 (`uv.lock` lists only the sdist plus macOS and Windows wheels, and the CI log shows `Built manimpango==0.7.1`): it is compiled from source and links the **system** Pango, Cairo and GLib dynamically (see the system components table). Pango, GLib and FriBidi are **LGPL-2.1-or-later**, and Cairo is LGPL-2.1 or MPL-1.1. The others are MIT, FreeType Licence, Old MIT or libpng. | Text shaping for Manim. Libraries used unmodified in the internal render worker. Never distributed (see the deployment assumption above). |
| pycairo | 1.29.2 | LGPL-2.1-only OR MPL-1.1 (used under MPL-1.1) | Drawing backend for Manim, unmodified. On Linux it builds against the system Cairo. |
| av (PyAV) | 19.0.2 | BSD-3-Clause. **Its wheels bundle FFmpeg 8.1 libraries plus libx264 and libx265.** Checked on 2026-12-11 in the macOS arm64 wheel (`avcodec_license()` and `avcodec_configuration()` through ctypes) and the manylinux_2_28 x86_64 wheel (`strings` on `av.libs/libavcodec-*.so`): the FFmpeg libraries are configured with `--enable-version3` but **without** `--enable-gpl` and report "LGPL version 3 or later", yet the same configuration enables `--enable-libx264 --enable-libx265`, and the wheel ships libx264 and libx265, which are **GPL-2.0-or-later**. The bundle as shipped is therefore treated as **GPL**. The Linux wheel also bundles LGPL libraries (GnuTLS, Nettle, GMP, libunistring). | Manim writes each scene clip through it, in-process, in the internal render worker. Never distributed (see the deployment assumption above). |
| Pillow | 13.0.0 | MIT-CMU | Image handling (Manim), PNG cropping |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 (metadata). **The Linux wheel** (manylinux_2_28 x86_64, checked 2026-12-11) bundles `numpy.libs/libscipy_openblas64_*.so`: OpenBLAS (BSD-3-Clause) and LAPACK (BSD-3-Clause-Open-MPI), with the GCC runtime libgfortran linked into it (**GPL-3.0-or-later WITH GCC-exception-3.1**), as its bundled licence text states. No libquadmath. The macOS arm64 wheel bundles no libraries (it links Apple's Accelerate). numpy is not in the apps/api or contracts lockfiles. | Manim dependency. The GCC Runtime Library Exception allows use and distribution of the runtime with non-GPL code. |
| scipy | 1.18.1 | BSD-3-Clause (LICENSE.txt). Its metadata is free text, so it has a version-pinned gate exception. **The wheels bundle** OpenBLAS and LAPACK (BSD-3-Clause), the GCC runtime **libgfortran and libgcc_s (GPL-3.0-or-later WITH GCC-exception-3.1)** and **libquadmath (LGPL-2.1-or-later)**. Checked 2026-12-11 in the installed macOS wheel (`scipy/.dylibs`: libgcc_s, libgfortran, libquadmath) and the manylinux_2_28 x86_64 wheel (`scipy.libs`: libgfortran, libquadmath, libscipy_openblas), against the licence text each wheel ships. | Manim dependency, used unmodified in the internal render worker. The runtime exception covers libgfortran and libgcc_s. libquadmath is LGPL and dynamically linked, so it stays replaceable. Never distributed (see the deployment assumption above). |
| networkx | 3.7 | BSD-3-Clause | Manim dependency |
| moderngl, moderngl-window, glcontext, pyglet, PyGLM, screeninfo, mapbox_earcut, isosurfaces, skia-pathops, svgelements, pydub, srt, cloup, click, rich, tqdm, watchdog, decorator, Pygments, beautifulsoup4, soupsieve | various | MIT / BSD / ISC / Apache-2.0 / Zlib; tqdm MPL-2.0 AND MIT. pyglet declares no licence in its metadata; its bundled LICENSE is BSD-3-Clause (gate exception). | Manim dependencies. The OpenGL path is not used: rendering uses Cairo. |
| python-pptx | 1.0.2 | MIT | PPTX slide decks (ADR 0014). Upstream is quiet, so the version is pinned in uv.lock. |
| XlsxWriter, lxml | 3.3.5, 6.2.1 | BSD-2-Clause, BSD-3-Clause | python-pptx dependencies. lxml also edits the deck's theme fonts. |
| ReportLab (open-source toolkit only) | 5.1.3 | BSD-3-Clause (LICENSE file; the metadata is free text, so it has a version-pinned gate exception). ADR 0014. | A4 PDF handouts and the slide-deck PDF. The paid "ReportLab Plus" (RML, PageCatcher) and pyRXP are **not** used. |
| fontTools | 4.69.1 | MIT | Static Archivo instances for ReportLab, generated at build time into a git-ignored cache |
| pydantic, pydantic_core | 2.14.4, 2.50.5 | MIT | Template input models (they mirror the storyboard-scene contract) |
| onnxruntime (with flatbuffers, protobuf) | 1.32.0 (26.12.11, 7.37.0) | MIT (Apache-2.0, BSD-3-Clause) | Kokoro-82M ONNX neural TTS inference (`services/media/src/onebe_media/tts.py`, ADR 0006) |
| pytest, ruff, mypy | 9.2.0, 0.17.7, 2.4.1 | MIT | Tests, lint, type-check (dev) |
| pypdf | 7.3.1 | BSD-3-Clause | PDF checks in tests: pages, embedded fonts (dev) |
| pypdfium2 | 5.15.2 | Apache-2.0 / BSD-3-Clause. It bundles PDFium (BSD-3-Clause) and its dependencies (FreeType, HarfBuzz, ICU, lcms, libjpeg-turbo, OpenJPEG, libpng, libtiff, zlib and others), all under permissive licences listed in its BUILD_LICENSES; its docs are CC-BY-4.0. Gate exception for the free-text metadata. | Rasterises the handout PDF and the slide-deck PDF into review stills (dev only, never shipped) |
| jsonschema, referencing, types-jsonschema | see contracts/ | MIT / Apache-2.0 | Contract-compatibility tests (dev) |
| pip-audit, pip-licenses | 2.10.1, 6.0.1 | Apache-2.0, MIT | Vulnerability and licence checks (dev) |
| certifi, pathspec | 2026.11.20, 1.1.1 | **MPL-2.0** | Used unmodified (transitive: requests, mypy) |

System components for services/media (not Python packages):

| Component | Licence | Use |
| --- | --- | --- |
| FFmpeg CLI (`ffmpeg`, `ffprobe`) | Depends on the build, all GPL with libx264 and libx265: **Ubuntu 24.04 `ffmpeg` 7:6.1.1-3ubuntu5** (CI and the planned image base) is **GPL-2.0-or-later**: checked 2026-12-11 in the `libavcodec60` .deb, whose embedded strings read "libavcodec license: GPL version 2 or later" and whose configuration has `--enable-gpl` and no `--enable-version3`. The **Homebrew 8.1.1** build used locally is **GPL-3.0-or-later**: `ffmpeg -L` says "version 3 of the License, or (at your option) any later version", and `ffmpeg -buildconf` shows `--enable-gpl --enable-version3 --enable-libx264 --enable-libx265`. | Run only as a subprocess, to concatenate, encode H.264 and AAC, normalise loudness and probe. Runs on our own servers and CI, never distributed (see the deployment assumption above). H.264 patent note: B-008. |
| Cairo (`libcairo2-dev`) | **LGPL-2.1 or MPL-1.1** | System library that pycairo builds and links against. Used unmodified. |
| Pango (`libpango1.0-dev`), with GLib, FriBidi and HarfBuzz | Pango, GLib, FriBidi: **LGPL-2.1-or-later**; HarfBuzz: Old MIT | System libraries for text. On Linux, ManimPango is built from source against them and links them dynamically (on macOS and Windows its wheels bundle their own copies). Used unmodified. |
| pkg-config | GPL-2.0-or-later | Build-time tool only (CI) |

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
| Ollama (developer machines only) | 0.13.5 | MIT (LICENSE "Copyright (c) Ollama", https://github.com/ollama/ollama/blob/main/LICENSE, checked 2026-12-11) | Optional local model runner for development (ADR 0015). Installed and run by the developer, outside the repository. **Not shipped**: not in any lockfile, container image or deployment. Model weights it downloads are never committed. |

## 2. Committed by the ADRs (checked before adoption, not yet installed)

| Component | Licence | Use / notes | ADR |
| --- | --- | --- | --- |
| React Icons | MIT wrapper. Per-set licences. | Gaps only, and only from MIT or Apache sets (Tabler, Phosphor, Heroicons, Radix). **Never** Typicons (CC-BY-SA), Simple Icons (brand logos) or Game Icons. | 0002 |
| Radix UI primitives | MIT | Accessible components (Phase 2) | 0002 |
| Storybook | MIT (tslib dependency 0BSD) | Component catalogue (Phase 2). Vitest is installed: section 1. | 0002 |
| vLLM | Apache-2.0 | Model server | 0005 |
| llama.cpp server | MIT | Optional local model runner (not chosen for now; Ollama is used, section 1) | 0005, 0015 |
| WeasyPrint | BSD-3-Clause | Planned in Phase 1 for PDF handouts. The Phase 2 handout and slide-deck PDFs use ReportLab instead (section 1); ADR 0014 records why. WeasyPrint stays a candidate for HTML lesson exports to PDF if one is ever needed. | 0014 |

## Fonts and assets

| Asset | Version | Licence (commercial use, $0) | Attribution and obligations | Use | Where |
| --- | --- | --- | --- | --- | --- |
| Archivo (variable, width and weight axes), Omnibus-Type | `@fontsource-variable/archivo` 5.3.1 | **OFL-1.1** (commercial use permitted, $0). Copyright 2020 The Archivo Project Authors; no Reserved Font Name declared (checked in the package's LICENSE, 2026-12-11) | Retain `OFL.txt` and copyright notice with the font files; do not sell the font files on their own; unmodified | Brand typeface for UI, slides and video (`design/brand/README.md`) | Latin woff2 files unmodified, with `OFL.txt`, in `design/brand/fonts/archivo/` and via `@fontsource-variable/archivo` |
| Archivo variable TTF (`Archivo[wdth,wght].ttf`), version 2.001 | google/fonts commit `6c70c829f09ea345d3590406693220ea35c6553f` | **OFL-1.1** (commercial use permitted, $0). Copyright 2020 The Archivo Project Authors; no Reserved Font Name. Checked on 2026-12-11 in the font's `name` table (IDs 0 and 13) and the `OFL.txt` published next to it in google/fonts. | Retain `OFL.txt` and copyright notice with the font files; do not sell the font files on their own; static build-time instances are never committed and never distributed standalone | Video text (Pango), and PDF handouts and the slide-deck PDF (ReportLab, through static instances generated at build time and embedded as subsets). The PPTX names the family only. | `design/brand/fonts/archivo/`, unmodified. Source URL and sha256 recorded in `design/brand/fonts/archivo/README.md` and verified by `services/media/tests/test_fonts_and_logo.py`. |
| Lucide icon set (`lucide-react`) | 1.89.0 | **ISC** (with Feather-derived icons under **MIT**; commercial use permitted, $0) | Retain the ISC (Lucide Contributors) and MIT (Feather / Cole Bemis) copyright and permission notices when distributing or bundling the web app | Primary and sole icon set across the web UI (61 unique icons / 62 semantic keys in `apps/web/src/components/icons.ts`, matching `docs/DESIGN_SYSTEM.md` §4) | Installed via `pnpm-lock.yaml` (`apps/web/package.json`) |
| ONEBE logo, mark, app icon, favicon and brand board | n/a | Original work for GG Life ($0, no third-party assets) | None (original code-generated work; no extracted game or third-party assets) | Brand identity | `design/brand/` (generated by `design/brand/tools/`: `build_logo.py`, `export_png.mjs`, `make_ico.py`), copied to `apps/web/public/` and `apps/web/src/assets/` |
| Empty-state schematic illustrations (5) | n/a | Original work for GG Life ($0, no third-party assets) | None (original inline SVGs in the board-and-route visual language) | Empty states (`courses`, `review`, `assets`, `history`, `results`) | `apps/web/src/components/EmptyState/illustrations.tsx` |
| Video, slide and handout brand templates and sample stills (14) | n/a | Original work for GG Life built with open-source toolchain (MIT/BSD/Apache-2.0/OFL-1.1 and internal-only MPL/LGPL/GPL; $0; see section 1 and ADR 0014) | Follow Archivo OFL-1.1 and section 1 deployment assumption (Q-10: single legal entity, no external image distribution) | Deterministic explainer video, 16:9 PPTX/PDF slides, A4 PDF handout | `services/media/` and `design/templates/samples/` |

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
