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
- Visual models mirror `contracts/schemas/storyboard-scene.schema.json` (`title_card`,
  `bullet_points`, `tactical_map`). `scene_from_storyboard()` turns a storyboard scene into a
  `SceneSpec`. Objectives and the end card are template chrome, so no contract change is needed.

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

`render_video` returns, and writes to `<name>.telemetry.json`, the render wall time per scene
and per video, the assembly time, the ffprobe facts of the output, and `tokens` and
`gpu_seconds` (both 0 for these templates). This meets the CLAUDE.md rule to log tokens,
GPU-seconds and render time per run.

## Determinism

There is no randomness. Durations are rounded to whole frames, and Manim's cache is off. Each
scene renders to H.264 RGB at QP 0 (lossless) in a `.mov` file. `tests/test_video.py` renders
the same scene twice and compares the FFmpeg `framemd5` of every frame. The final encode uses
FFmpeg's bit-exact flags and strips metadata.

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
- **Title slide limits:** title 100 characters, subtitle 160, eyebrow 60, enforced by the
  `TitleSlide` model. Titles step down display (up to 3 lines) to heading 1 (4) to heading 2
  (4), and subtitles step down body (3) to small (4). The block is laid out from the real line
  counts, and a test checks that no text box overlaps another at the maximum lengths. Text that
  still cannot be set (for example a run of very long words) raises `ValueError` instead of
  overlapping. Balanced line breaks are written as real `<a:br/>` elements, and
  `build_deck_pdf` raises if a paragraph needs more lines than its box reserved.
- **Narration:** the samples have no narration yet. Text-to-speech arrives in Phase 5, so the
  sample MP4 carries AAC silence, and its VTT uses placeholder segment durations. When a
  narration file is passed, it is normalised to EBU R128 (−16 LUFS, −1.5 dBTP) in two passes.
- **Diagrams** must be generic or fictional layouts (GAME_IP_POLICY guardrail 3). The template
  cannot tell a fictional layout from a real map, so the storyboard rules and the reviewer check
  still apply.
- **Beats** (`beats[]` in the storyboard contract) are not yet used. Each scene has one
  animation, the route drawing in. Beat-timed reveals belong to Phase 5 (E11).

## System requirements

- FFmpeg and ffprobe on `PATH`. They are used only as CLI subprocesses.
- Cairo, Pango and pkg-config, to build `pycairo` (Manim). On Ubuntu:
  `apt-get install ffmpeg libcairo2-dev libpango1.0-dev pkg-config`. On macOS with Homebrew:
  `brew install cairo pango pkgconf`. If pkg-config is missing, the PyPI `pkgconf` package
  provides one. Point `PKG_CONFIG_PATH` at Homebrew's `lib/pkgconfig`, `share/pkgconfig` and
  `Library/Homebrew/os/mac/pkgconfig/<macOS version>`.
