"""Camera metadata (cctv_info.csv) and geometry helpers."""

from __future__ import annotations

import math
from pathlib import Path

import pandas as pd

EARTH_RADIUS_M = 6_371_000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def load_cameras(path: str | Path) -> pd.DataFrame:
    """Read cctv_info.csv and return a clean camera table.

    Columns: camera_id, name_th, direction_th, name_en, direction_en, lat, lon, image_count
    ``name_en`` is blank when the source only says "connect BMAcctv" (no English name).
    """
    raw = pd.read_csv(path, dtype={"camera_id": int}, encoding="utf-8")
    required = {"camera_id", "location", "location_detail", "location_en",
                "location_detail_en", "latitude", "longitude", "image_count"}
    missing = required - set(raw.columns)
    if missing:
        raise ValueError(f"cctv_info.csv is missing columns: {sorted(missing)}")

    def clean_en(s: pd.Series) -> pd.Series:
        s = s.fillna("").astype(str).str.strip()
        # one row literally reads "17/5000 Ratchada-..." (a pasted translator counter)
        s = s.str.replace(r"^\d+/5000\s+", "", regex=True)
        return s.mask(s.str.lower() == "connect bmacctv", "")

    df = pd.DataFrame({
        "camera_id": raw["camera_id"].astype(int),
        "name_th": raw["location"].fillna("").str.replace("-", " ").str.strip(),
        "direction_th": raw["location_detail"].fillna("").str.replace("-", " ").str.strip(),
        "name_en": clean_en(raw["location_en"]),
        "direction_en": clean_en(raw["location_detail_en"]),
        "lat": raw["latitude"].astype(float),
        "lon": raw["longitude"].astype(float),
        "image_count": raw["image_count"].astype(int),
    })
    if df["camera_id"].duplicated().any():
        raise ValueError("duplicate camera_id in cctv_info.csv")
    bad = ~df["lat"].between(13.4, 14.2) | ~df["lon"].between(100.2, 100.95)
    if bad.any():
        raise ValueError(f"cameras outside Bangkok: {df.loc[bad, 'camera_id'].tolist()}")
    return df.sort_values("camera_id").reset_index(drop=True)
