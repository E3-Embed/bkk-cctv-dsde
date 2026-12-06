"""Fetch every external source and write tidy tables for the rest of the team.

Outputs (``data/external/``), all keyed so they join straight onto image rows:

| file                         | key                    | what                                   |
|------------------------------|------------------------|----------------------------------------|
| cameras.csv                  | camera_id              | cleaned camera metadata                |
| weather_hourly.csv           | camera_id, time        | rain, temperature, humidity, ...       |
| air_quality_hourly.csv       | camera_id, time        | PM2.5, PM10, CO, NO2, US AQI           |
| sun_daily.csv                | date                   | sunrise, sunset, civil twilight        |
| osm_camera_features.csv      | camera_id              | road class/lanes, POI counts, stations |
| traffy_reports.csv           | ticket_id              | Traffy Fondue reports within 500 m     |
| camera_hour_external.csv     | camera_id, time        | everything above joined (main output)  |
| image_external.csv.gz        | image_path             | one row per image + its camera-hour    |

``time`` is local Bangkok time (naive), floored to the hour. To join with an image taken at
``captured_at``: ``image["time"] = image["captured_at"].dt.floor("h")`` then merge on
``["camera_id", "time"]``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pandas as pd

from . import images, openmeteo, osm, sun, traffy
from .cameras import load_cameras
from .http import CachedClient


@dataclass
class Config:
    cameras_csv: Path
    out_dir: Path
    raw_dir: Path
    start: date
    end: date
    offline: bool = False
    image_index: Path | None = None


def run(cfg: Config, log=print) -> dict[str, pd.DataFrame]:
    client = CachedClient(cfg.raw_dir, offline=cfg.offline)
    cams = load_cameras(cfg.cameras_csv)
    log(f"cameras: {len(cams)}  window: {cfg.start} .. {cfg.end}")

    weather = openmeteo.fetch(client, cams, cfg.start, cfg.end, "weather")
    log(f"weather_hourly: {len(weather):,} rows")
    air = openmeteo.fetch(client, cams, cfg.start, cfg.end, "air")
    log(f"air_quality_hourly: {len(air):,} rows")
    sun_daily = sun.fetch(client, cams, cfg.start, cfg.end)
    log(f"sun_daily: {len(sun_daily)} days")
    feats = osm.fetch(client, cams)
    log(f"osm_camera_features: {len(feats)} cameras")
    reports = traffy.fetch(client, cams, cfg.start, cfg.end)
    log(f"traffy_reports (<= {traffy.RADIUS_M} m): {len(reports):,}")
    pairs = traffy.camera_pairs(reports, cams)
    feats = feats.merge(traffy.camera_week_counts(pairs, cams), on="camera_id", how="left")

    joined = build_camera_hour(cams, weather, air, sun_daily, feats)
    joined = joined.merge(traffy.hourly_counts(pairs, joined), on=["camera_id", "time"],
                          how="left", validate="one_to_one")

    img = None
    if cfg.image_index is not None and Path(cfg.image_index).exists():
        img = pd.read_csv(cfg.image_index, parse_dates=["captured_at"])
        cov = images.coverage(img)
        joined = joined.merge(cov, on=["camera_id", "time"], how="left", validate="one_to_one")
        joined[["n_images", "n_blank"]] = joined[["n_images", "n_blank"]].fillna(0).astype(int)
        log(f"images: {len(img):,} ({int(img['is_blank'].sum())} blank)")
    log(f"camera_hour_external: {len(joined):,} rows x {joined.shape[1]} cols")

    tables = {
        "cameras": cams,
        "weather_hourly": weather,
        "air_quality_hourly": air,
        "sun_daily": sun_daily,
        "osm_camera_features": feats,
        "traffy_reports": reports,
        "camera_hour_external": joined,
    }
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(cfg.out_dir / f"{name}.csv", index=False, encoding="utf-8")
    if img is not None:
        linked = images.link(img, joined.drop(columns=["n_images", "n_blank"]))
        # mtime=0: gzip ไม่ฝังเวลา ไฟล์ที่ commit จึงไม่เปลี่ยนเมื่อรันซ้ำแล้วเนื้อหาเท่าเดิม
        linked.to_csv(cfg.out_dir / "image_external.csv.gz", index=False, encoding="utf-8",
                      compression={"method": "gzip", "compresslevel": 9, "mtime": 0})
        log(f"image_external: {len(linked):,} rows x {linked.shape[1]} cols")
        tables["image_external"] = linked
    return tables


def build_camera_hour(cams, weather, air, sun_daily, feats) -> pd.DataFrame:
    w = weather.drop(columns=["grid_lat", "grid_lon"])
    a = air.drop(columns=["grid_lat", "grid_lon"])
    df = w.merge(a, on=["camera_id", "time"], how="outer", validate="one_to_one")
    df = df.merge(cams[["camera_id", "name_en", "name_th", "lat", "lon"]], on="camera_id",
                  how="left", validate="many_to_one")
    df = df.merge(feats, on="camera_id", how="left", validate="many_to_one")
    df["date"] = df["time"].dt.normalize()
    df["hour"] = df["time"].dt.hour
    df["dow"] = df["time"].dt.day_of_week          # 0 = Monday
    df["is_weekend"] = df["dow"] >= 5
    df["light_phase"] = sun.light_phase(df["time"], sun_daily)
    # rain in the previous 3 h (wet road / leftover congestion after rain)
    df = df.sort_values(["camera_id", "time"])
    df["precip_prev3h"] = (df.groupby("camera_id")["precipitation"]
                             .transform(lambda s: s.shift(1).rolling(3, min_periods=1).sum()))
    first = ["camera_id", "time", "date", "hour", "dow", "is_weekend", "light_phase",
             "precipitation", "is_rain", "is_heavy_rain", "precip_prev3h", "pm2_5"]
    return df[first + [c for c in df.columns if c not in first]].reset_index(drop=True)
