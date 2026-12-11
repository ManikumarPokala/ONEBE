"""Render one sample of every template: ``python -m onebe_media.samples --out DIR``.

The sample lesson is invented for the templates. Its diagram is a generic, fictional layout
(GAME_IP_POLICY guardrail 3) and the game is named only descriptively, with the trademark
notice from guardrail 2. The narration timings are placeholders standing in for synthesised
segment durations (Phase 5); no model is used anywhere here.

``--stills DIR`` also writes the small PNG stills committed under design/templates/samples/:
one frame per video scene (taken from the assembled MP4), one image per page of the deck
PDF (one per slide), and the handout's first page.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

from onebe_media.deck_pdf import build_deck_pdf
from onebe_media.handout import build_handout
from onebe_media.models import (
    BulletItem,
    BulletPoints,
    ContentSlide,
    Deck,
    DiagramSlide,
    EndCard,
    LessonDocument,
    MapPath,
    Marker,
    QuizQuestion,
    QuizSlide,
    SceneSpec,
    Section,
    SectionSlide,
    SummarySlide,
    TacticalMap,
    TitleCard,
    TitleSlide,
    Zone,
)
from onebe_media.slides import build_deck
from onebe_media.video.assemble import cues_from_segments, ffmpeg_binary
from onebe_media.video.pipeline import render_video
from onebe_media.video.render import render_diagram_png, render_logo_png

NOTICE = (
    "BGMI and BATTLEGROUNDS MOBILE INDIA are trademarks of KRAFTON, Inc. This course is "
    "independent and is not affiliated with, endorsed by, or sponsored by KRAFTON."
)
LESSON_LABEL = "Module 2 · Lesson 3"

DIAGRAM = TacticalMap(
    title="Schematic: the covered route into the next zone",
    zones=[
        Zone(
            id="squad",
            label="Your squad",
            style="safe",
            polygon=[(0.04, 0.64), (0.25, 0.64), (0.25, 0.92), (0.04, 0.92)],
        ),
        Zone(
            id="next_zone",
            label="Next zone",
            style="objective",
            polygon=[(0.66, 0.1), (0.95, 0.1), (0.95, 0.5), (0.66, 0.5)],
        ),
        Zone(
            id="compound",
            label="Compound",
            style="building",
            polygon=[(0.3, 0.07), (0.5, 0.07), (0.5, 0.21), (0.3, 0.21)],
        ),
        Zone(
            id="rocks",
            label="Rocks",
            style="cover",
            polygon=[(0.18, 0.38), (0.27, 0.38), (0.27, 0.52), (0.18, 0.52)],
        ),
        Zone(
            id="ridge",
            label="Ridge",
            style="danger",
            polygon=[(0.47, 0.56), (0.69, 0.56), (0.69, 0.77), (0.47, 0.77)],
        ),
    ],
    markers=[
        Marker(id="ally_1", at=(0.1, 0.76), role="ally"),
        Marker(id="ally_2", at=(0.19, 0.82), role="ally"),
        Marker(id="enemy_1", at=(0.55, 0.62), role="enemy"),
        Marker(id="enemy_2", at=(0.63, 0.63), role="enemy"),
    ],
    paths=[
        MapPath(
            id="covered",
            label="1. Covered route",
            style="movement",
            points=[(0.1, 0.76), (0.1, 0.3), (0.72, 0.3)],
        ),
        MapPath(
            id="short",
            label="2. Short route, contested",
            style="rotation",
            points=[(0.19, 0.82), (0.44, 0.87), (0.76, 0.87), (0.8, 0.5)],
        ),
    ],
)

LESSON = LessonDocument(
    course_title="BGMI squad fundamentals",
    module_label=LESSON_LABEL,
    lesson_title="Rotating early into the next zone",
    summary=(
        "A rotation is won before anyone moves. This lesson shows how to read the next "
        "zone, choose a covered route and move as one squad, so you arrive with cover "
        "instead of crossing open ground under fire."
    ),
    objectives=[
        "Pick a rotation route as soon as the next zone is shown",
        "Move from cover to cover instead of across open ground",
        "Choose the longer covered route when the short one is contested",
        "Call your route to the squad in short, plain words",
    ],
    sections=[
        Section(
            heading="Read the zone early",
            paragraphs=[
                "The moment the next zone appears, you have the most time you will get. Look at "
                "where it is, what lies between you and it, and which squads are likely to be "
                "on the way. Decide then, while moving is still cheap.",
                "Squads that wait for the timer have fewer choices. The routes that are left are "
                "usually the open ones, and the cover near the zone edge is already taken.",
            ],
        ),
        Section(
            heading="Cover to cover beats the shortest line",
            paragraphs=[
                "The straight line is rarely the safe one. Plan the route as a chain of short "
                "moves between pieces of cover, so that each teammate is only exposed for a few "
                "seconds at a time.",
                "In the diagram, the covered route is longer but every leg ends behind something "
                "solid. The short route crosses open ground below a ridge that another squad "
                "already holds.",
            ],
        ),
        Section(
            heading="When the short route is held",
            paragraphs=[
                "If the short route is contested, take the long one together rather than "
                "splitting up. A full squad that arrives late is stronger than two players who "
                "arrive early and alone.",
                "Keep calls short: the route, the next piece of cover and who moves first. Say "
                "it once, clearly, and then move.",
            ],
        ),
    ],
    diagram=DIAGRAM,
    diagram_caption="The covered route runs behind the rocks and the compound; the short "
    "route crosses open ground below a ridge held by another squad.",
    key_points=[
        "Decide the route when the zone appears, not when it starts to close",
        "Cover to cover beats the shortest line",
        "If the short route is held, take the long one together",
        "Keep calls short: route, cover, who moves first",
    ],
    quiz=[
        QuizQuestion(
            stem="The short route to the next zone passes a ridge held by another squad. "
            "What should your squad do?",
            options=[
                "Take the short route quickly before they react",
                "Take the longer covered route together",
                "Split up and try both routes",
                "Stay where you are until the zone closes",
            ],
            answer_index=1,
            explanation="Moving together along cover keeps the squad's strength; the "
            "contested route exposes everyone to a squad that already has height.",
        ),
        QuizQuestion(
            stem="When should you choose your rotation route?",
            options=[
                "As soon as the next zone is shown",
                "When the zone starts to close",
                "After the next fight",
                "When a teammate asks",
            ],
            answer_index=0,
            explanation="Early decisions keep the covered routes open.",
        ),
    ],
    notice=NOTICE,
)


def scene_specs() -> list[SceneSpec]:
    return [
        SceneSpec(
            id="title",
            template="title_card",
            lesson_label=LESSON_LABEL,
            duration_s=6,
            visual=TitleCard(
                title=LESSON.lesson_title,
                subtitle="Choose a covered route before the timer forces you into the open",
            ),
        ),
        SceneSpec(
            id="objectives",
            template="objectives",
            lesson_label=LESSON_LABEL,
            duration_s=8,
            visual=BulletPoints(
                heading="What you will learn",
                items=[
                    BulletItem(id=f"objective_{i}", text=o)
                    for i, o in enumerate(LESSON.objectives, start=1)
                ],
            ),
        ),
        SceneSpec(
            id="diagram",
            template="tactical_map",
            lesson_label=LESSON_LABEL,
            duration_s=10,
            visual=DIAGRAM,
        ),
        SceneSpec(
            id="key_points",
            template="key_points",
            lesson_label=LESSON_LABEL,
            duration_s=8,
            visual=BulletPoints(
                heading="Key points",
                items=[
                    BulletItem(id=f"point_{i}", text=p)
                    for i, p in enumerate(LESSON.key_points, start=1)
                ],
            ),
        ),
        SceneSpec(
            id="end",
            template="end_card",
            duration_s=5,
            visual=EndCard(next_up="Next: Lesson 4 · Fighting at the zone edge", notice=NOTICE),
        ),
    ]


# Placeholder narration timings (text, seconds, pause after in ms), one list per scene.
NARRATION = [
    [("Rotating early into the next zone.", 2.4, 400)],
    [
        ("By the end of this lesson you can pick a route early,", 3.2, 200),
        ("move from cover to cover, and call it to your squad.", 3.4, 300),
    ],
    [
        ("Here the short route crosses open ground below a held ridge.", 3.8, 300),
        ("The covered route is longer, but every leg ends behind cover.", 4.0, 300),
    ],
    [
        ("Decide early, move cover to cover,", 2.6, 200),
        ("and if the short route is held, take the long one together.", 4.0, 300),
    ],
    [],
]


def deck() -> Deck:
    return Deck(
        title=LESSON.course_title,
        footer=f"{LESSON.course_title} · {LESSON_LABEL}",
        slides=[
            TitleSlide(
                title=LESSON.lesson_title,
                eyebrow=LESSON_LABEL,
                subtitle="Choose a covered route before the timer forces you into the open",
            ),
            SectionSlide(eyebrow="Module 2", title="Rotations"),
            ContentSlide(heading="What you will learn", bullets=LESSON.objectives, style="route"),
            DiagramSlide(
                heading="The covered route into the next zone",
                diagram=DIAGRAM,
                caption=LESSON.diagram_caption,
            ),
            ContentSlide(
                heading="Cover to cover beats the shortest line",
                bullets=[
                    "Plan the route as a chain of short moves between cover",
                    "Each teammate is exposed for seconds, not the whole way",
                    "The straight line is rarely the safe one",
                ],
            ),
            QuizSlide(eyebrow="Question 1 of 2", question=LESSON.quiz[0]),
            QuizSlide(eyebrow="Question 2 of 2", question=LESSON.quiz[1]),
            SummarySlide(points=LESSON.key_points, notice=NOTICE),
        ],
    )


def render_assets(out: Path) -> dict[str, Path]:
    assets = out / "assets"
    paths = {
        "lockup": assets / "onebe-lockup.png",
        "mark_white": assets / "onebe-mark-white.png",
        "diagram": assets / "diagram.png",
    }
    render_logo_png(paths["lockup"], "horizontal", "full")
    render_logo_png(paths["mark_white"], "horizontal", "white", include_letters=False)
    render_diagram_png(DIAGRAM, paths["diagram"])
    return paths


def _frame(mp4: Path, at_s: float, png: Path, width: int) -> None:
    subprocess.run(  # noqa: S603
        [
            ffmpeg_binary(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{at_s:.3f}",
            "-i",
            str(mp4),
            "-frames:v",
            "1",
            "-vf",
            f"scale={width}:-1:flags=lanczos",
            "-compression_level",
            "9",
            str(png),
        ],
        check=True,
    )


STILL_NAME = re.compile(r"^(video-\d{2}-[a-z][a-z0-9_]*|slide-\d{2}|handout-page-\d+)\.png$")


def prepare_stills_dir(stills: Path) -> None:
    """Make ``stills`` ready for a fresh set of stills, deleting only stills this tool wrote.

    Refuses (ValueError) a path that is a file, or a directory holding anything else, so a
    mistyped ``--stills`` can never delete unrelated files.
    """
    if stills.exists() and not stills.is_dir():
        raise ValueError(f"--stills {stills} is not a directory")
    stills.mkdir(parents=True, exist_ok=True)
    entries = list(stills.iterdir())
    foreign = sorted(e.name for e in entries if not (e.is_file() and STILL_NAME.match(e.name)))
    if foreign:
        raise ValueError(
            f"--stills {stills} holds files this tool did not write ({', '.join(foreign[:5])}); "
            "use an empty directory or the stills directory"
        )
    for entry in entries:
        entry.unlink()


def render_all(
    out: Path, stills: Path | None = None, narration: Path | None = None
) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    specs = scene_specs()
    cues = []
    offset = 0.0
    for spec, segments in zip(specs, NARRATION, strict=True):
        cues += cues_from_segments(segments, offset_s=offset + 0.5)
        offset += spec.duration_s
    video = render_video(specs, out / "video", "lesson", narration=narration, cues=cues)

    start = time.perf_counter()
    assets = render_assets(out)
    assets_wall = time.perf_counter() - start
    start = time.perf_counter()
    pptx = build_deck(deck(), out / "slides" / "deck.pptx", assets)
    deck_wall = time.perf_counter() - start
    start = time.perf_counter()
    deck_pdf = build_deck_pdf(pptx, out / "slides" / "deck.pdf")
    deck_pdf_wall = time.perf_counter() - start
    start = time.perf_counter()
    pdf = build_handout(LESSON, out / "handout" / "handout.pdf", assets["diagram"])
    pdf_wall = time.perf_counter() - start

    summary: dict[str, Any] = {
        "video": video,
        "assets_render_wall_s": round(assets_wall, 3),
        "deck": {
            "path": str(pptx),
            "pdf_path": str(deck_pdf),
            "slides": len(deck().slides),
            "build_wall_s": round(deck_wall, 3),
            "pdf_build_wall_s": round(deck_pdf_wall, 3),
        },
        "handout": {"path": str(pdf), "build_wall_s": round(pdf_wall, 3)},
        "tokens": 0,
        "gpu_seconds": 0.0,
    }
    if stills is not None:
        # Preview rendering needs the dev dependency group (pypdfium2).
        from onebe_media.preview import pdf_page_png, pdf_pages_png

        prepare_stills_dir(stills)
        t = 0.0
        for index, spec in enumerate(specs, start=1):
            t += spec.duration_s
            _frame(
                out / "video" / "lesson.mp4",
                t - 0.5,
                stills / f"video-{index:02d}-{spec.id}.png",
                1280,
            )
        pdf_pages_png(deck_pdf, stills, stem="slide", width_px=1280)
        pdf_page_png(pdf, stills / "handout-page-1.png", 0, 1000)
        summary["stills"] = sorted(p.name for p in stills.glob("*.png"))
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--stills", type=Path, help="also write review PNGs here")
    parser.add_argument("--narration", type=Path, help="optional narration audio file")
    args = parser.parse_args()
    print(json.dumps(render_all(args.out, args.stills, args.narration), indent=2))


if __name__ == "__main__":
    main()
