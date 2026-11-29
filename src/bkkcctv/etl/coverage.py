"""นโยบายความครบของข้อมูล (coverage & gap policy) สำหรับตารางรายกล้องรายชั่วโมง.

Why this module exists: the cameras are **not** on 24 h duty. They publish between 06:00 and
21:59 only, so a 24-hour grid invents 5,600 empty rows (8 closed hours x 7 days x 100 cameras)
and makes the dataset look 36 % incomplete. On the real grid — 100 cameras x 7 days x 16 hours
= 11,200 camera-hours — 10,728 have at least one frame (95.8 %), and 546 are empty (4.9 %)
after flagging corrupt ones. Those 546 are *camera downtime*, not missing analysis, and the
DS part must know which ones they are instead of averaging over a grid it cannot see.

Policy, in one place so DS and BI cannot disagree:

1. The denominator is the operating grid in ``bkkcctv.etl.config.OPERATING_HOURS`` (06-21).
2. A camera-hour is *observed* when ``n_usable >= MIN_USABLE_IMAGES``. Empty hours keep their
   row with ``status`` set — dropping them silently would hide the downtime and bias means
   toward busy hours (a camera that dies mid-day is more likely to be missing at a quiet time).
3. Analysts filter on ``n_usable > 0`` (or a higher threshold) and report ``n_hours`` next to
   every mean. Never reindex to 24 h, never interpolate an empty hour as zero.
4. Overnight gaps are the schedule, not an outage: consecutive-frame gaps are only counted
   inside a day (``gap_summary``) — 85 intra-day gaps > 20 min, of which 69 are exactly 90 min.
"""

from __future__ import annotations

import pandas as pd

from . import clean, enums
from .config import MIN_USABLE_IMAGES, OPERATING_HOURS

STATUSES = ["ok", "all_flagged", "no_images"]


def operating_grid(cameras, start=None, end=None) -> pd.DataFrame:
    """Every camera x every operating hour between ``start`` and ``end`` (dates, inclusive)."""
    cameras = pd.Index(sorted(pd.Index(cameras).unique()), name="camera_id")
    if start is None or end is None:
        raise ValueError("start and end dates are required")
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    if end < start:
        raise ValueError("end is before start")
    days = pd.date_range(start, end, freq="D")
    hours = pd.DatetimeIndex([d + pd.Timedelta(hours=h) for d in days for h in OPERATING_HOURS],
                             name="time")
    grid = pd.MultiIndex.from_product([cameras, hours], names=["camera_id", "time"]).to_frame(
        index=False)
    grid["date"] = grid["time"].dt.normalize()
    grid["hour"] = grid["time"].dt.hour.astype("int8")
    grid["dow"] = grid["time"].dt.day_of_week.astype("int8")       # 0 = Monday
    grid["is_weekend"] = (grid["dow"] >= 5).astype(bool)
    return grid


def hour_stats(images: pd.DataFrame) -> pd.DataFrame:
    """One row per non-empty camera-hour of the image table."""
    g = images.assign(time=pd.to_datetime(images["captured_at"]).dt.floor("h"))
    stats = (g.groupby(["camera_id", "time"], as_index=False)
              .agg(n_images=("image_path", "size"),
                   n_usable=("is_usable", "sum"),
                   n_blank=("is_blank", "sum"),
                   n_blurry=("is_blurry", "sum"),
                   first_captured_at=("captured_at", "min"),
                   last_captured_at=("captured_at", "max")))
    for col in ("n_images", "n_usable", "n_blank", "n_blurry"):
        stats[col] = stats[col].astype("int32")
    stats["n_flagged"] = stats["n_images"] - stats["n_usable"]

    # one representative frame per camera-hour: usable if possible, closest to the hour's
    # midpoint. Gives a BI drill-down a thumbnail without loading the 61k-row image table.
    mid = pd.to_datetime(g["time"]) + pd.Timedelta(minutes=30)
    sample = (g.assign(_dist=(g["captured_at"] - mid).abs(), _bad=~g["is_usable"])
               .sort_values(["camera_id", "time", "_bad", "_dist"])
               .drop_duplicates(["camera_id", "time"])
               [["camera_id", "time", "image_path", "captured_at"]]
               .rename(columns={"image_path": "sample_image_path",
                                "captured_at": "sample_captured_at"}))
    return stats.merge(sample, on=["camera_id", "time"], how="left", validate="one_to_one")


def camera_hour(images: pd.DataFrame, features: pd.DataFrame | None = None,
                start=None, end=None) -> pd.DataFrame:
    """The coverage table (optionally joined onto the external camera-hour features).

    Returns one row per camera-hour on the operating grid, with ``status`` and ``coverage_ok``
    so a consumer never has to reconstruct the policy.
    """
    images_time = pd.to_datetime(images["captured_at"])
    start = pd.Timestamp(start) if start is not None else images_time.min().normalize()
    end = pd.Timestamp(end) if end is not None else images_time.max().normalize()
    grid = operating_grid(images["camera_id"], start, end)

    df = grid.merge(hour_stats(images), on=["camera_id", "time"], how="left", validate="one_to_one")
    counts = ["n_images", "n_usable", "n_blank", "n_blurry", "n_flagged"]
    df[counts] = df[counts].fillna(0).astype("int32")
    df["status"] = pd.Categorical(
        ["ok" if u >= MIN_USABLE_IMAGES else ("all_flagged" if n else "no_images")
         for n, u in zip(df["n_images"], df["n_usable"])],
        categories=STATUSES)
    df["coverage_ok"] = df["status"] == "ok"

    if features is not None:
        ext = features.drop(columns=[c for c in ("n_images", "n_blank") if c in features],
                            errors="ignore")
        ext = ext.drop(columns=[c for c in ("date", "hour", "dow", "is_weekend")
                                if c in ext.columns], errors="ignore")
        ext = ext.assign(time=pd.to_datetime(ext["time"]))
        ext = ext[ext["time"].dt.hour.isin(list(OPERATING_HOURS))]
        df = df.merge(ext, on=["camera_id", "time"], how="left", suffixes=("", "_ext"),
                      validate="one_to_one")
        # same labels/types as images.parquet: a consumer must not have to learn two schemas
        if "weather_code" in df.columns:
            df["weather_label"] = df["weather_code"].map(enums.weather_label).astype("category")
            df["weather_label_th"] = (df["weather_code"].map(enums.weather_label_th)
                                      .astype("category"))
        if "road_class" in df.columns:
            df["road_class"] = enums.ordered_road_class(df["road_class"])
        if "light_phase" in df.columns:
            df["light_phase"] = pd.Categorical(df["light_phase"],
                                               categories=enums.LIGHT_PHASES, ordered=True)
        # identical text/dtype handling to images.parquet — one schema, one set of rules
        df = clean.cast_frames(clean.strip_text(df))
    return df


def gap_summary(images: pd.DataFrame, threshold_min: float = 20.0) -> pd.DataFrame:
    """Per camera: inter-frame gaps inside the same day (overnight closures excluded)."""
    s = images[["camera_id", "captured_at"]].sort_values(["camera_id", "captured_at"]).copy()
    s["gap_min"] = s.groupby("camera_id")["captured_at"].diff().dt.total_seconds() / 60
    s["prev_date"] = s.groupby("camera_id")["captured_at"].shift().dt.normalize()
    intraday = s[s["captured_at"].dt.normalize() == s["prev_date"]]
    gaps = (intraday.groupby("camera_id")
             .agg(median_gap_min=("gap_min", "median"),
                  max_gap_min=("gap_min", "max"),
                  n_gaps_over_threshold=("gap_min", lambda g: int((g > threshold_min).sum()))))
    frames = s.groupby("camera_id").size().rename("n_frames")
    return (pd.concat([frames, gaps], axis=1)
            .fillna({"n_gaps_over_threshold": 0}).reset_index())


def summarise(camera_hour_table: pd.DataFrame) -> dict[str, object]:
    """Counts for the data-quality report / build log."""
    n = len(camera_hour_table)
    ok = int(camera_hour_table["coverage_ok"].sum())
    statuses = camera_hour_table["status"].value_counts().to_dict()
    return {
        "grid_rows": n,
        "observed": ok,
        "observed_pct": round(ok / n * 100, 2) if n else 0.0,
        "no_images": int(statuses.get("no_images", 0)),
        "all_flagged": int(statuses.get("all_flagged", 0)),
        "images": int(camera_hour_table["n_images"].sum()),
        "usable_images": int(camera_hour_table["n_usable"].sum()),
    }
