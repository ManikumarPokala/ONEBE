"""TTS synthesis, game-pack pronunciation lexicon (E12-S02), and WebVTT timing (E12-S03).

ADR 0006 & ADR 0017: The TTS backend stays behind a pluggable ``TtsProvider`` interface
so Kokoro-82M (``[term](/IPA/)``), Piper (``[[ IPA ]]``), and deterministic local/CI
synthesis (``FakeTtsProvider``) are cleanly swappable without model weights in git (B-007).
"""

from __future__ import annotations

import hashlib
import importlib.util
import math
import os
import re
import shutil
import struct
import subprocess
import threading
import wave
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from onebe_media.models import CueTiming

SAMPLE_RATE = 48_000
FPS = 30
TtsStyle = Literal["kokoro", "piper"]


class LexiconEntry(BaseModel):
    term: str
    ipa: str
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class LexiconResult:
    spoken_text: str
    display_text: str
    applied_terms: tuple[str, ...]


def _normalize_lexicon(
    lexicon: Sequence[LexiconEntry | Mapping[str, Any]],
) -> list[LexiconEntry]:
    entries = [
        item if isinstance(item, LexiconEntry) else LexiconEntry.model_validate(item)
        for item in lexicon
    ]
    # Longest terms first so multi-word or longer names win over prefixes.
    entries.sort(key=lambda e: (-len(e.term), e.term.lower()))
    return entries


def apply_lexicon(
    text: str,
    lexicon: Sequence[LexiconEntry | Mapping[str, Any]],
    *,
    style: TtsStyle = "kokoro",
) -> LexiconResult:
    """Apply game-pack IPA pronunciation hints for TTS while keeping ``display_text`` unchanged."""
    entries = _normalize_lexicon(lexicon)
    if not entries or not text.strip():
        return LexiconResult(spoken_text=text, display_text=text, applied_terms=())

    lookup: dict[str, LexiconEntry] = {}
    parts: list[str] = []
    for entry in entries:
        key = entry.term.casefold()
        if key in lookup:
            continue
        lookup[key] = entry
        escaped = re.escape(entry.term)
        left = r"(?<!\w)" if re.match(r"^\w", entry.term) else ""
        right = r"(?!\w)" if re.search(r"\w$", entry.term) else ""
        parts.append(f"{left}{escaped}{right}")

    pattern = re.compile("|".join(parts), flags=re.IGNORECASE)
    applied: list[str] = []

    def _replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        entry = lookup[raw.casefold()]
        applied.append(entry.term)
        if style == "piper":
            return f"[[ {entry.ipa} ]]"
        return f"[{raw}](/{entry.ipa}/)"

    spoken = pattern.sub(_replace, text)
    return LexiconResult(
        spoken_text=spoken,
        display_text=text,
        applied_terms=tuple(dict.fromkeys(applied)),
    )


def wrap_vtt_lines(text: str, max_lines: int = 2, max_chars: int = 42) -> list[str]:
    """Wrap cue text into up to ``max_lines`` lines of at most ``max_chars`` characters."""
    chunks = split_vtt_chunks(text, max_lines=max_lines, max_chars=max_chars)
    return chunks[0].splitlines() if chunks else []


def _vtt_rendered_len(text: str) -> int:
    return len(text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def split_vtt_chunks(text: str, max_lines: int = 2, max_chars: int = 42) -> list[str]:
    """Wrap text to ``<= max_chars`` per escaped line and paginate every ``max_lines`` lines."""
    words = text.split()
    if not words:
        return []

    wrapped_lines: list[str] = []
    current = ""
    for word in words:
        if _vtt_rendered_len(word) > max_chars:
            if current:
                wrapped_lines.append(current)
                current = ""
            buf = ""
            for ch in word:
                if buf and _vtt_rendered_len(buf + ch) > max_chars:
                    wrapped_lines.append(buf)
                    buf = ch
                else:
                    buf += ch
            if buf:
                wrapped_lines.append(buf)
            continue
        candidate = word if not current else f"{current} {word}"
        if _vtt_rendered_len(candidate) <= max_chars:
            current = candidate
        else:
            wrapped_lines.append(current)
            current = word
    if current:
        wrapped_lines.append(current)

    cues: list[str] = []
    for i in range(0, len(wrapped_lines), max_lines):
        cues.append("\n".join(wrapped_lines[i : i + max_lines]))
    return cues


class TtsProvider(Protocol):
    name: str
    lexicon_style: TtsStyle

    def synthesize_segment(self, text: str, out_wav: Path, *, voice: str = "af_heart") -> float: ...


def _write_pcm_wav(out_wav: Path, samples: Sequence[int], sample_rate: int = SAMPLE_RATE) -> None:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        payload = struct.pack(f"<{len(samples)}h", *samples)
        wf.writeframes(payload)


def _read_wav_frames(wav_path: Path) -> tuple[int, bytes]:
    with wave.open(str(wav_path), "rb") as wf:
        return wf.getframerate(), wf.readframes(wf.getnframes())


class FakeTtsProvider:
    """Deterministic 48 kHz mono PCM speech-cadence synthesizer for zero-weight local/CI runs."""

    name: str = "fake"
    lexicon_style: TtsStyle = "kokoro"

    def __init__(self, *, sample_rate: int = SAMPLE_RATE) -> None:
        self.sample_rate = sample_rate

    def synthesize_segment(self, text: str, out_wav: Path, *, voice: str = "af_heart") -> float:
        words = max(1, len(text.split()))
        # Duration scales linearly with word count, quantized to 30 fps frames, >= 0.90 s
        # so EBU R128 loudness integration has sufficient gated speech window.
        raw_s = max(0.90, min(14.0, words / 2.6 + 0.35))
        duration_s = round(raw_s * FPS) / FPS
        total_samples = round(duration_s * self.sample_rate)

        digest = hashlib.sha256(f"{voice}:{text}".encode()).digest()
        base_freq = 165.0 + (int.from_bytes(digest[:2], "big") % 65)
        syllable_hz = 3.2 + (digest[2] % 5) * 0.35
        amplitude = 9200  # steady spoken energy ~ -15 to -18 LUFS before loudnorm

        samples: list[int] = []
        fade = int(0.02 * self.sample_rate)
        for i in range(total_samples):
            t = i / self.sample_rate
            cadence = 0.45 + 0.55 * max(0.0, math.sin(2.0 * math.pi * syllable_hz * t))
            tone = (
                0.70 * math.sin(2.0 * math.pi * base_freq * t)
                + 0.22 * math.sin(2.0 * math.pi * base_freq * 2.0 * t)
                + 0.08 * math.sin(2.0 * math.pi * base_freq * 3.0 * t)
            )
            env = 1.0
            if i < fade:
                env = i / max(1, fade)
            elif i > total_samples - fade:
                env = max(0.0, (total_samples - i) / max(1, fade))
            val = int(max(-32767, min(32767, amplitude * cadence * tone * env)))
            samples.append(val)

        _write_pcm_wav(out_wav, samples, self.sample_rate)
        return total_samples / self.sample_rate


class KokoroTtsProvider:
    """Adapter for Kokoro-82M (`[term](/IPA/)`) via ONNX Runtime (`onnxruntime`) or CLI."""

    name: str = "kokoro"
    lexicon_style: TtsStyle = "kokoro"

    def __init__(
        self,
        *,
        cli_bin: str | None = None,
        model_dir: Path | str | None = None,
    ) -> None:
        self.cli_bin = cli_bin or os.environ.get("KOKORO_TTS_BIN")
        env_dir = os.environ.get("ONEBE_TTS_MODEL_DIR") or os.environ.get("KOKORO_MODEL_DIR")
        self.model_dir = Path(model_dir) if model_dir else (Path(env_dir) if env_dir else None)
        self._lock = threading.Lock()
        self._session: Any | None = None
        self._voices: dict[str, Any] | None = None
        self._tokens_name: str = "tokens"

    def _resolve_model_dir(self) -> Path | None:
        if self.model_dir is not None:
            cand = self.model_dir
            if cand.is_dir() and (cand / "voices-v1.0.bin").is_file():
                for fname in (
                    "kokoro-v1.0.onnx",
                    "kokoro-v1.0.fp16.onnx",
                    "kokoro-v1.0.int8.onnx",
                ):
                    if (cand / fname).is_file():
                        return cand
            return None
        repo_root = Path(__file__).resolve().parents[4]
        candidates = [
            Path.cwd() / ".data" / "models" / "kokoro",
            repo_root / ".data" / "models" / "kokoro",
            Path("/app/models/kokoro"),
        ]
        for cand in candidates:
            if cand.is_dir() and (cand / "voices-v1.0.bin").is_file():
                for fname in ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx", "kokoro-v1.0.int8.onnx"):
                    if (cand / fname).is_file():
                        return cand
        return None

    def _ensure_session(self) -> tuple[Any, dict[str, Any], str]:
        with self._lock:
            if self._session is not None and self._voices is not None:
                return self._session, self._voices, self._tokens_name
            resolved = self._resolve_model_dir()
            if resolved is None or importlib.util.find_spec("onnxruntime") is None:
                raise RuntimeError(
                    "Kokoro-82M ONNX weights or onnxruntime are not configured (ADR 0006); "
                    "run `python3 scripts/download_kokoro_models.py` or set ONEBE_TTS_MODEL_DIR."
                )
            import numpy as np
            import onnxruntime as ort

            onnx_path = next(
                resolved / fname
                for fname in ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx", "kokoro-v1.0.int8.onnx")
                if (resolved / fname).is_file()
            )
            session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
            input_names = [inp.name for inp in session.get_inputs()]
            tokens_name = "input_ids" if "input_ids" in input_names else "tokens"
            with np.load(str(resolved / "voices-v1.0.bin")) as voices_npz:
                voices = {
                    str(k): np.asarray(voices_npz[k], dtype=np.float32) for k in voices_npz.files
                }
            self._session = session
            self._voices = voices
            self._tokens_name = tokens_name
            return session, voices, tokens_name

    def synthesize_segment(self, text: str, out_wav: Path, *, voice: str = "bf_emma") -> float:
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        if self.cli_bin and shutil.which(self.cli_bin):
            res = subprocess.run(  # noqa: S603
                [self.cli_bin, "--voice", voice, "--text", text, "--output", str(out_wav)],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Kokoro CLI failed ({res.returncode}): {res.stderr[-2000:]}")
            sr, raw = _read_wav_frames(out_wav)
            return (len(raw) // 2) / sr

        espeak = shutil.which("espeak-ng")
        if not espeak:
            raise RuntimeError("espeak-ng binary is required for Kokoro-82M IPA phonemization")

        import numpy as np

        session, voices, tokens_name = self._ensure_session()
        voice_table = voices.get(voice)
        if voice_table is None:
            raise RuntimeError(f"Voice {voice!r} not found in voices-v1.0.bin")

        vocab = {
            ";": 1,
            ":": 2,
            ",": 3,
            ".": 4,
            "!": 5,
            "?": 6,
            "—": 9,
            "…": 10,
            " ": 16,
            "ʣ": 18,
            "ʥ": 19,
            "ʦ": 20,
            "ʨ": 21,
            "A": 24,
            "I": 25,
            "O": 31,
            "Q": 33,
            "S": 35,
            "T": 36,
            "W": 39,
            "Y": 41,
            "ᵊ": 42,
            "a": 43,
            "b": 44,
            "c": 45,
            "d": 46,
            "e": 47,
            "f": 48,
            "h": 50,
            "i": 51,
            "j": 52,
            "k": 53,
            "l": 54,
            "m": 55,
            "n": 56,
            "o": 57,
            "p": 58,
            "q": 59,
            "r": 60,
            "s": 61,
            "t": 62,
            "u": 63,
            "v": 64,
            "w": 65,
            "x": 66,
            "y": 67,
            "z": 68,
            "ɑ": 69,
            "ɐ": 70,
            "ɒ": 71,
            "æ": 72,
            "β": 75,
            "ɔ": 76,
            "ɕ": 77,
            "ç": 78,
            "ɖ": 80,
            "ð": 81,
            "ʤ": 82,
            "ə": 83,
            "ɚ": 85,
            "ɛ": 86,
            "ɜ": 87,
            "ɟ": 90,
            "ɡ": 92,
            "ɥ": 99,
            "ɨ": 101,
            "ɪ": 102,
            "ʝ": 103,
            "ɯ": 110,
            "ɰ": 111,
            "ŋ": 112,
            "ɳ": 113,
            "ɲ": 114,
            "ɴ": 115,
            "ø": 116,
            "ɸ": 118,
            "θ": 119,
            "œ": 120,
            "ɹ": 123,
            "ɾ": 125,
            "ɻ": 126,
            "ʁ": 128,
            "ɽ": 129,
            "ʂ": 130,
            "ʃ": 131,
            "ʈ": 132,
            "ʧ": 133,
            "ʊ": 135,
            "ʋ": 136,
            "ʌ": 138,
            "ɣ": 139,
            "ɤ": 140,
            "χ": 142,
            "ʎ": 143,
            "ʒ": 147,
            "ʔ": 148,
            "ˈ": 156,
            "ˌ": 157,
            "ː": 158,
            "ʰ": 162,
            "ʲ": 164,
            "ᵻ": 177,
        }
        espeak_lang = "en-us" if voice.startswith(("af_", "am_")) else "en-gb"

        def _espeak_span(span: str) -> str:
            proc = subprocess.run(  # noqa: S603
                [espeak, "--ipa", "-q", "-v", espeak_lang, "--", span],
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"espeak-ng failed ({proc.returncode}): {proc.stderr[-500:]}")
            return " ".join(proc.stdout.split())

        lex_re = re.compile(r"\[[^\]]+\]\(/([^/]+)/\)")
        parts: list[str] = []
        pos = 0
        for m in lex_re.finditer(text):
            if m.start() > pos:
                chunk = text[pos : m.start()].strip()
                if chunk:
                    parts.append(_espeak_span(chunk))
            parts.append(m.group(1))
            pos = m.end()
        if pos < len(text):
            tail = text[pos:].strip()
            if tail:
                parts.append(_espeak_span(tail))
        ipa = " ".join(parts).replace("\u200d", "").replace("dʒ", "ʤ").replace("tʃ", "ʧ")
        ipa = ipa.replace("g", "ɡ").replace("r", "ɹ")
        token_ids = [vocab[ch] for ch in ipa if ch in vocab][:510]
        if not token_ids:
            raise RuntimeError("Kokoro phonemization produced zero valid tokens")
        style_vec = voice_table[min(len(token_ids), voice_table.shape[0] - 1)].reshape(1, 256)
        outputs = session.run(
            None,
            {
                tokens_name: np.asarray([[0, *token_ids, 0]], dtype=np.int64),
                "style": style_vec,
                "speed": np.asarray([1.0], dtype=np.float32),
            },
        )
        if not outputs:
            raise RuntimeError("Kokoro ONNX inference returned no audio outputs")
        wav_24k = np.asarray(outputs[0], dtype=np.float64).reshape(-1)
        if wav_24k.size == 0:
            raise RuntimeError("Kokoro ONNX inference returned empty waveform")
        dst_len = max(1, round(wav_24k.size * (SAMPLE_RATE / 24_000.0)))
        wav_48k = np.interp(
            np.linspace(0.0, 1.0, dst_len, endpoint=True),
            np.linspace(0.0, 1.0, wav_24k.size, endpoint=True),
            wav_24k,
        )
        pcm = np.clip(np.round(wav_48k * 32767.0), -32767, 32767).astype(np.int16)
        _write_pcm_wav(out_wav, pcm.tolist(), SAMPLE_RATE)
        return pcm.size / float(SAMPLE_RATE)


class PiperTtsProvider:
    """Adapter for Piper TTS (`[[ IPA ]]`). Requires local binary + ONNX voice (`B-007`)."""

    name: str = "piper"
    lexicon_style: TtsStyle = "piper"

    def __init__(self, *, cli_bin: str | None = None, model_path: Path | None = None) -> None:
        self.cli_bin = cli_bin or os.environ.get("PIPER_TTS_BIN", "piper")
        env_model = os.environ.get("PIPER_MODEL_PATH")
        self.model_path = model_path or (Path(env_model) if env_model else None)

    def synthesize_segment(
        self, text: str, out_wav: Path, *, voice: str = "en_US-ljspeech-high"
    ) -> float:
        exe = shutil.which(self.cli_bin)
        if not exe or not self.model_path or not self.model_path.exists():
            raise RuntimeError(
                "Piper binary or voice model is not configured (ADR 0006 / B-007); "
                "set PIPER_TTS_BIN and PIPER_MODEL_PATH or use FakeTtsProvider."
            )
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        res = subprocess.run(  # noqa: S603
            [exe, "--model", str(self.model_path), "--output_file", str(out_wav)],
            input=text,
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Piper CLI failed ({res.returncode}): {res.stderr[-2000:]}")
        sr, raw = _read_wav_frames(out_wav)
        return (len(raw) // 2) / sr


def get_tts_provider(kind: Literal["fake", "kokoro", "piper"] = "fake") -> TtsProvider:
    if kind == "kokoro":
        return KokoroTtsProvider()
    if kind == "piper":
        return PiperTtsProvider()
    return FakeTtsProvider()


@dataclass(frozen=True, slots=True)
class SegmentSynthesis:
    scene_id: str
    segment_index: int
    display_text: str
    spoken_text: str
    applied_terms: tuple[str, ...]
    start_s: float
    end_s: float
    pause_after_ms: int


@dataclass(frozen=True, slots=True)
class NarrationSynthesis:
    wav_path: Path
    cues: list[CueTiming]
    scene_durations_s: dict[str, float]
    segments: list[SegmentSynthesis]
    segment_starts_s: list[float]
    provider: str
    sample_rate: int
    total_duration_s: float


def synthesize_storyboard_narration(
    scenes: Sequence[Mapping[str, Any]],
    out_dir: Path,
    *,
    provider: TtsProvider | None = None,
    lexicon: Sequence[LexiconEntry | Mapping[str, Any]] = (),
    voice: str = "af_heart",
    min_scene_seconds: float = 3.0,
) -> NarrationSynthesis:
    """Synthesize every narration segment for ordered storyboard scenes.

    Produces a single frame-aligned 48 kHz mono WAV at ``out_dir/narration.wav``, WebVTT
    ``CueTiming`` entries wrapped to ``<= 2 lines x 42 chars`` synced ``<= 100 ms`` to
    segment onset, and exact per-scene durations for Manim ``SceneSpec.duration_s``.
    """
    tts = provider or FakeTtsProvider()
    seg_dir = out_dir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)

    pcm_chunks: list[bytes] = []
    cues: list[CueTiming] = []
    segments_meta: list[SegmentSynthesis] = []
    segment_starts: list[float] = []
    scene_durations: dict[str, float] = {}
    sample_rate = SAMPLE_RATE
    cursor_s = 0.0

    for scene_idx, scene in enumerate(scenes):
        scene_id = str(scene.get("id") or f"scene-{scene_idx + 1}")
        scene_start_s = cursor_s
        narration = scene.get("narration") or {}
        raw_segments = narration.get("segments") or []

        for seg_idx, raw_seg in enumerate(raw_segments):
            display_text = str(raw_seg.get("text") or "").strip()
            pause_ms = int(raw_seg.get("pause_after_ms", 250))
            if not display_text:
                continue

            lex_res = apply_lexicon(display_text, lexicon, style=tts.lexicon_style)
            seg_wav = seg_dir / f"{scene_id}-{seg_idx:02d}.wav"
            seg_dur = tts.synthesize_segment(lex_res.spoken_text, seg_wav, voice=voice)
            sr, raw_bytes = _read_wav_frames(seg_wav)
            sample_rate = sr
            pcm_chunks.append(raw_bytes)

            seg_start = cursor_s
            seg_end = seg_start + seg_dur
            segment_starts.append(seg_start)
            segments_meta.append(
                SegmentSynthesis(
                    scene_id=scene_id,
                    segment_index=seg_idx,
                    display_text=lex_res.display_text,
                    spoken_text=lex_res.spoken_text,
                    applied_terms=lex_res.applied_terms,
                    start_s=seg_start,
                    end_s=seg_end,
                    pause_after_ms=pause_ms,
                )
            )

            chunks = split_vtt_chunks(lex_res.display_text, max_lines=2, max_chars=42)
            total_weight = sum(max(1, len(c)) for c in chunks)
            cue_cursor = seg_start
            for chunk_idx, chunk in enumerate(chunks):
                weight = max(1, len(chunk)) / max(1, total_weight)
                chunk_end = (
                    seg_end if chunk_idx == len(chunks) - 1 else cue_cursor + seg_dur * weight
                )
                cues.append(CueTiming(start_s=cue_cursor, end_s=chunk_end, text=chunk))
                cue_cursor = chunk_end

            pause_s = max(0, pause_ms) / 1000.0
            pause_samples = round(pause_s * sample_rate)
            if pause_samples > 0:
                pcm_chunks.append(b"\x00\x00" * pause_samples)
            cursor_s = seg_end + (pause_samples / sample_rate)

        elapsed_s = cursor_s - scene_start_s
        target_s = float(scene.get("target_seconds") or 0.0)
        desired_s = max(elapsed_s, target_s, min_scene_seconds)
        # Quantize scene length to exact 30 fps frame boundary so video + audio stay locked.
        frames = max(round(min_scene_seconds * FPS), math.ceil(desired_s * FPS))
        snapped_s = frames / FPS
        pad_s = snapped_s - elapsed_s
        pad_samples = max(0, round(pad_s * sample_rate))
        if pad_samples > 0:
            pcm_chunks.append(b"\x00\x00" * pad_samples)
        cursor_s = scene_start_s + elapsed_s + (pad_samples / sample_rate)
        scene_durations[scene_id] = snapped_s

    wav_path = out_dir / "narration.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        for pcm_chunk in pcm_chunks:
            wf.writeframes(pcm_chunk)

    return NarrationSynthesis(
        wav_path=wav_path,
        cues=cues,
        scene_durations_s=scene_durations,
        segments=segments_meta,
        segment_starts_s=segment_starts,
        provider=tts.name,
        sample_rate=sample_rate,
        total_duration_s=cursor_s,
    )
