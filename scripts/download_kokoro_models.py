#!/usr/bin/env python3
"""Download Kokoro-82M v1.0 ONNX weights into the gitignored local model cache.

Weights are Apache-2.0 (`hexgrad/Kokoro-82M` exported in `thewh1teagle/kokoro-onnx`
`model-files-v1.0`) and are NEVER committed to this public repository (B-002 / ADR 0006).

Usage:
    python3 scripts/download_kokoro_models.py [--variant fp32|int8|fp16] \\
        [--dest .data/models/kokoro]
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = ROOT / ".data" / "models" / "kokoro"

RELEASE_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
VARIANT_FILES: dict[str, str] = {
    "fp32": "kokoro-v1.0.onnx",
    "fp16": "kokoro-v1.0.fp16.onnx",
    "int8": "kokoro-v1.0.int8.onnx",
}
VOICES_FILE = "voices-v1.0.bin"
EXPECTED_SHA256: dict[str, str] = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify(path: Path, expected_name: str | None = None) -> str:
    digest = _sha256(path)
    expected = EXPECTED_SHA256.get(expected_name or path.name)
    if expected and digest != expected:
        raise RuntimeError(
            f"SHA-256 mismatch for {expected_name or path.name}: expected {expected}, got {digest}"
        )
    return digest


def _download(url: str, dest: Path) -> None:
    if dest.is_file() and dest.stat().st_size > 0:
        digest = _verify(dest)
        print(f"Already present: {dest} ({dest.stat().st_size:,} bytes, sha256={digest[:16]}...)")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not url.startswith("https://"):
        raise ValueError(f"Only https:// model URLs are permitted, got: {url}")
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"Downloading {url} -> {dest} ...")
    req = urllib.request.Request(  # noqa: S310
        url, headers={"User-Agent": "ONEBE-Kokoro-Downloader/1.0"}
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as out:  # noqa: S310
            while True:
                chunk = resp.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        digest = _verify(tmp, expected_name=dest.name)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    tmp.replace(dest)
    print(f"Saved {dest} ({dest.stat().st_size:,} bytes, sha256={digest})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--variant",
        choices=sorted(VARIANT_FILES),
        default="fp32",
        help="ONNX precision variant to download (default: fp32 for highest fidelity).",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=DEFAULT_DEST,
        help=f"Target directory (default: {DEFAULT_DEST}).",
    )
    args = parser.parse_args(argv)
    model_name = VARIANT_FILES[args.variant]
    _download(f"{RELEASE_BASE}/{model_name}", args.dest / model_name)
    _download(f"{RELEASE_BASE}/{VOICES_FILE}", args.dest / VOICES_FILE)
    print(f"\nKokoro-82M ONNX ready in {args.dest}")
    print(f"Set ONEBE_TTS_MODEL_DIR={args.dest} (or leave default .data/models/kokoro).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
