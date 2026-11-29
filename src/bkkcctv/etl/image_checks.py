"""ตรวจว่าภาพเสียแบบ "มองเห็นได้" หรือไม่ (detect visually corrupt frames).

Two failures look nothing alike and need different tools:

* **truncated / undecodable** — the JPEG is cut short: ``Image.open().load()`` raises
  ``OSError: image file is truncated``, or the file has no ``FFD9`` end marker. Pillow finds
  these with certainty and for free.
* **garbled** — a perfectly valid JPEG of the right size whose *content* is broken: a grey or
  green band where the encoder hiccuped, half a frame repeated, colour channels swapped. No
  decoder can call these errors (that is why 157 of them sit at 0.20-1.48x the camera's median
  file size — see ``reports/cleaning_audit.md``). They need image statistics.

This module implements the cheap, dependency-light half of the second case — the part that
works on fixed-camera CCTV without a model:

* ``block_seam``  – JPEG stores 8x8 blocks; a corrupted slice breaks the continuity between
  blocks, so the mean gradient *across* block edges jumps relative to the gradient inside them.
* ``row_jump``    – a band/tear produces one row (or column) whose mean is far from its
  neighbours: ``max |rowmean[i+1] - rowmean[i]|`` relative to the typical step.
* ``flat``        – the flat-scene frames (the 504 blank ones): almost no variance.
* ``saturated_fraction`` – the fraction of pixels pinned at 0 or 255 (dead sensor rows, blown
  highlights from a failed AGC).

Scores are **relative to the same camera on the same day**, not global: a night frame is dark
and low-contrast by nature, and would otherwise be flagged as broken. ``temporal_outliers``
does that comparison against the camera-day median frame, which is the most reliable signal for
a fixed camera (the scene is static, so anything that deviates in a large connected region is
either an object or a defect).

Validated against the 661 hand-labelled frames (``reports/image_check_benchmark.md``) — these
heuristics are the *candidate generator*; the label file stays the source of truth.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageFile, UnidentifiedImageError

ImageFile.LOAD_TRUNCATED_IMAGES = False      # let truncation raise instead of half-loading

# tuned on 4 images from this dataset + synthetic defects; documented in docs/data_engineering.md
FLAT_STD = 3.0            # greyscale std below this = flat scene
SEAM_SUSPECT = 1.60       # 8x8 block-edge gradient / interior gradient
ROW_JUMP_SUSPECT = 8.0    # worst row step / median row step


@dataclass
class FrameCheck:
    image_path: str
    ok: bool                 # decoded without error
    error: str | None = None
    width: int | None = None
    height: int | None = None
    bytes: int | None = None
    flat: bool | None = None
    std: float | None = None
    block_seam: float | None = None
    row_jump: float | None = None
    saturated_fraction: float | None = None

    @property
    def suspect(self) -> bool:
        """Content looks wrong even though the file is valid."""
        if not self.ok:
            return True
        return bool(self.flat
                    or (self.block_seam or 0) > SEAM_SUSPECT
                    or (self.row_jump or 0) > ROW_JUMP_SUSPECT)


def has_eoi_marker(path: Path | str) -> bool:
    """JPEG must end with ``FFD9``; anything else is a truncated download."""
    with open(path, "rb") as fh:
        fh.seek(-2, 2)
        return fh.read() == b"\xff\xd9"


def check_file(path: Path | str, compute_stats: bool = True) -> FrameCheck:
    path = Path(path)
    rel = path.as_posix()
    try:
        size = path.stat().st_size
    except OSError as exc:
        return FrameCheck(rel, ok=False, error=f"stat failed: {exc}")

    try:
        with Image.open(path) as probe:
            probe.verify()                       # structural check, cheap
        with Image.open(path) as im:
            im.load()                            # full decode
            arr = np.asarray(im.convert("L"), dtype=np.float32) if compute_stats else None
            width, height = im.size
    except UnidentifiedImageError:
        return FrameCheck(rel, ok=False, error="not an image", bytes=size)
    except (OSError, ValueError) as exc:         # truncated / bad huffman table / etc.
        return FrameCheck(rel, ok=False, error=str(exc)[:120], bytes=size)

    if not has_eoi_marker(path):
        return FrameCheck(rel, ok=False, error="no FFD9 end marker", bytes=size,
                          width=width, height=height)

    chk = FrameCheck(rel, ok=True, width=width, height=height, bytes=size)
    if arr is not None:
        chk.std = float(arr.std())
        chk.flat = chk.std < FLAT_STD
        chk.block_seam = block_seam_ratio(arr)
        chk.row_jump = row_jump_ratio(arr)
        chk.saturated_fraction = float(((arr <= 2) | (arr >= 253)).mean())
    return chk


def block_seam_ratio(gray: np.ndarray) -> float:
    """Mean gradient across 8-pixel block edges / mean gradient inside blocks (JPEG blocking)."""
    if gray.shape[1] < 24 or gray.shape[0] < 8:
        return float("nan")
    dx = np.abs(np.diff(gray, axis=1))
    boundary = dx[:, 7::8]                       # edges at x = 8, 16, 24 ...
    interior = np.delete(dx, np.s_[7::8], axis=1)
    denom = float(interior.mean()) or 1e-6
    return float(boundary.mean()) / denom


def row_jump_ratio(gray: np.ndarray) -> float:
    """Worst horizontal tear: biggest step between neighbouring row means / typical step."""
    rows = gray.mean(axis=1)
    steps = np.abs(np.diff(rows))
    if steps.size < 4:
        return float("nan")
    denom = float(np.median(steps)) or 1e-6
    return float(steps.max() / denom)


def scan(folder: Path | str, pattern: str = "*.jpg") -> pd.DataFrame:
    """Run ``check_file`` over a folder tree; returns one row per frame."""
    folder = Path(folder)
    files = sorted(folder.rglob(pattern))
    return pd.DataFrame([_row(p) for p in files])


def _row(path: Path) -> dict:
    chk = check_file(path)
    return chk.__dict__ | {"suspect": chk.suspect}


def temporal_outliers(folder: Path | str, pattern: str = "*.jpg", max_frames: int | None = None
                      ) -> pd.DataFrame:
    """Per frame: deviation from the *median frame of its camera-day*.

    A fixed camera sees the same scene all day, so the median over the day is the background.
    A corrupted slice deviates over a large area in a way that no vehicle would; a normal frame
    deviates only where something is actually moving. Needs the decoded frames, so it is a
    second pass — run it on the frame set of the camera-days that ``scan`` marked suspicious.
    """
    folder = Path(folder)
    files = sorted(folder.rglob(pattern))
    if max_frames:
        files = files[:max_frames]
    if not files:
        return pd.DataFrame()

    thumbs, kept = [], []
    for p in files:
        try:
            with Image.open(p) as im:
                thumbs.append(np.asarray(im.convert("L").resize((160, 90)), dtype=np.float32))
                kept.append(p)
        except (OSError, UnidentifiedImageError):
            continue
    stack = np.stack(thumbs)
    median = np.median(stack, axis=0)
    dev = np.abs(stack - median).mean(axis=(1, 2))
    return pd.DataFrame({"image_path": [p.as_posix() for p in kept], "scene_deviation": dev})
