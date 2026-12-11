"""Plain-data inputs for the templates.

The visual models mirror ``contracts/schemas/storyboard-scene.schema.json`` (``visual`` with
kind ``title_card``, ``bullet_points`` and ``tactical_map``) field for field, with the same
limits and ``extra="forbid"``, so a storyboard scene's ``visual`` object validates here
unchanged. Validation does not guarantee the content fits a template: the layout checks that
(``onebe_media.video.scenes.compose``) and raises ``LayoutError`` rather than clipping, and
``services/media/README.md`` lists the tested limits and the gap with the contract.

The learning-objectives and end-card scenes are template chrome added around the generated
scenes: objectives reuse the ``bullet_points`` shape, and the end card carries the trademark
notice (GAME_IP_POLICY guardrail 2). Neither needs a contract change.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ElementId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,39}$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=80, pattern=r"\S")]
Unit = Annotated[float, Field(ge=0, le=1)]
Point = tuple[Unit, Unit]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- Storyboard visuals (contract mirror) -------------------------------------------------
class TitleCard(_Strict):
    kind: Literal["title_card"] = "title_card"
    title: Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")]
    subtitle: Annotated[str, StringConstraints(max_length=160, pattern=r"\S")] | None = None


class BulletItem(_Strict):
    id: ElementId
    text: Annotated[str, StringConstraints(min_length=1, max_length=120, pattern=r"\S")]
    icon: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")] | None = None


class BulletPoints(_Strict):
    kind: Literal["bullet_points"] = "bullet_points"
    heading: Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")]
    items: Annotated[list[BulletItem], Field(min_length=1, max_length=6)]


ZoneStyle = Literal["ground", "building", "cover", "objective", "danger", "safe", "water"]
MarkerRole = Literal["ally", "enemy", "objective", "item", "point_of_interest"]
PathStyle = Literal["movement", "rotation", "line_of_sight", "throwable", "retreat"]


class Zone(_Strict):
    id: ElementId
    label: Label | None = None
    polygon: Annotated[list[Point], Field(min_length=3, max_length=24)]
    style: ZoneStyle


class Marker(_Strict):
    id: ElementId
    at: Point
    role: MarkerRole
    label: Label | None = None


class MapPath(_Strict):
    id: ElementId
    points: Annotated[list[Point], Field(min_length=2, max_length=20)]
    style: PathStyle
    label: Label | None = None


class TacticalMap(_Strict):
    """Original schematic only (GAME_IP_POLICY guardrail 3): never a real map layout."""

    kind: Literal["tactical_map"] = "tactical_map"
    title: Annotated[str, StringConstraints(max_length=100, pattern=r"\S")] | None = None
    zones: Annotated[list[Zone], Field(max_length=30)] = []
    markers: Annotated[list[Marker], Field(max_length=30)] = []
    paths: Annotated[list[MapPath], Field(max_length=20)] = []


DiagramLayout = Literal["flow_lr", "flow_tb", "cycle", "tree", "radial"]


class DiagramNode(_Strict):
    id: ElementId
    label: Label
    icon: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")] | None = None


class DiagramEdge(_Strict):
    id: ElementId
    from_id: ElementId = Field(alias="from")
    to: ElementId
    label: Label | None = None

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)


class DiagramVisual(_Strict):
    kind: Literal["diagram"] = "diagram"
    title: Annotated[str, StringConstraints(max_length=100, pattern=r"\S")] | None = None
    layout: DiagramLayout
    nodes: Annotated[list[DiagramNode], Field(min_length=1, max_length=12)]
    edges: Annotated[list[DiagramEdge], Field(max_length=24)] = []


ChartType = Literal["bar", "line", "stacked_bar"]


class ChartSeries(_Strict):
    id: ElementId
    name: Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"\S")]
    values: Annotated[list[float], Field(min_length=1, max_length=20)]


class ChartVisual(_Strict):
    kind: Literal["chart"] = "chart"
    chart_type: ChartType
    title: Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")]
    x_label: Annotated[str, StringConstraints(max_length=60, pattern=r"\S")] | None = None
    y_label: Annotated[str, StringConstraints(max_length=60, pattern=r"\S")] | None = None
    categories: Annotated[
        list[Annotated[str, StringConstraints(max_length=40, pattern=r"\S")]], Field(max_length=20)
    ] = []
    series: Annotated[list[ChartSeries], Field(min_length=1, max_length=6)]


ComparisonTone = Literal["neutral", "do", "dont"]


class ComparisonColumn(_Strict):
    id: ElementId
    heading: Annotated[str, StringConstraints(min_length=1, max_length=60, pattern=r"\S")]
    tone: ComparisonTone = "neutral"
    points: Annotated[
        list[Annotated[str, StringConstraints(min_length=1, max_length=100, pattern=r"\S")]],
        Field(min_length=1, max_length=5),
    ]


class ComparisonVisual(_Strict):
    kind: Literal["comparison"] = "comparison"
    title: Annotated[str, StringConstraints(max_length=100, pattern=r"\S")] | None = None
    left: ComparisonColumn
    right: ComparisonColumn


CalloutTone = Literal["tip", "warning", "key_point"]


class CalloutVisual(_Strict):
    kind: Literal["callout"] = "callout"
    text: Annotated[str, StringConstraints(min_length=1, max_length=200, pattern=r"\S")]
    tone: CalloutTone
    icon: Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")] | None = None


# --- Template chrome ----------------------------------------------------------------------
NOTICE_MAX_CHARS = 240
Notice = Annotated[str, StringConstraints(min_length=1, max_length=NOTICE_MAX_CHARS, pattern=r"\S")]


class EndCard(_Strict):
    kind: Literal["end_card"] = "end_card"
    heading: Annotated[str, StringConstraints(min_length=1, max_length=80)] = "Lesson complete"
    next_up: Annotated[str, StringConstraints(max_length=120, pattern=r"\S")] | None = None
    notice: Notice  # GAME_IP_POLICY guardrail 2: every lesson names a game


Template = Literal[
    "title_card",
    "objectives",
    "tactical_map",
    "key_points",
    "diagram",
    "chart",
    "comparison",
    "callout",
    "end_card",
]
Visual = (
    TitleCard
    | BulletPoints
    | TacticalMap
    | DiagramVisual
    | ChartVisual
    | ComparisonVisual
    | CalloutVisual
    | EndCard
)

_TEMPLATE_VISUAL: dict[str, type[BaseModel]] = {
    "title_card": TitleCard,
    "objectives": BulletPoints,
    "key_points": BulletPoints,
    "tactical_map": TacticalMap,
    "diagram": DiagramVisual,
    "chart": ChartVisual,
    "comparison": ComparisonVisual,
    "callout": CalloutVisual,
    "end_card": EndCard,
}


LESSON_LABEL_MAX_CHARS = 60  # template chrome: "Module 2 · Lesson 3"


class SceneSpec(_Strict):
    """One scene to render: a template, its data and how long it holds."""

    id: ElementId
    template: Template
    visual: Annotated[Visual, Field(discriminator="kind")]
    duration_s: Annotated[float, Field(ge=3, le=90)] = 8.0
    lesson_label: (
        Annotated[str, StringConstraints(max_length=LESSON_LABEL_MAX_CHARS, pattern=r"\S")] | None
    ) = None

    @model_validator(mode="after")
    def _visual_matches_template(self) -> SceneSpec:
        expected = _TEMPLATE_VISUAL[self.template]
        if not isinstance(self.visual, expected):
            raise ValueError(f"template {self.template!r} needs a {expected.__name__} visual")
        return self


_STORYBOARD_TEMPLATE = {
    "title_card": "title_card",
    "bullet_points": "key_points",
    "tactical_map": "tactical_map",
    "diagram": "diagram",
    "chart": "chart",
    "comparison": "comparison",
    "callout": "callout",
}


def scene_from_storyboard(
    scene: dict[str, Any],
    lesson_label: str | None = None,
    *,
    duration_s: float | None = None,
) -> SceneSpec:
    """Build a :class:`SceneSpec` from a storyboard-scene contract object (all 7 visual kinds)."""
    visual = scene["visual"]
    kind = visual["kind"]
    if kind not in _STORYBOARD_TEMPLATE:
        raise NotImplementedError(f"Unsupported storyboard visual {kind!r}")
    template = _STORYBOARD_TEMPLATE[kind]
    resolved_duration = (
        float(duration_s) if duration_s is not None else float(scene.get("target_seconds", 8))
    )
    resolved_duration = max(3.0, min(90.0, resolved_duration))
    return SceneSpec(
        id=f"scene_{int(scene['order']):03d}",
        template=template,  # type: ignore[arg-type]
        visual=_TEMPLATE_VISUAL[template].model_validate(visual),  # type: ignore[arg-type]
        duration_s=resolved_duration,
        lesson_label=lesson_label,
    )


# --- Narration timing (drives WebVTT) -----------------------------------------------------
class CueTiming(_Strict):
    start_s: Annotated[float, Field(ge=0)]
    end_s: Annotated[float, Field(gt=0)]
    text: Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]

    @model_validator(mode="after")
    def _ordered(self) -> CueTiming:
        if self.end_s <= self.start_s:
            raise ValueError("cue end must be after its start")
        return self


# --- Slides and handout -------------------------------------------------------------------
# Slide text limits. Each slide type is tested at these limits with capitals, the widest
# realistic text (tests/test_slides.py), and its layout steps the type down to fit; text
# that still cannot fit raises SlideLayoutError rather than overflowing.
HEADING_MAX_CHARS = 100
EYEBROW_MAX_CHARS = 60
SECTION_TITLE_MAX_CHARS = 60
BULLET_MAX_CHARS = 100
SUMMARY_POINT_MAX_CHARS = 80
CAPTION_MAX_CHARS = 160
QUIZ_STEM_MAX_CHARS = 120
OPTION_MAX_CHARS = 80

Heading = Annotated[str, StringConstraints(min_length=1, max_length=HEADING_MAX_CHARS)]
Eyebrow = Annotated[str, StringConstraints(min_length=1, max_length=EYEBROW_MAX_CHARS)]
Bullet = Annotated[str, StringConstraints(min_length=1, max_length=BULLET_MAX_CHARS)]
Option = Annotated[str, StringConstraints(min_length=1, max_length=OPTION_MAX_CHARS)]


class QuizQuestion(_Strict):
    """A question as it appears on a quiz slide and in the handout.

    Stricter than the assessment-item contract (stems up to 20 000 characters, up to 8
    options): a slide shows at most the limits below, and longer items stay in the
    assessment export only.
    """

    stem: Annotated[str, StringConstraints(min_length=1, max_length=QUIZ_STEM_MAX_CHARS)]
    options: Annotated[list[Option], Field(min_length=2, max_length=5)]
    answer_index: Annotated[int, Field(ge=0)]
    explanation: str | None = None

    @model_validator(mode="after")
    def _answer_in_range(self) -> QuizQuestion:
        if self.answer_index >= len(self.options):
            raise ValueError("answer_index is outside the options")
        return self


class Section(_Strict):
    heading: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    paragraphs: Annotated[list[str], Field(min_length=1)]


class LessonDocument(_Strict):
    """What a lesson handout and a lesson's slides are built from."""

    course_title: str
    module_label: str
    lesson_title: str
    summary: str
    objectives: Annotated[list[str], Field(min_length=1, max_length=8)]
    sections: Annotated[list[Section], Field(min_length=1)]
    diagram: TacticalMap
    diagram_caption: str
    key_points: Annotated[list[str], Field(min_length=1, max_length=6)]
    quiz: list[QuizQuestion] = []
    notice: Notice  # GAME_IP_POLICY guardrail 2


# --- Slide deck ---------------------------------------------------------------------------
TITLE_MAX_CHARS = 100  # the storyboard title_card limit
SUBTITLE_MAX_CHARS = 160


class TitleSlide(_Strict):
    kind: Literal["title"] = "title"
    title: Annotated[str, StringConstraints(min_length=1, max_length=TITLE_MAX_CHARS)]
    subtitle: Annotated[str, StringConstraints(max_length=SUBTITLE_MAX_CHARS)] | None = None
    eyebrow: Annotated[str, StringConstraints(max_length=EYEBROW_MAX_CHARS)] | None = None


class SectionSlide(_Strict):
    kind: Literal["section"] = "section"
    eyebrow: Eyebrow
    title: Annotated[str, StringConstraints(min_length=1, max_length=SECTION_TITLE_MAX_CHARS)]


class ContentSlide(_Strict):
    """Up to 6 bullets (the storyboard bullet_points limit). A lesson's 7th and 8th
    objectives (LessonDocument allows 8) go on a second objectives slide."""

    kind: Literal["content"] = "content"
    heading: Heading
    bullets: Annotated[list[Bullet], Field(min_length=1, max_length=6)]
    style: Literal["bullets", "route"] = "bullets"  # "route": stops on a path (objectives)


class DiagramSlide(_Strict):
    kind: Literal["diagram"] = "diagram"
    heading: Heading
    diagram: TacticalMap
    caption: Annotated[str, StringConstraints(max_length=CAPTION_MAX_CHARS)] | None = None


class QuizSlide(_Strict):
    kind: Literal["quiz"] = "quiz"
    eyebrow: Eyebrow
    question: QuizQuestion


class SummarySlide(_Strict):
    kind: Literal["summary"] = "summary"
    heading: Heading = "Summary"
    points: Annotated[
        list[Annotated[str, StringConstraints(min_length=1, max_length=SUMMARY_POINT_MAX_CHARS)]],
        Field(min_length=1, max_length=6),
    ]
    notice: Notice  # GAME_IP_POLICY guardrail 2


Slide = Annotated[
    TitleSlide | SectionSlide | ContentSlide | DiagramSlide | QuizSlide | SummarySlide,
    Field(discriminator="kind"),
]


FOOTER_MAX_CHARS = 60


class Deck(_Strict):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    footer: Annotated[str, StringConstraints(min_length=1, max_length=FOOTER_MAX_CHARS)]
    slides: Annotated[list[Slide], Field(min_length=1)]
