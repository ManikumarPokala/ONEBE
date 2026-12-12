# ADR 0017: Storyboard schema boundaries, pluggable TTS provider, and incremental rendering

- Status: **Accepted** (storyboard contract boundary, incremental clip reuse, pluggable `TtsProvider` interface, and **Kokoro-82M via ONNX Runtime** approved by PO on 2026-12-12, resolving [BLOCKERS B-007](../delivery/BLOCKERS.md) under [ADR 0006](0006-open-weight-model-selection.md)).
- Date: 2026-12-11
- Workstream: ws:media (with ws:ai)

## Context

Phase 5 wires lesson scripts and storyboards (`contracts/schemas/storyboard-scene.schema.json`) to deterministic Manim scene rendering, code-generated SVG/PNG tactical schematics and thumbnails, English pronunciation-controlled TTS narration, WebVTT subtitles, FFmpeg 1080p30 H.264 assembly, single-scene regeneration, and automated media QA (`E11`, `E12`, `E13`). Three design decisions need an explicit record before writing the pipeline:

1. **Whether `tactical_map` scenes need a `layout_basis` contract field (`E11-S01`).**
2. **How to implement TTS and pronunciation lexicons while `B-007` (Kokoro-82M vs Piper) awaits PO sign-off (`E12-S01`, `E12-S02`).**
3. **How to re-assemble a video cleanly when regenerating a single scene (`E11-S04`).**

## Options considered

### 1. Storyboard `tactical_map` schema (`layout_basis` vs contract-only validation)
- **Option A — Keep `storyboard-scene.schema.json` `tactical_map` unchanged without adding `layout_basis`:** Enforce `GAME_IP_POLICY` Guardrail 3 mechanically by checking all text fields (`title`, `zones[].label`, `markers[].label`, `paths[].label`) against the course's game-pack `maps` and non-generic `locations`, combined with the Domain Reviewer's Guardrail 3 verification checkbox implemented in Phase 4 (`ReviewPage.tsx`).
- **Option B — Add a required enum/string `layout_basis` field (`"generic_schematic"` / `"fictional"`) to `tacticalMap`:** Breaks existing validated example JSONs and relies on self-reported LLM tags that do not inspect labels or map geometry.

### 2. TTS provider interface under open `B-007`
- **Option A — Pluggable `TtsProvider` protocol (`kokoro`, `piper`, `fake`):** Shared `apply_lexicon(text, lexicon, style)` formatter produces `[term](/IPA/)` overrides for Kokoro and `[[ IPA ]]` overrides for Piper across every game pack's `pronunciation_lexicon`. Local dev and CI tests default to `FakeTtsProvider` (zero weight downloads, deterministic 48 kHz mono PCM WAV with spoken cadence cleanly measurable by EBU R128 `loudnorm`), while runtime adapters `KokoroTtsProvider` and `PiperTtsProvider` activate when configured and licensed for staging/production once `B-007` is resolved.
- **Option B — Hard-code Kokoro weights or GPL extras into `services/media/pyproject.toml` now:** Violates `B-007` governance and risks importing GPL packages or downloading large weights in CI/public repos.

### 3. Single-scene regeneration clip reuse
- **Option A — Per-scene content fingerprint (`sha256` of `TEMPLATE_VERSION` + serialized `SceneSpec`) alongside intermediate `.mov` clips:** Unchanged scenes reuse existing lossless `.mov` intermediates and only modified scenes invoke Manim CE, followed by FFmpeg concat/mux.
- **Option B — Re-render every scene on every edit:** Violates `E11-S04` acceptance criteria and wastes CPU render time.

## Decision

1. **Adopt Option A for `storyboard-scene.schema.json`:** Do not add `layout_basis`; enforce Guardrail 3 via automated game-pack map/location QA checks (`check_tactical_map_names`) and mandatory Domain Reviewer confirmation (`E10-S02`).
2. **Adopt Option A for TTS (`services/media/src/onebe_media/tts.py`):** Implement `TtsProvider` with `FakeTtsProvider`, `KokoroTtsProvider`, and `PiperTtsProvider`, plus shared lexicon substitution verified across all `game_packs/{bgmi,free-fire,valorant}.json` entries. `B-007` stays open for PO decision without blocking Phase 5.
3. **Adopt Option A for incremental scene rendering (`services/media/src/onebe_media/video/pipeline.py`):** Hash `TEMPLATE_VERSION` + `SceneSpec` JSON into `<scene_id>.sha256` and skip Manim rendering for matching clips during incremental regeneration.

## Consequences

- `contracts/schemas/storyboard-scene.schema.json` remains backward-compatible across Phases 2–5 (`0.1.0`–`0.5.0-draft`, before Phase 5.2 API contract extensions).
- Zero paid APIs, zero downloaded model weights, and zero GPL binaries enter the public repository (`B-002`, Rule 5).
- WebVTT subtitle cues are synthesized directly from per-segment WAV durations + `pause_after_ms` (`<= 2` lines × `<= 42` characters, `0 ms` delta at segment start, always `<= 100 ms` per `E12-S03` / `E11-S07`).
