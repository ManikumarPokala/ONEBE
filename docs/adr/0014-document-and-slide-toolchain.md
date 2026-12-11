# ADR 0014: Document and slide toolchain (PPTX, PDF, stills, font instancing)

- Status: Accepted
- Date: 2026-12-11
- Workstream: ws:media. Affects ws:platform (the media worker image) and ws:quality (CI checks, review stills).

## Context
The slide template must produce a 16:9 deck as **PPTX and PDF** (PRD §5 export list "PPTX/PDF slides"; E13-S02, E15-S04), and the handout template an A4 **PDF** per lesson (E13-S03). Both must use the brand tokens and the Archivo typeface (ADR 0012), render from code (CLAUDE.md Rule 1), use only free licences that allow commercial use (Rules 4 and 5), and be deterministic enough to test. Reviewers also need PNG stills of each output for the Phase 2 approval pack.

Phase 1 only listed candidates in `docs/THIRD_PARTY_LICENSES.md` section 2, with no ADR: WeasyPrint for "PDF handouts (Phase 5)", python-pptx for "PPTX slides (Phase 5)", and ReportLab "only if needed". ADR 0007 covers the video renderer and FFmpeg only, and says nothing about documents. This ADR records the choices made in Phase 2, deliverable 6, and reconciles them with that plan: **ReportLab replaces the planned WeasyPrint** for both PDFs, for the reasons below.

Licences below were checked on 2026-12-11 in each package's LICENSE file and metadata in `services/media/uv.lock`, and by `scripts/check_licences.py`.

## Options

### 1. Writing PPTX

| | **A. python-pptx** | B. PptxGenJS | C. Hand-written OOXML |
| --- | --- | --- | --- |
| Fit | Python, runs in the same worker as the video templates. Shapes, text, pictures, notes and theme parts, with lxml for anything it does not wrap (theme fonts) | Good API, but needs a Node runtime inside the Python media worker | Total control, but we would rebuild the package format and relationships |
| Licence | MIT (1.0.2) | MIT | n/a |
| Maintenance | Quiet: 1.0.2 is from 2024-08-07, so it is pinned in `uv.lock`. The OOXML format it writes is stable | Active | Ours |
| Cost | Free | Free | Free, but high effort |

### 2. PDF engine (handout and slide deck)

| | **A. ReportLab (open-source toolkit only)** | B. WeasyPrint | C. Headless Chromium print-to-PDF |
| --- | --- | --- | --- |
| Fit | Exact positioning, the platypus flow layout for the handout, TrueType embedding as subsets, and an `invariant` mode that makes output byte-identical across runs (tested). The same canvas API can redraw slide geometry | HTML and CSS paged media. Strong for flowing text, but fixed slide geometry has to be expressed in CSS, and it adds pydyf, tinycss2 and cssselect2 plus Pango through cffi | Full browser layout. Several hundred MB of browser in the worker image (estimate), and print-to-PDF output is harder to pin byte for byte |
| Licence | BSD-3-Clause (5.1.3). The paid "ReportLab Plus" (RML, PageCatcher) and the GPL pyRXP are **not** used | BSD-3-Clause; Pango is LGPL | BSD-3-Clause / Apache-2.0 (Playwright and Chromium) |
| Variable fonts | No: needs static instances (section 5) | Yes, through Pango | Yes |
| Cost | Free, small, pure Python with C accelerators | Free | Free, but a large image and slower cold starts on Cloud Run Jobs |

### 3. Slide-deck PDF

| | **A. Redraw the generated PPTX with ReportLab** (`onebe_media.deck_pdf.build_deck_pdf`) | B. Convert the PPTX with headless LibreOffice (`soffice --convert-to pdf`, or Gotenberg) | C. Lay the PDF out separately from the deck model |
| --- | --- | --- | --- |
| Fit | Reads the PPTX back with python-pptx and draws the shapes, pictures and text at the same geometry. The PDF follows the PPTX by construction, Archivo is embedded, speaker notes (quiz answers) are never drawn, and the output is byte-identical across runs. It covers only the features the template uses, and it raises if a paragraph needs more lines than its box reserved | A real office engine renders the file. But it is a second text engine that also differs from PowerPoint, it needs Archivo installed in the image, and it adds a large dependency (estimate: several hundred MB) and a slow process start to every conversion | Two layouts of the same content drift apart over time |
| Licence | Our code on BSD-3-Clause and MIT libraries | LibreOffice: MPL-2.0, with some components under LGPL-3.0-or-later. Gotenberg: MIT, but it wraps LibreOffice and Chromium | Our code |
| Line breaks | Set by ONEBE's own wrapping with Archivo's metrics. Balanced titles are written into the PPTX as explicit `<a:br/>` breaks, so they match. Text that PowerPoint wraps itself can break slightly differently there | LibreOffice's own breaks, which can also differ from PowerPoint | Ours |
| Cost | Free, about 0.2 s for the 8-slide sample | Free, but a heavier image and slower jobs | Free, but double the maintenance |

### 4. Review stills (PNG)

| | **A. pypdfium2 (dev dependency only)** | B. Poppler (`pdftoppm`, pdf2image) | C. PyMuPDF |
| --- | --- | --- | --- |
| Fit | Rasterises the real PDFs with PDFium, so a still shows the actual file | Good rendering | Good rendering |
| Licence | Apache-2.0 / BSD-3-Clause. It bundles PDFium (BSD-3-Clause) and permissive dependencies; its metadata is free text, so it has a version-pinned gate exception | **GPL-2.0 / GPL-3.0** (Poppler) | **AGPL-3.0** or a paid licence. Not allowed (THIRD_PARTY_LICENSES rules) |
| Shipped | No: dev group only, never in the worker image | — | — |

### 5. Archivo for ReportLab

| | **A. fontTools `instantiateVariableFont`, cached at build time** | B. Commit static Archivo TTFs from google/fonts | C. Use a different font in PDFs |
| --- | --- | --- | --- |
| Fit | Generates each needed static instance (weight and width) from the single verified variable TTF (sha256 recorded, ADR 0012) into `services/media/build/cache`, which is git-ignored. Deterministic, and only the instances the templates use | Works, but adds many binaries to a public repository (allowed for OFL fonts under B-002) and a second set of files whose provenance needs recording | Breaks the brand |
| Licence | fontTools: MIT (4.69.1). The instances are OFL-1.1 like the source font (no Reserved Font Name), and OFL allows embedding subsets in documents | OFL-1.1 | — |

## Decision
- **1A:** python-pptx writes the PPTX. The deck names Archivo on every run and in its theme fonts. python-pptx cannot embed fonts, so viewers need Archivo installed (free, OFL) or their app substitutes a fallback. PPTX cannot express Archivo's width axis or in-between weights, so slides use the Regular and Bold instances.
- **2A:** ReportLab (open-source toolkit only) writes the A4 handout and the slide-deck PDF, with Archivo embedded as subsets and `invariant=1`. **WeasyPrint, planned in Phase 1, is not used.** It stays a candidate if HTML lesson exports ever need a PDF rendering.
- **3A:** `build_deck_pdf(pptx_path, pdf_path)` draws the deck PDF with ReportLab from the PPTX geometry: one 16:9 page per slide, no speaker notes. The documentation says plainly that line breaks can differ slightly from PowerPoint's rendering of the PPTX. No LibreOffice in the image.
- **4A:** pypdfium2, in the dev group only, rasterises both PDFs into the committed review stills.
- **5A:** fontTools makes static Archivo instances for ReportLab at build time, into a git-ignored cache. Video text uses the variable font directly through Pango (ADR 0007).

## Deployment assumption (copyleft components)
The media worker image also contains GPL and LGPL components: FFmpeg with libx264 and libx265 (the apt package and PyAV's bundled libraries), Pango, Cairo and GLib, the GCC runtime bundled in SciPy and NumPy (libgfortran, and libgcc_s in SciPy), and libquadmath, which only SciPy bundles (details in `docs/THIRD_PARTY_LICENSES.md`). The toolchain in this ADR adds none of these: python-pptx, ReportLab, fontTools and pypdfium2 are MIT, BSD or Apache.

Using them unmodified without source obligations rests on one assumption: **one legal entity builds the container images, owns the GCP project and its private Artifact Registry, and runs the images there** (Cloud Run Jobs). Google is then only a hosting provider, and that is not distribution. GPLv3 §2 allows conveying "to provide you with facilities for running those works", and GPLv2 is commonly read the same way.

If an image, or the binaries in it, ever pass to another legal entity, that is distribution. ONEBE must then either:
- meet the obligations: a GPL source offer for FFmpeg, x264 and x265, plus LGPL notices and relinking rights for the LGPL libraries (dynamic linking on Linux makes relinking straightforward); or
- remove the GPL parts: encode H.264 with a permissive encoder (OpenH264, BSD-2-Clause, or a hardware encoder) and build PyAV without x264 and x265.

Confirmed by the PO on 2026-12-11 (**Q-10** in `docs/delivery/BLOCKERS.md`): a single legal entity (GG Life) builds, owns and runs the images internally with no external distribution.

## Consequences
- The slide template has two outputs from one layout: the PPTX, and a PDF that follows its geometry. As a second guard behind the templates' own fit checks, the PDF build raises if a paragraph needs more lines than its box reserved.
- PDFs are byte-identical across runs (`invariant=1`, tested).
- python-pptx's quiet upstream is a maintenance risk. It is pinned, and its use is small enough to replace with direct OOXML if it is ever abandoned.
- Four media dependencies carry free-text licence metadata (pyglet, ReportLab, SciPy, pypdfium2). Their gate exceptions are pinned to the reviewed versions, so every upgrade forces a licence re-check.
- If a Phase 5 feature needs PPTX-faithful rendering, for example PowerPoint-identical line breaks, revisit option 3B and its image cost then.
