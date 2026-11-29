"""Tests for the image-corruption detector — synthetic defects, no images needed."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.etl import image_checks as ic  # noqa: E402


def _scene(path: Path, seed: int = 0, size=(320, 180), flat: bool = False) -> Path:
    """A noisy 'road scene' — enough texture that a flat band stands out."""
    rng = np.random.default_rng(seed)
    if flat:
        arr = np.full((size[1], size[0]), 128, dtype=np.uint8)
    else:
        y, x = np.mgrid[0:size[1], 0:size[0]]
        arr = (90 + 40 * np.sin(x / 23) + 30 * np.cos(y / 17)
               + rng.normal(0, 8, size=(size[1], size[0]))).clip(0, 255).astype(np.uint8)
    Image.fromarray(arr).save(path, quality=92)
    return path


@pytest.fixture
def scene(tmp_path):
    return _scene(tmp_path / "clean.jpg")


def test_clean_frame_passes(scene):
    chk = ic.check_file(scene)
    assert chk.ok is True and chk.error is None
    assert chk.suspect is False
    assert chk.width == 320 and chk.height == 180
    assert chk.flat is False


def test_truncated_jpeg_is_caught(tmp_path, scene):
    data = scene.read_bytes()
    cut = tmp_path / "truncated.jpg"
    cut.write_bytes(data[: len(data) // 2])
    chk = ic.check_file(cut)
    assert chk.ok is False
    assert chk.suspect is True
    assert chk.error


def test_missing_end_marker_is_caught(tmp_path, scene):
    data = scene.read_bytes()
    no_eoi = tmp_path / "no_eoi.jpg"
    no_eoi.write_bytes(data[:-2])                 # valid image data, FF D9 chopped off
    assert ic.has_eoi_marker(scene) is True
    assert ic.has_eoi_marker(no_eoi) is False     # the marker check catches it on its own
    chk = ic.check_file(no_eoi)                    # ... and so does the decoder, earlier
    assert chk.ok is False and chk.suspect is True
    assert "truncated" in (chk.error or "").lower() or "FFD9" in (chk.error or "")


def test_non_image_file_is_caught(tmp_path):
    p = tmp_path / "not_an_image.jpg"
    p.write_bytes(b"<html>404 Not Found</html>")
    chk = ic.check_file(p)
    assert chk.ok is False and chk.suspect is True


def test_missing_file_is_reported_not_raised(tmp_path):
    chk = ic.check_file(tmp_path / "gone.jpg")
    assert chk.ok is False and "stat failed" in (chk.error or "")


def test_flat_frame_is_detected(tmp_path):
    p = _scene(tmp_path / "flat.jpg", flat=True)
    chk = ic.check_file(p)
    assert chk.ok is True
    assert chk.flat is True and chk.suspect is True   # the 504 blank frames
    assert chk.std is not None and chk.std < 1


def test_grey_band_is_detected_as_a_row_jump(tmp_path, scene):
    clean = ic.check_file(scene)
    with Image.open(scene) as im:
        arr = np.asarray(im.convert("L")).copy()
    arr[80:120, :] = 0                            # the classic half-frame tear / grey band
    band = tmp_path / "band.jpg"
    Image.fromarray(arr).save(band, quality=92)

    chk = ic.check_file(band)
    assert chk.ok is True                        # decodes perfectly: this is the 157-frame case
    assert chk.row_jump > ic.ROW_JUMP_SUSPECT
    assert chk.row_jump > clean.row_jump
    assert chk.suspect is True


def test_block_seam_ratio_is_near_one_on_a_clean_frame(scene):
    chk = ic.check_file(scene)
    assert 0.7 < chk.block_seam < 1.5            # no 8x8 blocking artefacts to speak of


def test_scan_returns_one_row_per_file(tmp_path):
    _scene(tmp_path / "a.jpg", seed=1)
    _scene(tmp_path / "b.jpg", seed=2)
    (tmp_path / "bad.jpg").write_bytes(b"nope")
    df = ic.scan(tmp_path)
    assert len(df) == 3
    assert set(df.columns) >= {"image_path", "ok", "suspect", "block_seam", "row_jump"}
    assert int(df["suspect"].sum()) == 1
    assert int((~df["ok"]).sum()) == 1


def test_temporal_outliers_finds_the_frame_that_does_not_fit(tmp_path):
    for k in range(4):
        _scene(tmp_path / f"f{k}.jpg", seed=k)
    with Image.open(tmp_path / "f0.jpg") as im:
        arr = np.asarray(im.convert("L")).copy()
    arr[:, :] = 0                                  # a black frame among textured ones
    Image.fromarray(arr).save(tmp_path / "odd.jpg", quality=92)

    out = ic.temporal_outliers(tmp_path).set_index("image_path")
    assert len(out) == 5
    odd = out.loc[str(tmp_path.as_posix() + "/odd.jpg"), "scene_deviation"]
    others = out.drop(index=str(tmp_path.as_posix() + "/odd.jpg"))["scene_deviation"]
    assert odd > others.max()
