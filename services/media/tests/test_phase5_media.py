"""Phase 5 media pipeline tests: 7 storyboard renderers, TTS lexicon, WebVTT, SVG, thumbnails,
incremental regeneration, FFmpeg/ebur128 QA, and game-IP/no-avatar guardrails.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from onebe_media.models import (
    CalloutVisual,
    ChartSeries,
    ChartVisual,
    ComparisonColumn,
    ComparisonVisual,
    DiagramEdge,
    DiagramNode,
    DiagramVisual,
    Marker,
    SceneSpec,
    TacticalMap,
    scene_from_storyboard,
)
from onebe_media.qa import check_no_avatars, check_tactical_map_names, check_video_qa
from onebe_media.svg_diagram import render_tactical_map_svg
from onebe_media.thumbnails import render_course_thumbnail, render_lesson_thumbnail
from onebe_media.tts import (
    FakeTtsProvider,
    KokoroTtsProvider,
    PiperTtsProvider,
    apply_lexicon,
    split_vtt_chunks,
    synthesize_storyboard_narration,
    wrap_vtt_lines,
)
from onebe_media.video.assemble import _cue_text, ffmpeg_binary, probe
from onebe_media.video.pipeline import render_video
from onebe_media.video.render import render_scene
from onebe_media.video.scenes import compose

ROOT = Path(__file__).resolve().parents[3]
GAME_PACKS_DIR = ROOT / "game_packs"


def _sample_specs() -> list[SceneSpec]:
    diagram_spec = SceneSpec(
        id="s_diagram",
        template="diagram",
        lesson_label="Lesson 1.1",
        duration_s=3.5,
        visual=DiagramVisual(
            title="Decision cycle under zone pressure",
            layout="flow_lr",
            nodes=[
                DiagramNode(id="n1", label="Gather info"),
                DiagramNode(id="n2", label="Pick cover"),
                DiagramNode(id="n3", label="Rotate early"),
                DiagramNode(id="n4", label="Hold angle"),
            ],
            edges=[
                DiagramEdge(id="e1", **{"from": "n1", "to": "n2", "label": "scout"}),
                DiagramEdge(id="e2", **{"from": "n2", "to": "n3"}),
                DiagramEdge(id="e3", **{"from": "n3", "to": "n4"}),
            ],
        ),
    )
    chart_spec = SceneSpec(
        id="s_chart",
        template="chart",
        lesson_label="Lesson 1.1",
        duration_s=3.5,
        visual=ChartVisual(
            title="Early rotation survival vs late entry",
            chart_type="bar",
            x_label="Zone phase",
            y_label="% top-5 rate",
            categories=["Safe Zone 1", "Safe Zone 2", "Safe Zone 3"],
            series=[
                ChartSeries(id="ser_early", name="Early route", values=[78, 69, 62]),
                ChartSeries(id="ser_late", name="Late crash", values=[44, 31, 22]),
            ],
        ),
    )
    comparison_spec = SceneSpec(
        id="s_comparison",
        template="comparison",
        lesson_label="Lesson 1.1",
        duration_s=3.5,
        visual=ComparisonVisual(
            title="Compound entry discipline",
            left=ComparisonColumn(
                id="col_do",
                heading="Do this",
                tone="do",
                points=[
                    "Scout windows before crossing open ground",
                    "Keep utility ready for hard cover breaks",
                    "Call crossfire angles for your squad",
                ],
            ),
            right=ComparisonColumn(
                id="col_dont",
                heading="Avoid this",
                tone="dont",
                points=[
                    "Sprint in a straight line without smoke",
                    "Stack two teammates in one doorway",
                    "Loot before clearing high ground",
                ],
            ),
        ),
    )
    callout_spec = SceneSpec(
        id="s_callout",
        template="callout",
        lesson_label="Lesson 1.1",
        duration_s=3.5,
        visual=CalloutVisual(
            tone="tip",
            text=(
                "Start moving while the blue timer still has buffer "
                "so you enter hard cover on your own terms."
            ),
        ),
    )
    return [diagram_spec, chart_spec, comparison_spec, callout_spec]


def test_all_seven_storyboard_visuals_compose_within_safe_area() -> None:
    sample_payloads: list[dict[str, Any]] = [
        {
            "id": "sc_title",
            "order": 1,
            "target_seconds": 4.0,
            "visual": {"kind": "title_card", "title": "Opening macro", "subtitle": "Timing routes"},
        },
        {
            "id": "sc_bullets",
            "order": 2,
            "target_seconds": 5.0,
            "visual": {
                "kind": "bullet_points",
                "heading": "Three squad priorities",
                "items": [
                    {"id": "b1", "text": "Information first"},
                    {"id": "b2", "text": "Layered cover"},
                    {"id": "b3", "text": "Clean trades"},
                ],
            },
        },
        {
            "id": "sc_map",
            "order": 3,
            "target_seconds": 5.0,
            "visual": {
                "kind": "tactical_map",
                "title": "Generic ridge flank",
                "markers": [
                    {"id": "m1", "role": "ally", "at": [0.2, 0.7], "label": "Scout"},
                    {"id": "m2", "role": "objective", "at": [0.8, 0.3], "label": "Compound A"},
                ],
                "paths": [
                    {
                        "id": "p1",
                        "style": "rotation",
                        "points": [[0.2, 0.7], [0.5, 0.4], [0.8, 0.3]],
                    }
                ],
            },
        },
        {
            "id": "sc_diag",
            "order": 4,
            "target_seconds": 5.0,
            "visual": {
                "kind": "diagram",
                "title": "Trade sequence",
                "layout": "cycle",
                "nodes": [
                    {"id": "a", "label": "Flash"},
                    {"id": "b", "label": "Entry"},
                    {"id": "c", "label": "Trade"},
                ],
                "edges": [
                    {"id": "e1", "from": "a", "to": "b"},
                    {"id": "e2", "from": "b", "to": "c"},
                    {"id": "e3", "from": "c", "to": "a"},
                ],
            },
        },
        {
            "id": "sc_chart",
            "order": 5,
            "target_seconds": 5.0,
            "visual": {
                "kind": "chart",
                "title": "Round conversion rate",
                "chart_type": "line",
                "y_label": "%",
                "categories": ["Eco", "Half-buy", "Full-buy"],
                "series": [{"id": "s1", "name": "Conversion", "values": [21, 38, 64]}],
            },
        },
        {
            "id": "sc_cmp",
            "order": 6,
            "target_seconds": 5.0,
            "visual": {
                "kind": "comparison",
                "title": "Peak timing",
                "left": {
                    "id": "col_l",
                    "heading": "Good",
                    "tone": "do",
                    "points": ["Double swing off contact"],
                },
                "right": {
                    "id": "col_r",
                    "heading": "Risky",
                    "tone": "dont",
                    "points": ["Dry peek one by one"],
                },
            },
        },
        {
            "id": "sc_call",
            "order": 7,
            "target_seconds": 4.0,
            "visual": {
                "kind": "callout",
                "tone": "warning",
                "text": (
                    "Reset crosshair discipline immediately after securing the first elimination."
                ),
            },
        },
    ]
    for payload in sample_payloads:
        spec = scene_from_storyboard(payload, lesson_label="Module 1")
        assert spec.duration_s == float(payload["target_seconds"])
        comp = compose(spec)
        assert comp.static is not None


@pytest.mark.parametrize("layout", ["flow_lr", "flow_tb", "cycle", "tree", "radial"])
def test_diagram_layouts_safe(layout: str) -> None:
    spec = SceneSpec(
        id=f"diag_{layout}",
        template="diagram",
        lesson_label="Lesson 2.1",
        visual=DiagramVisual(
            title=f"Layout {layout}",
            layout=layout,  # type: ignore[arg-type]
            nodes=[DiagramNode(id=f"n{i}", label=f"Step {i}") for i in range(1, 6)],
            edges=[
                DiagramEdge(id="e1", **{"from": "n1", "to": "n2"}),
                DiagramEdge(id="e2", **{"from": "n2", "to": "n3"}),
            ],
        ),
    )
    compose(spec)


@pytest.mark.parametrize("layout", ["flow_lr", "flow_tb", "cycle", "tree", "radial"])
def test_diagram_twelve_nodes_no_overlap(layout: str) -> None:
    nodes = [DiagramNode(id=f"n{i}", label=f"Node {i}") for i in range(1, 13)]
    edges = [DiagramEdge(id=f"e{i}", **{"from": f"n{i}", "to": f"n{i + 1}"}) for i in range(1, 12)]
    spec = SceneSpec(
        id=f"diag12_{layout}",
        template="diagram",
        lesson_label="Lesson 2.2",
        visual=DiagramVisual(title=f"Dense {layout}", layout=layout, nodes=nodes, edges=edges),  # type: ignore[arg-type]
    )
    compose(spec)


def test_chart_multiline_categories_and_overflow_guard() -> None:
    from onebe_media.video.canvas import LayoutError

    ok_spec = SceneSpec(
        id="chart_multi",
        template="chart",
        visual=ChartVisual(
            title="Zone rotation breakdown",
            chart_type="bar",
            x_label="Match phase",
            categories=["First Zone Entry", "Mid Circle Hold", "Late Game Trade"],
            series=[ChartSeries(id="s1", name="Rate", values=[70, 55, 48])],
        ),
    )
    compose(ok_spec)

    bad_spec = SceneSpec(
        id="chart_overflow",
        template="chart",
        visual=ChartVisual(
            title="Overflow check",
            chart_type="bar",
            categories=["Supercalifragilisticexpialidociouslabel", "B", "C", "D", "E", "F"],
            series=[ChartSeries(id="s1", name="Rate", values=[10, 20, 30, 40, 50, 60])],
        ),
    )
    with pytest.raises(LayoutError):
        compose(bad_spec)


@pytest.mark.parametrize("pack_name", ["bgmi.json", "free-fire.json", "valorant.json"])
def test_all_three_game_pack_lexicons_apply_cleanly(pack_name: str) -> None:
    pack = json.loads((GAME_PACKS_DIR / pack_name).read_text(encoding="utf-8"))
    lexicon = pack["pronunciation_lexicon"]
    assert lexicon, f"{pack_name} must define pronunciation_lexicon"

    for entry in lexicon:
        term = entry["term"]
        ipa = entry["ipa"]
        sentence = f"Use {term} when contesting the ridge compound."
        kokoro = apply_lexicon(sentence, lexicon, style="kokoro")
        piper = apply_lexicon(sentence, lexicon, style="piper")
        assert f"/{ipa}/" in kokoro.spoken_text, f"{pack_name}: missing Kokoro IPA for {term}"
        assert f"[[ {ipa} ]]" in piper.spoken_text, f"{pack_name}: missing Piper IPA for {term}"
        assert kokoro.display_text == sentence
        assert term in kokoro.applied_terms


def test_webvtt_two_line_forty_two_char_wrap_and_preserve_newline() -> None:
    long_line = "Rotate & hold <north> ridge cover > open fields before twenty seconds remaining."
    chunks = split_vtt_chunks(long_line, max_lines=2, max_chars=42)
    assert len(chunks) >= 2
    for chunk in chunks:
        lines = chunk.splitlines()
        assert len(lines) <= 2
        formatted = _cue_text(chunk)
        assert "\n" in formatted or len(lines) == 1
        assert all(len(ln) <= 42 for ln in formatted.splitlines())
    assert len(wrap_vtt_lines("Short cue text")) == 1


def test_svg_diagram_export(tmp_path: Path) -> None:
    tmap = TacticalMap(
        title="Generic ridge control",
        markers=[Marker(id="m_origin", role="ally", at=(0.2, 0.7), label="Origin")],
    )
    out = tmp_path / "ridge.svg"
    svg = render_tactical_map_svg(tmap, out)
    assert out.exists()
    assert svg.startswith("<?xml")
    assert "Origin" in svg
    assert "<circle" in svg


def test_tactical_map_names_and_no_avatars_guardrails() -> None:
    bgmi = json.loads((GAME_PACKS_DIR / "bgmi.json").read_text(encoding="utf-8"))
    denied_cfg = bgmi["real_map_and_location_names"]
    dirty_scene = {
        "id": "sc_dirty",
        "visual": {
            "kind": "tactical_map",
            "title": "Drop strategy on Erangel",
            "markers": [
                {"id": "m1", "role": "objective", "at": [0.5, 0.5], "label": "Pochinki center"}
            ],
        },
    }
    findings = check_tactical_map_names(
        dirty_scene,
        maps=denied_cfg["maps"],
        locations=denied_cfg["locations"],
        generic_terms=denied_cfg.get("generic_terms", ()),
    )
    assert any("Erangel" in f for f in findings)
    assert any("Pochinki" in f for f in findings)

    clean_scene = {
        "id": "sc_clean",
        "visual": {
            "kind": "tactical_map",
            "title": "Generic ridge rotation",
            "markers": [
                {"id": "m1", "role": "objective", "at": [0.5, 0.5], "label": "Compound North"}
            ],
        },
    }
    assert (
        check_tactical_map_names(
            clean_scene,
            maps=denied_cfg["maps"],
            locations=denied_cfg["locations"],
            generic_terms=denied_cfg.get("generic_terms", ()),
        )
        == []
    )
    assert check_no_avatars([clean_scene]) == []
    assert check_no_avatars([{"id": "bad", "visual": {"kind": "avatar_presenter"}}]) != []


def test_tts_provider_swap_guards_when_unconfigured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    unused = tmp_path / "unused.wav"
    kokoro = KokoroTtsProvider(cli_bin="nonexistent-kokoro-cli", model_dir=tmp_path / "missing")
    monkeypatch.setattr(kokoro, "_resolve_model_dir", lambda: None)
    with pytest.raises(RuntimeError):
        kokoro.synthesize_segment("Hello", unused)
    with pytest.raises(RuntimeError):
        PiperTtsProvider(cli_bin="nonexistent-piper-cli", model_path=None).synthesize_segment(
            "Hello", unused
        )


def _frame_hashes(clip: Path) -> list[str]:
    cmd = [ffmpeg_binary(), "-v", "error", "-i", str(clip), "-f", "framehash", "-"]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return [line for line in res.stdout.splitlines() if not line.startswith("#")]


@pytest.mark.render
def test_render_four_new_visual_types_and_determinism(tmp_path: Path) -> None:
    specs = _sample_specs()
    for spec in specs:
        rendered = render_scene(spec, tmp_path / "run1")
        assert rendered.path.exists()
        info = probe(rendered.path)
        assert (info["width"], info["height"]) == (1920, 1080)
        assert info["fps"] == 30.0

    # Double-render determinism check for diagram & chart templates (ADR 0007).
    diag_1 = render_scene(specs[0], tmp_path / "det1")
    diag_2 = render_scene(specs[0], tmp_path / "det2")
    assert _frame_hashes(diag_1.path) == _frame_hashes(diag_2.path)


@pytest.mark.render
def test_incremental_single_scene_regeneration_reuses_unchanged_clips(tmp_path: Path) -> None:
    specs = _sample_specs()[:3]
    out_dir = tmp_path / "video"
    first = render_video(specs, out_dir, name="lesson", reuse_clips=True)
    assert first["rendered_scene_count"] == 3
    assert first["reused_scene_count"] == 0

    clip0_sha = hashlib.sha256((out_dir / "clips" / f"{specs[0].id}.mov").read_bytes()).hexdigest()
    edited_specs = [
        specs[0],
        specs[1].model_copy(
            update={
                "visual": specs[1].visual.model_copy(
                    update={"title": "Updated late-zone survival benchmark"}
                )
            }
        ),
        specs[2],
    ]
    second = render_video(edited_specs, out_dir, name="lesson", reuse_clips=True)
    assert second["reused_scene_count"] == 2
    assert second["rendered_scene_count"] == 1
    assert second["scenes"][0]["reused"] is True
    assert second["scenes"][1]["reused"] is False
    assert second["scenes"][2]["reused"] is True
    assert (
        hashlib.sha256((out_dir / "clips" / f"{specs[0].id}.mov").read_bytes()).hexdigest()
        == clip0_sha
    )


@pytest.mark.render
def test_full_fake_tts_pipeline_passes_ebur128_and_vtt_qa(tmp_path: Path) -> None:
    bgmi = json.loads((GAME_PACKS_DIR / "bgmi.json").read_text(encoding="utf-8"))
    lexicon = bgmi["pronunciation_lexicon"]

    storyboard_scenes: list[dict[str, Any]] = [
        {
            "id": "scene_1",
            "order": 1,
            "target_seconds": 3.5,
            "visual": {
                "kind": "callout",
                "tone": "tip",
                "text": "Scout windows and ridge lines before committing your squad.",
            },
            "narration": {
                "segments": [
                    {
                        "text": "Carry M416 recoil discipline into every mid-range ridge fight.",
                        "pause_after_ms": 250,
                    }
                ]
            },
        },
        {
            "id": "scene_2",
            "order": 2,
            "target_seconds": 3.5,
            "visual": {
                "kind": "comparison",
                "title": "Cover habits",
                "left": {
                    "id": "c_do",
                    "heading": "Strong",
                    "tone": "do",
                    "points": ["Play hard terrain angles"],
                },
                "right": {
                    "id": "c_dont",
                    "heading": "Weak",
                    "tone": "dont",
                    "points": ["Expose body in open fields"],
                },
            },
            "narration": {
                "segments": [
                    {
                        "text": (
                            "Hold hard terrain cover rather than sprinting across "
                            "open ground without smoke."
                        ),
                        "pause_after_ms": 300,
                    }
                ]
            },
        },
    ]

    tts_dir = tmp_path / "tts"
    narration = synthesize_storyboard_narration(
        storyboard_scenes,
        tts_dir,
        provider=FakeTtsProvider(),
        lexicon=lexicon,
    )
    assert narration.wav_path.exists()
    assert any("M416" in seg.applied_terms for seg in narration.segments)

    specs = [
        scene_from_storyboard(
            sc,
            lesson_label="BGMI Foundations",
            duration_s=narration.scene_durations_s[str(sc["id"])],
        )
        for sc in storyboard_scenes
    ]
    out_dir = tmp_path / "lesson_out"
    telemetry = render_video(
        specs,
        out_dir,
        name="lesson",
        narration=narration.wav_path,
        cues=narration.cues,
    )
    assert telemetry["tokens"] == 0
    assert telemetry["gpu_seconds"] == 0.0

    report = check_video_qa(
        out_dir / "lesson.mp4",
        expected_scene_count=len(specs),
        scene_clips=[out_dir / "clips" / f"{sp.id}.mov" for sp in specs],
        vtt=out_dir / "lesson.vtt",
        segment_starts_s=narration.segment_starts_s,
    )
    assert report.passed, f"QA errors: {report.errors}"
    assert report.max_vtt_delta_s is not None
    assert report.max_vtt_delta_s <= 0.100

    bad_report = check_video_qa(
        out_dir / "lesson.mp4",
        expected_scene_count=len(specs),
        scene_clips=[out_dir / "clips" / "missing.mov", out_dir / "clips" / f"{specs[1].id}.mov"],
    )
    assert not bad_report.passed

    course_png = tmp_path / "course_thumb.png"
    lesson_png = tmp_path / "lesson_thumb.png"
    course_wall = render_course_thumbnail(
        course_title="BGMI Squad Tactics",
        subtitle="Early Rotations",
        game_label="BGMI",
        out_png=course_png,
    )
    lesson_wall = render_lesson_thumbnail(
        lesson_id="les_01JF3Q8Z9X4K2M7N5P6R8S0T1V",
        lesson_title="Three Macro Rules",
        module_label="Module 1",
        subtitle="Scout early, hold cover, trade cleanly",
        out_png=lesson_png,
    )
    assert course_wall >= 0.0
    assert lesson_wall >= 0.0
    assert course_png.exists()
    assert course_png.stat().st_size > 1024
    assert lesson_png.exists()
    assert lesson_png.stat().st_size > 1024
