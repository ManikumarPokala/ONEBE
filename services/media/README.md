# onebe-media

ONEBE's brand templates for lesson media (Phase 2, deliverable 6): video scenes, slide decks and
PDF handouts. Everything is rendered by code (CLAUDE.md Rule 1). No model, no GPU and no paid
service is involved, and there are no avatars or presenters.

| Output | Library | Format |
| --- | --- | --- |
| Video scenes | Manim Community Edition (Cairo renderer) | 1920×1080, 30 fps, one lossless clip per scene |
| Video assembly | FFmpeg CLI, run as a subprocess (ADR 0007) | H.264 High, yuv420p (BT.709), AAC 48 kHz, MP4, plus WebVTT |
| Slides | python-pptx; ReportLab for the PDF | 16:9 PPTX, and a 16:9 PDF with Archivo embedded |
| Handout | ReportLab (toolkit only) | A4 PDF, Archivo embedded |

Templates and their stills are described in [design/templates/README.md](../../design/templates/README.md).

## Design sources

- Colours, type scale, radii and motion come from `design/tokens/tokens.json` through
  `onebe_media.theme`, which resolves `{ref}` values the way `design/tokens/build.py` does. No
  brand hex value appears anywhere else in this package, and a test enforces that.
- The logo is parsed from the SVGs that `design/brand/tools/build_logo.py` generates (`onebe_media.logo`).
- The font is `design/brand/fonts/archivo/Archivo[wdth,wght].ttf` (OFL-1.1, unmodified). Pango uses
  the variable font directly. ReportLab gets static instances that fontTools generates into
  `build/cache/`, which is git-ignored.
- Visual models mirror `contracts/schemas/storyboard-scene.schema.json` across all 7
  visual kinds (`title_card`, `bullet_points`, `tactical_map`, `diagram`, `chart`, `comparison`,
  `callout`). `scene_from_storyboard()` turns any storyboard scene into a `SceneSpec`. Objectives
  and the end card are template chrome, so no contract change is needed.
- **Tactical SVG & thumbnails:** `svg_diagram.py` exports code-rendered generic SVG tactical
  schematics (`render_tactical_map_svg`) using brand tokens with zero extracted game assets.
  `thumbnails.py` renders deterministic 16:9 course and lesson PNG thumbnails via `render_scene_still`.
- **TTS, lexicons, incremental reuse & QA:** `tts.py` provides a swappable `TtsProvider`
  interface (`FakeTtsProvider` deterministic 48 kHz mono PCM WAV for local/CI; `KokoroTtsProvider`
  `[term](/IPA/)` and `PiperTtsProvider` `[[ IPA ]]` behind `B-007`), `apply_lexicon`, and 2×42
  WebVTT cue wrapping/pagination. `video/pipeline.py` supports SHA-256 single-scene clip reuse
  (`reuse_clips=True`), and `qa.py` validates H.264/AAC/ebur128/VTT sync plus Guardrail 3 and
  no-avatar checks.

## Use

```sh
cd services/media
uv sync
uv run python -m onebe_media.samples --out /tmp/onebe-samples            # MP4, VTT, PPTX, PDF
uv run python -m onebe_media.samples --out /tmp/onebe-samples \
    --stills ../../design/templates/samples                               # also the review PNGs
uv run pytest -m "not render"                                             # fast tests
uv run pytest -m render                                                   # Manim + FFmpeg tests
```

```python
from onebe_media.video.pipeline import render_video

telemetry = render_video(specs, out_dir, "lesson", narration=None, cues=cues)
```

`render_video` returns, and writes to `<name>.telemetry.json`, the render wall and CPU seconds
per scene and per video, the assembly wall and CPU seconds, the ffprobe facts of the output,
and `tokens` and `gpu_seconds` (both 0 for these templates). CPU seconds count this process
and its finished child processes (FFmpeg), which is what Cloud Run Jobs bills as vCPU time
(ADR 0009). This meets the CLAUDE.md rule to log tokens,
GPU-seconds and render time per run.

## Determinism

There is no randomness. Durations are rounded to whole frames, and Manim's cache is off. Each
scene renders to H.264 RGB at QP 0 (lossless) in a `.mov` file. `tests/test_video.py` renders
the same scene twice and compares the FFmpeg `framemd5` of every frame. The final encode uses
FFmpeg's bit-exact flags and strips metadata. The PDFs use ReportLab's invariant mode, and the
PPTX is written with fixed zip timestamps, so the same input gives byte-identical files.

## Notes and limits

- **PPTX cannot embed Archivo.** Viewers need Archivo installed (free from Google Fonts, OFL),
  or PowerPoint, Keynote or LibreOffice substitute a fallback font. The deck names Archivo on
  every run and in its theme fonts. PPTX cannot express Archivo's width axis or the
  650 weight, so slides use the Regular and Bold instances.
- **Slide PDF:** the slide template produces a PPTX and a PDF (`slides/deck.pdf` in the
  samples). `onebe_media.deck_pdf.build_deck_pdf(pptx_path, pdf_path)` reads the generated PPTX
  back with python-pptx and draws each slide with ReportLab at the PPTX geometry: one 16:9 page
  per slide, Archivo embedded, speaker notes (and so quiz answers) left out. No free PPTX
  renderer is part of the stack, so the PDF is drawn by ReportLab from the PPTX geometry, not
  by PowerPoint: line breaks can differ slightly from PowerPoint's rendering of the PPTX.
- **Stills** of the slides and the handout are rasterisations of the real PDFs, made with
  PDFium through `pypdfium2` (a dev dependency) in `onebe_media.preview`.
- **Fit or raise.** Every template with variable text lays it out from the real line counts,
  steps the type down a ladder of token sizes, and raises (`LayoutError` for video,
  `SlideLayoutError` for slides, both `ValueError`) when nothing fits. Nothing is clipped or
  overlapped silently. `onebe_media.video.scenes.compose()` lays out a scene and checks that no
  text leaves the 144 px side margins, enters the bottom 160 px subtitle band (every scene but
  the end card) or overlaps other text; `build_deck` checks every slide for text boxes that
  leave the slide or overlap. A word wider than its box does not count as fitting. Phase 5
  generation can call these before rendering to retry or split content.
- **Tested limits.** Tests set every template at its limits twice: in capitals, the widest
  realistic text, and in sentence case (`tests/test_video_layout.py`, `tests/test_slides.py`).

  | Template | Limits (characters) |
  | --- | --- |
  | Video title card | title 100, subtitle 160, lesson label 60 (the contract's `title_card` limits) |
  | Video objectives and key points | heading 100 with 6 items of 75, or 5 items of 120 |
  | Video tactics board | title 100 (wraps to two lines and scales the board), all 8 key entries |
  | Video end card | heading 80, next up 120, notice 240 |
  | Title slide | title 100, subtitle 160, eyebrow 60 |
  | Other slides | heading 100, eyebrow 60, section title 60, 6 bullets of 100, 6 summary points of 80, caption 160 (the diagram slide with all 8 key entries), quiz stem 120 with 2 to 5 options of 80, notice 240, footer 60 |

  The slide limits are enforced by the slide models. **Gap with the contract:** the storyboard
  `bullet_points` visual allows 6 items of 120 characters. The objectives and key-points scenes
  fit that in sentence case only up to about 6 × 105, and in capitals up to the limits above;
  beyond that they raise `LayoutError` (tested) instead of clipping. Closing the gap needs
  either a contract change (a lower item limit, through an ADR or a `contract-change` PR) or
  Phase 5 storyboard generation splitting long lists across scenes. The quiz model is likewise
  stricter than the assessment-item contract (stems up to 20 000 characters, up to 8
  options): longer items stay in the assessment export and are not put on slides.
- **Objective counts.** A lesson has 1 to 8 objectives (PRD §4, `LessonDocument`), and the
  handout lists all of them. The objectives video scene and slide show at most 6, the
  storyboard `bullet_points` limit, so a lesson with 7 or 8 objectives needs two objectives
  scenes or slides; the deck builder does not split them automatically yet.
- **Line breaks** in balanced headings are written as real `<a:br/>` elements, and
  `build_deck_pdf` raises if a paragraph needs more lines than its box reserved.
- **Narration & EBU R128:** the sample pack carries AAC silence by default; `onebe_media.tts`
  synthesizes storyboard narration segments via `TtsProvider` (defaulting to deterministic
  `FakeTtsProvider` until `B-007` selects Kokoro-82M or Piper), producing a frame-locked 48 kHz WAV
  track and 2×42 WebVTT cues synced `<= 100 ms`. FFmpeg normalizes narration to EBU R128
  (`−16.0 LUFS`, `−1.5 dBTP`) in two passes.
- **Diagrams** must be generic or fictional layouts (GAME_IP_POLICY guardrail 3). The template
  cannot tell a fictional layout from a real map, so the storyboard rules and the reviewer check
  still apply.
- **Beats** (`beats[]` in the storyboard contract) are not yet used. Each scene has one
  animation, the route drawing in. Beat-timed reveals belong to Phase 5 (E11).
- **Item icons** (`bullet_points.items[].icon` in the contract) are accepted and validated but
  not drawn yet. Lucide icons in bullets belong to Phase 5 with the beats.
- **Diagram key.** `onebe_media.legend` decides the primary route and the key once, so video,
  slides and handout show the same entries: the first movement path (or rotation path) and the
  paths that continue it are the primary route, drawn solid to the target ring; other movement
  or rotation paths are dotted alternatives; retreat, throwable and line of sight have their own
  entries. A board with no movement or rotation path has no primary route and no target ring.
  Retreat (long grey dashes ending in an arrowhead), throwable (ink dots ending in a landing
  ring) and line of sight (short thin grey dashes, no end marker) differ by pattern and end
  marker as well as colour, so they stay distinct in greyscale and for colour-blind readers.
- **Many key entries.** A board can have up to eight key entries. Tests set a board with all
  eight (`FULL_KEY_BOARD` in `tests/worst_case.py`) in every medium: the video tactics board at
  title 100; the diagram slide at headings of 20 to 100 characters, with and without a
  160-character caption, in capitals and sentence case; and the handout. On the slide the key
  steps down to caption size, then the image narrows, then the heading steps down a size; the
  slide raises only if none of these fit. In the handout, a key that wraps to a second row
  takes its height from the figure, so the page layout does not change.
- **Colour and subtitles.** The MP4's frames are tagged BT.709 (primaries, transfer, matrix)
  and limited range, and ffprobe checks all four in the render tests. WebVTT cue text escapes
  `&`, `<` and `>`.
- **`--stills DIR`** deletes only stills it wrote earlier (`video-*`, `slide-*`,
  `handout-page-*` PNGs) and refuses a directory that holds anything else.
- **Trademark notice.** `EndCard`, `SummarySlide` and `LessonDocument` require the notice
  (GAME_IP_POLICY guardrail 2), since every ONEBE lesson names a game.

## System requirements

- FFmpeg and ffprobe on `PATH`. They are used only as CLI subprocesses.
- Cairo, Pango and pkg-config, to build `pycairo` (Manim). On Ubuntu:
  `apt-get install ffmpeg libcairo2-dev libpango1.0-dev pkg-config`. On macOS with Homebrew:
  `brew install cairo pango pkgconf`. If pkg-config is missing, the PyPI `pkgconf` package
  provides one. Point `PKG_CONFIG_PATH` at Homebrew's `lib/pkgconfig`, `share/pkgconfig` and
  `Library/Homebrew/os/mac/pkgconfig/<macOS version>`.
