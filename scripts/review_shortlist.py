"""จัดลำดับภาพ/ชั่วโมงที่ "ควรมีคนดูจริง ๆ" (a review shortlist that fits in one sitting).

The CV pipeline queued 40,802 frames for review — 67 % of the dataset. That is not a review
queue, it is a quota: nobody looks at 40,000 frames before a deadline, and the flags describe
the normal state of this dataset (blur, dark, glare), not defects.

This script picks the frames and hours where a human eye would actually change a published
number, in three groups:

* ``label_check``      — broken frames the model counted a lot in. Confirms (or corrects) the
                         661-frame label, the one number quoted on camera.
* ``exclusion_impact`` — camera-hours whose mean moved most when corrupt frames were refused.
                         Verify the refusal was right in the worst cases.
* ``extreme_mean``     — hours whose mean is far above the camera's own typical value while
                         most frames were flagged. Either a real jam or a model artefact.

    python scripts/review_shortlist.py        # -> reports/review_shortlist.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "reports" / "review_shortlist.csv"
IMAGES_ROOT_HINT = "C:/Users/ASUS/Downloads/cctv_images/cctv_images"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--images-root", type=str, default=IMAGES_ROOT_HINT,
                   help="prefix used to print an openable path")
    args = p.parse_args(argv)

    images = pd.read_parquet(PROCESSED / "images.parquet")
    ch = pd.read_parquet(PROCESSED / "camera_hour.parquet")
    base = args.images_root.rstrip("/")

    rows = []

    # A. the label itself: broken frames with the highest counts
    broken = (images[images["is_garbled"] & images["cv_n_vehicle"].gt(0)]
              .sort_values("cv_n_vehicle", ascending=False).head(10))
    for _, r in broken.iterrows():
        rows.append({
            "reason": "label_check",
            "camera_id": int(r["camera_id"]), "time": r["time"],
            "n_counted": 1, "n_needs_review": int(r["cv_quality_status"] == "needs_review"),
            "mean_n_vehicle": r["cv_n_vehicle"], "mean_n_vehicle_all": r["cv_n_vehicle"],
            "open": f"{base}/{r['image_path']}",
            "why": f"labelled corrupt (garbled) but model counted {int(r['cv_n_vehicle'])} "
                   f"— does it look broken?",
        })

    # B. where refusing corrupt frames moved the published mean the most
    moved = (ch.dropna(subset=["mean_n_vehicle", "mean_n_vehicle_all"])
               .assign(delta=lambda d: d["mean_n_vehicle_all"] - d["mean_n_vehicle"]))
    moved = moved.reindex(moved["delta"].abs().sort_values(ascending=False).index).head(15)
    for _, r in moved.iterrows():
        rows.append(_hour_row("exclusion_impact", r, base,
                              f"refusing {int(r['n_corrupt_excluded'])} broken frames moved the "
                              f"mean by {r['delta']:+.1f} vehicles"))

    # C. unusually high hours, mostly flagged: real jam or artefact?
    cam_median = ch.groupby("camera_id")["mean_n_vehicle"].transform("median")
    hot = ch[(ch["n_counted"] >= 3) & ch["mean_n_vehicle"].gt(cam_median * 2.5)]
    hot = hot.assign(flag_share=hot["n_needs_review"] / hot["n_counted"].clip(lower=1))
    hot = hot.sort_values(["flag_share", "mean_n_vehicle"], ascending=False).head(20)
    for _, r in hot.iterrows():
        rows.append(_hour_row("extreme_mean", r, base,
                              f"{r['mean_n_vehicle']:.1f} vehicles/frame = "
                              f"{r['mean_n_vehicle'] / max(cam_median[r.name], .01):.1f}x this "
                              f"camera's median, {r['flag_share']:.0%} of frames flagged"))

    out = pd.DataFrame(rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False, encoding="utf-8")
    print(f"{len(out)} items -> {args.out.relative_to(ROOT)}")
    print(out["reason"].value_counts().to_string())
    print(f"\nvs the CV queue's 40,802 flagged frames: this is "
          f"{len(out) / 40802 * 100:.2f}% of it, sorted by impact on a published number")
    return 0


def _hour_row(reason: str, r: pd.Series, base: str, why: str) -> dict:
    sample = r.get("sample_image_path")
    return {"reason": reason, "camera_id": int(r["camera_id"]), "time": r["time"],
            "n_counted": int(r["n_counted"]), "n_needs_review": int(r["n_needs_review"]),
            "mean_n_vehicle": round(float(r["mean_n_vehicle"]), 2),
            "mean_n_vehicle_all": round(float(r["mean_n_vehicle_all"]), 2),
            "open": f"{base}/{sample}" if isinstance(sample, str) else "", "why": why}


if __name__ == "__main__":
    raise SystemExit(main())
