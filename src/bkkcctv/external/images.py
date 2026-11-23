"""จับคู่ภาพแต่ละภาพกับข้อมูลภายนอก.

ชื่อไฟล์ใน cctv_images.zip: ``<camera_id>/<camera_id>_<ชื่อจุด>_<รายละเอียด>_<YYYYMMDD>_<HHMMSS>.jpg``
ภาพที่ใหญ่ไม่ถึง ~2 KB เป็นภาพขาวล้วน (กล้องไม่ส่งภาพ) -> ``is_blank``
"""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

NAME_RE = re.compile(r"^(?P<camera_id>\d+)_.*_(?P<d>\d{8})_(?P<t>\d{6})\.jpg$")
BLANK_MAX_BYTES = 2000


def parse_name(filename: str) -> tuple[int, pd.Timestamp] | None:
    m = NAME_RE.match(Path(filename).name)
    if not m:
        return None
    ts = pd.to_datetime(m["d"] + m["t"], format="%Y%m%d%H%M%S")
    return int(m["camera_id"]), ts


def index_rows(items: list[tuple[str, int]]) -> pd.DataFrame:
    """``items`` = [(path relative to cctv_images/, size_bytes)]."""
    rows = []
    for rel, size in items:
        parsed = parse_name(rel)
        if parsed is None:
            continue
        cam, ts = parsed
        rows.append((cam, rel, ts, int(size)))
    df = pd.DataFrame(rows, columns=["camera_id", "image_path", "captured_at", "bytes"])
    df["is_blank"] = df["bytes"] < BLANK_MAX_BYTES
    return df.sort_values(["camera_id", "captured_at"]).reset_index(drop=True)


def index_folder(root: Path) -> pd.DataFrame:
    root = Path(root)
    items = [(p.relative_to(root).as_posix(), p.stat().st_size) for p in root.rglob("*.jpg")]
    return index_rows(items)


def link(images: pd.DataFrame, camera_hour: pd.DataFrame) -> pd.DataFrame:
    """ภาพ 1 แถว + ข้อมูลภายนอกของกล้องนั้นในชั่วโมงนั้น."""
    img = images.copy()
    img["time"] = img["captured_at"].dt.floor("h")
    return img.merge(camera_hour, on=["camera_id", "time"], how="left", validate="many_to_one")


def coverage(images: pd.DataFrame) -> pd.DataFrame:
    """จำนวนภาพ / ภาพว่าง รายกล้องรายชั่วโมง (ไว้ดูช่วงที่ข้อมูลขาด)."""
    g = images.assign(time=images["captured_at"].dt.floor("h"))
    return (g.groupby(["camera_id", "time"])
             .agg(n_images=("image_path", "size"), n_blank=("is_blank", "sum"))
             .reset_index())
