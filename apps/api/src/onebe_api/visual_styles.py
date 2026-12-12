"""Subject-aware visual treatment registry and configurable export profiles (ONEBE-STD-VID-001).

Core principle: standardize production quality, not visual appearance.
Every subject domain receives an intentional, WCAG-AA verified palette, visual background
treatment, transition cadence, and callout vocabulary while sharing one deterministic,
reusable motion-graphics and QA pipeline.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VisualStyleSpec:
    """Complete visual design token set and motion treatment for a subject family."""

    id: str
    name: str
    subject_family: str
    description: str
    is_dark: bool
    bg_canvas: str
    bg_panel: str
    bg_card: str
    bg_card_active: str
    bg_accent_panel: str
    ink_primary: str
    ink_secondary: str
    ink_on_accent: str
    accent_primary: str
    accent_secondary: str
    accent_warning: str
    accent_danger: str
    accent_info: str
    border: str
    grid: str
    tint_primary: str
    tint_secondary: str
    tint_warning: str
    tint_danger: str
    caption_bg: str
    caption_ink: str
    caption_border: str
    background_pattern: str  # dot_grid | code_matrix | blueprint_grid | tactical_radar | etc.
    transition_style: str  # dissolve | slide_left | wipe_left
    callout_key_label: str
    callout_tip_label: str
    callout_warning_label: str
    hero_motif: str  # route | terminal | neural | blueprint | executive | tactical | language

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "subject_family": self.subject_family,
            "description": self.description,
            "is_dark": self.is_dark,
            "transition_style": self.transition_style,
            "accent_primary": self.accent_primary,
            "accent_secondary": self.accent_secondary,
        }


@dataclass(frozen=True)
class ExportProfile:
    """Configurable technical output profile for rendered educational videos."""

    id: str
    name: str
    description: str
    width: int
    height: int
    aspect_ratio: str
    orientation: str  # landscape | portrait | square
    fps: int
    video_codec: str
    crf: int
    audio_codec: str
    audio_bitrate: str
    sample_rate: int = 48_000
    channels: int = 2
    tier: str = "standard"  # web_fast | standard | archival

    def to_api_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "width": self.width,
            "height": self.height,
            "aspect_ratio": self.aspect_ratio,
            "orientation": self.orientation,
            "fps": self.fps,
            "video_codec": self.video_codec,
            "audio_codec": self.audio_codec,
            "audio_bitrate": self.audio_bitrate,
            "tier": self.tier,
        }


@dataclass(frozen=True)
class SubjectClassification:
    """Deterministic classification result selecting a subject-appropriate visual style."""

    style_id: str
    subject_family: str
    confidence: float
    matched_signals: tuple[str, ...]
    auto_detected: bool


VISUAL_STYLES: tuple[VisualStyleSpec, ...] = (
    VisualStyleSpec(
        id="editorial_clean",
        name="Editorial Clean (ONEBE)",
        subject_family="General & Professional Education",
        description=(
            "Refined daylight editorial palette with elevated cards, subtle dot grid, "
            "and clear instructional hierarchy."
        ),
        is_dark=False,
        bg_canvas="#F4F7F6",
        bg_panel="#FFFFFF",
        bg_card="#FFFFFF",
        bg_card_active="#E9F5F2",
        bg_accent_panel="#0D6A57",
        ink_primary="#132029",
        ink_secondary="#455663",
        ink_on_accent="#FFFFFF",
        accent_primary="#0D6A57",
        accent_secondary="#D97706",
        accent_warning="#B45309",
        accent_danger="#B3261E",
        accent_info="#1D4ED8",
        border="#CFDAD6",
        grid="#DCE5E2",
        tint_primary="#E1F2ED",
        tint_secondary="#FEF3DC",
        tint_warning="#FEF3DC",
        tint_danger="#FDECEB",
        caption_bg="#101B23",
        caption_ink="#FFFFFF",
        caption_border="#14856E",
        background_pattern="editorial_mesh",
        transition_style="dissolve",
        callout_key_label="KEY TAKEAWAY",
        callout_tip_label="PRACTICAL TIP",
        callout_warning_label="COMMON PITFALL",
        hero_motif="route",
    ),
    VisualStyleSpec(
        id="programming_studio",
        name="Programming & Systems Studio",
        subject_family="Programming & Software Engineering",
        description=(
            "High-contrast dark IDE canvas with terminal/code windows, syntax highlights, "
            "and clean architectural flows."
        ),
        is_dark=True,
        bg_canvas="#0B1220",
        bg_panel="#111B2E",
        bg_card="#162238",
        bg_card_active="#1D2F4D",
        bg_accent_panel="#0F2942",
        ink_primary="#F1F5F9",
        ink_secondary="#94A3B8",
        ink_on_accent="#0B1220",
        accent_primary="#38BDF8",
        accent_secondary="#34D399",
        accent_warning="#FBBF24",
        accent_danger="#F87171",
        accent_info="#818CF8",
        border="#263854",
        grid="#1A2942",
        tint_primary="#122B42",
        tint_secondary="#12322A",
        tint_warning="#332810",
        tint_danger="#3B1A1E",
        caption_bg="#060A13",
        caption_ink="#F8FAFC",
        caption_border="#38BDF8",
        background_pattern="code_matrix",
        transition_style="slide_left",
        callout_key_label="ENGINEERING PRINCIPLE",
        callout_tip_label="DEV BEST PRACTICE",
        callout_warning_label="PRODUCTION GOTCHA",
        hero_motif="terminal",
    ),
    VisualStyleSpec(
        id="ai_ml_lab",
        name="AI & Machine Learning Lab",
        subject_family="Artificial Intelligence & Data Science",
        description=(
            "Deep indigo-obsidian canvas with tensor/network motifs, vibrant cyan-violet "
            "accents, and animated metric visualizations."
        ),
        is_dark=True,
        bg_canvas="#0E1022",
        bg_panel="#151934",
        bg_card="#1C2244",
        bg_card_active="#252E5B",
        bg_accent_panel="#1E1B4B",
        ink_primary="#F5F7FF",
        ink_secondary="#A5B0D4",
        ink_on_accent="#0E1022",
        accent_primary="#22D3EE",
        accent_secondary="#A78BFA",
        accent_warning="#FBBF24",
        accent_danger="#FB7185",
        accent_info="#60A5FA",
        border="#2E3868",
        grid="#1F264C",
        tint_primary="#132F44",
        tint_secondary="#272052",
        tint_warning="#362A12",
        tint_danger="#3E1A2A",
        caption_bg="#070914",
        caption_ink="#F8FAFC",
        caption_border="#22D3EE",
        background_pattern="neural_nodes",
        transition_style="dissolve",
        callout_key_label="MODEL INSIGHT",
        callout_tip_label="TRAINING NOTE",
        callout_warning_label="EVALUATION RISK",
        hero_motif="neural",
    ),
    VisualStyleSpec(
        id="math_science_board",
        name="Mathematics & Science Board",
        subject_family="Mathematics, Physics & Sciences",
        description=(
            "Crisp studio graph-paper canvas with royal-cobalt accents, step-by-step "
            "derivation cards, and scientific process diagrams."
        ),
        is_dark=False,
        bg_canvas="#F7FAFD",
        bg_panel="#FFFFFF",
        bg_card="#FFFFFF",
        bg_card_active="#EBF4FF",
        bg_accent_panel="#1E3A8A",
        ink_primary="#0F172A",
        ink_secondary="#475569",
        ink_on_accent="#FFFFFF",
        accent_primary="#1D4ED8",
        accent_secondary="#0D9488",
        accent_warning="#C2410C",
        accent_danger="#B91C1C",
        accent_info="#0369A1",
        border="#CBD5E1",
        grid="#E2E8F0",
        tint_primary="#DBEAFE",
        tint_secondary="#CCFBF1",
        tint_warning="#FFEDD5",
        tint_danger="#FEE2E2",
        caption_bg="#0F172A",
        caption_ink="#FFFFFF",
        caption_border="#3B82F6",
        background_pattern="blueprint_grid",
        transition_style="dissolve",
        callout_key_label="CORE THEOREM",
        callout_tip_label="PROBLEM-SOLVING TIP",
        callout_warning_label="COMMON MISTAKE",
        hero_motif="blueprint",
    ),
    VisualStyleSpec(
        id="business_briefing",
        name="Executive Business Briefing",
        subject_family="Business, Finance & Management",
        description=(
            "Warm editorial canvas with executive charcoal, deep forest, and amber gold "
            "framing KPI charts, frameworks, and case studies."
        ),
        is_dark=False,
        bg_canvas="#FAF8F4",
        bg_panel="#FFFFFF",
        bg_card="#FFFFFF",
        bg_card_active="#F3EFE6",
        bg_accent_panel="#1A3A32",
        ink_primary="#1C1917",
        ink_secondary="#57534E",
        ink_on_accent="#FFFFFF",
        accent_primary="#166534",
        accent_secondary="#B45309",
        accent_warning="#C2410C",
        accent_danger="#991B1B",
        accent_info="#1E40AF",
        border="#DCD5C9",
        grid="#E8E2D7",
        tint_primary="#DCFCE7",
        tint_secondary="#FEF3C7",
        tint_warning="#FFEDD5",
        tint_danger="#FEE2E2",
        caption_bg="#1C1917",
        caption_ink="#FAF8F4",
        caption_border="#D97706",
        background_pattern="warm_linen",
        transition_style="slide_left",
        callout_key_label="EXECUTIVE TAKEAWAY",
        callout_tip_label="STRATEGIC PLAY",
        callout_warning_label="RISK FACTOR",
        hero_motif="executive",
    ),
    VisualStyleSpec(
        id="gaming_tactical",
        name="Tactical Esports HUD",
        subject_family="Gaming & Competitive Strategy",
        description=(
            "High-contrast tactical dark canvas with radar elevation grid, emerald/amber "
            "route vectors, and collision-free callout badges."
        ),
        is_dark=True,
        bg_canvas="#0B141A",
        bg_panel="#111F28",
        bg_card="#162732",
        bg_card_active="#1C3542",
        bg_accent_panel="#0D4A3F",
        ink_primary="#F2F7F6",
        ink_secondary="#9CB2BC",
        ink_on_accent="#070E12",
        accent_primary="#10B981",
        accent_secondary="#F59E0B",
        accent_warning="#FB923C",
        accent_danger="#F87171",
        accent_info="#38BDF8",
        border="#27404E",
        grid="#192D38",
        tint_primary="#10362F",
        tint_secondary="#382B11",
        tint_warning="#3C2412",
        tint_danger="#3F1B1D",
        caption_bg="#070E12",
        caption_ink="#F8FAFC",
        caption_border="#10B981",
        background_pattern="tactical_radar",
        transition_style="wipe_left",
        callout_key_label="TACTICAL CALLOUT",
        callout_tip_label="EXECUTION EDGE",
        callout_warning_label="DANGER ZONE",
        hero_motif="tactical",
    ),
    VisualStyleSpec(
        id="language_studio",
        name="Language & Communication Studio",
        subject_family="Language Learning & Communication",
        description=(
            "Warm studio palette with terracotta and indigo accents highlighting vocabulary, "
            "pronunciation cues, and contextual examples."
        ),
        is_dark=False,
        bg_canvas="#FDFBF7",
        bg_panel="#FFFFFF",
        bg_card="#FFFFFF",
        bg_card_active="#FFF4EB",
        bg_accent_panel="#7C2D12",
        ink_primary="#1F1A17",
        ink_secondary="#5B5049",
        ink_on_accent="#FFFFFF",
        accent_primary="#C2410C",
        accent_secondary="#3730A3",
        accent_warning="#B45309",
        accent_danger="#B91C1C",
        accent_info="#115E59",
        border="#E4D8CC",
        grid="#EFE6DC",
        tint_primary="#FFEDD5",
        tint_secondary="#E0E7FF",
        tint_warning="#FEF3C7",
        tint_danger="#FEE2E2",
        caption_bg="#1F1A17",
        caption_ink="#FDFBF7",
        caption_border="#EA580C",
        background_pattern="warm_linen",
        transition_style="dissolve",
        callout_key_label="LANGUAGE INSIGHT",
        callout_tip_label="PRONUNCIATION CUE",
        callout_warning_label="USAGE WATCHOUT",
        hero_motif="language",
    ),
)

VISUAL_STYLE_MAP: dict[str, VisualStyleSpec] = {s.id: s for s in VISUAL_STYLES}
DEFAULT_VISUAL_STYLE_ID = "editorial_clean"

EXPORT_PROFILES: tuple[ExportProfile, ...] = (
    ExportProfile(
        id="hd_landscape",
        name="Full HD 1080p (16:9)",
        description="Standard 1920x1080 widescreen MP4 optimized for web and LMS courses.",
        width=1920,
        height=1080,
        aspect_ratio="16:9",
        orientation="landscape",
        fps=30,
        video_codec="libx264",
        crf=20,
        audio_codec="aac",
        audio_bitrate="192k",
        tier="standard",
    ),
    ExportProfile(
        id="web_fast_720p",
        name="Web Fast 720p (16:9)",
        description=(
            "Lightweight 1280x720 widescreen MP4 for low-bandwidth delivery and fast previews."
        ),
        width=1280,
        height=720,
        aspect_ratio="16:9",
        orientation="landscape",
        fps=30,
        video_codec="libx264",
        crf=22,
        audio_codec="aac",
        audio_bitrate="128k",
        tier="web_fast",
    ),
    ExportProfile(
        id="portrait_short",
        name="Portrait 1080x1920 (9:16)",
        description="Vertical mobile-first layout with stacked cards and large captions.",
        width=1080,
        height=1920,
        aspect_ratio="9:16",
        orientation="portrait",
        fps=30,
        video_codec="libx264",
        crf=20,
        audio_codec="aac",
        audio_bitrate="192k",
        tier="standard",
    ),
    ExportProfile(
        id="square_social",
        name="Square 1080x1080 (1:1)",
        description="Balanced square canvas suited for social feeds and embedded lesson cards.",
        width=1080,
        height=1080,
        aspect_ratio="1:1",
        orientation="square",
        fps=30,
        video_codec="libx264",
        crf=20,
        audio_codec="aac",
        audio_bitrate="192k",
        tier="standard",
    ),
    ExportProfile(
        id="archival_hd",
        name="Archival Master 1080p60",
        description="High-bitrate 60 fps archival master (CRF 16, 256 kbps stereo AAC).",
        width=1920,
        height=1080,
        aspect_ratio="16:9",
        orientation="landscape",
        fps=60,
        video_codec="libx264",
        crf=16,
        audio_codec="aac",
        audio_bitrate="256k",
        tier="archival",
    ),
    ExportProfile(
        id="uhd_4k",
        name="Ultra HD 4K (16:9)",
        description="3840x2160 crisp large-screen publication master (CRF 18, 256 kbps AAC).",
        width=3840,
        height=2160,
        aspect_ratio="16:9",
        orientation="landscape",
        fps=30,
        video_codec="libx264",
        crf=18,
        audio_codec="aac",
        audio_bitrate="256k",
        tier="archival",
    ),
)

EXPORT_PROFILE_MAP: dict[str, ExportProfile] = {p.id: p for p in EXPORT_PROFILES}
DEFAULT_EXPORT_PROFILE_ID = "hd_landscape"

_SUBJECT_SIGNALS: dict[str, tuple[str, ...]] = {
    "programming_studio": (
        "python",
        "javascript",
        "typescript",
        "rust",
        "golang",
        "java",
        "c++",
        "sql",
        "api",
        "rest",
        "graphql",
        "docker",
        "kubernetes",
        "git",
        "algorithm",
        "data structure",
        "microservices",
        "backend",
        "frontend",
        "compiler",
        "terminal",
        "code",
        "function",
        "async",
        "database",
        "software engineering",
        "debugging",
        "testing",
    ),
    "ai_ml_lab": (
        "machine learning",
        "deep learning",
        "neural network",
        "transformer",
        "attention",
        "gradient descent",
        "backpropagation",
        "llm",
        "embedding",
        "fine-tuning",
        "reinforcement learning",
        "tensor",
        "inference",
        "artificial intelligence",
        "classification",
        "regression",
        "overfitting",
        "tokenization",
        "rag",
    ),
    "math_science_board": (
        "calculus",
        "derivative",
        "integral",
        "algebra",
        "matrix",
        "eigenvalue",
        "theorem",
        "proof",
        "equation",
        "probability",
        "statistics",
        "physics",
        "thermodynamics",
        "quantum",
        "chemistry",
        "molecule",
        "biology",
        "photosynthesis",
        "genetics",
        "cell",
        "velocity",
        "acceleration",
        "trigonometry",
        "geometry",
    ),
    "business_briefing": (
        "strategy",
        "finance",
        "revenue",
        "margin",
        "ebitda",
        "unit economics",
        "marketing",
        "funnel",
        "cohort",
        "retention",
        "product management",
        "roadmap",
        "stakeholder",
        "kpi",
        "okr",
        "leadership",
        "negotiation",
        "valuation",
        "supply chain",
        "operations",
        "pricing",
        "case study",
    ),
    "gaming_tactical": (
        "bgmi",
        "valorant",
        "free fire",
        "erangel",
        "igl",
        "esports",
        "squad rotation",
        "crossfire",
        "recoil",
        "smoke grenade",
        "flank",
        "utility timing",
        "site execute",
        "peek",
        "tactical",
        "loadout",
        "scrim",
        "booyah",
        "clutch",
        "frag",
    ),
    "language_studio": (
        "vocabulary",
        "pronunciation",
        "grammar",
        "phonetics",
        "conjugation",
        "fluency",
        "idiom",
        "conversation",
        "spanish",
        "french",
        "japanese",
        "hindi",
        "english speaking",
        "accent",
        "syntax",
        "syllable",
        "tense",
        "dialogue",
        "listening comprehension",
    ),
}


def classify_subject_visual_style(
    *,
    course_title: str = "",
    lesson_title: str = "",
    lesson_text: str = "",
    domain_hint: str = "",
) -> SubjectClassification:
    """Classify subject domain from course/lesson content and select a visual style."""
    haystack = " ".join([domain_hint, course_title, lesson_title, lesson_text]).lower()
    scores: dict[str, list[str]] = {}
    for style_id, keywords in _SUBJECT_SIGNALS.items():
        matched: list[str] = []
        for kw in keywords:
            if " " in kw:
                if kw in haystack:
                    matched.append(kw)
            else:
                if re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", haystack):
                    matched.append(kw)
        if matched:
            scores[style_id] = matched

    if not scores:
        fallback = VISUAL_STYLE_MAP[DEFAULT_VISUAL_STYLE_ID]
        return SubjectClassification(
            style_id=fallback.id,
            subject_family=fallback.subject_family,
            confidence=0.4,
            matched_signals=(),
            auto_detected=True,
        )

    best_id, best_matches = max(scores.items(), key=lambda item: (len(item[1]), item[0]))
    spec = VISUAL_STYLE_MAP[best_id]
    confidence = round(min(0.98, 0.55 + 0.12 * len(best_matches)), 2)
    return SubjectClassification(
        style_id=spec.id,
        subject_family=spec.subject_family,
        confidence=confidence,
        matched_signals=tuple(best_matches[:8]),
        auto_detected=True,
    )


def resolve_visual_style(
    style_id: str | None = None,
    *,
    course_title: str = "",
    lesson_title: str = "",
    lesson_text: str = "",
    domain_hint: str = "",
) -> tuple[VisualStyleSpec, SubjectClassification]:
    """Resolve an explicit visual style ID or auto-detect from subject content."""
    clean = (style_id or "auto").strip().lower()
    if clean in {"", "auto"}:
        classification = classify_subject_visual_style(
            course_title=course_title,
            lesson_title=lesson_title,
            lesson_text=lesson_text,
            domain_hint=domain_hint,
        )
        return VISUAL_STYLE_MAP[classification.style_id], classification
    spec = VISUAL_STYLE_MAP.get(clean)
    if spec is None:
        supported = ", ".join(s.id for s in VISUAL_STYLES)
        raise ValueError(f"Unsupported visual style {style_id!r}. Choose 'auto' or: {supported}")
    return spec, SubjectClassification(
        style_id=spec.id,
        subject_family=spec.subject_family,
        confidence=1.0,
        matched_signals=(),
        auto_detected=False,
    )


def resolve_export_profile(profile_id: str | None = None) -> ExportProfile:
    """Resolve a configurable technical export profile by ID."""
    clean = (profile_id or DEFAULT_EXPORT_PROFILE_ID).strip().lower()
    if not clean:
        clean = DEFAULT_EXPORT_PROFILE_ID
    profile = EXPORT_PROFILE_MAP.get(clean)
    if profile is None:
        supported = ", ".join(p.id for p in EXPORT_PROFILES)
        raise ValueError(f"Unsupported export profile {profile_id!r}. Supported: {supported}")
    return profile


def get_visual_catalog() -> dict[str, Any]:
    """Return backend-supported visual styles and export profiles for the API/UI."""
    return {
        "default_visual_style": "auto",
        "default_export_profile": DEFAULT_EXPORT_PROFILE_ID,
        "visual_styles": [s.to_api_dict() for s in VISUAL_STYLES],
        "export_profiles": [p.to_api_dict() for p in EXPORT_PROFILES],
    }


def extract_lesson_text_summary(lesson_doc: Mapping[str, Any] | None) -> str:
    """Flatten lesson fields into a compact text snippet for subject classification."""
    if not lesson_doc:
        return ""
    parts: list[str] = [
        str(lesson_doc.get("title") or ""),
        str(lesson_doc.get("explanation") or ""),
    ]
    for key in ("examples", "tactical_breakdowns", "drills", "scenarios"):
        for item in lesson_doc.get(key) or []:
            if isinstance(item, Mapping):
                parts.append(str(item.get("title") or ""))
                parts.append(
                    str(item.get("body") or item.get("situation") or item.get("setup") or "")
                )
    return " ".join(p for p in parts if p)[:4000]
