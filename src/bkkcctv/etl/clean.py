"""ทำความสะอาดตารางภาพ (normalise the per-image table into the gold `images` table).

Rules applied here (each one is documented with its evidence in ``docs/data_engineering.md``):

* the key ``image_path`` must stay unique and complete — no row is ever dropped;
* columns the downstream never needs are removed (``full_path``: a FiftyOne export artifact);
* text is trimmed and empty strings become NA;
* ``weather_code`` keeps its WMO integer **and** gets ``weather_label`` / ``weather_label_th``;
* ``road_class`` and ``light_phase`` become ordered categoricals;
* flag columns from the quality file are joined 1:1 — corrupted frames stay in the table with
  ``is_corrupted = True`` and ``is_usable = False``. Filtering happens in the analysis, so the
  dataset keeps its shape and every exclusion is visible and reversible.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import enums, quality as quality_mod
from .config import IMAGE_EXTERNAL_CSV, IMAGE_EXTERNAL_GZ, OPERATING_HOURS

IMAGE_KEY = "image_path"

# Columns dropped from the gold table, and why.
DROPPED = {
    "full_path": "FiftyOne export path (../datasets/11/...); image_path is the key",
}

STRING_COLUMNS = ["name_en", "name_th", "road_name", "road_name_en", "nearest_station"]
BOOL_COLUMNS = ["is_blank", "is_weekend", "is_rain", "is_heavy_rain",
                "road_oneway", "road_is_bridge", "is_intersection"]
COUNT_COLUMNS = ["n_named_roads_60m", "n_amenity_300m", "n_shop_300m", "n_bus_stop_300m",
                 "n_school_300m", "n_hospital_300m", "n_rail_station_300m",
                 "traffy_week_all_500m", "traffy_week_traffic_500m", "traffy_week_flood_500m",
                 "traffy_week_road_500m", "traffy_week_sidewalk_500m",
                 "traffy_all_500m_3h", "traffy_traffic_500m_3h", "traffy_flood_500m_3h",
                 "traffy_road_500m_3h"]
PERCENT_COLUMNS = ["relative_humidity_2m", "cloud_cover"]
INDEX_COLUMNS = ["us_aqi"]

# Column order of the gold table: keys and time first, then what the image is, then flags,
# then weather, air, camera, road, POIs, Traffy. Anything not listed is appended unchanged.
FIRST = [
    "camera_id", "image_path", "captured_at", "time", "date", "hour", "dow", "is_weekend",
    "light_phase", "bytes", "is_blank", "is_corrupted", "is_garbled", "is_usable",
    "is_odd_size", "is_low_information", "is_light", "is_blurry", "is_exact_duplicate",
    "is_near_duplicate",
    "precipitation", "is_rain", "is_heavy_rain", "precip_prev3h", "rain",
    "temperature_2m", "apparent_temperature", "dew_point_2m", "relative_humidity_2m",
    "cloud_cover", "wind_speed_10m", "weather_code", "weather_label", "weather_label_th",
    "pm2_5", "pm10", "carbon_monoxide", "nitrogen_dioxide", "us_aqi",
    "name_en", "name_th", "lat", "lon",
    "road_name", "road_name_en", "road_class", "road_lanes", "road_oneway", "road_maxspeed",
    "road_is_bridge", "n_named_roads_60m", "is_intersection",
    "n_amenity_300m", "n_shop_300m", "n_bus_stop_300m", "n_school_300m", "n_hospital_300m",
    "n_rail_station_300m", "nearest_station", "nearest_station_m",
    "traffy_week_all_500m", "traffy_week_traffic_500m", "traffy_week_flood_500m",
    "traffy_week_road_500m", "traffy_week_sidewalk_500m",
    "traffy_all_500m_3h", "traffy_traffic_500m_3h", "traffy_flood_500m_3h",
    "traffy_road_500m_3h",
]


def read_external(path: Path | str | None = None) -> pd.DataFrame:
    """Load the pipeline output, preferring the committed ``.gz`` over a local ``.csv`` copy."""
    if path is not None:
        return pd.read_csv(path)
    if Path(IMAGE_EXTERNAL_GZ).exists():
        return pd.read_csv(IMAGE_EXTERNAL_GZ)
    if Path(IMAGE_EXTERNAL_CSV).exists():
        return pd.read_csv(IMAGE_EXTERNAL_CSV)
    raise FileNotFoundError(f"neither {IMAGE_EXTERNAL_GZ} nor {IMAGE_EXTERNAL_CSV} exists")


def build_images(image_external: pd.DataFrame, quality: pd.DataFrame) -> pd.DataFrame:
    """Per-image pipeline output + quality flags -> the gold ``images`` table."""
    flags = quality.drop(columns=[c for c in ("is_blank",) if c in quality], errors="ignore")
    flag_cols = [c for c in flags.columns if c != IMAGE_KEY]
    df = image_external.merge(flags, on=IMAGE_KEY, how="left", validate="one_to_one",
                              suffixes=("", "_quality"))
    if df["is_corrupted"].isna().any():
        missing = int(df["is_corrupted"].isna().sum())
        raise ValueError(f"{missing} images have no quality flag — the join is not lossless")

    df = df.drop(columns=[c for c in DROPPED if c in df.columns])
    df = strip_text(df)
    df = _add_labels(df)
    df = cast_frames(df)

    # one definition for the whole project: a frame is usable unless it is visually unusable
    df["is_usable"] = ~df["is_corrupted"].astype(bool)

    order = [c for c in FIRST if c in df.columns]
    order += [c for c in df.columns if c not in order]
    return df[order].sort_values([IMAGE_KEY]).reset_index(drop=True)


def strip_text(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace and turn empty strings into NA (reused by every gold table)."""
    for col in STRING_COLUMNS:
        if col in df.columns:
            s = df[col].astype("string").str.strip()
            df[col] = s.mask(s.eq(""), pd.NA)
    return df


def _add_labels(df: pd.DataFrame) -> pd.DataFrame:
    df["weather_label"] = df["weather_code"].map(enums.weather_label).astype("category")
    df["weather_label_th"] = df["weather_code"].map(enums.weather_label_th).astype("category")
    if "road_class" in df.columns:
        df["road_class"] = enums.ordered_road_class(df["road_class"])
    df["light_phase"] = pd.Categorical(df["light_phase"], categories=enums.LIGHT_PHASES,
                                       ordered=True)
    return df


def cast_frames(df: pd.DataFrame) -> pd.DataFrame:
    """Narrow dtypes to what the column means. Tolerates a subset of columns."""
    for col in ("captured_at", "time", "date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col])
    for col in BOOL_COLUMNS:
        if col in df.columns:
            df[col] = df[col].astype(bool)
    narrow = {"camera_id": "int16", "bytes": "int32", "hour": "int8", "dow": "int8",
              "weather_code": "Int8", "carbon_monoxide": "Int32"}
    for col in PERCENT_COLUMNS + INDEX_COLUMNS:
        narrow[col] = "Int16"
    for col in COUNT_COLUMNS:
        narrow[col] = "Int32"
    for col, dtype in narrow.items():
        if col in df.columns:
            df[col] = df[col].astype(dtype)
    return df


def validate(df: pd.DataFrame) -> dict[str, object]:
    """Fail loudly on anything that would quietly distort every downstream number."""
    problems = []
    if df[IMAGE_KEY].duplicated().any():
        problems.append(f"{int(df[IMAGE_KEY].duplicated().sum())} duplicate image_path")
    if df[IMAGE_KEY].isna().any():
        problems.append("null image_path")
    if df["camera_id"].isna().any():
        problems.append("null camera_id")
    if df["captured_at"].isna().any():
        problems.append("null captured_at")
    off = df[~df["hour"].isin(list(OPERATING_HOURS))]
    if len(off):
        problems.append(f"{len(off)} images outside the 06:00-21:59 operating window")
    if (df["time"] != df["captured_at"].dt.floor("h")).any():
        problems.append("`time` is not `captured_at` floored to the hour")
    if (df["date"] != df["time"].dt.normalize()).any():
        problems.append("`date` does not match `time`")
    if problems:
        raise ValueError("images table failed validation: " + "; ".join(problems))
    return {
        "rows": len(df),
        "cameras": int(df["camera_id"].nunique()),
        "first_captured_at": df["captured_at"].min(),
        "last_captured_at": df["captured_at"].max(),
        "unusable": int((~df["is_usable"]).sum()),
        "labels": f"{df['weather_label'].nunique()} weather labels, "
                  f"{df['road_class'].nunique()} road classes, "
                  f"{df['light_phase'].nunique()} light phases",
    }


def load(quality_path: Path | str | None = None, external_path: Path | str | None = None
         ) -> pd.DataFrame:
    """Read both inputs from disk and return the validated gold table."""
    quality = quality_mod.load(quality_path) if quality_path else quality_mod.load()
    df = build_images(read_external(external_path), quality)
    validate(df)
    return df


# backwards-compatible aliases (older call sites used the private names)
_strip_text = strip_text
_cast = cast_frames
