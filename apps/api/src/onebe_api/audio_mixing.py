"""Professional audio mixing, loudness normalization, ducking, and quality verification.

Implements:
- Procedural royalty-free ambient music bed synthesis ($0, original, zero third-party assets).
- Two-pass linear EBU R128 loudness normalization (`I=-16 LUFS`, `TP=-1.5 dBTP`, `LRA=11`).
- Automatic sidechain background music ducking when speech narration is active.
- Anti-clipping limiting (`alimiter`), smooth audio fades, and 48 kHz stereo output.
- Automated audio quality verification (duration, sample rate, non-silence, speech vs. tone
  discrimination, audio/video parity, subtitle range checks, and music ducking balance).
"""

from __future__ import annotations

import io
import json
import math
import re
import shutil
import subprocess
import tempfile
import wave
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

SAMPLE_RATE = 48_000
LOUDNESS_TARGET_I = -16.0
LOUDNESS_TARGET_TP = -1.5
LOUDNESS_TARGET_LRA = 11.0


class AudioMixingError(RuntimeError):
    """Raised when FFmpeg audio mastering or mixing fails."""


@dataclass(frozen=True, slots=True)
class AudioMixOptions:
    """Validated user-configurable voiceover and background music mix parameters."""

    narration_enabled: bool = True
    voice: str = "bf_emma"
    speed: float = 1.0
    narration_volume: float = 1.0
    music_enabled: bool = False
    music_volume: float = 0.18


@dataclass(frozen=True, slots=True)
class AudioVerificationReport:
    """Automated verification metrics for narration WAV or assembled final MP4."""

    passed: bool
    errors: tuple[str, ...]
    duration_s: float
    sample_rate: int
    channels: int
    rms_dbfs: float
    peak_dbfs: float
    active_speech_ratio: float
    spectral_centroid_hz: float
    spectral_bandwidth_hz: float
    speech_band_ratio: float
    looks_like_speech: bool
    integrated_lufs: float | None = None
    true_peak_dbtp: float | None = None
    video_duration_s: float | None = None
    ducking_separation_db: float | None = None


def generate_ambient_music_bed(
    duration_s: float,
    *,
    sample_rate: int = SAMPLE_RATE,
    seed: int = 17,
) -> bytes:
    """Synthesize a clean, gentle, royalty-free stereo ambient pad WAV (48 kHz, 16-bit).

    Designed to sit unobtrusively underneath spoken educational narration: warm low-mid chords
    (A2/E3/A3/C#4/E4 gentle progression) with slow LFO breathing and smooth head/tail fades so
    vocal formants (1-4 kHz) remain completely uncluttered.
    """
    dur = max(1.0, float(duration_s))
    n_samples = round(dur * sample_rate)
    t = np.arange(n_samples, dtype=np.float64) / float(sample_rate)

    # Four-bar calm progression cycling every 16 seconds (A major9 -> F#m7 -> Dmaj7 -> Esus4).
    chords: tuple[tuple[float, ...], ...] = (
        (110.00, 164.81, 220.00, 277.18, 329.63),
        (92.50, 138.59, 185.00, 220.00, 277.18),
        (73.42, 146.83, 220.00, 277.18, 329.63),
        (82.41, 164.81, 220.00, 246.94, 329.63),
    )
    bar_s = 4.0
    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    n_bars = max(1, math.ceil(dur / bar_s))
    for bar_idx in range(n_bars):
        start_s = bar_idx * bar_s
        end_s = min(dur, (bar_idx + 1) * bar_s)
        i0 = max(0, round(start_s * sample_rate))
        i1 = min(n_samples, round(end_s * sample_rate))
        if i1 <= i0:
            continue
        local_t = t[i0:i1] - start_s
        local_dur = (i1 - i0) / float(sample_rate)
        # Smooth crossfade envelope per chord bar to avoid any clicks or jumps.
        env = np.ones(i1 - i0, dtype=np.float64)
        xfade = min(int(0.45 * sample_rate), (i1 - i0) // 3)
        if xfade > 1:
            ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, xfade))
            env[:xfade] *= ramp
            env[-xfade:] *= ramp[::-1]

        chord = chords[(bar_idx + seed) % len(chords)]
        bar_l = np.zeros(i1 - i0, dtype=np.float64)
        bar_r = np.zeros(i1 - i0, dtype=np.float64)
        for idx, freq in enumerate(chord):
            weight = 0.28 if idx == 0 else (0.18 if idx < 3 else 0.11)
            detune = 0.35 * ((idx % 2) * 2 - 1)
            lfo = 0.85 + 0.15 * np.sin(2.0 * math.pi * (0.18 + 0.04 * idx) * local_t)
            bar_l += weight * lfo * np.sin(2.0 * math.pi * (freq + detune) * local_t)
            bar_r += weight * lfo * np.sin(2.0 * math.pi * (freq - detune) * local_t + 0.35)
        # Gentle harmonic shimmer on the bar downbeat.
        if local_dur > 0.2:
            pulse = 0.06 * np.exp(-local_t * 2.4) * np.sin(2.0 * math.pi * chord[2] * 2.0 * local_t)
            bar_l += pulse
            bar_r += pulse
        left[i0:i1] += bar_l * env
        right[i0:i1] += bar_r * env

    # Master fade-in (0.5s) and fade-out (0.9s).
    fade_in = min(int(0.5 * sample_rate), n_samples // 4)
    fade_out = min(int(0.9 * sample_rate), n_samples // 3)
    if fade_in > 1:
        r_in = np.linspace(0.0, 1.0, fade_in)
        left[:fade_in] *= r_in
        right[:fade_in] *= r_in
    if fade_out > 1:
        r_out = np.linspace(1.0, 0.0, fade_out)
        left[-fade_out:] *= r_out
        right[-fade_out:] *= r_out

    # Normalize bed to a conservative -20 dBFS peak before FFmpeg ducking/gain staging.
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-9)
    scale = (0.12 * 32767.0) / peak
    interleaved = np.empty(n_samples * 2, dtype=np.int16)
    interleaved[0::2] = np.clip(np.round(left * scale), -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(np.round(right * scale), -32767, 32767).astype(np.int16)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(interleaved.tobytes())
    return buf.getvalue()


def generate_silence_wav(
    duration_s: float,
    *,
    sample_rate: int = SAMPLE_RATE,
    channels: int = 2,
) -> bytes:
    """Generate clean PCM16 silence WAV of exact duration (used only when narration is disabled)."""
    n_frames = max(1, round(max(0.1, duration_s) * sample_rate))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * (n_frames * channels))
    return buf.getvalue()


def _measure_loudnorm(ffmpeg: str, audio_path: Path) -> dict[str, str] | None:
    """Pass 1 of two-pass linear EBU R128 loudness normalization."""
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-i",
        str(audio_path),
        "-af",
        (
            f"loudnorm=I={LOUDNESS_TARGET_I}:TP={LOUDNESS_TARGET_TP}:"
            f"LRA={LOUDNESS_TARGET_LRA}:print_format=json"
        ),
        "-f",
        "null",
        "-",
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)  # noqa: S603
    except (subprocess.TimeoutExpired, OSError):
        return None
    if res.returncode != 0:
        return None
    match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    # Validate every loudnorm measurement is a finite number before filter interpolation.
    validated: dict[str, str] = {}
    for key in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
        raw_val = data.get(key)
        try:
            num = float(str(raw_val))
        except (TypeError, ValueError):
            return None
        if not math.isfinite(num):
            return None
        validated[key] = f"{num:.4f}"
    return validated


def _build_loudnorm_filter(measured: dict[str, str] | None) -> str:
    base = f"loudnorm=I={LOUDNESS_TARGET_I}:TP={LOUDNESS_TARGET_TP}:LRA={LOUDNESS_TARGET_LRA}"
    if measured is None:
        return base
    return (
        f"{base}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
    )


def master_lesson_audio(
    narration_wav: bytes | None,
    *,
    duration_s: float,
    options: AudioMixOptions,
) -> tuple[bytes, dict[str, Any]]:
    """Master narration and optional sidechain-ducked background music into a 48 kHz stereo WAV.

    Returns ``(mastered_wav_bytes, mix_metadata)``.
    - When ``narration_enabled=True`` and ``music_enabled=True``: two-pass EBU R128 narration
      normalization + automatic sidechain ducking on the procedural ambient music bed + limiter.
    - When ``narration_enabled=True`` and ``music_enabled=False``: two-pass EBU R128 narration
      normalization + clean stereo upmix + fades + limiter.
    - When ``narration_enabled=False``: optional background music bed (or clean stereo silence).
    """
    if options.narration_enabled and not narration_wav:
        raise AudioMixingError("Narration audio is required when narration_enabled=True")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        if options.narration_enabled and narration_wav is not None:
            return narration_wav, {
                "mixed_with_ffmpeg": False,
                "narration_enabled": True,
                "music_enabled": False,
                "ducking_applied": False,
            }
        return generate_silence_wav(duration_s), {
            "mixed_with_ffmpeg": False,
            "narration_enabled": False,
            "music_enabled": False,
            "ducking_applied": False,
        }

    dur = max(0.5, float(duration_s))
    narr_gain = max(0.25, min(1.5, float(options.narration_volume)))
    music_gain = max(0.05, min(0.50, float(options.music_volume)))
    fade_out_start = max(0.0, dur - 0.6)

    with tempfile.TemporaryDirectory(prefix="onebe-mix-") as tmp:
        tmp_dir = Path(tmp)
        out_wav = tmp_dir / "master.wav"

        if not options.narration_enabled:
            if options.music_enabled:
                bed_path = tmp_dir / "bed.wav"
                bed_path.write_bytes(generate_ambient_music_bed(dur))
                af = (
                    f"volume={music_gain:.3f},"
                    f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.3f}:d=0.6,"
                    f"alimiter=limit=0.8414:attack=5:release=50:level=disabled,"
                    f"aresample={SAMPLE_RATE}"
                )
                cmd = [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-nostdin",
                    "-loglevel",
                    "error",
                    "-i",
                    str(bed_path),
                    "-af",
                    af,
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s16le",
                    "-t",
                    f"{dur:.3f}",
                    str(out_wav),
                ]
                try:
                    res = subprocess.run(  # noqa: S603
                        cmd, capture_output=True, text=True, timeout=120, check=False
                    )
                except (subprocess.TimeoutExpired, OSError) as exc:
                    raise AudioMixingError(f"FFmpeg music-only mix failed: {exc}") from exc
                if res.returncode != 0 or not out_wav.is_file():
                    raise AudioMixingError(
                        f"FFmpeg music-only mix failed ({res.returncode}): {res.stderr[-1000:]}"
                    )
                return out_wav.read_bytes(), {
                    "mixed_with_ffmpeg": True,
                    "narration_enabled": False,
                    "music_enabled": True,
                    "music_volume": music_gain,
                    "ducking_applied": False,
                }
            return generate_silence_wav(dur), {
                "mixed_with_ffmpeg": False,
                "narration_enabled": False,
                "music_enabled": False,
                "ducking_applied": False,
            }

        if not narration_wav:
            raise AudioMixingError("Narration audio is required when narration_enabled=True")

        narr_path = tmp_dir / "narration.wav"
        narr_path.write_bytes(narration_wav)
        measured = _measure_loudnorm(ffmpeg, narr_path)
        loudnorm_expr = _build_loudnorm_filter(measured)

        if options.music_enabled:
            bed_path = tmp_dir / "bed.wav"
            bed_path.write_bytes(generate_ambient_music_bed(dur))
            # Professional sidechain ducking graph:
            # 1) Normalize narration linearly to -16 LUFS and apply user narration_volume.
            # 2) Split normalized narration: one branch feeds final mix, one triggers sidechain.
            # 3) Shape music bed (highpass 60Hz, lowpass 3500Hz gentle warmth so vocals stay clear),
            #    apply user music_volume, then duck heavily whenever narration speech is active.
            # 4) Mix without auto-halving (normalize=0) and guard peaks with alimiter at -1.5 dBTP.
            filter_complex = (
                f"[0:a]{loudnorm_expr},aresample={SAMPLE_RATE},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={narr_gain:.3f},asplit=2[voice_mix][voice_sc];"
                f"[1:a]aresample={SAMPLE_RATE},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"highpass=f=60,lowpass=f=3600,"
                f"volume={music_gain:.3f},"
                f"afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.3f}:d=0.6[bed_pre];"
                f"[bed_pre][voice_sc]sidechaincompress="
                f"threshold=0.025:ratio=6:attack=35:release=320:makeup=1:knee=3[bed_ducked];"
                f"[voice_mix][bed_ducked]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
                f"alimiter=limit=0.8414:attack=5:release=50:level=disabled,"
                f"aresample={SAMPLE_RATE}[out]"
            )
            cmd = [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-nostdin",
                "-loglevel",
                "error",
                "-i",
                str(narr_path),
                "-i",
                str(bed_path),
                "-filter_complex",
                filter_complex,
                "-map",
                "[out]",
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                "-t",
                f"{dur:.3f}",
                str(out_wav),
            ]
        else:
            af = (
                f"{loudnorm_expr},aresample={SAMPLE_RATE},"
                f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"volume={narr_gain:.3f},"
                f"afade=t=in:st=0:d=0.02,afade=t=out:st={max(0.0, dur - 0.04):.3f}:d=0.04,"
                f"alimiter=limit=0.8414:attack=5:release=50:level=disabled"
            )
            cmd = [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-nostdin",
                "-loglevel",
                "error",
                "-i",
                str(narr_path),
                "-af",
                af,
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                "-t",
                f"{dur:.3f}",
                str(out_wav),
            ]

        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=False)  # noqa: S603
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise AudioMixingError(f"FFmpeg audio mastering failed: {exc}") from exc
        if res.returncode != 0 or not out_wav.is_file() or out_wav.stat().st_size <= 44:
            raise AudioMixingError(
                f"FFmpeg audio mastering failed ({res.returncode}): {res.stderr[-1500:]}"
            )
        return out_wav.read_bytes(), {
            "mixed_with_ffmpeg": True,
            "narration_enabled": True,
            "narration_volume": narr_gain,
            "music_enabled": options.music_enabled,
            "music_volume": music_gain if options.music_enabled else 0.0,
            "ducking_applied": options.music_enabled,
            "loudnorm_two_pass": measured is not None,
            "loudnorm_measured": measured,
        }


def _pcm_from_wav_bytes(wav_bytes: bytes) -> tuple[np.ndarray[Any, Any], int, int]:
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sampwidth != 2 or not raw:
        return np.zeros(0, dtype=np.float64), sr, channels
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)
    return samples, sr, channels


def _analyze_speech_signal(
    mono: np.ndarray[Any, Any],
    sample_rate: int,
) -> tuple[float, float, float, float, float, float, bool]:
    """Compute loudness, speech-activity, and spectral features distinguishing speech from tones.

    Returns:
      ``(rms_dbfs, peak_dbfs, active_ratio, centroid_hz, bandwidth_hz, speech_band_ratio,
      looks_like_speech)``
    """
    if mono.size == 0 or sample_rate <= 0:
        return -120.0, -120.0, 0.0, 0.0, 0.0, 0.0, False

    rms = float(np.sqrt(np.mean(mono * mono)))
    peak = float(np.max(np.abs(mono)))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-12))
    peak_dbfs = 20.0 * math.log10(max(peak, 1e-12))

    # Frame-level analysis (25 ms frames).
    frame_len = max(1, int(0.025 * sample_rate))
    n_frames = mono.size // frame_len
    if n_frames == 0:
        return rms_dbfs, peak_dbfs, 0.0, 0.0, 0.0, 0.0, False

    frames = mono[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(frames * frames, axis=1))
    active_mask = frame_rms > 0.01  # > -40 dBFS
    active_ratio = float(np.mean(active_mask))

    active_frames = frames[active_mask]
    if active_frames.shape[0] == 0:
        return rms_dbfs, peak_dbfs, active_ratio, 0.0, 0.0, 0.0, False

    # Spectral distribution across active frames (Hann-windowed rFFT).
    window = np.hanning(frame_len)
    spec = np.abs(np.fft.rfft(active_frames * window[None, :], axis=1))
    power = spec * spec
    mean_power = np.mean(power, axis=0)
    freqs = np.fft.rfftfreq(frame_len, d=1.0 / sample_rate)

    total_power = float(np.sum(mean_power)) + 1e-18
    centroid_hz = float(np.sum(freqs * mean_power) / total_power)
    bandwidth_hz = float(
        math.sqrt(max(0.0, float(np.sum(((freqs - centroid_hz) ** 2) * mean_power) / total_power)))
    )
    # Full human vocal band (80-4000 Hz covers male baritone F0 down to ~85 Hz through formants).
    speech_band_mask = (freqs >= 80.0) & (freqs <= 4000.0)
    speech_band_ratio = float(np.sum(mean_power[speech_band_mask]) / total_power)
    # Upper formant / consonant band (600-6000 Hz) distinguishes speech from 170-350 Hz sine tones
    # and low-passed ambient pads.
    formant_mask = (freqs >= 600.0) & (freqs <= 6000.0)
    formant_ratio = float(np.sum(mean_power[formant_mask]) / total_power)

    # Frame-to-frame zero-crossing variation distinguishes broadband speech consonants/vowels
    # from synthetic sine cadence or static chord pads.
    zcr = np.mean(np.abs(np.diff(np.signbit(active_frames), axis=1)), axis=1)
    zcr_std = float(np.std(zcr)) if zcr.size > 1 else 0.0

    # Real speech (male baritone through bright female) exhibits wide spectral spread
    # (bandwidth >= 350 Hz), non-trivial upper-formant energy (>= 5%), strong vocal band
    # concentration (>= 55%), and consonant/vowel ZCR diversity (>= 0.010).
    # Accept active speech when either active_ratio >= 12% OR total active speech >= 0.25s
    # (avoids false rejection on short real speech padded to a long target_seconds).
    active_seconds = active_frames.shape[0] * (frame_len / float(sample_rate))
    looks_like_speech = bool(
        rms_dbfs > -42.0
        and (active_ratio >= 0.12 or active_seconds >= 0.25)
        and centroid_hz >= 220.0
        and bandwidth_hz >= 350.0
        and speech_band_ratio >= 0.55
        and formant_ratio >= 0.05
        and zcr_std >= 0.010
    )
    return (
        round(rms_dbfs, 2),
        round(peak_dbfs, 2),
        round(active_ratio, 3),
        round(centroid_hz, 1),
        round(bandwidth_hz, 1),
        round(speech_band_ratio, 3),
        looks_like_speech,
    )


def verify_narration_wav(
    wav_bytes: bytes,
    *,
    expected_sample_rate: int = SAMPLE_RATE,
    require_real_speech: bool = True,
) -> AudioVerificationReport:
    """Verify narration WAV duration, sample rate, non-silence, and real speech acoustics."""
    errors: list[str] = []
    if len(wav_bytes) <= 44 or wav_bytes[:4] != b"RIFF":
        return AudioVerificationReport(
            passed=False,
            errors=("Narration asset is missing or not a valid RIFF WAV",),
            duration_s=0.0,
            sample_rate=0,
            channels=0,
            rms_dbfs=-120.0,
            peak_dbfs=-120.0,
            active_speech_ratio=0.0,
            spectral_centroid_hz=0.0,
            spectral_bandwidth_hz=0.0,
            speech_band_ratio=0.0,
            looks_like_speech=False,
        )

    mono, sr, channels = _pcm_from_wav_bytes(wav_bytes)
    duration_s = round(mono.size / float(max(1, sr)), 3)
    if sr != expected_sample_rate:
        errors.append(f"Expected sample rate {expected_sample_rate} Hz, got {sr} Hz")
    if duration_s <= 0.1:
        errors.append(f"Invalid narration duration: {duration_s:.3f}s")

    rms_dbfs, peak_dbfs, active_ratio, centroid_hz, bandwidth_hz, speech_ratio, is_speech = (
        _analyze_speech_signal(mono, sr)
    )
    if rms_dbfs <= -45.0 or (active_ratio < 0.10 and (active_ratio * duration_s) < 0.25):
        errors.append(
            f"Narration audio is silent or near-silent (rms={rms_dbfs:.1f} dBFS, "
            f"active_ratio={active_ratio:.2f})"
        )
    if require_real_speech and not is_speech:
        errors.append(
            "Narration audio does not exhibit real speech acoustics (possible tone/fallback): "
            f"centroid={centroid_hz:.1f}Hz, bandwidth={bandwidth_hz:.1f}Hz, "
            f"speech_band={speech_ratio:.2f}"
        )

    return AudioVerificationReport(
        passed=not errors,
        errors=tuple(errors),
        duration_s=duration_s,
        sample_rate=sr,
        channels=channels,
        rms_dbfs=rms_dbfs,
        peak_dbfs=peak_dbfs,
        active_speech_ratio=active_ratio,
        spectral_centroid_hz=centroid_hz,
        spectral_bandwidth_hz=bandwidth_hz,
        speech_band_ratio=speech_ratio,
        looks_like_speech=is_speech,
    )


def verify_mp4_audio_and_subtitles(
    mp4_bytes: bytes,
    *,
    vtt_text: str | None = None,
    expected_speech_windows: Sequence[tuple[float, float]] | None = None,
    require_real_speech: bool = True,
    music_enabled: bool = False,
) -> AudioVerificationReport:
    """Decode final MP4 audio via FFmpeg/FFprobe and verify speech, duration, loudness, & VTT."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise AudioMixingError("ffmpeg and ffprobe are required for MP4 audio verification")

    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="onebe-verify-") as tmp:
        tmp_dir = Path(tmp)
        mp4_path = tmp_dir / "lesson.mp4"
        decoded_wav = tmp_dir / "decoded.wav"
        mp4_path.write_bytes(mp4_bytes)

        probe_res = subprocess.run(  # noqa: S603
            [
                ffprobe,
                "-v",
                "error",
                "-show_format",
                "-show_streams",
                "-of",
                "json",
                str(mp4_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if probe_res.returncode != 0:
            raise AudioMixingError(f"ffprobe failed: {probe_res.stderr}")
        probed = json.loads(probe_res.stdout)
        streams = probed.get("streams", [])
        video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
        if video_stream is None:
            errors.append("MP4 is missing video stream")
        if audio_stream is None:
            errors.append("MP4 is missing audio stream")

        video_dur = (
            float(video_stream.get("duration") or probed.get("format", {}).get("duration") or 0.0)
            if video_stream
            else 0.0
        )
        audio_dur = (
            float(audio_stream.get("duration") or probed.get("format", {}).get("duration") or 0.0)
            if audio_stream
            else 0.0
        )
        if video_dur > 0 and audio_dur > 0 and abs(video_dur - audio_dur) > 0.35:
            errors.append(
                f"Audio duration ({audio_dur:.3f}s) diverges from video duration ({video_dur:.3f}s)"
            )

        # Decode MP4 audio track to 48 kHz PCM16 WAV for acoustic inspection.
        dec_res = subprocess.run(  # noqa: S603
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-nostdin",
                "-loglevel",
                "error",
                "-i",
                str(mp4_path),
                "-vn",
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(decoded_wav),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if dec_res.returncode != 0 or not decoded_wav.is_file():
            raise AudioMixingError(f"Failed decoding MP4 audio: {dec_res.stderr}")

        # Measure EBU R128 integrated loudness and true peak.
        ebur_res = subprocess.run(  # noqa: S603
            [
                ffmpeg,
                "-hide_banner",
                "-nostdin",
                "-i",
                str(mp4_path),
                "-vn",
                "-af",
                "ebur128=peak=true",
                "-f",
                "null",
                "-",
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        lufs_m = re.search(
            r"Integrated loudness:\s*I:\s*([-+]?\d+(?:\.\d+)?)\s*LUFS", ebur_res.stderr
        )
        peak_m = re.search(r"True peak:\s*Peak:\s*([-+]?\d+(?:\.\d+)?)\s*dB", ebur_res.stderr)
        lufs = float(lufs_m.group(1)) if lufs_m else None
        true_peak = float(peak_m.group(1)) if peak_m else None

        mono, sr, channels = _pcm_from_wav_bytes(decoded_wav.read_bytes())

    duration_s = round(mono.size / float(max(1, sr)), 3)
    rms_dbfs, peak_dbfs, active_ratio, centroid_hz, bandwidth_hz, speech_ratio, is_speech = (
        _analyze_speech_signal(mono, sr)
    )

    if require_real_speech:
        if rms_dbfs <= -45.0 or (active_ratio < 0.10 and (active_ratio * duration_s) < 0.25):
            errors.append(f"Final MP4 audio is silent (rms={rms_dbfs:.1f} dBFS)")
        if not is_speech:
            errors.append(
                "Final MP4 audio does not exhibit real speech acoustics "
                f"(centroid={centroid_hz:.1f}Hz, bandwidth={bandwidth_hz:.1f}Hz, "
                f"speech_band={speech_ratio:.2f})"
            )
    if true_peak is not None and true_peak > -0.5:
        errors.append(f"Final MP4 audio clips/exceeds true peak ceiling ({true_peak:.2f} dBTP)")

    # Verify background music does not overpower narration when both are active.
    ducking_sep_db: float | None = None
    if music_enabled and expected_speech_windows and mono.size > 0:
        speech_mask = np.zeros(mono.size, dtype=bool)
        for s0, s1 in expected_speech_windows:
            i0 = max(0, min(mono.size, round(s0 * sr)))
            i1 = max(0, min(mono.size, round(s1 * sr)))
            if i1 > i0:
                speech_mask[i0:i1] = True
        pause_mask = ~speech_mask
        if np.any(speech_mask) and np.sum(pause_mask) > sr // 5:
            speech_rms = float(np.sqrt(np.mean(mono[speech_mask] ** 2)))
            pause_rms = float(np.sqrt(np.mean(mono[pause_mask] ** 2)))
            ducking_sep_db = round(
                20.0 * math.log10(max(speech_rms, 1e-9) / max(pause_rms, 1e-9)), 2
            )
            if ducking_sep_db < 4.5:
                errors.append(
                    f"Narration-to-music separation too narrow ({ducking_sep_db:.1f} dB < 4.5 dB); "
                    "background music may overpower narration"
                )

    # Verify WebVTT cue timestamps stay within actual video/audio duration.
    if vtt_text:
        ts_re = re.compile(
            r"(\d{2}):(\d{2}):(\d{2})\.(\d{3})\s+-->\s+(\d{2}):(\d{2}):(\d{2})\.(\d{3})"
        )
        prev_end = 0.0
        cue_count = 0
        for m in ts_re.finditer(vtt_text):
            cue_count += 1
            h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(x) for x in m.groups())
            c_start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000.0
            c_end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000.0
            if c_end <= c_start:
                errors.append(f"VTT cue {cue_count} has non-positive duration")
            if c_start < prev_end - 0.005:
                errors.append(f"VTT cue {cue_count} overlaps previous cue")
            if duration_s > 0 and c_end > duration_s + 0.25:
                errors.append(
                    f"VTT cue {cue_count} end ({c_end:.3f}s) exceeds "
                    f"audio duration ({duration_s:.3f}s)"
                )
            prev_end = c_end
        if require_real_speech and cue_count == 0:
            errors.append("WebVTT contains no subtitle cues")

    return AudioVerificationReport(
        passed=not errors,
        errors=tuple(errors),
        duration_s=duration_s,
        sample_rate=sr,
        channels=channels,
        rms_dbfs=rms_dbfs,
        peak_dbfs=peak_dbfs,
        active_speech_ratio=active_ratio,
        spectral_centroid_hz=centroid_hz,
        spectral_bandwidth_hz=bandwidth_hz,
        speech_band_ratio=speech_ratio,
        looks_like_speech=is_speech,
        integrated_lufs=lufs,
        true_peak_dbtp=true_peak,
        video_duration_s=round(video_dur, 3) if video_dur > 0 else None,
        ducking_separation_db=ducking_sep_db,
    )
