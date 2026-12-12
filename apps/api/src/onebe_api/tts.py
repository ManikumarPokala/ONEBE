"""Self-hosted neural TTS pipeline powered by Kokoro-82M via ONNX Runtime (ADR 0006, B-007).

Provides:
- Curated catalog of approved Kokoro-82M voices (British/Neutral, US, and South Asian timbres).
- Game-pack IPA pronunciation lexicon application (`[term](/IPA/)` for Kokoro, `[[ IPA ]]` for
  Piper) keeping display captions completely unchanged.
- Punctuation-preserving IPA phonemization via unmodified `espeak-ng` subprocess (zero GPL Python
  packages in `uv.lock`, compliant with internal server policy `Q-10`).
- Sentence-aware chunking for long lessons respecting Kokoro's 510-phoneme token window.
- Speech-edge silence trimming, cosine fades, 24 kHz -> 48 kHz resampling, retries, and strict
  failure reporting (never silently falling back to placeholder tones or background music).
"""
# ruff: noqa: RUF001

from __future__ import annotations

import hashlib
import io
import math
import os
import re
import shutil
import subprocess
import threading
import time
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

import numpy as np

from onebe_api.agents.media_agent import split_into_sentences
from onebe_api.config import Settings, TtsProviderKind

SAMPLE_RATE = 48_000
KOKORO_NATIVE_RATE = 24_000
MAX_KOKORO_TOKENS = 510
CHUNK_PHONEME_BUDGET = 380

TtsStyle = Literal["kokoro", "piper"]

# Canonical 114-token IPA vocabulary from `hexgrad/Kokoro-82M/config.json` (Apache-2.0).
KOKORO_VOCAB: dict[str, int] = {
    ";": 1,
    ":": 2,
    ",": 3,
    ".": 4,
    "!": 5,
    "?": 6,
    "—": 9,
    "…": 10,
    '"': 11,
    "(": 12,
    ")": 13,
    "“": 14,
    "”": 15,
    " ": 16,
    "\u0303": 17,
    "ʣ": 18,
    "ʥ": 19,
    "ʦ": 20,
    "ʨ": 21,
    "ᵝ": 22,
    "ꭧ": 23,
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
    "↓": 169,
    "→": 171,
    "↗": 172,
    "↘": 173,
    "ᵻ": 177,
}


@dataclass(frozen=True, slots=True)
class VoiceProfile:
    """Approved voice metadata exposed to the Video Workspace UI and validated by the API."""

    id: str
    label: str
    accent: str
    gender: str
    espeak_lang: str
    description: str

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "label": self.label,
            "accent": self.accent,
            "gender": self.gender,
            "description": self.description,
        }


APPROVED_VOICES: tuple[VoiceProfile, ...] = (
    VoiceProfile(
        id="bf_emma",
        label="Emma (British / Neutral)",
        accent="en-gb",
        gender="female",
        espeak_lang="en-gb",
        description="Clear, warm instructor voice well suited for Indian and global English.",
    ),
    VoiceProfile(
        id="bm_george",
        label="George (British / Neutral)",
        accent="en-gb",
        gender="male",
        espeak_lang="en-gb",
        description="Calm, authoritative male narrator for tactical breakdowns.",
    ),
    VoiceProfile(
        id="bf_isabella",
        label="Isabella (British / Neutral)",
        accent="en-gb",
        gender="female",
        espeak_lang="en-gb",
        description="Articulate, steady coaching cadence for technical lessons.",
    ),
    VoiceProfile(
        id="hf_alpha",
        label="Ananya (South Asian English)",
        accent="en-in",
        gender="female",
        espeak_lang="en-gb",
        description="South Asian female timbre tailored for Indian esports learners.",
    ),
    VoiceProfile(
        id="hm_omega",
        label="Arjun (South Asian English)",
        accent="en-in",
        gender="male",
        espeak_lang="en-gb",
        description="South Asian male timbre for Indian gaming and coaching courses.",
    ),
    VoiceProfile(
        id="af_heart",
        label="Heart (US English)",
        accent="en-us",
        gender="female",
        espeak_lang="en-us",
        description="Expressive, natural American English flagship Kokoro voice.",
    ),
    VoiceProfile(
        id="af_bella",
        label="Bella (US English)",
        accent="en-us",
        gender="female",
        espeak_lang="en-us",
        description="Bright, energetic American English narrator.",
    ),
    VoiceProfile(
        id="am_michael",
        label="Michael (US English)",
        accent="en-us",
        gender="male",
        espeak_lang="en-us",
        description="Steady American English technical instructor voice.",
    ),
)

APPROVED_VOICE_MAP: dict[str, VoiceProfile] = {v.id: v for v in APPROVED_VOICES}
DEFAULT_VOICE_ID = "bf_emma"


class TtsSynthesisError(RuntimeError):
    """Raised when mandatory neural TTS synthesis fails (never silently replaced)."""


@dataclass(frozen=True, slots=True)
class SynthesizedAudio:
    """48 kHz mono 16-bit PCM narration result with exact speech timing."""

    pcm_bytes: bytes
    sample_rate: int
    duration_s: float
    provider: str
    voice: str
    chunks_count: int


class TtsProvider(Protocol):
    name: str
    lexicon_style: TtsStyle

    def synthesize_text(
        self,
        text: str,
        *,
        voice: str = DEFAULT_VOICE_ID,
        speed: float = 1.0,
        lexicon: Mapping[str, str] | None = None,
    ) -> SynthesizedAudio: ...


def list_approved_voices() -> list[dict[str, str]]:
    """Return the approved voice catalog for API responses and Video Workspace UI."""
    return [v.as_dict() for v in APPROVED_VOICES]


def resolve_voice_profile(voice: str | None) -> VoiceProfile:
    """Validate and resolve a requested voice ID against the approved catalog."""
    key = (voice or DEFAULT_VOICE_ID).strip()
    profile = APPROVED_VOICE_MAP.get(key)
    if profile is None:
        allowed = ", ".join(v.id for v in APPROVED_VOICES)
        raise ValueError(f"Unsupported voice {key!r}. Approved voices: {allowed}")
    return profile


def apply_game_lexicon(
    text: str,
    lexicon: Mapping[str, str] | None,
    *,
    style: TtsStyle = "kokoro",
) -> tuple[str, list[str]]:
    """Apply game-pack IPA pronunciation hints while keeping display text untouched."""
    if not lexicon or not text.strip():
        return text, []
    entries = sorted(lexicon.items(), key=lambda item: (-len(item[0]), item[0].lower()))
    lookup = {term.casefold(): (term, ipa) for term, ipa in entries if term.strip()}
    parts: list[str] = []
    for term, _ipa in entries:
        if not term.strip():
            continue
        escaped = re.escape(term)
        left = r"(?<!\w)" if re.match(r"^\w", term) else ""
        right = r"(?!\w)" if re.search(r"\w$", term) else ""
        parts.append(f"{left}{escaped}{right}")
    if not parts:
        return text, []
    pattern = re.compile("|".join(parts), flags=re.IGNORECASE)
    applied: list[str] = []

    def _sub(match: re.Match[str]) -> str:
        raw = match.group(0)
        canonical, ipa = lookup[raw.casefold()]
        applied.append(canonical)
        if style == "piper":
            return f"[[ {ipa} ]]"
        return f"[{raw}](/{ipa}/)"

    spoken = pattern.sub(_sub, text)
    return spoken, list(dict.fromkeys(applied))


_LEXICON_TOKEN_RE = re.compile(r"\[[^\]]+\]\(/([^/]+)/\)")
_PUNCT_SPLIT_RE = re.compile(r"([,;:.!?—…])")


def normalize_text_for_tts(text: str) -> str:
    """Expand technical patch numbers, durations, and esports notation for clear speech.

    Preserves `[term](/IPA/)` overrides verbatim.
    """
    parts = re.split(r"(\[[^\]]+\]\(/[^/]+/\))", text)
    out: list[str] = []
    for part in parts:
        if _LEXICON_TOKEN_RE.fullmatch(part):
            out.append(part)
            continue
        s = part
        # Patch versions like v4.7.0 -> version 4 point 7 point 0
        s = re.sub(
            r"\bv(\d+)\.(\d+)(?:\.(\d+))?\b",
            lambda m: (
                f"version {m.group(1)} point {m.group(2)}"
                + (f" point {m.group(3)}" if m.group(3) is not None else "")
            ),
            s,
            flags=re.IGNORECASE,
        )
        # Match formats like 4v4, 3v3, 5v5, 1v1 -> 4 versus 4
        s = re.sub(r"\b(\d)v(\d)\b", r"\1 versus \2", s, flags=re.IGNORECASE)
        # Video/audio units: 1080p, 48kHz, 30fps, 60fps
        s = re.sub(r"\b(\d{3,4})p\b", r"\1 p", s)
        s = re.sub(r"\b(\d+)\s*kHz\b", r"\1 kilohertz", s, flags=re.IGNORECASE)
        s = re.sub(r"\b(\d+)\s*fps\b", r"\1 frames per second", s, flags=re.IGNORECASE)
        # Short durations like "8s to 6s" -> "8 seconds to 6 seconds"
        s = re.sub(r"\b(\d+(?:\.\d+)?)s\b", r"\1 seconds", s)
        # Percent sign -> percent
        s = re.sub(r"(\d)\s*%", r"\1 percent", s)
        # Numeric en-dash ranges like "3-5 minutes" -> "3 to 5 minutes"
        s = re.sub(r"(\d)\s*\u2013\s*(\d)", r"\1 to \2", s)
        # Em/en dashes used as clause pauses
        s = s.replace("—", ", ").replace("\u2013", ", ")
        out.append(s)
    return "".join(out)


def _normalize_ipa_to_kokoro(ipa: str) -> str:
    """Translate espeak-ng / standard IPA output into Kokoro-82M's 114-token IPA alphabet."""
    s = ipa.replace("\u200d", "").replace("\u200c", "").replace("\u0361", "").replace("\u035c", "")
    # Affricates and single-char Kokoro symbols.
    replacements = (
        ("dʒ", "ʤ"),
        ("tʃ", "ʧ"),
        ("dʑ", "ʥ"),
        ("tɕ", "ʨ"),
        ("dz", "ʣ"),
        ("ts", "ʦ"),
        ("ɡ", "ɡ"),
        ("g", "ɡ"),
        ("r", "ɹ"),
        ("ɝ", "ɜː"),
        ("ɫ", "l"),
        ("ˌ", "ˌ"),
        ("ˈ", "ˈ"),
        ("ː", "ː"),
    )
    for src, dst in replacements:
        s = s.replace(src, dst)
    # Keep only tokens present in Kokoro's vocabulary and collapse extra whitespace.
    filtered = "".join(ch for ch in s if ch in KOKORO_VOCAB)
    return re.sub(r"\s+", " ", filtered).strip()


def _run_espeak_ipa(text: str, *, espeak_lang: str, timeout_s: float) -> str:
    espeak = shutil.which("espeak-ng")
    if not espeak:
        raise TtsSynthesisError(
            "espeak-ng binary is required for Kokoro-82M IPA phonemization "
            "but was not found on PATH"
        )
    clean = " ".join(text.split()).strip()
    if not clean:
        return ""
    try:
        res = subprocess.run(  # noqa: S603
            [espeak, "--ipa", "-q", "-v", espeak_lang, "--", clean],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise TtsSynthesisError(
            f"espeak-ng phonemization timed out after {timeout_s:.1f}s"
        ) from exc
    except OSError as exc:
        raise TtsSynthesisError(f"Failed executing espeak-ng: {exc}") from exc
    if res.returncode != 0:
        raise TtsSynthesisError(
            f"espeak-ng phonemization failed ({res.returncode}): {res.stderr.strip()[:500]}"
        )
    # espeak-ng splits clauses onto multiple lines; join with single space.
    return " ".join(line.strip() for line in res.stdout.splitlines() if line.strip())


def phonemize_for_kokoro(
    spoken_text: str,
    *,
    espeak_lang: str = "en-gb",
    timeout_s: float = 15.0,
) -> str:
    """Convert `[term](/IPA/)` lexicon text into punctuation-preserving Kokoro IPA."""
    normalized = normalize_text_for_tts(spoken_text)
    if not normalized.strip():
        return ""

    pieces: list[str] = []
    pos = 0
    for match in _LEXICON_TOKEN_RE.finditer(normalized):
        if match.start() > pos:
            span = normalized[pos : match.start()]
            pieces.append(_phonemize_plain_span(span, espeak_lang, timeout_s))
        # Splice game-pack IPA verbatim!
        lex_ipa = _normalize_ipa_to_kokoro(match.group(1))
        if lex_ipa:
            pieces.append(lex_ipa)
        pos = match.end()
    if pos < len(normalized):
        pieces.append(_phonemize_plain_span(normalized[pos:], espeak_lang, timeout_s))

    combined = " ".join(p for p in pieces if p).strip()
    # Tighten space before punctuation marks for natural Kokoro phrasing.
    combined = re.sub(r"\s+([,;:.!?—…])", r"\1", combined)
    return re.sub(r"\s+", " ", combined).strip()


def _phonemize_plain_span(span: str, espeak_lang: str, timeout_s: float) -> str:
    if not span.strip():
        return ""
    tokens = _PUNCT_SPLIT_RE.split(span)
    out: list[str] = []
    for tok in tokens:
        if not tok.strip():
            continue
        if _PUNCT_SPLIT_RE.fullmatch(tok):
            out.append(tok)
        else:
            ipa = _run_espeak_ipa(tok, espeak_lang=espeak_lang, timeout_s=timeout_s)
            norm = _normalize_ipa_to_kokoro(ipa)
            if norm:
                out.append(norm)
    return " ".join(out)


def encode_kokoro_tokens(phonemes: str) -> list[int]:
    """Encode a Kokoro IPA string into integer token IDs (excluding start/end 0 pads)."""
    return [KOKORO_VOCAB[ch] for ch in phonemes if ch in KOKORO_VOCAB]


def chunk_text_for_tts(text: str, *, max_chars: int = 340) -> list[tuple[str, int]]:
    """Split arbitrary lesson text into ordered sentence chunks with natural pause timings.

    Returns list of ``(chunk_text, pause_after_ms)`` preserving paragraph structure.
    """
    chunks: list[tuple[str, int]] = []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    for p_idx, para in enumerate(paragraphs):
        sentences = split_into_sentences(para)
        for s_idx, sent in enumerate(sentences):
            is_last_in_para = s_idx == len(sentences) - 1
            is_last_overall = p_idx == len(paragraphs) - 1 and is_last_in_para
            sub_chunks = _split_sentence_budget(sent, max_chars=max_chars)
            for c_idx, sub in enumerate(sub_chunks):
                is_last_sub = c_idx == len(sub_chunks) - 1
                if is_last_overall and is_last_sub:
                    pause_ms = 0
                elif is_last_in_para and is_last_sub:
                    pause_ms = 380
                elif is_last_sub:
                    pause_ms = 180
                else:
                    pause_ms = 90
                chunks.append((sub, pause_ms))
    return chunks


def _split_sentence_budget(sentence: str, *, max_chars: int) -> list[str]:
    clean = " ".join(sentence.split()).strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    clauses = re.split(r"(?<=[;:,—])\s+", clean)
    out: list[str] = []
    buf = ""
    for clause in clauses:
        cand = clause if not buf else f"{buf} {clause}"
        if len(cand) <= max_chars:
            buf = cand
            continue
        if buf:
            out.append(buf)
            buf = ""
        if len(clause) <= max_chars:
            buf = clause
        else:
            for word in clause.split():
                cand_w = word if not buf else f"{buf} {word}"
                if len(cand_w) <= max_chars:
                    buf = cand_w
                else:
                    if buf:
                        out.append(buf)
                    buf = word[:max_chars]
    if buf:
        out.append(buf)
    return out


def _split_phonemes_budget(phonemes: str, *, max_tokens: int = CHUNK_PHONEME_BUDGET) -> list[str]:
    """Ensure every Kokoro phoneme sequence fits safely within the 510-token window."""
    if len(encode_kokoro_tokens(phonemes)) <= max_tokens:
        return [phonemes]
    words = phonemes.split(" ")
    batches: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        w_len = len(encode_kokoro_tokens(w)) + (1 if cur else 0)
        if cur and cur_len + w_len > max_tokens:
            batches.append(" ".join(cur))
            cur = [w]
            cur_len = len(encode_kokoro_tokens(w))
        else:
            cur.append(w)
            cur_len += w_len
    if cur:
        batches.append(" ".join(cur))
    # Final hard clamp in case a single unbroken token exceeded max_tokens.
    safe: list[str] = []
    for b in batches:
        ids = encode_kokoro_tokens(b)
        if len(ids) <= max_tokens:
            safe.append(b)
        else:
            # Slice characters until token count <= max_tokens.
            buf_chars: list[str] = []
            for ch in b:
                if ch in KOKORO_VOCAB:
                    buf_chars.append(ch)
                    if len(buf_chars) >= max_tokens:
                        safe.append("".join(buf_chars))
                        buf_chars = []
            if buf_chars:
                safe.append("".join(buf_chars))
    return [s for s in safe if encode_kokoro_tokens(s)]


def _trim_speech_edges(
    audio: np.ndarray[Any, Any],
    sample_rate: int,
    *,
    threshold: float = 0.008,
    pad_s: float = 0.025,
) -> np.ndarray[Any, Any]:
    """Trim dead leading/trailing silence while preserving a clean 25 ms breath margin."""
    if audio.size == 0:
        return audio
    above = np.flatnonzero(np.abs(audio) >= threshold)
    if above.size == 0:
        return audio
    pad = int(pad_s * sample_rate)
    start = max(0, int(above[0]) - pad)
    end = min(audio.size, int(above[-1]) + pad)
    return audio[start:end]


def _resample_float_to_pcm16(
    audio: np.ndarray[Any, Any],
    src_rate: int,
    dst_rate: int = SAMPLE_RATE,
) -> tuple[bytes, float]:
    """Resample float32 mono waveform to 48 kHz int16 mono PCM with cosine edge fades."""
    if audio.size == 0:
        return b"", 0.0
    mono = np.asarray(audio, dtype=np.float64).reshape(-1)
    mono = _trim_speech_edges(mono, src_rate)
    if mono.size == 0:
        return b"", 0.0

    # Peak safety before resampling so strong transients never clip int16.
    peak = float(np.max(np.abs(mono)))
    if peak > 0.95:
        mono = mono * (0.95 / peak)

    if src_rate != dst_rate:
        dst_len = max(1, round(mono.size * (dst_rate / float(src_rate))))
        src_x = np.linspace(0.0, 1.0, mono.size, endpoint=True)
        dst_x = np.linspace(0.0, 1.0, dst_len, endpoint=True)
        resampled = np.interp(dst_x, src_x, mono)
    else:
        resampled = mono.copy()

    # Apply smooth 12 ms cosine fade-in / fade-out to prevent inter-segment clicks.
    fade = min(int(0.012 * dst_rate), resampled.size // 4)
    if fade > 1:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade))
        resampled[:fade] *= ramp
        resampled[-fade:] *= ramp[::-1]

    pcm16 = np.clip(np.round(resampled * 32767.0), -32767, 32767).astype(np.int16)
    return pcm16.tobytes(), pcm16.size / float(dst_rate)


def pcm16_to_wav_bytes(
    pcm_bytes: bytes,
    *,
    sample_rate: int = SAMPLE_RATE,
    channels: int = 1,
) -> bytes:
    """Wrap raw PCM16 frames in a valid RIFF/WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def resolve_kokoro_model_dir(configured_dir: str | None = None) -> Path | None:
    """Locate the Kokoro-82M ONNX model directory across env var, repo cache, and container path.

    If ``configured_dir`` or ``ONEBE_TTS_MODEL_DIR``/``KOKORO_MODEL_DIR`` is explicitly set,
    only that directory is checked (never silently falling back to an unrelated directory).
    """
    explicit = (
        configured_dir
        or os.environ.get("ONEBE_TTS_MODEL_DIR")
        or os.environ.get("KOKORO_MODEL_DIR")
    )
    if explicit:
        cand = Path(explicit)
        if cand.is_dir() and (cand / "voices-v1.0.bin").is_file():
            for name in ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx", "kokoro-v1.0.int8.onnx"):
                if (cand / name).is_file():
                    return cand
        return None

    repo_root = Path(__file__).resolve().parents[4]
    candidates = [
        Path.cwd() / ".data" / "models" / "kokoro",
        repo_root / ".data" / "models" / "kokoro",
        Path("/app/models/kokoro"),
        Path("/models/kokoro"),
    ]
    for cand in candidates:
        if cand.is_dir() and (cand / "voices-v1.0.bin").is_file():
            for name in ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx", "kokoro-v1.0.int8.onnx"):
                if (cand / name).is_file():
                    return cand
    return None


def _find_onnx_model_file(model_dir: Path) -> Path:
    for name in ("kokoro-v1.0.onnx", "kokoro-v1.0.fp16.onnx", "kokoro-v1.0.int8.onnx"):
        candidate = model_dir / name
        if candidate.is_file():
            return candidate
    raise TtsSynthesisError(
        f"Kokoro-82M ONNX model file not found in {model_dir}. "
        "Run `python3 scripts/download_kokoro_models.py` to populate the local cache."
    )


class KokoroOnnxTtsProvider:
    """Production self-hosted Kokoro-82M ONNX neural TTS provider (CPU-only, Apache-2.0 weights)."""

    name: str = "kokoro"
    lexicon_style: TtsStyle = "kokoro"

    def __init__(
        self,
        *,
        model_dir: Path | str | None = None,
        timeout_seconds: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        self._configured_dir = str(model_dir) if model_dir is not None else None
        self._timeout_s = float(timeout_seconds)
        self._max_retries = max(0, int(max_retries))
        self._lock = threading.Lock()
        self._session: Any | None = None
        self._voices: dict[str, np.ndarray[Any, Any]] | None = None
        self._tokens_input_name: str = "tokens"
        self._model_path: Path | None = None

    @property
    def is_ready(self) -> bool:
        return resolve_kokoro_model_dir(self._configured_dir) is not None and bool(
            shutil.which("espeak-ng")
        )

    def _ensure_loaded(self) -> tuple[Any, dict[str, np.ndarray[Any, Any]], str]:
        with self._lock:
            if self._session is not None and self._voices is not None:
                return self._session, self._voices, self._tokens_input_name

            model_dir = resolve_kokoro_model_dir(self._configured_dir)
            if model_dir is None:
                raise TtsSynthesisError(
                    "Kokoro-82M ONNX weights are not installed. "
                    "Run `python3 scripts/download_kokoro_models.py` or set ONEBE_TTS_MODEL_DIR."
                )
            onnx_path = _find_onnx_model_file(model_dir)
            voices_path = model_dir / "voices-v1.0.bin"
            if not voices_path.is_file():
                raise TtsSynthesisError(f"Kokoro voices bundle missing: {voices_path}")

            try:
                import onnxruntime as ort
            except ImportError as exc:
                raise TtsSynthesisError(
                    "onnxruntime is required for Kokoro-82M TTS but is not installed"
                ) from exc

            sess_opts = ort.SessionOptions()
            sess_opts.intra_op_num_threads = max(1, min(4, os.cpu_count() or 2))
            sess_opts.inter_op_num_threads = 1
            session = ort.InferenceSession(
                str(onnx_path),
                sess_options=sess_opts,
                providers=["CPUExecutionProvider"],
            )
            input_names = [inp.name for inp in session.get_inputs()]
            tokens_name = "input_ids" if "input_ids" in input_names else "tokens"

            raw_voices = np.load(str(voices_path))
            voices_map: dict[str, np.ndarray[Any, Any]] = {
                str(k): np.asarray(raw_voices[k], dtype=np.float32) for k in raw_voices.files
            }
            raw_voices.close()

            self._session = session
            self._voices = voices_map
            self._tokens_input_name = tokens_name
            self._model_path = onnx_path
            return session, voices_map, tokens_name

    def _infer_phonemes(
        self,
        phonemes: str,
        *,
        voice_id: str,
        speed: float,
    ) -> np.ndarray[Any, Any]:
        session, voices_map, tokens_name = self._ensure_loaded()
        voice_table = voices_map.get(voice_id)
        if voice_table is None:
            raise TtsSynthesisError(f"Voice {voice_id!r} not present in Kokoro voices-v1.0.bin")

        token_ids = encode_kokoro_tokens(phonemes)
        if not token_ids:
            raise TtsSynthesisError("Phonemization produced zero valid Kokoro tokens")
        if len(token_ids) > MAX_KOKORO_TOKENS:
            token_ids = token_ids[:MAX_KOKORO_TOKENS]

        style_idx = min(len(token_ids), voice_table.shape[0] - 1)
        style_vec = np.asarray(voice_table[style_idx], dtype=np.float32).reshape(1, 256)
        tokens_arr = np.asarray([[0, *token_ids, 0]], dtype=np.int64)
        speed_arr = np.asarray([max(0.5, min(2.0, float(speed)))], dtype=np.float32)

        outputs = session.run(
            None,
            {
                tokens_name: tokens_arr,
                "style": style_vec,
                "speed": speed_arr,
            },
        )
        if not outputs:
            raise TtsSynthesisError("Kokoro ONNX inference returned empty output list")
        waveform = np.asarray(outputs[0], dtype=np.float32).reshape(-1)
        if waveform.size == 0:
            raise TtsSynthesisError("Kokoro ONNX inference produced 0 audio samples")
        rms = float(np.sqrt(np.mean(waveform.astype(np.float64) ** 2)))
        if not math.isfinite(rms) or rms < 1e-4:
            raise TtsSynthesisError(
                f"Kokoro ONNX inference produced silent or non-finite audio (rms={rms})"
            )
        return waveform

    def synthesize_text(
        self,
        text: str,
        *,
        voice: str = DEFAULT_VOICE_ID,
        speed: float = 1.0,
        lexicon: Mapping[str, str] | None = None,
    ) -> SynthesizedAudio:
        """Synthesize full text with chunking, lexicon overrides, retries, and strict errors."""
        profile = resolve_voice_profile(voice)
        clamped_speed = max(0.75, min(1.35, float(speed)))
        clean = text.strip()
        if not clean:
            raise TtsSynthesisError("Cannot synthesize empty narration text")

        chunks = chunk_text_for_tts(clean)
        if not chunks:
            raise TtsSynthesisError("Narration text contained no speakable sentences")

        pcm_parts: list[bytes] = []
        total_dur_s = 0.0
        total_inferred = 0
        started = time.monotonic()

        for chunk_text, pause_ms in chunks:
            if time.monotonic() - started > self._timeout_s:
                raise TtsSynthesisError(
                    f"Kokoro TTS exceeded timeout of {self._timeout_s:.1f}s during lesson narration"
                )
            spoken_chunk, _ = apply_game_lexicon(chunk_text, lexicon, style="kokoro")
            phonemes = phonemize_for_kokoro(
                spoken_chunk,
                espeak_lang=profile.espeak_lang,
                timeout_s=min(20.0, self._timeout_s),
            )
            if not phonemes:
                continue
            for sub_phonemes in _split_phonemes_budget(phonemes):
                waveform = self._infer_with_retries(
                    sub_phonemes,
                    voice_id=profile.id,
                    speed=clamped_speed,
                    deadline=started + self._timeout_s,
                )
                pcm, dur_s = _resample_float_to_pcm16(waveform, KOKORO_NATIVE_RATE, SAMPLE_RATE)
                if not pcm or dur_s <= 0.0:
                    raise TtsSynthesisError("Kokoro audio resampling produced empty PCM")
                pcm_parts.append(pcm)
                total_dur_s += dur_s
                total_inferred += 1

            if pause_ms > 0 and pcm_parts:
                pause_samples = round((pause_ms / 1000.0) * SAMPLE_RATE)
                pcm_parts.append(b"\x00\x00" * pause_samples)
                total_dur_s += pause_samples / float(SAMPLE_RATE)

        if not pcm_parts or total_dur_s <= 0.0:
            raise TtsSynthesisError("Kokoro TTS produced no audible narration segments")

        return SynthesizedAudio(
            pcm_bytes=b"".join(pcm_parts),
            sample_rate=SAMPLE_RATE,
            duration_s=round(total_dur_s, 4),
            provider=self.name,
            voice=profile.id,
            chunks_count=total_inferred,
        )

    def _infer_with_retries(
        self,
        phonemes: str,
        *,
        voice_id: str,
        speed: float,
        deadline: float,
    ) -> np.ndarray[Any, Any]:
        last_err: Exception | None = None
        for attempt in range(self._max_retries + 1):
            if time.monotonic() > deadline:
                raise TtsSynthesisError(
                    f"Kokoro TTS exceeded deadline ({self._timeout_s:.1f}s) "
                    f"on attempt {attempt + 1}"
                )
            try:
                return self._infer_phonemes(phonemes, voice_id=voice_id, speed=speed)
            except TtsSynthesisError as exc:
                last_err = exc
                # Permanent config errors should not waste retry cycles.
                msg = str(exc)
                if "not installed" in msg or "not present" in msg or "not found" in msg:
                    raise
                if attempt < self._max_retries:
                    time.sleep(0.15 * (attempt + 1))
            except Exception as exc:
                last_err = exc
                if attempt < self._max_retries:
                    time.sleep(0.15 * (attempt + 1))
        raise TtsSynthesisError(
            f"Kokoro TTS failed after {self._max_retries + 1} attempts: {last_err}"
        ) from last_err


class PiperTtsProvider:
    """Fallback Piper CLI subprocess provider (`OHF-Voice/piper1-gpl`, ADR 0006)."""

    name: str = "piper"
    lexicon_style: TtsStyle = "piper"

    def __init__(
        self,
        *,
        cli_bin: str | None = None,
        model_path: Path | str | None = None,
        timeout_seconds: float = 60.0,
    ) -> None:
        self.cli_bin = cli_bin or os.environ.get("PIPER_TTS_BIN", "piper")
        env_model = os.environ.get("PIPER_MODEL_PATH")
        self.model_path = (
            Path(model_path) if model_path is not None else (Path(env_model) if env_model else None)
        )
        self._timeout_s = float(timeout_seconds)

    @property
    def is_ready(self) -> bool:
        return bool(shutil.which(self.cli_bin) and self.model_path and self.model_path.is_file())

    def synthesize_text(
        self,
        text: str,
        *,
        voice: str = DEFAULT_VOICE_ID,
        speed: float = 1.0,
        lexicon: Mapping[str, str] | None = None,
    ) -> SynthesizedAudio:
        exe = shutil.which(self.cli_bin)
        if not exe or not self.model_path or not self.model_path.is_file():
            raise TtsSynthesisError(
                "Piper binary or voice ONNX model is not configured "
                "(set PIPER_TTS_BIN and PIPER_MODEL_PATH)."
            )
        spoken, _ = apply_game_lexicon(text, lexicon, style="piper")
        length_scale = max(0.5, min(2.0, 1.0 / max(0.5, float(speed))))
        try:
            res = subprocess.run(  # noqa: S603
                [
                    exe,
                    "--model",
                    str(self.model_path),
                    "--length_scale",
                    f"{length_scale:.3f}",
                    "--output-raw",
                ],
                input=spoken.encode("utf-8"),
                capture_output=True,
                timeout=self._timeout_s,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError) as exc:
            raise TtsSynthesisError(f"Piper CLI execution failed: {exc}") from exc
        if res.returncode != 0 or len(res.stdout) < 2:
            err_tail = res.stderr.decode("utf-8", "ignore")[-500:]
            raise TtsSynthesisError(f"Piper CLI failed ({res.returncode}): {err_tail}")
        even_len = len(res.stdout) - (len(res.stdout) % 2)
        raw = np.frombuffer(res.stdout[:even_len], dtype=np.int16).astype(np.float64) / 32768.0
        pcm, dur_s = _resample_float_to_pcm16(raw, 22_050, SAMPLE_RATE)
        if not pcm or dur_s <= 0.0:
            raise TtsSynthesisError("Piper CLI produced empty or silent audio")
        return SynthesizedAudio(
            pcm_bytes=pcm,
            sample_rate=SAMPLE_RATE,
            duration_s=round(dur_s, 4),
            provider=self.name,
            voice=voice,
            chunks_count=1,
        )


class FakeTtsProvider:
    """Deterministic in-process test double (ONEBE_ENV=test only; never deployed or fallback)."""

    name: str = "fake"
    lexicon_style: TtsStyle = "kokoro"

    def synthesize_text(
        self,
        text: str,
        *,
        voice: str = DEFAULT_VOICE_ID,
        speed: float = 1.0,
        lexicon: Mapping[str, str] | None = None,
    ) -> SynthesizedAudio:
        profile = resolve_voice_profile(voice)
        clamped_speed = max(0.75, min(1.35, float(speed)))
        spoken, _ = apply_game_lexicon(text, lexicon, style="kokoro")
        words = max(1, len(text.split()))
        raw_s = max(0.65, min(14.0, (words / 2.6 + 0.25) / clamped_speed))
        total_samples = max(1, round(raw_s * SAMPLE_RATE))

        # Generate multi-formant modulated vowel/consonant test waveform for deterministic CI tests.
        digest = hashlib.sha256(f"{profile.id}:{spoken}".encode()).digest()
        f0 = 140.0 + (int.from_bytes(digest[:2], "big") % 70)
        f1 = 580.0 + (digest[2] % 220)
        f2 = 1650.0 + (digest[3] % 480)
        syllable_hz = 3.4 + (digest[4] % 4) * 0.4

        t = np.arange(total_samples, dtype=np.float64) / float(SAMPLE_RATE)
        cadence = 0.25 + 0.75 * np.maximum(0.0, np.sin(2.0 * math.pi * syllable_hz * t))
        # Modulate high-frequency consonant bursts so test audio has speech-band energy.
        consonant_gate = (np.sin(2.0 * math.pi * (syllable_hz * 1.7) * t) > 0.72).astype(np.float64)
        rng = np.random.default_rng(int.from_bytes(digest[:4], "big"))
        fricative = rng.normal(0.0, 0.14, size=total_samples) * consonant_gate
        signal = (
            0.35 * np.sin(2.0 * math.pi * f0 * t)
            + 0.32 * np.sin(2.0 * math.pi * f1 * t)
            + 0.20 * np.sin(2.0 * math.pi * f2 * t)
            + fricative
        ) * cadence

        fade = min(int(0.015 * SAMPLE_RATE), total_samples // 4)
        if fade > 1:
            ramp = np.linspace(0.0, 1.0, fade)
            signal[:fade] *= ramp
            signal[-fade:] *= ramp[::-1]

        pcm16 = np.clip(np.round(signal * 14000.0), -32767, 32767).astype(np.int16)
        return SynthesizedAudio(
            pcm_bytes=pcm16.tobytes(),
            sample_rate=SAMPLE_RATE,
            duration_s=round(total_samples / float(SAMPLE_RATE), 4),
            provider=self.name,
            voice=profile.id,
            chunks_count=max(1, len(chunk_text_for_tts(text))),
        )


def build_tts_provider(settings: Settings) -> TtsProvider:
    """Construct the configured process TTS provider from runtime settings."""
    kind = settings.effective_tts_provider
    if kind is TtsProviderKind.KOKORO:
        return KokoroOnnxTtsProvider(
            model_dir=settings.tts_model_dir,
            timeout_seconds=settings.tts_timeout_seconds,
            max_retries=settings.tts_max_retries,
        )
    if kind is TtsProviderKind.PIPER:
        return PiperTtsProvider(timeout_seconds=settings.tts_timeout_seconds)
    return FakeTtsProvider()
