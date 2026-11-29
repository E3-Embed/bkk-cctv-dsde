"""Paths and constants shared by the ETL steps (the "data engineering" part).

The scrapers put raw tables in ``data/external/``; this layer turns them into the gold
tables in ``data/processed/`` that the DS and BI parts read. Nothing here touches the
network, so ``python scripts/build_dataset.py`` reproduces every output from the repo alone.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]   # src/bkkcctv/etl/config.py -> repo root
DATA = ROOT / "data"
EXTERNAL_DIR = DATA / "external"
INTERIM_DIR = DATA / "interim"
PROCESSED_DIR = DATA / "processed"

# --- inputs (produced by scripts/fetch_external.py + scripts/index_images.py) -------------
IMAGE_INDEX = DATA / "raw" / "image_index.csv.gz"
IMAGE_EXTERNAL_GZ = EXTERNAL_DIR / "image_external.csv.gz"
IMAGE_EXTERNAL_CSV = EXTERNAL_DIR / "image_external.csv"   # local uncompressed copy
CAMERA_HOUR_EXTERNAL = EXTERNAL_DIR / "camera_hour_external.csv"
CAMERAS_CSV = EXTERNAL_DIR / "cameras.csv"

# --- manual / tool annotations (see docs/data_engineering.md) -----------------------------
# FiftyOne export of the image-quality review. Large, never committed: data/interim/ is ignored.
QUALITY_SOURCE = INTERIM_DIR / "clean_metadata.csv"
# hand-drawn road polygon per camera (normalized_xy) — owned by the CV part, read-only here
ROIS_JSON = DATA / "annotations" / "camera_rois.json"

# --- outputs ------------------------------------------------------------------------------
QUALITY_CSV = PROCESSED_DIR / "image_quality.csv.gz"
QUALITY_PARQUET = PROCESSED_DIR / "image_quality.parquet"
IMAGES_PARQUET = PROCESSED_DIR / "images.parquet"
CAMERA_HOUR_PARQUET = PROCESSED_DIR / "camera_hour.parquet"
CAMERAS_PARQUET = PROCESSED_DIR / "cameras.parquet"
COVERAGE_CSV = PROCESSED_DIR / "camera_hour_coverage.csv"

# --- policy -------------------------------------------------------------------------------
# The cameras only publish between 06:00 and 21:59 (verified on the whole index: no frame
# outside this window, and all 700 camera-days start at 06:00-08:00 / stop at 20:00-21:00).
# Hours 22:00-05:59 are therefore "closed", not "missing", and must stay out of every
# denominator; a 24 h grid invents 5,600 empty rows and makes coverage look 36 % broken.
OPERATING_HOURS = range(6, 22)

# One usable frame is enough to call a camera-hour "observed". Exposed as a column instead of
# a hard filter so the DS part can raise it to 3-5 frames if it wants a stabler mean.
MIN_USABLE_IMAGES = 1
