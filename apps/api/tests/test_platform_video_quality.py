"""Platform-wide video quality engineering tests (ONEBE-STD-VID-001).

Covers:
- Subject-aware visual style classification & explicit overrides across 7 domains
- Configurable export profiles (16:9 1080p/720p/4K, 9:16 portrait, 1:1 square, 1080p60 archival)
- Motion graphics choreography & smooth inter-scene transitions (dissolve, slide_left, wipe_left)
- Collision-free responsive layouts (zero header overlap, zero tactical map label collisions,
  zero mid-word truncation, code/terminal & math derivation panels)
- Automated VideoQualityReport (Video, Audio, Subtitles, Visual, Educational + Human Review gate)
- Live API endpoints: GET /api/v1/media/styles, GET /scenes/{id}/preview, POST /media with profiles
"""

from __future__ import annotations

import shutil
from typing import Any

import pytest
from fastapi.testclient import TestClient

from onebe_api.agents.media_agent import _safe_short
from onebe_api.audio_mixing import AudioMixOptions, master_lesson_audio
from onebe_api.media_service import build_webvtt_and_wav, render_lesson_mp4
from onebe_api.motion_engine import TimelineSlideInput, build_animated_scene_frames
from onebe_api.scene_renderer import LayoutTelemetry, MotionState, render_scene_base
from onebe_api.tts import FakeTtsProvider
from onebe_api.video_qa import aggregate_video_quality_reports, evaluate_video_quality
from onebe_api.visual_styles import (
    EXPORT_PROFILES,
    VISUAL_STYLES,
    classify_subject_visual_style,
    resolve_export_profile,
    resolve_visual_style,
)

from .test_phase5_media_api import _generate_full_course


def test_subject_classification_selects_appropriate_visual_styles() -> None:
    cases = [
        (
            "Async Python API Engineering",
            "Writing Concurrent FastAPI Endpoints with SQL",
            "Use async def handlers, pytest fixtures, and Docker Compose databases.",
            "programming_studio",
        ),
        (
            "Applied Machine Learning",
            "Transformer Self-Attention & Gradient Descent",
            "Compute scaled dot-product attention tensors and monitor validation overfitting.",
            "ai_ml_lab",
        ),
        (
            "Multivariable Calculus & Physics",
            "Derivatives, Integrals, and Thermodynamics",
            "Solve differential equation proofs and compute velocity from acceleration.",
            "math_science_board",
        ),
        (
            "SaaS Unit Economics & Strategy",
            "Improving Cohort Retention and EBITDA Margin",
            "Track marketing funnel KPIs, pricing strategy, and stakeholder OKRs.",
            "business_briefing",
        ),
        (
            "BGMI Competitive Squads",
            "Erangel Mid-Game Rotations & Utility Timing",
            "Your IGL deploys smoke grenades to hold hard cover and control crossfire.",
            "gaming_tactical",
        ),
        (
            "Spoken English Fluency",
            "Mastering Syllables, Phonetics, and Conversation Idioms",
            "Practice pronunciation, verb tense grammar, and everyday dialogue vocabulary.",
            "language_studio",
        ),
        (
            "Workplace Collaboration Essentials",
            "Running Clear Weekly Check-Ins",
            "Keep notes brief and share next steps with the group.",
            "editorial_clean",
        ),
    ]
    for course_title, lesson_title, text, expected_style in cases:
        cls = classify_subject_visual_style(
            course_title=course_title, lesson_title=lesson_title, lesson_text=text
        )
        assert cls.style_id == expected_style
        assert cls.auto_detected is True

    # Explicit override bypasses auto-classification
    spec, override_cls = resolve_visual_style("programming_studio", course_title="BGMI Squads")
    assert spec.id == "programming_studio"
    assert override_cls.auto_detected is False

    with pytest.raises(ValueError, match="Unsupported visual style"):
        resolve_visual_style("nonexistent_theme")
    with pytest.raises(ValueError, match="Unsupported export profile"):
        resolve_export_profile("8k_invalid")


def test_word_boundary_shortening_never_slices_mid_word() -> None:
    sample = "Follow each spray with a quick smoke toss and rotate left behind hard cover."
    short = _safe_short(sample, 44, "Fallback")
    assert len(short) <= 44
    assert not short.endswith(" an")
    assert short == "Follow each spray with a quick smoke toss"


def test_collision_free_layouts_and_responsive_orientations() -> None:
    """Verify baseline visual defects are eliminated across 16:9, 9:16 portrait, and 1:1 square."""
    tactical_scene: dict[str, Any] = {
        "id": "scn_map_01",
        "visual": {
            "kind": "tactical_map",
            "title": "Schematic: ridge flank and cover entry",
            "zones": [
                {
                    "id": "zone_cover",
                    "label": "Hard Cover",
                    "polygon": [[0.14, 0.56], [0.34, 0.56], [0.34, 0.78], [0.14, 0.78]],
                    "style": "cover",
                },
                {
                    "id": "zone_obj",
                    "label": "Objective Sector",
                    "polygon": [[0.66, 0.22], [0.88, 0.22], [0.88, 0.48], [0.66, 0.48]],
                    "style": "objective",
                },
            ],
            "markers": [
                {"id": "ally_entry", "at": [0.22, 0.66], "role": "ally", "label": "Entry"},
                {"id": "obj_anchor", "at": [0.76, 0.35], "role": "objective", "label": "Anchor"},
            ],
            "paths": [
                {
                    "id": "route_main",
                    "points": [[0.22, 0.66], [0.48, 0.42], [0.76, 0.35]],
                    "style": "movement",
                    "label": "Primary flank",
                },
                {
                    "id": "route_fallback",
                    "points": [[0.22, 0.66], [0.30, 0.84]],
                    "style": "retreat",
                    "label": "Fallback",
                },
            ],
        },
    }
    code_scene: dict[str, Any] = {
        "id": "scn_code_01",
        "visual": {
            "kind": "bullet_points",
            "heading": "Async FastAPI Handler Pattern",
            "items": [
                {"id": "pt_1", "text": "import asyncio"},
                {"id": "pt_2", "text": "async def fetch_course(course_id: str):"},
                {"id": "pt_3", "text": "return await repo.get_by_id(course_id)"},
            ],
        },
    }
    math_scene: dict[str, Any] = {
        "id": "scn_math_01",
        "visual": {
            "kind": "bullet_points",
            "heading": "Chain Rule Derivation",
            "items": [
                {"id": "pt_1", "text": "f(x) = (3x^2 + 1)^4"},
                {"id": "pt_2", "text": "u = 3x^2 + 1 -> du/dx = 6x"},
                {"id": "pt_3", "text": "df/dx = 4u^3 * 6x = 24x(3x^2 + 1)^3"},
            ],
        },
    }
    chart_scene: dict[str, Any] = {
        "id": "scn_chart_01",
        "visual": {
            "kind": "chart",
            "title": "Quarterly Retention Cohort (%)",
            "chart_type": "bar",
            "categories": ["Q1", "Q2", "Q3", "Q4"],
            "y_label": "Retention %",
            "series": [{"id": "s1", "name": "Enterprise", "values": [72, 78, 84, 91]}],
        },
    }

    for profile_id in ("web_fast_720p", "portrait_short", "square_social"):
        prof = resolve_export_profile(profile_id)
        for style_id, scene in (
            ("gaming_tactical", tactical_scene),
            ("programming_studio", code_scene),
            ("math_science_board", math_scene),
            ("business_briefing", chart_scene),
        ):
            style, _ = resolve_visual_style(style_id)
            tel = LayoutTelemetry()
            img = render_scene_base(
                scene,
                lesson_title="Very Long Lesson Title That Must Never Collide With Scene Pill",
                course_title="Platform Engineering Course",
                scene_index=2,
                total_scenes=5,
                style=style,
                profile=prof,
                motion=MotionState(entrance=1.0, reveal_count=3, focus_index=1, route_progress=0.8),
                telemetry=tel,
            )
            assert img.size == (prof.width, prof.height)
            assert len(tel.collisions) == 0, f"{style_id}@{profile_id}: {tel.collisions}"
            assert len(tel.placeholder_hits) == 0


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required for video QA tests")
def test_motion_engine_transitions_and_automated_video_qa_report() -> None:
    scenes: list[dict[str, Any]] = [
        {
            "id": "scn_01",
            "order": 1,
            "purpose": "Introduce asynchronous request pipelines",
            "target_seconds": 5.0,
            "narration": {
                "segments": [
                    {
                        "id": "n1",
                        "text": "Welcome to asynchronous Python API architecture.",
                        "pause_after_ms": 250,
                    },
                    {
                        "id": "n2",
                        "text": (
                            "Non-blocking I/O lets one worker serve hundreds of concurrent clients."
                        ),
                        "pause_after_ms": 300,
                    },
                ]
            },
            "visual": {
                "kind": "title_card",
                "title": "Async Python APIs",
                "subtitle": "Concurrency & Non-Blocking I/O",
            },
        },
        {
            "id": "scn_02",
            "order": 2,
            "purpose": "Demonstrate async database query code",
            "target_seconds": 6.0,
            "narration": {
                "segments": [
                    {
                        "id": "n1",
                        "text": (
                            "Define handlers with async def and await database queries cleanly."
                        ),
                        "pause_after_ms": 250,
                    },
                    {
                        "id": "n2",
                        "text": "Keep CPU-heavy tasks off the event loop using background workers.",
                        "pause_after_ms": 300,
                    },
                ]
            },
            "visual": {
                "kind": "bullet_points",
                "heading": "Async Endpoint Structure",
                "items": [
                    {"id": "pt_1", "text": "async def get_lesson(lesson_id: str):"},
                    {"id": "pt_2", "text": "row = await db.fetch_one(lesson_id)"},
                    {"id": "pt_3", "text": "return serialize_lesson(row)"},
                ],
            },
        },
        {
            "id": "scn_03",
            "order": 3,
            "purpose": "Summarize production concurrency rule",
            "target_seconds": 4.5,
            "narration": {
                "segments": [
                    {
                        "id": "n1",
                        "text": "Never call blocking network or disk I/O inside an async route.",
                        "pause_after_ms": 300,
                    }
                ]
            },
            "visual": {
                "kind": "callout",
                "tone": "key_point",
                "text": (
                    "Keep event loops non-blocking: await I/O and offload heavy work to workers."
                ),
            },
        },
    ]

    style, _ = resolve_visual_style("programming_studio")
    profile = resolve_export_profile("web_fast_720p")
    opts = AudioMixOptions(
        narration_enabled=True, voice="bf_emma", speed=1.0, music_enabled=True, music_volume=0.16
    )

    narration = build_webvtt_and_wav(scenes, {}, tts_provider=FakeTtsProvider(), audio_options=opts)
    assert narration.wav_bytes is not None
    master_wav, mix_meta = master_lesson_audio(
        narration.wav_bytes, duration_s=narration.total_duration_s, options=opts
    )
    motion_res = build_animated_scene_frames(
        [
            TimelineSlideInput(
                scene_index=sl.scene_index,
                scene_doc=sl.scene_doc,
                caption_text=sl.caption_text,
                duration_s=sl.duration_s,
                progress=sl.progress,
            )
            for sl in narration.timeline
        ],
        lesson_title="Async Python APIs",
        course_title="Software Engineering Mastery",
        total_scenes=len(scenes),
        style=style,
        profile=profile,
        fast_mode=False,
    )
    assert motion_res.transition_count == 2
    assert motion_res.animated_keyframe_count >= 15
    assert not any(motion_res.scene_blank_flags)
    # Exact duration preservation across all motion & transition keyframes
    total_frame_dur = sum(d for _, d in motion_res.frames)
    assert abs(total_frame_dur - narration.total_duration_s) < 0.05

    mp4_bytes, rendered = render_lesson_mp4(
        narration.total_duration_s,
        master_wav,
        scene_frames=motion_res.frames,
        vtt_text=narration.vtt_text,
        already_mastered=bool(mix_meta.get("mixed_with_ffmpeg")),
        export_profile=profile,
    )
    assert rendered is True

    qa_report = evaluate_video_quality(
        mp4_bytes=mp4_bytes,
        mp4_rendered_by_ffmpeg=rendered,
        narration_wav=narration.wav_bytes,
        vtt_text=narration.vtt_text,
        scenes=scenes,
        speech_windows=narration.speech_windows,
        audio_options=opts,
        visual_style=style,
        export_profile=profile,
        layout_reports=motion_res.layout_reports,
        transition_count=motion_res.transition_count,
        animated_keyframe_count=motion_res.animated_keyframe_count,
        require_real_speech=True,
    )
    assert qa_report["technical_status"] == "passed", qa_report["automated_checks"]
    assert qa_report["automated_checks"]["video"]["actual_resolution"] == "1280x720"
    assert qa_report["automated_checks"]["video"]["black_frame_segments"] == 0
    assert qa_report["automated_checks"]["subtitles"]["embedded_subtitle_stream"] is True
    assert qa_report["automated_checks"]["visual_quality"]["collision_count"] == 0
    # Automated QA MUST NEVER mark human visual review as passed.
    assert qa_report["human_review"]["status"] == "pending_human_review"
    assert qa_report["human_review"]["automated_cannot_certify"] is True

    # Negative test: placeholder text and resolution mismatch fail automated QA cleanly.
    bad_scene = {
        **scenes[2],
        "visual": {"kind": "callout", "tone": "tip", "text": "TODO: placeholder text here"},
    }
    bad_qa = evaluate_video_quality(
        mp4_bytes=mp4_bytes,
        mp4_rendered_by_ffmpeg=rendered,
        narration_wav=narration.wav_bytes,
        vtt_text=narration.vtt_text,
        scenes=[scenes[0], scenes[1], bad_scene],
        speech_windows=narration.speech_windows,
        audio_options=opts,
        visual_style=style,
        export_profile=resolve_export_profile("portrait_short"),  # mismatches 1280x720 MP4
        layout_reports=motion_res.layout_reports,
        transition_count=2,
        animated_keyframe_count=10,
        require_real_speech=False,
    )
    assert bad_qa["technical_status"] == "failed"
    assert bad_qa["automated_checks"]["video"]["passed"] is False
    assert bad_qa["automated_checks"]["visual_quality"]["passed"] is False


def test_api_visual_styles_scene_preview_and_portrait_profile_end_to_end(
    client: TestClient,
) -> None:
    headers, course_id = _generate_full_course(client, game="bgmi")
    course = client.get(f"/api/v1/courses/{course_id}").json()
    lesson_id = course["modules"][0]["lessons"][0]["id"]

    # GET /api/v1/media/styles returns complete backend catalog
    styles_resp = client.get("/api/v1/media/styles")
    assert styles_resp.status_code == 200
    catalog = styles_resp.json()
    assert catalog["default_visual_style"] == "auto"
    assert catalog["default_export_profile"] == "hd_landscape"
    assert len(catalog["visual_styles"]) == len(VISUAL_STYLES)
    assert len(catalog["export_profiles"]) == len(EXPORT_PROFILES)

    # Produce media using explicit portrait 9:16 profile + tactical style
    prod = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={
            "lesson_id": lesson_id,
            "reuse_clips": False,
            "narration_enabled": True,
            "voice": "bf_emma",
            "music_enabled": True,
            "visual_style": "gaming_tactical",
            "export_profile": "portrait_short",
        },
    )
    assert prod.status_code == 200, prod.text
    tel = prod.json()["telemetry"]
    assert tel["visual_style"] == "gaming_tactical"
    assert tel["visual_style_auto_detected"] is False
    assert tel["export_profile"] == "portrait_short"
    assert tel["quality_report"]["standard_version"] == "ONEBE-STD-VID-001@1.0.0"
    assert tel["quality_report"]["human_review"]["status"] == "pending_human_review"
    if shutil.which("ffmpeg"):
        assert tel["resolution"] == "1080x1920"
        assert tel["quality_report"]["technical_status"] == "passed"

    # Live individual scene preview PNG works across styles and rejects invalid styles
    scenes = client.get(f"/api/v1/courses/{course_id}/lessons/{lesson_id}/scenes").json()
    scene_id = scenes[0]["id"]
    prev = client.get(
        f"/api/v1/courses/{course_id}/scenes/{scene_id}/preview",
        params={"visual_style": "programming_studio", "export_profile": "square_social", "v": 2},
    )
    assert prev.status_code == 200
    assert prev.headers["content-type"] == "image/png"
    assert prev.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert prev.headers["x-onebe-visual-style"] == "programming_studio"
    assert prev.headers["x-onebe-export-profile"] == "square_social"

    bad_prev = client.get(
        f"/api/v1/courses/{course_id}/scenes/{scene_id}/preview",
        params={"visual_style": "invalid_style_xyz"},
    )
    assert bad_prev.status_code == 400


def _contrast_ratio(hex1: str, hex2: str) -> float:
    def _lum(hx: str) -> float:
        c = hx.lstrip("#")
        vals = []
        for i in (0, 2, 4):
            s = int(c[i : i + 2], 16) / 255.0
            vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
        return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]

    l1, l2 = _lum(hex1), _lum(hex2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def test_review_regressions_contrast_dense_chart_flow_tb_cpp_truncation_and_qa_resilience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. All 7 visual styles meet WCAG 2.2 AA (>= 4.5:1) on primary text, accent badges & captions.
    for style in VISUAL_STYLES:
        for fg, bg, pair in (
            (style.ink_primary, style.bg_canvas, "ink_primary/bg_canvas"),
            (style.ink_primary, style.bg_card, "ink_primary/bg_card"),
            (style.ink_primary, style.bg_card_active, "ink_primary/bg_card_active"),
            (style.ink_on_accent, style.accent_primary, "ink_on_accent/accent_primary"),
            (style.ink_on_accent, style.accent_danger, "ink_on_accent/accent_danger"),
            (style.ink_on_accent, style.accent_info, "ink_on_accent/accent_info"),
            (style.caption_ink, style.caption_bg, "caption_ink/caption_bg"),
        ):
            ratio = _contrast_ratio(fg, bg)
            assert ratio >= 4.5, f"{style.id} {pair} contrast {ratio:.2f} < 4.5"

    # 2. C++ keyword matches with non-word trailing boundary.
    cpp_cls = classify_subject_visual_style(
        course_title="Systems Mastery", lesson_title="Modern C++ Memory Safety", lesson_text=""
    )
    assert cpp_cls.style_id == "programming_studio"

    # 3. Dense 20-category x 6-series bar chart in portrait 9:16 does not crash Pillow.
    dense_chart: dict[str, Any] = {
        "id": "scn_dense_chart",
        "visual": {
            "kind": "chart",
            "title": "Dense Multi-Series Benchmark",
            "chart_type": "bar",
            "categories": [f"C{i}" for i in range(20)],
            "series": [
                {"id": f"s{s}", "name": f"S{s}", "values": [float(i + s) for i in range(20)]}
                for s in range(6)
            ],
        },
    }
    portrait = resolve_export_profile("portrait_short")
    img_dense = render_scene_base(
        dense_chart,
        lesson_title="Dense Chart",
        style=resolve_visual_style("business_briefing")[0],
        profile=portrait,
    )
    assert img_dense.size == (1080, 1920)

    # 4. 6-node flow_tb diagram renders cleanly with no overlapping columns.
    flow_tb_scene: dict[str, Any] = {
        "id": "scn_tb6",
        "visual": {
            "kind": "diagram",
            "title": "Six Stage Pipeline",
            "layout": "flow_tb",
            "nodes": [{"id": f"n{i}", "label": f"Stage {i} Action"} for i in range(1, 7)],
            "edges": [{"id": f"e{i}", "from": f"n{i}", "to": f"n{i + 1}"} for i in range(1, 6)],
        },
    }
    tel_tb = LayoutTelemetry()
    render_scene_base(
        flow_tb_scene,
        lesson_title="Pipeline",
        style=resolve_visual_style("editorial_clean")[0],
        profile=resolve_export_profile("hd_landscape"),
        telemetry=tel_tb,
    )
    assert len(tel_tb.collisions) == 0

    # 5. Truncated content labels are actually recorded in LayoutTelemetry (not dead code).
    long_callout: dict[str, Any] = {
        "id": "scn_trunc",
        "visual": {
            "kind": "callout",
            "tone": "key_point",
            "text": " ".join(["Unusually verbose educational explanation sentence"] * 20),
        },
    }
    tel_trunc = LayoutTelemetry()
    render_scene_base(
        long_callout,
        lesson_title="Truncation Check",
        style=resolve_visual_style("editorial_clean")[0],
        profile=resolve_export_profile("web_fast_720p"),
        telemetry=tel_trunc,
    )
    assert len(tel_trunc.truncated_labels) >= 1

    # 6. AudioMixingError inside QA does not raise HTTP 500; records audio failure cleanly.
    from onebe_api.audio_mixing import AudioMixingError

    def _boom(*_a: Any, **_k: Any) -> Any:
        raise AudioMixingError("Simulated ffprobe crash during QA")

    monkeypatch.setattr("onebe_api.video_qa.verify_mp4_audio_and_subtitles", _boom)
    qa = evaluate_video_quality(
        mp4_bytes=b"\x00\x00\x00\x18ftypmp42",
        mp4_rendered_by_ffmpeg=True,
        narration_wav=None,
        vtt_text="WEBVTT\n",
        scenes=[flow_tb_scene],
        speech_windows=[],
        audio_options=AudioMixOptions(narration_enabled=False, music_enabled=False),
        visual_style=resolve_visual_style("editorial_clean")[0],
        export_profile=resolve_export_profile("web_fast_720p"),
        layout_reports=[],
        transition_count=0,
        animated_keyframe_count=0,
    )
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        assert qa["automated_checks"]["audio"]["passed"] is False
        assert any(
            "Simulated ffprobe crash" in e for e in qa["automated_checks"]["audio"]["issues"]
        )

    # 7. Multi-lesson QA aggregation never hides Lesson 1 failure when Lesson 2 passes.
    rep_fail = {
        "standard_version": "ONEBE-STD-VID-001@1.0.0",
        "technical_status": "failed",
        "automated_checks": {
            "video": {"passed": False, "issues": ["Black frame detected"]},
            "audio": {"passed": True, "issues": []},
            "subtitles": {"passed": True, "issues": []},
            "visual_quality": {"passed": True, "issues": []},
            "educational_quality": {"passed": True, "issues": []},
        },
        "human_review": {"status": "pending_human_review", "automated_cannot_certify": True},
    }
    rep_pass = {
        "standard_version": "ONEBE-STD-VID-001@1.0.0",
        "technical_status": "passed",
        "automated_checks": {
            "video": {"passed": True, "issues": []},
            "audio": {"passed": True, "issues": []},
            "subtitles": {"passed": True, "issues": []},
            "visual_quality": {"passed": True, "issues": []},
            "educational_quality": {"passed": True, "issues": []},
        },
        "human_review": {"status": "pending_human_review", "automated_cannot_certify": True},
    }
    agg = aggregate_video_quality_reports([("les_1", rep_fail), ("les_2", rep_pass)])
    assert agg is not None
    assert agg["technical_status"] == "failed"
    assert agg["automated_checks"]["video"]["passed"] is False
    assert any("[les_1]" in msg for msg in agg["automated_checks"]["video"]["issues"])
