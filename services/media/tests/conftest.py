from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image


@pytest.fixture(scope="session")
def placeholder_assets(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    """Flat PNGs standing in for the rendered logo and diagram, so slide and handout tests do
    not depend on Manim. The render tests cover the real images."""
    out = tmp_path_factory.mktemp("assets")
    paths = {}
    for name, size in {
        "lockup": (480, 96),
        "mark_white": (400, 380),
        "diagram": (1920, 1080),
    }.items():
        path = out / f"{name}.png"
        Image.new("RGBA", size, (128, 128, 128, 255)).save(path)
        paths[name] = path
    return paths
