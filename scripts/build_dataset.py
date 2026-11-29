"""สร้างตาราง gold ทั้งหมด -> data/processed/ (สัญญาข้อมูลสำหรับ DS และ BI).

    python scripts/build_dataset.py

Inputs (all in the repo, no network, no images on the shared Drive needed):

* ``data/external/image_external.csv.gz``   one row per image + its camera-hour features
* ``data/processed/image_quality.csv.gz``   frozen quality flags (built by build_quality.py)
* ``data/external/camera_hour_external.csv`` weather / air / OSM / Traffy per camera-hour

Outputs:

| file                            | rows    | key                  | for                          |
|---------------------------------|---------|----------------------|------------------------------|
| data/processed/images.parquet   | 61,319  | image_path           | image-level work (CV, QC)     |
| data/processed/camera_hour.parquet | 11,200 | camera_id, time     | DS model + BI dashboard       |
| data/processed/camera_hour_coverage.csv | 11,200 | camera_id, time | coverage review (small, Excel-friendly) |
| data/processed/cameras.parquet  | 100     | camera_id            | camera-level joins / maps     |

Re-running is idempotent: the outputs are rewritten from the same inputs every time.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.etl import cameras as cameras_etl
from bkkcctv.etl import clean, coverage, cv, quality        # noqa: E402
from bkkcctv.etl.config import (CAMERAS_CSV, ROIS_JSON, CAMERAS_PARQUET, CAMERA_HOUR_EXTERNAL,  # noqa: E402
                               CAMERA_HOUR_PARQUET, COVERAGE_CSV, IMAGES_PARQUET,
                               PROCESSED_DIR, QUALITY_CSV)

COVERAGE_COLUMNS = ["camera_id", "time", "date", "hour", "dow", "is_weekend",
                    "n_images", "n_usable", "n_flagged", "n_blank", "status", "coverage_ok",
                    "sample_image_path", "sample_captured_at"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--quality", type=Path, default=QUALITY_CSV)
    p.add_argument("--out-dir", type=Path, default=PROCESSED_DIR)
    args = p.parse_args(argv)

    if not args.quality.exists():
        print(f"missing {args.quality} — run scripts/build_quality.py first", file=sys.stderr)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. images -----------------------------------------------------------------------------
    external = clean.read_external()
    flags = quality.load(args.quality)
    quality.validate_against(flags, external)
    images = clean.build_images(external, flags)
    stats = clean.validate(images)

    # 1b. CV counts (YOLO): attached read-only; the CV output stays the upstream truth ----------
    has_cv = cv.CV_IMAGE.exists()
    if has_cv:
        images = cv.attach(images, cv.load_images())
    print(f"images: {stats['rows']:,} rows x {images.shape[1]} cols, "
          f"{stats['cameras']} cameras, {stats['unusable']:,} unusable "
          f"({stats['first_captured_at']:%Y-%m-%d %H:%M} .. {stats['last_captured_at']:%Y-%m-%d %H:%M})")
    print(f"  {stats['labels']}")
    if has_cv:
        scope = images["cv_scope"].value_counts().to_dict()
        print(f"  cv_scope: {scope}")
    else:
        print("  cv_scope: no CV results found (skipped)")
    _write(images, out_dir / IMAGES_PARQUET.name, "images")

    # 2. camera-hour ------------------------------------------------------------------------
    features = pd.read_csv(CAMERA_HOUR_EXTERNAL)
    ch = coverage.camera_hour(images, features)
    cov = coverage.summarise(ch)
    print(f"camera_hour: {cov['grid_rows']:,} camera-hours on the 06-21 grid "
          f"({cov['observed']:,} observed = {cov['observed_pct']}%, "
          f"{cov['no_images']:,} no_images, {cov['all_flagged']:,} all_flagged)")
    print(f"  images {cov['images']:,} of which {cov['usable_images']:,} usable")

    if has_cv:
        ch = ch.merge(cv.hour_counts(images), on=["camera_id", "time"], how="left",
                      validate="one_to_one")
        for col in ("n_counted", "n_needs_review", "n_corrupt_excluded", "n_cv_missing"):
            ch[col] = ch[col].fillna(0).astype("int32")
        ch["cv_ok"] = ch["cv_ok"].fillna(False).astype(bool)
        excluded = int(images.loc[images["is_corrupted"], "cv_scope"].eq("in_scope").sum())
        print(f"  cv: {int(ch['n_counted'].sum()):,} counted frames, "
              f"{excluded:,} corrupt frames refused (of "
              f"{int(ch['n_corrupt_excluded'].sum()):,} that CV had counted), "
              f"{int(ch['n_cv_missing'].sum()):,} frames without a measurement")
        check = cv.crosscheck(ch)
        if check.get("available"):
            print(f"  crosscheck vs camera_hour_cv.csv: {check['comparable_hours']:,} comparable "
                  f"hours, {check['identical_unfiltered']:,} identical to the published file")
            print(f"  exclusion: {check['hours_only_corrupt']:,} hours had only corrupt frames "
                  f"counted (no mean published), {check['hours_changed_by_exclusion']:,} hours "
                  f"change value (max {check['worst_clean_diff']:.2f} vehicles/hour)")
    _write(ch, out_dir / CAMERA_HOUR_PARQUET.name, "camera_hour")
    ch[COVERAGE_COLUMNS].to_csv(out_dir / COVERAGE_CSV.name, index=False, encoding="utf-8")

    # 3. cameras: metadata + ROI geometry (the normaliser for cross-camera counts) -----------
    cv_cameras = set(cv.load_images()["camera_id"].astype(int)) if has_cv else None
    cams = cameras_etl.build(CAMERAS_CSV, ROIS_JSON, cv_cameras)
    cam_stats = cameras_etl.summary(cams)
    print(f"cameras: {cam_stats['cameras']} cameras, {cam_stats['with_cv']} with CV, "
          f"ROI area {cam_stats['roi_area_frac_range'][0]:.1%}-{cam_stats['roi_area_frac_range'][1]:.1%} "
          f"of frame (median {cam_stats['roi_area_frac_median']:.1%})")
    _write(cams, out_dir / CAMERAS_PARQUET.name, "cameras")

    # 4. gaps: what the doc quotes ----------------------------------------------
    gaps = coverage.gap_summary(images)
    print(f"gaps: {int(gaps['n_gaps_over_threshold'].sum())} intra-day gaps > 20 min "
          f"(overnight closures excluded), worst camera "
          f"{int(gaps.loc[gaps['max_gap_min'].idxmax(), 'camera_id'])} at "
          f"{gaps['max_gap_min'].max():.0f} min")
    return 0


def _write(df: pd.DataFrame, path: Path, name: str) -> None:
    try:
        df.to_parquet(path, index=False)
    except ImportError as exc:                                    # pragma: no cover
        raise SystemExit(f"writing {path} needs pyarrow (pip install pyarrow>=15): {exc}") from exc
    print(f"  -> {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path} "
          f"({path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    raise SystemExit(main())
