from __future__ import annotations

from pathlib import Path

import pytest

from onebe_media.samples import prepare_stills_dir


def test_stills_dir_keeps_nothing_but_replaces_only_its_own_stills(tmp_path: Path) -> None:
    stills = tmp_path / "samples"
    stills.mkdir()
    for name in ("slide-01.png", "video-03-diagram.png", "handout-page-1.png"):
        (stills / name).write_bytes(b"old")
    prepare_stills_dir(stills)
    assert list(stills.iterdir()) == []


def test_stills_dir_refuses_a_directory_with_other_files(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("keep me", encoding="utf-8")
    (tmp_path / "slide-01.png").write_bytes(b"old")
    with pytest.raises(ValueError, match="did not write"):
        prepare_stills_dir(tmp_path)
    assert (tmp_path / "README.md").read_text(encoding="utf-8") == "keep me"
    assert (tmp_path / "slide-01.png").exists()  # nothing deleted


def test_stills_dir_refuses_a_file_and_creates_a_missing_dir(tmp_path: Path) -> None:
    target = tmp_path / "file.png"
    target.write_bytes(b"x")
    with pytest.raises(ValueError, match="not a directory"):
        prepare_stills_dir(target)
    prepare_stills_dir(tmp_path / "new" / "samples")
    assert (tmp_path / "new" / "samples").is_dir()
