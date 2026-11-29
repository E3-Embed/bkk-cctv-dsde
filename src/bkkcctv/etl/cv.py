"""เชื่อมผลนับรถจาก CV (YOLO26s) เข้าตาราง gold — และกันภาพที่ใช้ไม่ได้ออกจากค่าเฉลี่ย.

ผล CV ถูกผลิตโดย `src/bkkcctv/vision/` และถือเป็น **ข้อมูลต้นทางที่แก้ไม่ได้**
(`data/processed/yolo26s_finetuned_gpu/`) เหมือน `data/external/` — โมดูลนี้อ่านอย่างเดียว
ไม่เคยเขียนทับ สิ่งที่อยู่ตรงนี้คือการตัดสินใจว่า "ภาพไหนคือการวัดที่ใช้ได้" ซึ่งเป็นงาน DE

สามสถานะที่ต้องแยกให้ชัด (ถ้ารวมกัน ค่าเฉลี่ยจะผิดแบบเงียบ ๆ):

| `cv_scope` | ความหมาย | ค่าที่ได้ |
|---|---|---|
| `in_scope` | ประมวลผลสำเร็จ (`processing_status == done`) | ตัวเลขจริง รวมถึง `0` ที่แปลว่านับแล้วไม่พบรถ |
| `rejected_roi_mismatch` | สัดส่วนภาพไม่ตรงกับ ROI (500 ภาพ = ภาพขาวล้วนทั้งชุด) | **missing** ไม่ใช่ 0 |
| `not_in_cv_scope` | ไม่มีแถวในผล CV เลย (615 ภาพ = กล้อง 1815 ทั้งกล้อง) | **missing** ไม่ใช่ 0 |

และกฎที่โมดูลนี้บังคับใช้: **ภาพที่ `is_corrupted` ไม่เข้านับค่าเฉลี่ย** — 157 ภาพเพี้ยนถูก
โมเดลนับรถไปแล้ว (111 ภาพได้ค่ามากกว่า 0, ค่าเฉลี่ย 4.29 คัน/ภาพ ซึ่งเป็นสัญญาณรบกวน)
ผลกระทบอยู่ที่ 100 จาก 10,547 ชั่วโมง-กล้อง สูงสุด 11.67 คัน/ชั่วโมง
เพื่อไม่ให้เป็นการกรองแบบปิดบัง ค่าเฉลี่ยแบบรวมทุกภาพยังเก็บไว้ใน `mean_n_vehicle_all`
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import PROCESSED_DIR

CV_DIR = PROCESSED_DIR / "yolo26s_finetuned_gpu"
CV_IMAGE = CV_DIR / "image_cv.csv.gz"
CV_HOUR = CV_DIR / "camera_hour_cv.csv"

IMAGE_KEY = "image_path"
COUNT_KINDS = ["car", "motorcycle", "bus", "truck", "vehicle"]
SCOPES = ["in_scope", "rejected_roi_mismatch", "not_in_cv_scope"]

# source column -> gold column (everything a consumer may legitimately need)
PASSTHROUGH = {
    "processing_status": "cv_processing_status",
    "quality_status": "cv_quality_status",
    "quality_flags": "cv_quality_flags",
    "review_status": "cv_review_status",
    "blur_score": "cv_blur_score",
    "brightness_mean": "cv_brightness_mean",
    "contrast_std": "cv_contrast_std",
    "dark_ratio": "cv_dark_ratio",
    "bright_ratio": "cv_bright_ratio",
    "width": "cv_width",
    "height": "cv_height",
}
for _kind in COUNT_KINDS:
    PASSTHROUGH[f"final_n_{_kind}"] = f"cv_n_{_kind}"

MEAN_COLUMNS = [f"mean_n_{k}" for k in COUNT_KINDS]

# per-frame CV quality metrics -> hourly covariates. Lets a model control for "this hour was
# dark/blurry" without loading the 61k-row image table.
COVARIATES = {
    "cv_brightness_mean": "mean_cv_brightness_mean",
    "cv_dark_ratio": "mean_cv_dark_ratio",
    "cv_bright_ratio": "mean_cv_bright_ratio",
    "cv_blur_score": "mean_cv_blur_score",
    "cv_contrast_std": "mean_cv_contrast_std",
}


def load_images(path: Path | str = CV_IMAGE) -> pd.DataFrame:
    """อ่านผลรายภาพของ CV และตรวจรูปร่างของไฟล์ก่อนใช้."""
    cv = pd.read_csv(path, encoding="utf-8-sig")          # the export has a BOM
    missing = [c for c in [IMAGE_KEY, "processing_status", *PASSTHROUGH] if c not in cv]
    if missing:
        raise ValueError(f"CV image table is missing columns: {missing}")
    if cv[IMAGE_KEY].duplicated().any():
        raise ValueError("CV image table has duplicate image_path")
    bad = set(cv["processing_status"].dropna().unique()) - {"done", "roi_mismatch"}
    if bad:
        raise ValueError(f"unknown processing_status values: {sorted(bad)}")
    return cv


def attach(images: pd.DataFrame, cv: pd.DataFrame) -> pd.DataFrame:
    """ต่อผล CV เข้าตารางภาพ + กำหนด `cv_scope` (1:1, ไม่มีแถวหลุด)."""
    sub = cv[[IMAGE_KEY, *PASSTHROUGH]].rename(columns=PASSTHROUGH)
    out = images.merge(sub, on=IMAGE_KEY, how="left", validate="one_to_one")

    scope = pd.Series("not_in_cv_scope", index=out.index, dtype="object")
    done = out["cv_processing_status"].eq("done")
    mismatch = out["cv_processing_status"].eq("roi_mismatch")
    scope[done] = "in_scope"
    scope[mismatch] = "rejected_roi_mismatch"
    out["cv_scope"] = pd.Categorical(scope, categories=SCOPES)

    # a missing measurement must stay missing: 0 means "processed, no vehicles found"
    ok = out["cv_scope"] == "in_scope"
    for kind in COUNT_KINDS:
        out[f"cv_n_{kind}"] = out[f"cv_n_{kind}"].astype("float64").where(ok)

    validate(out, images)
    return out


def validate(with_cv: pd.DataFrame, images: pd.DataFrame) -> None:
    problems = []
    if len(with_cv) != len(images):
        problems.append(f"row count changed: {len(images)} -> {len(with_cv)}")
    if with_cv[IMAGE_KEY].duplicated().any():
        problems.append("duplicate image_path after the CV join")
    off = with_cv[(with_cv["cv_scope"] != "in_scope") & with_cv["cv_n_vehicle"].notna()]
    if len(off):
        problems.append(f"{len(off)} frames outside CV scope still carry a count")
    filled = with_cv[(with_cv["cv_scope"] == "in_scope") & with_cv["cv_n_vehicle"].isna()]
    if len(filled):
        problems.append(f"{len(filled)} processed frames have no count")
    if problems:
        raise ValueError("CV join failed validation: " + "; ".join(problems))


def hour_counts(with_cv: pd.DataFrame) -> pd.DataFrame:
    """จำนวนรถรายกล้องรายชั่วโมง — ค่าเฉลี่ยใช้เฉพาะภาพที่วัดได้และไม่เสีย.

    Besides the counts this returns the things a model needs to trust them: the quality
    covariates of the frames that were averaged, the within-hour spread, and ``cv_ok``.
    """
    d = with_cv.assign(time=pd.to_datetime(with_cv["captured_at"]).dt.floor("h"))
    d["_valid"] = (d["cv_scope"] == "in_scope") & ~d["is_corrupted"].astype(bool)
    d["_corrupt_counted"] = (d["cv_scope"] == "in_scope") & d["is_corrupted"].astype(bool)
    # flagged for review (blur / dark / glare / low contrast) but still a real measurement
    d["_suspect"] = d["cv_scope"].eq("in_scope") & d["cv_quality_status"].eq("needs_review")

    out = (d.groupby(["camera_id", "time"], observed=True)
            .apply(_summarise_hour, include_groups=False)
            .reset_index())
    out["cv_ok"] = out["n_counted"] > 0
    for col in ("n_counted", "n_needs_review", "n_corrupt_excluded", "n_cv_missing"):
        out[col] = out[col].fillna(0).astype("int32")
    return out


def _summarise_hour(sub: pd.DataFrame) -> pd.Series:
    valid = sub[sub["_valid"]]
    counts = valid["cv_n_vehicle"]
    row = {
        "n_counted": len(valid),
        "n_needs_review": int(sub["_suspect"].sum()),
        "n_corrupt_excluded": int(sub["_corrupt_counted"].sum()),
        "n_cv_missing": int((sub["cv_scope"] != "in_scope").sum()),
        # unfiltered mean, kept so the exclusion is auditable rather than invisible
        "mean_n_vehicle_all": sub.loc[sub["cv_scope"] == "in_scope", "cv_n_vehicle"].mean(),
        # within-hour spread: 6 frames of "12" is not the same hour as 1, 3, 18, 4, 2, 12
        "std_n_vehicle": counts.std() if len(counts) > 1 else np.nan,
        "median_n_vehicle": counts.median() if len(counts) else np.nan,
    }
    for kind in COUNT_KINDS:
        row[f"mean_n_{kind}"] = valid[f"cv_n_{kind}"].mean()
    for src, dst in COVARIATES.items():
        row[dst] = valid[src].mean()
    return pd.Series(row)


def crosscheck(mine: pd.DataFrame, his_path: Path | str = CV_HOUR) -> dict[str, object]:
    """เทียบค่าเฉลี่ยของเรากับไฟล์ที่ CV เผยแพร่ (`camera_hour_cv.csv`, 99 กล้อง)."""
    his_path = Path(his_path)
    result: dict[str, object] = {"available": his_path.exists()}
    if not his_path.exists():
        return result
    his = pd.read_csv(his_path, encoding="utf-8-sig")
    his["time"] = pd.to_datetime(his["time"])

    both = mine.merge(his[["camera_id", "time", "n_counted", "mean_n_vehicle"]],
                      on=["camera_id", "time"], how="inner", suffixes=("", "_his"),
                      validate="one_to_one")
    comparable = both.dropna(subset=["mean_n_vehicle", "mean_n_vehicle_his"])
    raw = (comparable["mean_n_vehicle_all"] - comparable["mean_n_vehicle_his"]).abs()
    clean = (comparable["mean_n_vehicle"] - comparable["mean_n_vehicle_his"]).abs()

    result |= {
        "his_hours": len(his),
        "matched_hours": len(both),
        "comparable_hours": len(comparable),
        "identical_unfiltered": int((raw < 1e-9).sum()),
        # hours where CV counted only frames we call corrupt -> we publish no mean there
        "hours_only_corrupt": int((both["mean_n_vehicle_all"].notna()
                                   & both["mean_n_vehicle"].isna()).sum()),
        "worst_unfiltered_diff": float(raw.max()) if len(raw) else 0.0,
        "hours_changed_by_exclusion": int((clean >= 1e-9).sum()),
        "worst_clean_diff": float(clean.max()) if len(clean) else 0.0,
        "his_cameras": int(his["camera_id"].nunique()),
    }
    return result
