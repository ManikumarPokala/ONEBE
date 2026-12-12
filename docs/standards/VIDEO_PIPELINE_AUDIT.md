# ONEBE Video Pipeline Audit Report (Stage 1 Baseline)

**Audit Date:** 2026-12-12  
**Branch / Baseline:** `feat/kokoro-tts-voiceover-pipeline` (`339413f`)  
**Visual Reference Sample Inspected:** `renders/bgmi_kokoro_verification/bgmi_lesson_bf_emma_ducked.mp4` (161.9 s, 1920×1080, 30 fps, Kokoro-82M `bf_emma`, 5 scenes, 26 speech chunks, `-16.1 LUFS` / `-4.2 dBTP`)  
**Scope:** Platform-wide audit across `apps/api`, `services/media`, `contracts`, and `apps/web`.

---

## 1. Executive Summary

ONEBE's **audio, voiceover, and subtitle synchronization stack** is now production-ready (Kokoro-82M ONNX neural TTS, pronunciation lexicons, two-pass linear EBU R128 loudness mastering, automatic FFmpeg `sidechaincompress` music ducking, exact-PCM WebVTT + embedded `mov_text`, and strict failure propagation).

However, direct visual inspection of rendered frames from the baseline MP4 and a full code audit of `scene_renderer.py`, `media_agent.py`, `media_service.py`, `services/media`, and `VideoWorkspacePage.tsx` reveal that **the visual production layer still produces static, single-theme slides with visible layout defects, zero animation, hard cuts, and no visual QA**.

---

## 2. Capability Matrix

### A. Implemented and Working
- **Neural TTS & Lexicons (`apps/api/src/onebe_api/tts.py`, `services/media/src/onebe_media/tts.py`):** Kokoro-82M ONNX inference, 8 approved voices (including Indian English `hf_alpha`/`hm_omega`), IPA lexicon splicing, technical-term normalization, sentence-aware chunking under 510 tokens, retries, timeouts, and strict `TtsSynthesisError` (HTTP 503; zero silent fallbacks).
- **Audio Mixing & Mastering (`apps/api/src/onebe_api/audio_mixing.py`):** Procedural 48 kHz stereo ambient music beds, two-pass linear EBU R128 loudness (`-16 LUFS`, `-1.5 dBTP`), FFmpeg `sidechaincompress` ducking, non-boosting `alimiter`, and acoustic speech verification (rejects silence, sine tones, and music-only tracks).
- **Real-Audio Subtitle Sync (`apps/api/src/onebe_api/media_service.py`):** Sentence-level WebVTT cues derived from actual synthesized PCM durations plus embedded `mov_text` English captions.
- **Full-Lesson Narration Coverage (`apps/api/src/onebe_api/agents/media_agent.py`):** Complete lesson script narration across explanation paragraphs, examples, tactical breakdowns, drills, training routines, and scenarios.
- **Declarative Scene Contract (`contracts/schemas/storyboard-scene.schema.json`):** 7 schema-valid visual kinds (`title_card`, `bullet_points`, `tactical_map`, `diagram`, `chart`, `comparison`, `callout`) plus `beats` (`appear`, `highlight`, `draw`, `move`, `fade_out`).
- **Offline High-Quality Templates (`services/media/`):** Manim + Cairo/Pango template suite, PPTX/PDF decks, handouts, and EBU R128 QA helpers.
- **Storage, Versioning & Audio Controls (`storage.py`, `VideoWorkspacePage.tsx`, `AssetLibraryPage.tsx`):** Path-safe local/GCS storage, scene optimistic locking, voice/speed/volume/music controls, and live narration preview.

### B. Partially Implemented
- **Storyboard Visual Planning (`media_agent.py`):** Generates 5 schema-valid scenes, but uses a fixed 5-scene gaming-oriented sequence (always includes `tactical_map` even when a lesson is conceptual, mathematical, programming, or business-focused), puts only 1 bullet into `bullet_points` when a lesson has 1 example, and truncates drill labels blindly at 44 chars (`_safe_short(inst, 44)`).
- **Targeted Scene Regeneration (`media_service.py`):** Tracks per-scene SHA-256 `scene_fingerprints` and reports `reused_scene_count`, and supports `PUT /scenes/{id}` + single-scene LLM regeneration, but still re-renders the entire MP4 from scratch without caching per-scene rendered visual segments or motion keyframes.
- **Automated Quality Checks (`audio_mixing.py`):** Verifies WAV/MP4 audio acoustics, loudness, ducking, A/V duration parity, and VTT bounds — but does **not** check video geometry/codec profile compliance, black frames, text truncation/overflow, element collisions, blank/sparse scenes, placeholder strings, or educational objective alignment.

### C. Missing
1. **Subject-Aware Visual Treatment System:** Zero subject classification or visual theme/layout selection. Every course (whether Python, Calculus, Corporate Finance, Biology, Language Learning, or BGMI) is forced into a single flat light-gray + ONEBE teal slide theme.
2. **Motion Graphics & Smooth Scene Transitions:** `beats` in `storyboard-scene.schema.json` are completely ignored by `apps/api/src/onebe_api/scene_renderer.py`. Every scene renders one static PNG swapped on jarring hard cuts with zero entrance animations, zero progressive reveals, zero animated route/bar/diagram drawing, and zero smooth transitions.
3. **Subject-Rich Visual Components:** No code/terminal block renderer, no mathematical equation/derivation step renderer, no timeline/process milestone visual polish, no vocabulary/pronunciation card styling, and no adaptive data-card layouts.
4. **Configurable Export Profiles:** Resolution (`1920×1080`), aspect ratio (`16:9`), frame rate (`30 fps`), and encoding quality (`crf=20`) are hardcoded. No portrait (`9:16`), square (`1:1`), fast web (`720p`), or high-quality archival profiles exist.
5. **Platform-Wide Video Quality Report (Technical + Human Review Separation):** No unified per-video quality report combining Video, Audio, Subtitles, Visual Layout, and Educational Coverage checks with a clearly separated Subjective Review section.
6. **Video Workspace Visual Controls:** No visual style selector, no export profile selector, no live rendered scene-frame preview endpoint/viewer, no structured Quality Report view, and no direct video review/approval workflow link/controls inside the workspace.

### D. Concrete Visual Defects Observed in Baseline BGMI Video Frames
Direct visual inspection of 6 frames extracted from `renders/bgmi_kokoro_verification/bgmi_lesson_bf_emma_ducked.mp4` (`renders/audit_baseline_frames/frame_01.png`–`frame_06.png`) confirmed these specific production defects:

| Frame / Scene | Visual Kind | Observed Defect | Root Cause in Code |
|---|---|---|---|
| Frame 1 (Scene 1) | `title_card` | Static flat split panel with oversized logo; zero motion, zero learning objective preview, identical look for all subjects. | `scene_renderer.py:215-299` static draw; no entrance/motion frames or style tokens. |
| Frames 2–3 (Scene 2) | `bullet_points` | **1. Header collision:** long breadcrumb collides into `Scene 2 of 5` pill.<br>**2. Motif cuts through heading:** horizontal route accent at `y=440` slices across line 3 of heading.<br>**3. 80% empty canvas:** only 1 bullet shown for 40+ s of narration with zero progressive reveal. | `scene_renderer.py:313` (unwrapped kicker), `scene_renderer.py:337` (hardcoded `y=440`), `media_agent.py:324` (only appends `examples[i].title` when non-empty). |
| Frame 4 (Scene 3) | `tactical_map` | **Severe text collisions:** `Hard Cover` overlaps `Entry`; `Objective` + `Sector` + `Anchor` collapse into an unreadable cluster (`Objec●Aechor`); `Primary flank` sits directly on top of the route line. Generic MS-Paint look, zero motion. | `scene_renderer.py:432-480` draws zone labels dead-center where markers also sit; path labels have no offset/backdrop pill; no animated route draw. |
| Frame 5 (Scene 4) | `diagram` | **Mid-word text clipping:** `"Follow each spray with a quick smoke toss an"` cut off mid-word; tiny 2-box diagram inside 85% blank white card; edge label overlaps line. | `media_agent.py:465` (`_safe_short(inst, 44)` hard char slice), `scene_renderer.py:575` (`box_w` capped at `340px`). |
| Frame 6 (Scene 5) | `callout` | Giant 600px empty blue box around 2 lines of text; hardcoded `"COACHING TIP"` header regardless of subject; static for 30+ s. | `scene_renderer.py:826,834` fixed tall card bounds and hardcoded label. |
| All Scenes | Editing | Abrupt hard cuts between scenes; zero transitions; zero animated highlights or visual continuity across 161.9 s. | `media_service.py:501-527` concatenates static scene PNGs with no transition or keyframe interpolation. |

---

## 3. Root Architectural Reason Output Looks Like Basic Slides

The live API pipeline (`apps/api/src/onebe_api/media_service.py` + `scene_renderer.py`) treated video rendering as **"concatenate 1 static slide image per scene + swap caption text at bottom."** Meanwhile, `storyboard-scene.schema.json` already defines rich declarative `beats` (`appear`, `highlight`, `draw`, `move`, `fade_out`) and 7 visual kinds, and `audio_mixing.py` already tracks exact per-segment speech windows.

**Strategic Takeaway:** ONEBE does **not** need a second overlapping rendering engine or paid cloud video APIs. By extending the existing Pillow + NumPy + FFmpeg architecture in `apps/api` with:
1. a **Subject-Aware Visual Style System**,
2. a **Beat-Synchronized Motion Graphics & Smooth Transition Engine**,
3. **Collision-Free Responsive Layout & Subject-Rich Visual Components** (fixing every overlap, truncation, and empty-canvas defect across 16:9, 9:16, and 1:1),
4. **Configurable Export Profiles**,
5. an **Automated Technical & Layout Quality Assurance Engine + Quality Report**, and
6. **Real Backend-Connected Video Workspace Controls**,

ONEBE transforms from a static slide exporter into a true reusable, multi-subject educational video production platform while keeping CI fast, deterministic, open-source, and \$0 in cloud spend.
