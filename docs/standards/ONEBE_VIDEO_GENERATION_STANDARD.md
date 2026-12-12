# ONEBE Platform-Wide Video Generation Standard

**Document ID:** `ONEBE-STD-VID-001`  
**Version:** `1.0.0`  
**Status:** Active Engineering Standard  
**Applies To:** All courses, subjects, languages, aspect ratios, and media pipelines across `apps/api`, `services/media`, `contracts`, and `apps/web`.

> **Core Principle:** **Standardize production quality, not visual appearance.**  
> Every ONEBE educational video must meet uniform standards for pedagogy, visual polish, motion clarity, audio mastering, subtitle accessibility, and automated QA — while adapting its color system, typography treatment, iconography, diagram style, and pacing to fit the subject matter and audience.

---

## 1. Educational Content Quality Standards

Every generated lesson video must:
1. **State clear learning objectives** in the opening sequence and align every subsequent scene to at least one objective.
2. **Follow a logical pedagogical arc:** Hook / Framing → Core Concept Explanation → Worked Example or Concrete Demonstration → Guided Practice / Process Breakdown → Synthesis & Actionable Takeaway.
3. **Use subject-appropriate examples and visual aids** (never forcing gaming maps onto software engineering lessons, or abstract boxes onto data-driven business lessons).
4. **Maintain consistent terminology** across narration, on-screen headings, diagrams, and subtitles.
5. **Avoid unnecessary repetition and unsupported facts:** All factual claims originate from verified course/lesson content and source-tagged knowledge bases.
6. **Cover the complete lesson script:** Narration and visuals must represent the full lesson without silently dropping body paragraphs, drills, or takeaways.

---

## 2. Visual Design Quality Standards

1. **Typography & Hierarchy:** Clear 4-level hierarchy (Kicker/Meta → Scene Title → Primary Content / Diagram Label → Caption/Footnote), scaled proportionally to canvas dimensions and aspect ratio.
2. **Safe Margins & Alignment:** Strict outer safe zones (≥ 5% horizontal, ≥ 4.5% vertical) plus dedicated non-overlapping bottom subtitle safe zone so captions never obscure primary visuals.
3. **Color Contrast:** Minimum WCAG 2.2 AA contrast (≥ 4.5:1 for normal text, ≥ 3.0:1 for large headings and UI/graphic elements) across every visual theme (both light editorial and dark technical/tactical themes).
4. **Zero Text Clipping or Truncation:** No mid-word slicing (e.g., `"smoke toss an"`). Text must wrap cleanly on word boundaries, auto-size or split across balanced cards, and never overflow its container bounds.
5. **Zero Element or Label Collisions:** Header breadcrumbs must never collide with scene pills; decorative motifs must position dynamically below measured title bounds; map/diagram/chart labels must use collision-free placement with high-contrast pill backdrops.
6. **Balanced Density & No Empty Canvases:** Scenes must fill 45%–82% of the active visual stage with meaningful structured visuals (numbered cards, multi-step diagrams, code/formula panels, charts, comparison tables, spatial schematics). Never leave > 70% of the stage blank with a single orphan bullet or tiny 2-box diagram.
7. **No Generic Placeholder Graphics or Strings:** Zero `TODO`, `TBD`, `Lorem ipsum`, `placeholder`, or empty stub assets in final outputs.

---

## 3. Motion Graphics and Animation Standards

Motion must **clarify understanding**, never distract:
1. **Purposeful Opening & Closing Motion:** Smooth eased entrance choreography (accent bar sweep, title/badge glide-in, subject artwork reveal) and deliberate closing synthesis transition.
2. **Beat-Synchronized Progressive Reveals:** Visual elements synchronize directly with actual narration segment timestamps:
   - **Key Points / Lists:** Progressive card-by-card reveal with active-item spotlight (accent border, subtle elevation, dimming of unvisited items).
   - **Diagrams & Processes:** Sequential node activation + animated connector arrow drawing + active-stage highlight ring.
   - **Charts:** Animated bar/line growth from baseline to target values with numeric data labels and category spotlighting.
   - **Spatial / Tactical Schematics:** Animated route drawing (`0% → 100%`) with directional arrowheads, pulsing active markers, and collision-free callout pills.
   - **Comparisons:** Structured left-to-right column build and synchronized row spotlighting.
   - **Code / Terminal / Formula Panels:** Progressive line-by-line or step-by-step highlight tracking the narrator's explanation.
   - **Callouts / Takeaways:** Animated accent rail, subject icon emblem, and structured takeaway card reveal.
3. **Smooth Scene Transitions:** Eased cross-dissolve or directional slide/wipe transitions (0.35 s–0.50 s) between scenes — never unintended abrupt hard cuts.
4. **Continuous Visual Continuity:** Smoothly advancing lesson progress rail and subtle chapter indicator across the entire timeline.
5. **Consistent Timing:** Standardized cubic ease-out (`1 - (1 - t)^3`) for entrances and ease-in-out for transitions.

---

## 4. Subject-Aware Visual Treatment System

ONEBE implements a **configurable visual style registry** (`apps/api/src/onebe_api/visual_styles.py`) that automatically classifies lessons by subject, course metadata, and content signals — while allowing designers to override the visual style explicitly in the API and Video Workspace.

| Style ID | Target Subject Families (Examples, Not Exhaustive) | Visual Aesthetic & Palette | Preferred Motion & Components |
|---|---|---|---|
| `programming_studio` | Programming, Software Engineering, DevOps, Web/Systems | Dark slate IDE canvas (`#0F172A`), syntax-accent teal/cyan/amber (`#38BDF8`, `#34D399`, `#FBBF24`), monospace code/terminal panels, subtle dot-matrix grid | Line-by-line code/terminal highlight, architecture flow diagrams, clean slide-left transitions |
| `ai_ml_lab` | Artificial Intelligence, Machine Learning, Data Science | Deep indigo-obsidian canvas (`#111827`), violet/cyan tensor accents (`#818CF8`, `#22D3EE`, `#F59E0B`), neural/node network motifs | Pipeline/tensor flow animations, animated metric charts, cross-dissolve transitions |
| `math_science_board` | Mathematics, Physics, Chemistry, Biology, Engineering | Crisp studio ivory/blueprint (`#F8FAFC`), royal navy & cobalt (`#1E3A8A`, `#0284C7`, `#0D9488`), subtle graph-paper grid, derivation step cards | Step-by-step equation/process cards, animated curve/bar plots, clean fade transitions |
| `business_briefing` | Business, Finance, Management, Strategy, Marketing | Warm editorial parchment (`#FAF8F5`), executive charcoal & forest/gold (`#14532D`, `#B45309`, `#1D4ED8`), KPI & framework cards | Animated KPI/comparison matrices, executive bar/line charts, smooth slide transitions |
| `gaming_tactical` | Esports, BGMI, VALORANT, Free Fire, Competitive Strategy | High-contrast dark tactical HUD (`#0B141A`), emerald/amber/ember tactical accents (`#10B981`, `#F59E0B`, `#EF4444`), radar/elevation grid, telemetry header | Animated flank/utility paths, pulsing objective beacons, collision-free tactical callouts |
| `language_studio` | Language Learning, Communication, Phonetics, Writing | Warm daylight studio (`#FDFBF7`), terracotta/indigo/sage (`#C2410C`, `#3730A3`, `#0F766E`), pronunciation & vocabulary focus cards | Pronunciation/IPA highlight cards, side-by-side phrase comparisons, gentle dissolve |
| `editorial_clean` | General, Professional Skills, Cross-Disciplinary (Fallback) | Refined ONEBE daylight palette (`#F4F7F6`), deep pine & amber (`#0D6A57`, `#D97706`), layered elevated cards, subtle dot grid | Progressive numbered cards, balanced diagrams & takeaways, smooth cross-dissolve |

**Extensibility Rule:** Adding a new subject domain requires registering a new `VisualStyleSpec` entry and optional keyword classifier signals — never duplicating the rendering pipeline.

---

## 5. Narration & Audio Standards

Preserves the Product Owner–approved Kokoro-82M ONNX pipeline (`B-007` resolved):
1. **Engine:** Self-hosted Kokoro-82M ONNX (`onnxruntime` + `numpy` + unmodified `espeak-ng` subprocess G2P); `FakeTtsProvider` permitted only in `ONEBE_ENV=test`.
2. **Subject Pronunciation Lexicons:** Game packs and subject lexicons inject IPA overrides (`[term](/IPA/)`) plus technical-term normalization (`v4.7.0`, `48kHz`, `O(n log n)`, `%`, numeric ranges).
3. **Configurable Delivery:** Approved voice selection (including Indian English `hf_alpha`/`hm_omega`), speaking speed (`0.75×–1.35×`), narration volume (`0.25–1.50`), optional procedural royalty-free music bed, and music volume (`0.05–0.50`).
4. **Audio Mastering:** 48 kHz stereo PCM → AAC (`192 kbps` standard / `256 kbps` archival), two-pass linear EBU R128 loudness normalization (`I=-16 LUFS`, `TP=-1.5 dBTP`, `LRA=11`), FFmpeg `sidechaincompress` music ducking (≥ 4.5 dB separation during speech), and non-boosting ceiling limiter (`alimiter=limit=0.8414:level=disabled`).
5. **Strict Error Policy:** Mandatory narration failures must fail with HTTP 503 Problem Details — never silently substituting placeholder tones, silence, or music-only tracks.

---

## 6. Subtitles & Accessibility Standards

1. **Exact Audio Synchronization:** Every cue timestamp derives from actual synthesized segment PCM durations and trimmed speech boundaries.
2. **Readability & Safe Placement:** Max 2 lines per cue, ≤ 42–56 characters per line (adapted to aspect ratio), high-contrast dark backdrop pill (≥ 10:1 text contrast), positioned inside the dedicated bottom safe zone.
3. **Dual Delivery:** Embedded `mov_text` subtitle stream inside MP4 **and** standalone downloadable WebVTT (`.vtt`) + optional SRT export.
4. **Multilingual Readiness:** UTF-8 preservation across WebVTT, `mov_text`, and Unicode font fallback; language metadata tagged in container streams.

---

## 7. Technical Export Profiles (Configurable, Non-Hardcoded)

| Profile ID | Label | Dimensions | Aspect | FPS | Video Codec / Quality | Audio Codec / Bitrate | Typical Use |
|---|---|---|---|---|---|---|---|
| `hd_landscape` *(default)* | Full HD 1080p (16:9) | `1920×1080` | `16:9` | `30` | H.264 High, CRF 20, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 192 kbps | Standard web & LMS courses |
| `web_fast_720p` | Web Fast 720p (16:9) | `1280×720` | `16:9` | `30` | H.264 High, CRF 22, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 128 kbps | Low-bandwidth / rapid preview |
| `portrait_short` | Portrait 1080×1920 (9:16) | `1080×1920` | `9:16` | `30` | H.264 High, CRF 20, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 192 kbps | Mobile-first vertical micro-lessons |
| `square_social` | Square 1080×1080 (1:1) | `1080×1080` | `1:1` | `30` | H.264 High, CRF 20, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 192 kbps | Embedded cards & social feeds |
| `archival_hd` | Archival Master 1080p60 | `1920×1080` | `16:9` | `60` | H.264 High, CRF 16, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 256 kbps | High-bitrate archival master |
| `uhd_4k` | Ultra HD 4K (16:9) | `3840×2160` | `16:9` | `30` | H.264 High, CRF 18, `yuv420p`, `+faststart` | AAC-LC 48 kHz Stereo 256 kbps | Large-screen / 4K publishing |

All profiles preserve BT.709 color metadata, responsive layout recalculation (no stretching), and embedded subtitles.

---

## 8. 15-Stage Reusable Video Production Pipeline & Architecture Mapping

| Stage | Responsibility | Primary ONEBE Module(s) | Inputs → Outputs | Validation / Error Gate |
|---|---|---|---|---|
| 1 | Course & lesson understanding | `courses.py`, `media_service.py` | Course + Lesson JSON → normalized lesson model | Missing/invalid lesson raises `404`/`422` |
| 2 | Learning objective extraction | `media_agent.py` | Lesson explanation, examples, drills, scenarios → structured objectives | At least 1 objective extracted per lesson |
| 3 | Content & narration preparation | `media_agent.py`, `tts.py` | Lesson sections → ordered sentence segments + pause budgets | Preserves full script; sentence order verified |
| 4 | Subject & audience classification | `visual_styles.py` *(new)* | Course/pack metadata + lesson text → `SubjectClassification` | Deterministic confidence + fallback `editorial_clean` |
| 5 | Visual style selection | `visual_styles.py` *(new)* | Requested style or auto classification → `VisualStyleSpec` | Unknown style raises `400` |
| 6 | Scene & storyboard planning | `media_agent.py` | Lesson + style + objectives → schema-valid scenes + beats | Validated against `storyboard-scene.schema.json` |
| 7 | Visual asset generation / retrieval | `media_service.py`, `storage.py` | Storyboard scenes → SVG schematics, thumbnails, cached assets | Path-safe storage, SHA-256 scene fingerprints |
| 8 | Graphics & animation generation | `scene_renderer.py`, `motion_engine.py` *(new)* | Scenes + style + export profile + segment timings → animated motion frames + transitions + layout telemetry | Zero text overflow, zero label collisions, responsive layout |
| 9 | Narration synthesis | `tts.py` | Segments + lexicon + voice + speed → 48 kHz PCM/WAV + real timings | Retries + strict `TtsSynthesisError` (HTTP 503) |
| 10 | Subtitle generation & sync | `media_service.py` | Real segment speech windows → WebVTT + embedded `mov_text` | Monotonic non-overlapping cues within duration |
| 11 | Audio mixing & mastering | `audio_mixing.py` | Narration WAV + procedural bed + options → mastered stereo 48 kHz WAV | Two-pass EBU R128 + `sidechaincompress` + `alimiter` |
| 12 | Video rendering & editing | `media_service.py` | Animated keyframe timeline + transitions + mastered WAV + VTT + `ExportProfile` → final MP4 | FFmpeg strict exit check; per-scene clip reuse cache |
| 13 | Automated quality validation | `video_qa.py` *(new)*, `audio_mixing.py` | Final MP4 + WAV + VTT + layout telemetry + storyboard → structured `VideoQualityReport` | Automated checks across Video, Audio, Subtitles, Visual Layout, Educational Coverage |
| 14 | Human review & approval | `VideoWorkspacePage.tsx`, `ReviewPage.tsx`, `routes/courses.py` | Quality report + scene/video preview → Reviewer approval or targeted revision | Explicitly separates Automated Technical Pass from Subjective Human Review |
| 15 | Final export & publishing | `export_service.py`, `routes/exports.py` | Approved course + media assets + quality reports → deterministic ZIP package | Approval gate (`409` if unapproved), SHA-256 manifest |

**Targeted Scene Regeneration:** Each scene stores a composite fingerprint (`scene_content_hash + visual_style + export_profile + audio_options`). Updating or regenerating a single scene invalidates only that scene's cached narration/visual segment and preserves all untouched scenes intact.

---

## 9. Platform-Wide Quality Assurance Criteria

Every generated video persists a structured `quality_report` JSON document (returned in API telemetry and stored as a reviewable metadata payload) with **two explicitly separated sections**:

### Section A — Automated Technical Validation (Deterministic, Machine-Checked)
1. **Video Technical Checks:** Valid MP4 container, expected codec (`h264`), exact target dimensions (`width × height`) matching `export_profile`, valid frame rate, non-empty size, zero unexpected black frames (`ffmpeg blackdetect`), zero missing scenes, zero render errors.
2. **Audio Technical Checks:** Narration asset present (when enabled), 48 kHz stereo mastered stream, non-silent RMS, spectral speech verification (`looks_like_speech`), zero clipping (`true_peak_dbtp <= -1.0`), EBU R128 loudness in broadcast band (`-20` to `-12 LUFS`), A/V duration parity (`|Δ| <= 0.6s`), music ducking separation (`>= 4.5 dB` when music enabled).
3. **Subtitle Technical Checks:** Valid `WEBVTT` header and cues, monotonic non-overlapping timestamps, zero out-of-range timestamps, coverage of all spoken scenes, embedded `mov_text` stream present.
4. **Visual Layout & Composition Checks:** Zero clipped/mid-word truncated labels, zero bounding-box collisions between header/badges/markers/zones/nodes, zero blank/low-entropy frames (measured pixel variance & active-stage occupancy), zero placeholder strings (`TODO`, `TBD`, `Lorem ipsum`, `placeholder`).
5. **Educational Structural Checks:** Non-empty learning objectives, scene-to-narration alignment, presence of concrete examples/practice/takeaway, full lesson script coverage, zero repetitive back-to-back identical layouts.

### Section B — Subjective Human Visual & Educational Review (Never Auto-Passed)
Always initialized with `status: "pending_human_review"` and explicit checklist prompts for human reviewers:
- Visual craftsmanship & subject appropriateness (does it look professionally designed for this discipline?)
- Motion clarity & pacing (are transitions and highlights helpful rather than rushed or distracting?)
- Pronunciation & voice naturalness (domain terms, regional accent clarity, music balance)
- Pedagogical clarity & learner engagement

**Non-Negotiable Honesty Rule:** Automated checks passing yields `technical_status = "passed"`, **never** `"visually_approved"`. Visual and educational excellence always requires human inspection.
