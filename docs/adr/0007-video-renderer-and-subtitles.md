# ADR 0007: Deterministic video renderer and subtitle timing

- Status: Accepted
- Date: 2026-12-10
- Workstream: ws:media

## Context
Each lesson gets a 2–5 minute animated explainer: 1920×1080, 30 fps, H.264 MP4, with narration and subtitles (PRD §5, §6). Diagrams, schematic maps, text and motion graphics must be **rendered from code**, so that a scene re-renders alone and **renders identically twice**. Scenes are declared in `contracts/schemas/storyboard-scene.schema.json`. No avatars or presenters. Rule 4 says to start from maintained open-source libraries with commercial-use licences, and to avoid tools needing paid company licences (CLAUDE.md names Remotion as one, and Motion Canvas as an example of a preferred option).

## Renderer options

| | **A. Manim Community Edition** | B. Motion Canvas | C. Revideo | D. Remotion | E. Hand-rolled (Pillow/Cairo frames + FFmpeg) |
| --- | --- | --- | --- | --- | --- |
| Fit | Python, headless CLI or API rendering, a vector scene graph, precise timing and easing. Fonts via Pango (custom brand fonts). Fits the Python backend and workers directly. | TypeScript. Excellent motion design, but rendering is driven through its editor and browser. Headless batch rendering is not first-class. | MIT fork of Motion Canvas with a headless rendering API (Node + headless browser) | React-based, excellent | Total control, but we rebuild easing, layout and text shaping |
| Licence (LICENSE files, 2026-12-10) | MIT | MIT | MIT | **Source-available. Company licence required** for for-profits with more than 3 employees ($25/seat/month or $100/month minimum) | Pillow MIT-CMU, pycairo LGPL/MPL |
| Maintenance | **Active**: v0.22.1 (2026-10-27), commits Dec 2026 | **Dormant**: last release 2024-12-14, last code commit 2025-02 | Moderate. **Repo moved to Midrender**, a commercial owner (2026) | Very active | Ours |
| Cost | Free. CPU rendering on Cloud Run Jobs | Free | Free | **Paid**, so it fails Rule 5 | Free |

CLAUDE.md gives Motion Canvas as a preferred example, but on 2026-12-10 it has had no release for two years. Its active fork has changed to commercial ownership, and it needs a Node plus browser runtime alongside our Python workers. Rule 4 asks for *well-maintained* libraries, so Manim CE is chosen and this deviation is recorded here.

## Assembly and encoding
**FFmpeg** (CLI, called as a subprocess) concatenates scene clips, muxes narration, normalises loudness (EBU R128 `loudnorm`) and encodes H.264 with libx264 (`-pix_fmt yuv420p -r 30 -s 1920x1080`).

- Licensing: FFmpeg built with libx264 is GPL. The exact version depends on the build: Ubuntu 24.04's `ffmpeg` 6.1.1 (CI and the planned image base) is GPL-2.0-or-later, and the Homebrew 8.1.1 build used locally is GPL-3.0-or-later (`--enable-version3`). Manim also loads FFmpeg in-process through PyAV, whose PyPI wheels bundle LGPL-3.0-or-later FFmpeg libraries together with libx264 and libx265 (GPL-2.0-or-later), so that bundle is treated as GPL. Details and evidence: `docs/THIRD_PARTY_LICENSES.md` (updated 2026-12-11). ONEBE runs both only on its own servers and never distributes them, so no source obligation arises. That rests on the deployment assumption recorded in THIRD_PARTY_LICENSES and ADR 0014: one legal entity builds, owns and runs the images (PO question Q-10). The distribution trigger in `docs/THIRD_PARTY_LICENSES.md` applies.
- **Patent note:** H.264 is patent-encumbered. Cisco's free patent coverage applies only to Cisco's prebuilt OpenH264 binary. The PRD requires H.264, so this is recorded as a risk for the PO (B-008), not a legal opinion.

## Subtitle timing options

| | **A. Timings from per-segment synthesis** | B. Forced alignment (e.g. a Whisper-based aligner) | C. Estimate from words per minute |
| --- | --- | --- | --- |
| Fit | Each narration segment (`narration.segments[]`) is synthesised separately. Its exact audio duration plus `pause_after_ms` gives cue start and end with no model. | Adds a second model and GPU or CPU cost to recover information we already have | Inaccurate |
| Rule 1 | Code only | Model | Code |

## Decision
- **Manim CE** renders each scene from its storyboard spec using ONEBE's brand template (Phase 2), to a lossless intermediate clip per scene.
- **Determinism:** pinned Manim, FFmpeg and font versions in the render container, no randomness (or a seeded generator from the scene id), and a fixed frame rate. A test renders the same spec twice and compares frame hashes (E11-S02).
- **Scene-level regeneration** re-renders only the changed scene, then re-runs the cheap concat and mux (E11-S04).
- **FFmpeg CLI** assembles, normalises loudness and encodes to the PRD format. Media QA uses `ffprobe` and `ebur128` (E11-S07).
- **Subtitles:** WebVTT generated from per-segment narration durations. No alignment model.
- **Rendering runs on CPU** in Cloud Run Jobs (ADR 0009), with **one task per scene in parallel** (Cloud Run Jobs task parallelism), so wall time is about the slowest scene plus the concat and mux, not the sum of all scenes. Narration segments are also synthesised in parallel. This parallelism is what makes the under-15-minute video target reachable: rendered serially at the assumed 4× real time, a 3.5-minute video would take about 14 minutes before narration. Cloud Batch Spot VMs are the fallback if measured render time or cost misses the targets.

## Consequences
- Rendering stays inside the Python worker image. No Node or browser runtime is needed on the media path.
- The Phase 2 video template is built as Manim scene classes and theme tokens.
- Render time per video is measured in Phase 5 against the under-15-minute target, and the result may tune ADR 0009.
