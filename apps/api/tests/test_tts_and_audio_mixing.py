"""Comprehensive tests for Kokoro-82M TTS, chunking, audio mixing/ducking, subtitles & QA."""
# ruff: noqa: RUF001

from __future__ import annotations

import math
import shutil
import struct
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from onebe_api.agents.media_agent import MediaProductionAgent, split_into_sentences
from onebe_api.audio_mixing import (
    AudioMixOptions,
    generate_ambient_music_bed,
    generate_silence_wav,
    master_lesson_audio,
    verify_mp4_audio_and_subtitles,
    verify_narration_wav,
)
from onebe_api.config import AuthMode, Environment, Settings, TtsProviderKind
from onebe_api.game_packs import GamePackRegistry
from onebe_api.llm import FakeModelClient
from onebe_api.main import create_app
from onebe_api.media_service import build_webvtt_and_wav, render_lesson_mp4
from onebe_api.scene_renderer import render_scene_frame
from onebe_api.schemas import validate_document
from onebe_api.tts import (
    APPROVED_VOICES,
    SAMPLE_RATE,
    FakeTtsProvider,
    KokoroOnnxTtsProvider,
    PiperTtsProvider,
    SynthesizedAudio,
    TtsSynthesisError,
    apply_game_lexicon,
    build_tts_provider,
    chunk_text_for_tts,
    normalize_text_for_tts,
    pcm16_to_wav_bytes,
    resolve_kokoro_model_dir,
    resolve_voice_profile,
)

from .test_phase5_media_api import _generate_full_course


def _sine_placeholder_wav(duration_s: float = 2.0) -> bytes:
    """Reproduce the legacy placeholder sine-wave cadence tone that MUST be rejected."""
    n = round(duration_s * SAMPLE_RATE)
    samples = [
        int(
            8800
            * (0.45 + 0.55 * max(0.0, math.sin(2.0 * math.pi * 3.5 * (i / SAMPLE_RATE))))
            * (
                0.72 * math.sin(2.0 * math.pi * 190.0 * (i / SAMPLE_RATE))
                + 0.22 * math.sin(2.0 * math.pi * 380.0 * (i / SAMPLE_RATE))
            )
        )
        for i in range(n)
    ]
    return pcm16_to_wav_bytes(struct.pack(f"<{n}h", *samples))


def test_tts_provider_initialization_and_config_guards() -> None:
    # Default in local is Kokoro-82M; default in test is Fake.
    local_cfg = Settings(
        env=Environment.LOCAL, auth_mode=AuthMode.DEV, database_url=None, _env_file=None
    )
    assert local_cfg.effective_tts_provider is TtsProviderKind.KOKORO
    assert isinstance(build_tts_provider(local_cfg), KokoroOnnxTtsProvider)

    test_cfg = Settings(
        env=Environment.TEST, auth_mode=AuthMode.DEV, database_url=None, _env_file=None
    )
    assert test_cfg.effective_tts_provider is TtsProviderKind.FAKE
    assert isinstance(build_tts_provider(test_cfg), FakeTtsProvider)

    piper_cfg = Settings(
        env=Environment.LOCAL,
        auth_mode=AuthMode.DEV,
        database_url=None,
        tts_provider=TtsProviderKind.PIPER,
        _env_file=None,
    )
    assert isinstance(build_tts_provider(piper_cfg), PiperTtsProvider)

    # Deployed environments MUST reject fake TTS.
    with pytest.raises(ValueError, match="ONEBE_TTS_PROVIDER=fake is not allowed"):
        Settings(
            env=Environment.PRODUCTION,
            auth_mode=AuthMode.GOOGLE,
            tts_provider=TtsProviderKind.FAKE,
            _env_file=None,
        )

    assert len(APPROVED_VOICES) >= 6
    assert resolve_voice_profile("bf_emma").accent == "en-gb"
    assert resolve_voice_profile("hf_alpha").accent == "en-in"
    with pytest.raises(ValueError, match="Unsupported voice"):
        resolve_voice_profile("nonexistent_voice_xyz")


def test_long_lesson_chunking_and_technical_normalization() -> None:
    long_lesson = (
        "In BGMI v4.7.0, Med Kit use time dropped from 8s to 6s and recoil was reduced by 10%. "
        "Keep 4v4 spacing tight at 1080p and 60fps when reviewing VOD clips.\n\n"
        + " ".join(
            f"Sentence {idx} teaches disciplined Erangel compound holds and utility timing."
            for idx in range(1, 22)
        )
    )
    chunks = chunk_text_for_tts(long_lesson, max_chars=240)
    assert len(chunks) >= 22
    # Order preserved from first sentence to last sentence.
    assert "v4.7.0" in chunks[0][0]
    assert "Sentence 1 teaches" in chunks[2][0]
    assert "Sentence 21 teaches" in chunks[-1][0]
    # Paragraph break pause is longer than intra-paragraph pause.
    assert chunks[1][1] > chunks[0][1]

    # Version numbers do not split mid-version.
    sents = split_into_sentences("Update v4.7.0 adjusts Bandage healing. Rotate early.")
    assert len(sents) == 2
    assert "v4.7.0" in sents[0]

    # Technical normalization expands version numbers, durations, percentages, ranges & match sizes.
    norm = normalize_text_for_tts(
        "BGMI v4.7.0: 4v4 drills drop 8s to 6s over 3–5 rounds by 25% at 48kHz."
    )
    assert "version 4 point 7 point 0" in norm
    assert "4 versus 4" in norm
    assert "8 seconds to 6 seconds" in norm
    assert "3 to 5 rounds" in norm
    assert "25 percent" in norm
    assert "48 kilohertz" in norm


def test_storyboard_covers_complete_lesson_not_just_first_sentence() -> None:
    registry = GamePackRegistry.from_dir()
    pack = registry.get("bgmi")
    assert pack is not None
    agent = MediaProductionAgent(FakeModelClient(), registry)
    lesson_doc: dict[str, Any] = {
        "id": "les_01J00000000000000000000099",
        "title": "Mid-Game Squad Rotations",
        "explanation": (
            "Paragraph one explains early center scouting with your IGL.\n\n"
            "Paragraph two explains edge clearing and blue-zone timing before Phase 4."
        ),
        "examples": [
            {
                "title": "Ridge Smoke Crossing",
                "body": (
                    "Deploy two overlapping smokes before shifting vehicles across open ground."
                ),
            }
        ],
        "tactical_breakdowns": [
            {
                "title": "Compound Anchor Setup",
                "situation": "Three squads contest a central hill before circle close.",
                "steps": [
                    "Assign two players to high-ground crossfire.",
                    "Keep one vehicle sheltered behind hard cover.",
                ],
                "key_takeaway": "Secure exit angles before initiating peeks.",
            }
        ],
        "drills": [
            {
                "title": "M416 Gyro Spray Transfer",
                "instructions": ["Track moving targets for 60 seconds.", "Reset recoil stance."],
                "duration_minutes": 10,
                "success_criteria": "Land 70 percent chest-level bursts across three lanes.",
            }
        ],
        "training_routines": [
            {
                "title": "Daily Aim Routine",
                "frequency": "5 days per week",
                "blocks": [{"activity": "Training Grounds recoil control", "minutes": 15}],
            }
        ],
        "scenarios": [
            {
                "title": "Zone 4 Open Ridge",
                "setup": "Two intact vehicles remain with three smoke grenades.",
                "decision_points": [
                    {
                        "prompt": "Hold ridge or crash compound?",
                        "recommended": "Smoke the dip and secure the lower stone wall.",
                        "reasoning": "Preserves squad health and avoids third-party crossfire.",
                    }
                ],
            }
        ],
    }
    scenes = agent.build_lesson_storyboard(
        lesson_doc=lesson_doc,
        pack=pack,
        course_title="BGMI Competitive Squads",
        run_id="run_01J00000000000000000000099",
    )
    assert len(scenes) >= 5
    for scene in scenes:
        validate_document("storyboard-scene", scene)

    all_narration = " ".join(seg["text"] for sc in scenes for seg in sc["narration"]["segments"])
    # Complete lesson script content must appear in narration, not just paragraph 1!
    for expected in (
        "Paragraph one explains early center scouting",
        "Paragraph two explains edge clearing",
        "Ridge Smoke Crossing",
        "Compound Anchor Setup",
        "M416 Gyro Spray Transfer",
        "Daily Aim Routine",
        "Zone 4 Open Ridge",
        "Smoke the dip and secure the lower stone wall",
    ):
        assert expected in all_narration


def test_kokoro_retry_and_strict_failure_never_silently_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Missing weights -> immediate TtsSynthesisError (no silent fallback even when
    # default .data/models/kokoro weights are installed locally).
    assert resolve_kokoro_model_dir(str(tmp_path / "absent")) is None
    missing_provider = KokoroOnnxTtsProvider(model_dir=tmp_path / "absent", max_retries=1)
    with pytest.raises(TtsSynthesisError, match="not installed"):
        missing_provider.synthesize_text("Test narration", voice="bf_emma")

    # Transient error retried and succeeds on attempt 2.
    flaky = KokoroOnnxTtsProvider(model_dir=tmp_path, max_retries=2)
    calls = {"n": 0}
    monkeypatch.setattr("onebe_api.tts.phonemize_for_kokoro", lambda *_a, **_k: "həloʊ")

    def _flaky_infer(_ph: str, *, voice_id: str, speed: float) -> Any:
        import numpy as np

        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient ONNX glitch")
        t = np.linspace(0.0, 1.0, 24_000, dtype=np.float32)
        return (0.4 * np.sin(2 * math.pi * 600 * t)).astype(np.float32)

    monkeypatch.setattr(flaky, "_infer_phonemes", _flaky_infer)
    res = flaky.synthesize_text("Hello world.", voice="bf_emma")
    assert calls["n"] == 2
    assert res.duration_s > 0.5

    # Persistent failure raises TtsSynthesisError and propagates out of build_webvtt_and_wav.
    class _AlwaysFailTts:
        name = "kokoro"
        lexicon_style = "kokoro"

        def synthesize_text(
            self,
            text: str,
            *,
            voice: str = "bf_emma",
            speed: float = 1.0,
            lexicon: Mapping[str, str] | None = None,
        ) -> SynthesizedAudio:
            del text, voice, speed, lexicon
            raise TtsSynthesisError("Simulated TTS backend outage")

    scene = {
        "id": "scn_01",
        "narration": {
            "segments": [{"id": "n1", "text": "Mandatory speech.", "pause_after_ms": 200}]
        },
        "visual": {"kind": "title_card", "title": "Fail Test"},
        "target_seconds": 4.0,
    }
    with pytest.raises(TtsSynthesisError, match="Simulated TTS backend outage"):
        build_webvtt_and_wav(
            [scene],
            {},
            tts_provider=_AlwaysFailTts(),  # type: ignore[arg-type]
            audio_options=AudioMixOptions(narration_enabled=True, music_enabled=True),
        )


def test_audio_verification_rejects_silence_sine_tone_and_music_only() -> None:
    rep_silent = verify_narration_wav(generate_silence_wav(2.5), require_real_speech=True)
    assert not rep_silent.passed

    rep_sine = verify_narration_wav(_sine_placeholder_wav(2.5), require_real_speech=True)
    assert not rep_sine.passed
    assert not rep_sine.looks_like_speech

    rep_music = verify_narration_wav(generate_ambient_music_bed(4.0), require_real_speech=True)
    assert not rep_music.passed
    assert not rep_music.looks_like_speech


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg required for mixing tests")
def test_audio_mixing_ducking_and_mp4_verification_with_fake_and_options() -> None:
    scene = {
        "id": "scn_mix",
        "order": 1,
        "target_seconds": 6.0,
        "narration": {
            "segments": [
                {
                    "id": "n1",
                    "text": "Apply BGMI v4.7.0 squad rotation discipline across every zone.",
                    "pause_after_ms": 900,
                },
                {
                    "id": "n2",
                    "text": "Keep hard cover and smoke utility ready before crossing.",
                    "pause_after_ms": 800,
                },
            ]
        },
        "visual": {"kind": "title_card", "title": "Audio Mix Test"},
    }
    opts_with_music = AudioMixOptions(
        narration_enabled=True,
        voice="bf_emma",
        speed=1.0,
        narration_volume=1.0,
        music_enabled=True,
        music_volume=0.18,
    )
    narration = build_webvtt_and_wav(
        [scene],
        {"BGMI": "biː dʒiː ɛm aɪ"},
        tts_provider=FakeTtsProvider(),
        audio_options=opts_with_music,
    )
    assert narration.wav_bytes is not None
    assert "BGMI" in narration.applied_terms
    assert len(narration.speech_windows) == 2

    master_wav, mix_meta = master_lesson_audio(
        narration.wav_bytes,
        duration_s=narration.total_duration_s,
        options=opts_with_music,
    )
    assert mix_meta["ducking_applied"] is True
    assert mix_meta["music_enabled"] is True

    frames = [
        (
            render_scene_frame(
                slide.scene_doc,
                lesson_title="Mix Test",
                caption_text=slide.caption_text,
                progress=slide.progress,
                scene_index=slide.scene_index,
                total_scenes=1,
            ),
            slide.duration_s,
        )
        for slide in narration.timeline
    ]
    mp4_bytes, rendered = render_lesson_mp4(
        narration.total_duration_s,
        master_wav,
        scene_frames=frames,
        vtt_text=narration.vtt_text,
        already_mastered=True,
    )
    assert rendered is True
    mp4_report = verify_mp4_audio_and_subtitles(
        mp4_bytes,
        vtt_text=narration.vtt_text,
        expected_speech_windows=narration.speech_windows,
        require_real_speech=True,
        music_enabled=True,
    )
    assert mp4_report.passed, mp4_report.errors
    assert mp4_report.channels == 2
    assert mp4_report.sample_rate == SAMPLE_RATE
    assert mp4_report.ducking_separation_db is not None
    assert mp4_report.ducking_separation_db >= 4.5

    # Narration-only (no background music) also passes cleanly.
    opts_no_music = AudioMixOptions(narration_enabled=True, music_enabled=False)
    master_no_music, meta_no_music = master_lesson_audio(
        narration.wav_bytes, duration_s=narration.total_duration_s, options=opts_no_music
    )
    assert meta_no_music["music_enabled"] is False
    assert meta_no_music["ducking_applied"] is False
    assert master_no_music[:4] == b"RIFF"

    # Narration disabled with background music works only when explicitly disabled.
    opts_disabled = AudioMixOptions(narration_enabled=False, music_enabled=True, music_volume=0.2)
    no_narr = build_webvtt_and_wav([scene], {}, audio_options=opts_disabled)
    assert no_narr.wav_bytes is None
    music_only, meta_music_only = master_lesson_audio(
        None, duration_s=no_narr.total_duration_s, options=opts_disabled
    )
    assert meta_music_only["narration_enabled"] is False
    assert meta_music_only["music_enabled"] is True
    assert music_only[:4] == b"RIFF"

    # High narration volume (1.5x) must stay below clipping thanks to alimiter:level=disabled.
    opts_boosted = AudioMixOptions(
        narration_enabled=True,
        narration_volume=1.5,
        music_enabled=True,
        music_volume=0.2,
    )
    boosted_wav, _ = master_lesson_audio(
        narration.wav_bytes, duration_s=narration.total_duration_s, options=opts_boosted
    )
    boosted_rep = verify_narration_wav(boosted_wav, require_real_speech=True)
    assert boosted_rep.passed, boosted_rep.errors
    assert boosted_rep.peak_dbfs <= -0.8


def test_master_lesson_audio_rejects_missing_narration_even_without_ffmpeg(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from onebe_api.audio_mixing import AudioMixingError

    monkeypatch.setattr("onebe_api.audio_mixing.shutil.which", lambda _name: None)
    with pytest.raises(AudioMixingError, match="Narration audio is required"):
        master_lesson_audio(
            None,
            duration_s=3.0,
            options=AudioMixOptions(narration_enabled=True, music_enabled=True),
        )


def test_api_voices_preview_and_tts_error_propagation(client: TestClient) -> None:
    headers, course_id = _generate_full_course(client, game="bgmi")
    course = client.get(f"/api/v1/courses/{course_id}").json()
    lesson_id = course["modules"][0]["lessons"][0]["id"]

    # GET /api/v1/media/voices exposes backend-supported approved voices.
    voices_resp = client.get("/api/v1/media/voices")
    assert voices_resp.status_code == 200
    catalog = voices_resp.json()
    assert catalog["provider"] == "fake"
    assert catalog["default_voice"] == "bf_emma"
    assert any(v["id"] == "hf_alpha" for v in catalog["voices"])

    # POST /api/v1/courses/{id}/media/preview-narration returns real 48kHz WAV preview.
    preview = client.post(
        f"/api/v1/courses/{course_id}/media/preview-narration",
        headers=headers,
        json={"lesson_id": lesson_id, "voice": "bf_emma", "speed": 1.05},
    )
    assert preview.status_code == 200, preview.text
    assert preview.headers["content-type"].startswith("audio/wav")
    assert preview.content[:4] == b"RIFF"
    assert float(preview.headers["x-onebe-audio-duration"]) > 0.2
    assert preview.headers["x-onebe-voice"] == "bf_emma"

    # Invalid voice and whitespace-only preview text return 400 validation errors.
    bad_voice = client.post(
        f"/api/v1/courses/{course_id}/media/preview-narration",
        headers=headers,
        json={"lesson_id": lesson_id, "voice": "not_approved_voice"},
    )
    assert bad_voice.status_code == 400
    blank_text = client.post(
        f"/api/v1/courses/{course_id}/media/preview-narration",
        headers=headers,
        json={"lesson_id": lesson_id, "voice": "bf_emma", "text": "   \t\n  "},
    )
    assert blank_text.status_code == 400

    # Produce media with explicit audio mix options (music + ducking + voice + speed).
    prod = client.post(
        f"/api/v1/courses/{course_id}/media",
        headers=headers,
        json={
            "lesson_id": lesson_id,
            "reuse_clips": False,
            "narration_enabled": True,
            "voice": "hf_alpha",
            "speed": 1.05,
            "narration_volume": 1.1,
            "music_enabled": True,
            "music_volume": 0.16,
        },
    )
    assert prod.status_code == 200, prod.text
    tel = prod.json()["telemetry"]
    assert tel["voice"] == "hf_alpha"
    assert tel["speed"] == 1.05
    assert tel["narration_enabled"] is True
    assert tel["music_enabled"] is True
    assert tel["ducking_applied"] is True

    # Simulate TTS failure -> API MUST return 503 Problem Details (never silent fallback).
    app_settings = Settings(
        env=Environment.LOCAL,
        auth_mode=AuthMode.DEV,
        database_url=None,
        tts_provider=TtsProviderKind.KOKORO,
        tts_model_dir="/nonexistent/kokoro/weights",
        _env_file=None,
    )
    kokoro_app = create_app(app_settings)
    with TestClient(kokoro_app) as kokoro_client:
        h2, cid2 = _generate_full_course(kokoro_client, game="bgmi")
        c2 = kokoro_client.get(f"/api/v1/courses/{cid2}").json()
        lid2 = c2["modules"][0]["lessons"][0]["id"]

        class _BrokenTts:
            name = "kokoro"
            lexicon_style = "kokoro"

            def synthesize_text(self, *_a: Any, **_k: Any) -> SynthesizedAudio:
                raise TtsSynthesisError("Kokoro-82M weights unavailable")

        kokoro_app.state.media_service._tts = _BrokenTts()
        fail_resp = kokoro_client.post(
            f"/api/v1/courses/{cid2}/media",
            headers=h2,
            json={"lesson_id": lid2, "narration_enabled": True},
        )
        assert fail_resp.status_code == 503
        assert "Kokoro-82M weights unavailable" in fail_resp.json()["detail"]


@pytest.mark.skipif(
    resolve_kokoro_model_dir() is None
    or shutil.which("espeak-ng") is None
    or shutil.which("ffmpeg") is None,
    reason="Real Kokoro-82M ONNX weights + espeak-ng + ffmpeg required",
)
def test_real_kokoro_onnx_bgmi_lesson_audio_and_mp4_end_to_end() -> None:
    """Real non-mocked Kokoro-82M ONNX synthesis + mixing + subtitle sync + MP4 verification."""
    registry = GamePackRegistry.from_dir()
    pack = registry.get("bgmi")
    assert pack is not None
    tts = KokoroOnnxTtsProvider()
    assert tts.is_ready

    # Lexicon IPA overrides applied for BGMI terms.
    spoken, terms = apply_game_lexicon(
        "In BGMI on Erangel, your IGL coordinates M416 crossfires.",
        pack.pronunciation_lexicon,
        style="kokoro",
    )
    assert {"BGMI", "Erangel", "IGL", "M416"}.issubset(set(terms))
    assert "[BGMI](/biː dʒiː ɛm aɪ/)" in spoken

    scene = {
        "id": "scn_bgmi_real",
        "order": 1,
        "target_seconds": 6.0,
        "narration": {
            "segments": [
                {
                    "id": "n1",
                    "text": (
                        "Welcome to BGMI v4.7.0 squad rotations on Erangel. "
                        "Your IGL should anchor hard cover before pushing with an M416."
                    ),
                    "pause_after_ms": 600,
                },
                {
                    "id": "n2",
                    "text": "Deploy smoke grenades to deny enemy sightlines before crossing.",
                    "pause_after_ms": 500,
                },
            ]
        },
        "visual": {
            "kind": "title_card",
            "title": "BGMI Squad Rotations",
            "subtitle": "Patch 4.7.0 Fundamentals",
        },
    }
    opts = AudioMixOptions(
        narration_enabled=True,
        voice="bf_emma",
        speed=1.0,
        narration_volume=1.0,
        music_enabled=True,
        music_volume=0.18,
    )
    built = build_webvtt_and_wav(
        [scene],
        pack.pronunciation_lexicon,
        tts_provider=tts,
        audio_options=opts,
    )
    assert built.tts_provider == "kokoro"
    assert built.speech_engine == "kokoro-onnx"
    assert built.wav_bytes is not None

    wav_report = verify_narration_wav(built.wav_bytes, require_real_speech=True)
    assert wav_report.passed, wav_report.errors
    assert wav_report.looks_like_speech is True

    master_wav, mix_meta = master_lesson_audio(
        built.wav_bytes, duration_s=built.total_duration_s, options=opts
    )
    assert mix_meta["ducking_applied"] is True
    assert mix_meta["loudnorm_two_pass"] is True

    frames = [
        (
            render_scene_frame(
                slide.scene_doc,
                lesson_title="BGMI Squad Rotations",
                course_title="BGMI Competitive Mastery",
                caption_text=slide.caption_text,
                progress=slide.progress,
                scene_index=slide.scene_index,
                total_scenes=1,
            ),
            slide.duration_s,
        )
        for slide in built.timeline
    ]
    mp4_bytes, rendered = render_lesson_mp4(
        built.total_duration_s,
        master_wav,
        scene_frames=frames,
        vtt_text=built.vtt_text,
        already_mastered=True,
    )
    assert rendered is True

    mp4_report = verify_mp4_audio_and_subtitles(
        mp4_bytes,
        vtt_text=built.vtt_text,
        expected_speech_windows=built.speech_windows,
        require_real_speech=True,
        music_enabled=True,
    )
    assert mp4_report.passed, mp4_report.errors
    assert mp4_report.looks_like_speech is True
    assert mp4_report.ducking_separation_db is not None
    assert mp4_report.ducking_separation_db >= 4.5
    assert mp4_report.integrated_lufs is not None
    assert -20.0 <= mp4_report.integrated_lufs <= -12.0
