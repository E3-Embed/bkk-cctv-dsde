"""Read the gold tables used by the CCTV data science notebook."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from bkkcctv.etl.config import OPERATING_HOURS


MIN_COUNTED = 3
RAIN_THRESHOLD_MM = 0.5
IMAGE_COLUMNS = ["camera_id", "captured_at", "is_corrupted", "cv_scope", "cv_n_vehicle"]
HOUR_COLUMNS = [
    "camera_id", "time", "is_weekend", "status", "coverage_ok",
    "n_images", "n_counted", "mean_n_vehicle", "precipitation",
]
POI_COLUMNS = [
    "n_school_300m", "n_hospital_300m", "n_rail_station_300m", "n_bus_stop_300m", "road_lanes",
]


@dataclass(frozen=True)
class AnalysisData:
    frames: pd.DataFrame
    grid: pd.DataFrame
    hours: pd.DataFrame
    cameras: pd.DataFrame
    coverage: pd.DataFrame


def prepare(images: pd.DataFrame, grid: pd.DataFrame, cameras: pd.DataFrame) -> AnalysisData:
    """Keep the full gold grid for denominators and select measured rows separately."""
    grid = grid.copy()
    grid["time"] = pd.to_datetime(grid["time"], errors="raise")
    if grid[["camera_id", "time"]].isna().any().any() or grid.duplicated(["camera_id", "time"]).any():
        raise ValueError("camera_hour requires a non-null, unique (camera_id, time) key")
    if not grid["time"].dt.hour.isin(OPERATING_HOURS).all():
        raise ValueError("camera_hour contains rows outside the ETL operating hours")
    if (grid["mean_n_vehicle"].notna() != grid["n_counted"].gt(0)).any():
        raise ValueError("mean_n_vehicle and n_counted disagree about measurement availability")
    use_frame = images["cv_scope"].eq("in_scope") & ~images["is_corrupted"]
    frames = images.loc[use_frame, ["camera_id", "captured_at", "cv_n_vehicle"]].rename(
        columns={"cv_n_vehicle": "vehicles"}
    )
    frames["captured_at"] = pd.to_datetime(frames["captured_at"], errors="raise")
    if frames[["camera_id", "captured_at", "vehicles"]].isna().any().any() or frames["vehicles"].lt(0).any():
        raise ValueError("Counted images must have camera, local capture time and a nonnegative vehicle count")
    keys = ["camera_id", "time"]
    expected = grid.set_index(keys)
    observed = frames.assign(time=frames["captured_at"].dt.floor("h")).groupby(keys)["vehicles"].agg(["size", "mean"])
    counts = observed["size"].reindex(expected.index, fill_value=0)
    if (len(observed.index.difference(expected.index))
            or not counts.eq(expected["n_counted"]).fillna(False).all()):
        raise ValueError("images and camera_hour counts disagree by camera-hour. Rebuild both from the same commit.")
    means = observed["mean"].reindex(expected.index)
    if not np.allclose(means.to_numpy(dtype=float, na_value=np.nan),
                       expected["mean_n_vehicle"].to_numpy(dtype=float, na_value=np.nan),
                       rtol=1e-9, atol=1e-9, equal_nan=True):
        raise ValueError("images and camera_hour means disagree by camera-hour. Rebuild both from the same commit.")
    use_hour = grid["coverage_ok"] & grid["n_counted"].ge(MIN_COUNTED)
    hours = grid.loc[use_hour].rename(columns={"mean_n_vehicle": "vehicles"}).copy()
    hours["hour_of_day"] = hours["time"].dt.hour
    hours["date"] = hours["time"].dt.date
    coverage = pd.DataFrame([{
        "first_capture": frames["captured_at"].min(),
        "last_capture": frames["captured_at"].max(),
        "source_images": len(images),
        "counted_frames": len(frames),
        "counted_cameras": frames["camera_id"].nunique(),
        "grid_hours": len(grid),
        "no_measurement_hours": int(grid["n_counted"].eq(0).sum()),
        "analysis_hours": len(hours),
        "excluded_cv_out_of_scope": int(images["cv_scope"].eq("not_in_cv_scope").sum()),
        "excluded_roi_mismatch": int(images["cv_scope"].eq("rejected_roi_mismatch").sum()),
        "excluded_corrupt_counted": int((images["cv_scope"].eq("in_scope") & images["is_corrupted"]).sum()),
    }])
    return AnalysisData(frames, grid, hours, cameras, coverage)


def load(gold_dir: Path) -> AnalysisData:
    """Read same-build image, camera-hour and camera tables."""
    gold_dir = Path(gold_dir)
    names = ["images.parquet", "camera_hour.parquet", "cameras.parquet"]
    missing = [name for name in names if not (gold_dir / name).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing {missing} in {gold_dir}. Run python scripts/build_dataset.py.")
    images = pd.read_parquet(gold_dir / names[0], columns=IMAGE_COLUMNS + POI_COLUMNS)
    poi = images[["camera_id", *POI_COLUMNS]].drop_duplicates()
    cameras = pd.read_parquet(gold_dir / names[2], columns=["camera_id", "name_th", "direction_en"])
    cameras = cameras.merge(poi, on="camera_id", how="left", validate="one_to_one")
    return prepare(images, pd.read_parquet(gold_dir / names[1], columns=HOUR_COLUMNS), cameras)
