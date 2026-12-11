# ONEBE video and slide templates

Status: **proposed, part of the Phase 2 brand and design approval** (hard stop 1).

The templates are code in [`services/media`](../../services/media/README.md). They use the brand
concept from [design/brand/README.md](../brand/README.md), the coaching tactics board: a
quiet board surface, routes that run from an origin node to an amber target ring, and plain
labels in sentence case. Colours, type and motion come from
[design/tokens/tokens.json](../tokens/tokens.json). The logo comes from the generated SVGs. The
typeface is Archivo (OFL-1.1). The templates use flat colour only, with no gradients, stock
imagery, emoji, avatars or presenters.

The stills below come from `python -m onebe_media.samples --stills design/templates/samples`.
Video stills are frames taken from the assembled MP4, half a second before each scene ends.
Slide stills are pages of the generated slide PDF (see the note under the slide stills). The
handout still is page 1 of the generated PDF. The sample lesson is invented for these templates. Its diagram is a
fictional layout, and the game is named only as plain text, with the trademark notice from
[GAME_IP_POLICY.md](../../docs/research/GAME_IP_POLICY.md) guardrail 2.

## Video (1920×1080, 30 fps, H.264 MP4 and WebVTT)

Every scene has exactly one animation: a route drawing from origin to target in 400 ms
(`motion.duration.route`), eased with `motion.easing.standard`, after a 0.5 s still frame. Nothing
loops. Side margins are 144 px. The bottom 160 px of every scene except the end card carry no
text, so player subtitles never cover content; a layout check enforces this. Type uses the
token scale ×2.25, which puts body text at 36 px. Long text steps down the token sizes (never
below `small`, 31.5 px, for list items), and lists that outgrow the heading-left layout move
under a full-width heading. Text that still does not fit raises an error instead of being
clipped; the tested limits are in [services/media/README.md](../../services/media/README.md).

| Scene | Data | Animation |
| --- | --- | --- |
| Title card | storyboard `title_card` (title, subtitle) plus the lesson label | The mark's route draws on a route-green board panel |
| Learning objectives | `bullet_points` | The route through the objective stops draws to the target |
| Schematic diagram | storyboard `tactical_map` (zones, markers, paths) | The primary route draws from origin to the target ring |
| Key points | storyboard `bullet_points` | The short route under the heading draws |
| End card | template data (heading, next lesson, trademark notice), on route green with the reversed lockup (white, amber target), the brand's main dark presentation | The stacked lockup's route draws |

![Title card](samples/video-01-title.png)
![Learning objectives](samples/video-02-objectives.png)
![Schematic diagram](samples/video-03-diagram.png)
![Key points](samples/video-04-key_points.png)
![End card](samples/video-05-end.png)

**Diagram rules** (brand README, "Visual language"):
- Side A is shown as teal circles and side B as ember triangles, so the sides never rely on colour alone.
- Zones are plain rounded shapes. Cover is a grey block. Objective areas are hatched, safe zones are route tint, danger zones are pale red, and buildings are outlined.
- The primary route is a solid stroke. Alternatives are dotted teal. Retreat is long grey dashes ending in an arrowhead, a throwable is ink dots ending in a landing ring, and line of sight is short thin grey dashes, so these never rely on colour alone either.
- The target is an amber ring with an ink centre.
- A key, built from the elements present, and the note "Original schematic, not a real map layout" sit beside the board.

## Slides (16:9 PPTX and PDF)

There are six slide types: title, section, content (bullets, or objectives as stops on a route),
diagram, quiz question and summary. They are drawn on the blank layout with explicit shapes,
so no default template look leaks in. Quiz answers and explanations go only in the speaker
notes. The summary slide carries the lockup and the trademark notice. The diagram slide embeds a
PNG of the same `tactical_map` data, drawn by the video renderer.

Every slide type has text limits in its model (the title slide takes a title of up to 100
characters, a subtitle of up to 160 and an eyebrow of up to 60). Long text steps down the token
sizes, and quiz rows grow with their options, so each slide stays clear of the footer without
overlapping; text that still does not fit raises an error. The diagram slide's key lists the
same entries as the video key; with many entries it steps down to caption size, so a board with
all eight entries fits at the heading and caption limits. The limits are in
[services/media/README.md](../../services/media/README.md).

| | |
| --- | --- |
| ![Title](samples/slide-01.png) | ![Section](samples/slide-02.png) |
| ![Objectives](samples/slide-03.png) | ![Diagram](samples/slide-04.png) |
| ![Content](samples/slide-05.png) | ![Quiz](samples/slide-06.png) |
| ![Quiz](samples/slide-07.png) | ![Summary](samples/slide-08.png) |

**Fonts.** PPTX files cannot embed Archivo. Every run, and the deck's theme fonts, name
"Archivo". Viewers need Archivo installed (free, OFL), or their app substitutes a fallback.
PPTX cannot express Archivo's width axis or in-between weights, so slides use the Regular and
Bold instances.

**PDF export and stills.** The slide template produces a PPTX and a PDF, one 16:9 page per
slide with Archivo embedded and without the speaker notes. No free PPTX renderer is part of the
stack, so the PDF is drawn by ReportLab from the PPTX geometry (`onebe_media.deck_pdf`): the
shapes, pictures, colours and text are the PPTX's own, but line breaks can differ slightly from
PowerPoint's rendering of the PPTX. The slide stills are pages of that PDF, rasterised with
PDFium.

## Handout (A4 PDF)

The handout contains:
- a header with the vector lockup;
- the lesson heading and summary;
- learning objectives drawn as stops on a route;
- the diagram, from the same data, with its key and caption;
- body sections;
- a key-takeaways box;
- on every page, the trademark notice and "Page n of N".

Archivo is subset-embedded as six static instances: display 700 at width 112, section headings
650 at width 106, and at width 100 body 400, header, caption and key text 450, box headings 650
and the takeaway numerals 700.
Body text keeps a measure of about 75 characters.

![Handout page 1](samples/handout-page-1.png)

## Regenerating

```sh
cd services/media
uv sync
uv run python -m onebe_media.samples --out /tmp/onebe-samples --stills ../../design/templates/samples
```

Only these PNG stills are committed. MP4, PPTX and PDF files are build outputs and are never
committed.
