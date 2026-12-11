"""Locations of the shared design sources (tokens, palette, fonts, logo geometry)."""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path


@cache
def repo_root() -> Path:
    """The ONEBE repository root. ``ONEBE_REPO_ROOT`` overrides the search."""
    override = os.environ.get("ONEBE_REPO_ROOT")
    if override:
        return Path(override).resolve()
    for parent in Path(__file__).resolve().parents:
        if (parent / "design" / "tokens" / "tokens.json").is_file():
            return parent
    raise FileNotFoundError("design/tokens/tokens.json not found above onebe_media")


def design_dir() -> Path:
    return repo_root() / "design"


def tokens_path() -> Path:
    return design_dir() / "tokens" / "tokens.json"


def palette_path() -> Path:
    return design_dir() / "brand" / "palette.json"


def archivo_variable_ttf() -> Path:
    return design_dir() / "brand" / "fonts" / "archivo" / "Archivo[wdth,wght].ttf"


def logo_script() -> Path:
    return design_dir() / "brand" / "tools" / "build_logo.py"


def cache_dir() -> Path:
    """Generated, never committed (``build/`` is git-ignored). ``ONEBE_MEDIA_CACHE`` overrides."""
    override = os.environ.get("ONEBE_MEDIA_CACHE")
    path = Path(override) if override else Path(__file__).resolve().parents[2] / "build" / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path
