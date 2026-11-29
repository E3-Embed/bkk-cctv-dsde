"""Data-engineering layer: scraped/indexed tables -> gold tables the team can build on.

Pipeline inside this package (no network, fully reproducible):

| step      | module      | in                                    | out                                  |
|-----------|-------------|---------------------------------------|--------------------------------------|
| QC freeze | `quality`   | FiftyOne export (`clean_metadata.csv`) | `data/processed/image_quality.csv.gz` |
| cleansing | `clean`     | `data/external/image_external.csv.gz` + quality file | `data/processed/images.parquet` |
| coverage  | `coverage`  | `images` + `camera_hour_external.csv`  | `data/processed/camera_hour.parquet`, `camera_hour_coverage.csv` |
| codes     | `enums`     | WMO weather codes, OSM road classes    | labels (EN + TH), ordered categories |

Run everything with ``python scripts/build_dataset.py`` (or ``make data``). The rules, their
thresholds and the evidence behind them are written down in ``docs/data_engineering.md``.
"""

from __future__ import annotations

__all__ = ["clean", "config", "coverage", "enums", "quality"]
