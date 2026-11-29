"""ข้อมูลกล้อง + เรขาคณิตของ ROI (camera metadata and the ROI geometry the counts depend on).

Why this exists: both documents say counts are not comparable across cameras because the road
area differs — but until now the tables gave nobody the ROI size to normalise by. A DS asking
"is this camera busy or is its ROI just big?" had no way to answer.

`camera_rois.json` carries one hand-drawn polygon per camera in ``normalized_xy`` (0-1 of the
frame) plus the reference frame size it was drawn on. From that:

* ``roi_area_frac``   — polygon area as a fraction of the frame. **The normaliser**: vehicles
  per frame divided by this is roughly vehicles per road-area, which is comparable across cameras.
* ``roi_pixel_area``  — the same area in reference-frame pixels, for a human sanity check.
* ``ref_width`` / ``ref_height`` — the frame the polygon was drawn on. A camera whose reference
  aspect differs from its actual frames gets every frame rejected as ``roi_mismatch`` (that is
  exactly what happened to camera 1815: 348x261 versus the 352x288 every other camera uses).
* ``has_cv`` — whether the published CV run covers this camera at all.

Source data (`data/external/cameras.csv`, `data/annotations/camera_rois.json`) is never edited;
``0`` and ``""`` placeholders are turned into NULL here, at the ETL boundary.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from .clean import cast_frames, strip_text

PLACEHOLDERS = {"", "0", "-", "n/a", "na", "none", "nan", "null"}
TEXT_COLUMNS = ["name_th", "direction_th", "name_en", "direction_en"]


def polygon_area_frac(polygon: list[list[float]]) -> float:
    """|shoelace| area of a polygon in normalised coordinates -> fraction of the frame."""
    if not polygon or len(polygon) < 3:
        return float("nan")
    area = 0.0
    for i, (x, y) in enumerate(polygon):
        x2, y2 = polygon[(i + 1) % len(polygon)]
        area += x * y2 - x2 * y
    return abs(area) / 2.0


def load_rois(path: Path | str) -> dict[str, dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("coordinate_system") != "normalized_xy":
        raise ValueError(f"unexpected ROI coordinate system: {data.get('coordinate_system')}")
    return {str(k): v for k, v in data["cameras"].items()}


def build(cameras_csv: Path | str, rois_json: Path | str,
          cv_camera_ids: set[int] | None = None) -> pd.DataFrame:
    """`cameras.csv` + ROI geometry -> the gold ``cameras`` table (one row per camera)."""
    cams = pd.read_csv(cameras_csv, encoding="utf-8-sig")
    if cams["camera_id"].duplicated().any():
        raise ValueError("cameras.csv has duplicate camera_id")

    for col in TEXT_COLUMNS:
        if col in cams.columns:
            s = cams[col].astype("string").str.strip()
            # "0" arrives as a string in some rows, but pandas may infer the whole column as
            # numeric and hand back 0.0 — both mean "no value here"
            # .fillna(False): nullable booleans turn NA into "mask it" under mask()
            numeric_zero = pd.to_numeric(s, errors="coerce").eq(0).fillna(False).astype(bool)
            cams[col] = s.mask(s.str.lower().isin(PLACEHOLDERS) | numeric_zero, pd.NA)

    rois = load_rois(rois_json)
    rows = []
    for camera_id, record in rois.items():
        polygon = record.get("polygon") or []
        width, height = int(record["image_width"]), int(record["image_height"])
        area_frac = polygon_area_frac(polygon)
        rows.append({
            "camera_id": int(camera_id),
            "roi_id": record.get("roi_id", "road_roi"),
            "roi_n_vertices": len(polygon),
            "roi_area_frac": area_frac,
            "ref_width": width,
            "ref_height": height,
            "roi_aspect_ratio": width / height if height else float("nan"),
            "roi_pixel_area": area_frac * width * height,
        })
    geo = pd.DataFrame(rows, columns=["camera_id", "roi_id", "roi_n_vertices", "roi_area_frac",
                                      "ref_width", "ref_height", "roi_aspect_ratio",
                                      "roi_pixel_area"])
    if geo.empty:
        raise ValueError("camera_rois.json contains no cameras")

    out = cams.merge(geo, on="camera_id", how="left", validate="one_to_one")
    missing = out["roi_area_frac"].isna().sum()
    if missing:
        raise ValueError(f"{missing} cameras have no ROI geometry")

    if cv_camera_ids is not None:
        out["has_cv"] = out["camera_id"].isin({int(c) for c in cv_camera_ids})
    out = cast_frames(out)
    return out.sort_values("camera_id").reset_index(drop=True)


def summary(cameras: pd.DataFrame) -> dict[str, object]:
    return {
        "cameras": len(cameras),
        "with_cv": int(cameras.get("has_cv", pd.Series(dtype=bool)).sum()),
        "roi_area_frac_median": round(float(cameras["roi_area_frac"].median()), 3),
        "roi_area_frac_range": (round(float(cameras["roi_area_frac"].min()), 3),
                                round(float(cameras["roi_area_frac"].max()), 3)),
        "ref_sizes": cameras.groupby(["ref_width", "ref_height"]).size().to_dict(),
    }
