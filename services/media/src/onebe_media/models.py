"""Plain-data inputs for the templates.

The visual models mirror ``contracts/schemas/storyboard-scene.schema.json`` (``visual`` with
kind ``title_card``, ``bullet_points`` and ``tactical_map``) field for field, with the same
limits and ``extra="forbid"``, so a storyboard scene's ``visual`` object validates here
unchanged. The learning-objectives and end-card scenes are template chrome added around the
generated scenes: objectives reuse the ``bullet_points`` shape, and the end card carries the
trademark notice (GAME_IP_POLICY guardrail 2). Neither needs a contract change.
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
    zones: Annotated[list[Zone], Field(max_length=30)]
    markers: Annotated[list[Marker], Field(max_length=30)]
    paths: Annotated[list[MapPath], Field(max_length=20)]


# --- Template chrome ----------------------------------------------------------------------
class EndCard(_Strict):
    kind: Literal["end_card"] = "end_card"
    heading: Annotated[str, StringConstraints(min_length=1, max_length=80)] = "Lesson complete"
    next_up: Annotated[str, StringConstraints(max_length=120, pattern=r"\S")] | None = None
    notice: Annotated[str, StringConstraints(max_length=320, pattern=r"\S")] | None = None


Template = Literal["title_card", "objectives", "tactical_map", "key_points", "end_card"]
Visual = TitleCard | BulletPoints | TacticalMap | EndCard

_TEMPLATE_VISUAL: dict[str, type[BaseModel]] = {
    "title_card": TitleCard,
    "objectives": BulletPoints,
    "key_points": BulletPoints,
    "tactical_map": TacticalMap,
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
}


def scene_from_storyboard(scene: dict[str, Any], lesson_label: str | None = None) -> SceneSpec:
    """Build a :class:`SceneSpec` from a storyboard-scene contract object.

    Diagram, chart, comparison and callout visuals get their templates in Phase 5 (E11).
    """
    visual = scene["visual"]
    kind = visual["kind"]
    if kind not in _STORYBOARD_TEMPLATE:
        raise NotImplementedError(f"No brand template for storyboard visual {kind!r} yet")
    template = _STORYBOARD_TEMPLATE[kind]
    return SceneSpec(
        id=f"scene_{int(scene['order']):03d}",
        template=template,  # type: ignore[arg-type]
        visual=_TEMPLATE_VISUAL[template].model_validate(visual),  # type: ignore[arg-type]
        duration_s=float(scene.get("target_seconds", 8)),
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
class QuizQuestion(_Strict):
    stem: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    options: Annotated[list[str], Field(min_length=2, max_length=5)]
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
    notice: str | None = None


# --- Slide deck ---------------------------------------------------------------------------
TITLE_MAX_CHARS = 100  # the storyboard title_card limit
SUBTITLE_MAX_CHARS = 160
EYEBROW_MAX_CHARS = 60


class TitleSlide(_Strict):
    kind: Literal["title"] = "title"
    title: Annotated[str, StringConstraints(min_length=1, max_length=TITLE_MAX_CHARS)]
    subtitle: Annotated[str, StringConstraints(max_length=SUBTITLE_MAX_CHARS)] | None = None
    eyebrow: Annotated[str, StringConstraints(max_length=EYEBROW_MAX_CHARS)] | None = None


class SectionSlide(_Strict):
    kind: Literal["section"] = "section"
    eyebrow: str
    title: str


class ContentSlide(_Strict):
    kind: Literal["content"] = "content"
    heading: str
    bullets: Annotated[list[str], Field(min_length=1, max_length=6)]
    style: Literal["bullets", "route"] = "bullets"  # "route": stops on a path (objectives)


class DiagramSlide(_Strict):
    kind: Literal["diagram"] = "diagram"
    heading: str
    diagram: TacticalMap
    caption: str | None = None


class QuizSlide(_Strict):
    kind: Literal["quiz"] = "quiz"
    eyebrow: str
    question: QuizQuestion


class SummarySlide(_Strict):
    kind: Literal["summary"] = "summary"
    heading: str = "Summary"
    points: Annotated[list[str], Field(min_length=1, max_length=6)]
    notice: str | None = None


Slide = Annotated[
    TitleSlide | SectionSlide | ContentSlide | DiagramSlide | QuizSlide | SummarySlide,
    Field(discriminator="kind"),
]


class Deck(_Strict):
    title: str
    footer: str
    slides: Annotated[list[Slide], Field(min_length=1)]
