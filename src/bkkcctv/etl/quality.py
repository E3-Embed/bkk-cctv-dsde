"""ตรึงผลตรวจคุณภาพภาพ (image quality) ให้เป็นไฟล์เล็กที่ commit ได้.

`is_corrupted` is **not** a rule that can be recomputed from the data: it comes from looking
at the JPEGs (a 157 of the flagged frames are garbled at perfectly normal file sizes — see
`reports/cleaning_audit.md`). So it is treated exactly like a manual label: frozen once into
`data/processed/image_quality.csv.gz`, keyed on `image_path`, and joined onto the image table
at build time. Re-deriving it means re-inspecting the images on the shared Drive.

The FiftyOne export it is read from (``data/interim/clean_metadata.csv``) also carries nine
"issue" flags from the image-quality plugin. Three of them are all-False in this snapshot and
are dropped; the rest are kept, with two documented redundancies (see the module constants).
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import QUALITY_CSV, QUALITY_SOURCE

IMAGE_KEY = "image_path"

# source column (FiftyOne plugin) -> column name in the gold quality file
FLAG_COLUMNS = {
    "is_odd_size_issue": "is_odd_size",
    "is_odd_aspect_ratio_issue": "is_odd_aspect_ratio",
    "is_low_information_issue": "is_low_information",
    "is_light_issue": "is_light",
    "is_grayscale_issue": "is_grayscale",
    "is_dark_issue": "is_dark",
    "is_blurry_issue": "is_blurry",
    "is_exact_duplicates_issue": "is_exact_duplicate",
    "is_near_duplicates_issue": "is_near_duplicate",
}
SCORE_COLUMNS = {
    "odd_size_score": "odd_size_score",
    "odd_aspect_ratio_score": "odd_aspect_ratio_score",
    "low_information_score": "low_information_score",
    "light_score": "light_score",
    "grayscale_score": "grayscale_score",
    "dark_score": "dark_score",
    "blurry_score": "blurry_score",
    "exact_duplicates_score": "exact_duplicate_score",
    "near_duplicates_score": "near_duplicate_score",
}

# Flags that never fired on this snapshot. They are dropped from the output, but only after
# proving they are empty — a re-export that does fire them raises instead of losing the signal.
NO_SIGNAL_FLAGS = ["is_odd_aspect_ratio", "is_grayscale", "is_dark"]

KNOWN_REASONS = {"is_corrupted"}   # values allowed in the export's `drop_reason` column


def build(clean_csv: Path | str = QUALITY_SOURCE, source_images: pd.DataFrame | None = None
          ) -> pd.DataFrame:
    """FiftyOne export -> gold quality table (one row per image, boolean flags only)."""
    raw = pd.read_csv(clean_csv, encoding="utf-8-sig")   # the export has a BOM
    missing = [c for c in [IMAGE_KEY, "is_blank", "drop_reason", *FLAG_COLUMNS] if c not in raw]
    if missing:
        raise ValueError(f"quality export is missing columns: {missing}")
    if raw[IMAGE_KEY].duplicated().any():
        raise ValueError("quality export has duplicate image_path rows")
    if "is_usable" in raw and not (raw["is_usable"] == ~raw["drop_reason"].eq("is_corrupted")).all():
        raise ValueError("quality export: is_usable is not the negation of is_corrupted")

    reasons = set(raw["drop_reason"].dropna().astype(str)) - KNOWN_REASONS
    if reasons:
        raise ValueError(f"quality export has unknown drop_reason values: {sorted(reasons)}")

    q = pd.DataFrame({IMAGE_KEY: raw[IMAGE_KEY].astype(str)})
    q["is_blank"] = raw["is_blank"].astype(bool)
    q["is_corrupted"] = raw["drop_reason"].eq("is_corrupted").fillna(False).astype(bool)
    # blank = valid JPEG of a flat scene; garbled = visually broken at a normal size.
    q["is_garbled"] = q["is_corrupted"] & ~q["is_blank"]
    # Kept for the record only: the 155 light_phase edits in the export were eyeballed per
    # image, so they are neither applied nor reproducible. The gold table recomputes the phase
    # from sunrise/sunset instead; the flag says where a human disagreed.
    if "light_phase_corrected" in raw:
        q["light_phase_override_eyeballed"] = raw["light_phase_corrected"].astype(bool)

    for src, dst in FLAG_COLUMNS.items():
        q[dst] = raw[src].fillna(False).astype(bool)
    for src, dst in SCORE_COLUMNS.items():
        # 4 decimals is more precision than any of these scores has; it also halves the file
        q[dst] = raw[src].astype("float64").round(4)

    empty = [f for f in NO_SIGNAL_FLAGS if q[f].any()]
    if empty:
        raise ValueError(f"flags expected to be empty now fire: {empty} — keep them in the output")
    q = q.drop(columns=NO_SIGNAL_FLAGS)

    # every blank frame is a corrupt (unusable) frame — true in this snapshot, and a definition
    # change should be a conscious edit here, not a silent one
    if q["is_blank"].sum() and not q.loc[q["is_blank"], "is_corrupted"].all():
        raise ValueError("an is_blank image is not flagged is_corrupted — definitions drifted")

    q = q.sort_values(IMAGE_KEY).reset_index(drop=True)

    if source_images is not None:
        validate_against(q, source_images)
    return q


def validate_against(quality: pd.DataFrame, source_images: pd.DataFrame) -> None:
    """The annotation must describe exactly the same images as the pipeline, with no losses."""
    if len(quality) != len(source_images):
        raise ValueError(f"row count changed: {len(source_images)} images -> {len(quality)} flags")
    if quality[IMAGE_KEY].duplicated().any():
        raise ValueError("quality table has duplicate image_path")
    src = set(source_images[IMAGE_KEY])
    if set(quality[IMAGE_KEY]) != src:
        raise ValueError("quality table covers a different set of images than the pipeline")
    if "is_blank" in source_images:
        same = source_images.set_index(IMAGE_KEY)["is_blank"].reindex(quality[IMAGE_KEY]).to_numpy()
        if not (same == quality["is_blank"].to_numpy()).all():
            raise ValueError("is_blank disagrees with the pipeline for some images")


def summarise(quality: pd.DataFrame) -> dict[str, int]:
    """Counts for the data-quality report / build log."""
    return {
        "images": len(quality),
        "corrupted": int(quality["is_corrupted"].sum()),
        "garbled": int(quality["is_garbled"].sum()),
        "blank": int(quality["is_blank"].sum()),
        "near_duplicate": int(quality["is_near_duplicate"].sum()),
        "blurry": int(quality["is_blurry"].sum()),
        "light_phase_override": int(quality.get("light_phase_override_eyeballed", pd.Series(dtype=bool)).sum()),
    }


def save(quality: pd.DataFrame, path: Path | str = QUALITY_CSV) -> Path:
    """Write the file deterministically: same input -> same bytes.

    gzip embeds a timestamp by default, which would make the committed file show up as
    modified after every rebuild even when nothing changed.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    quality.to_csv(path, index=False, encoding="utf-8",
                   compression={"method": "gzip", "compresslevel": 9, "mtime": 0})
    return path


def load(path: Path | str = QUALITY_CSV) -> pd.DataFrame:
    return pd.read_csv(path, encoding="utf-8")
