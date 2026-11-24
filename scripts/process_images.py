"""Process CCTV images with saved ROIs; use --quality-only for quality calibration."""
import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, default=ROOT.parent / "Datasets/CCTV/cctv_images")
    parser.add_argument("--index", type=Path, default=ROOT / "data/raw/image_index.csv.gz")
    parser.add_argument("--rois", type=Path, default=ROOT / "data/annotations/camera_rois.json")
    parser.add_argument("--out", type=Path, default=ROOT / "data/interim/cv/baseline")
    parser.add_argument("--quality-config", type=Path, help="Optional per-camera review thresholds JSON")
    parser.add_argument("--quality-only", action="store_true", help="No YOLO import or weights required")
    parser.add_argument("--model", type=str, default=str(ROOT.parent / "yolo26s.pt"))
    parser.add_argument("--conf", type=float, default=0.25)
    parser.add_argument("--motorcycle-conf", type=float, default=0.15,
                        help="Separate confidence threshold for motorcycle detections")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="cpu", help="cpu, 0, etc.")
    parser.add_argument("--preprocess", choices=["none", "gamma", "clahe"], default="none")
    parser.add_argument("--gamma", type=float, default=0.8, help="Power exponent; <1 brightens")
    parser.add_argument("--clip-limit", type=float, default=2.0)
    parser.add_argument("--enhance-flagged-only", action="store_true", help="Only enhance dark/low_contrast flags")
    parser.add_argument("--review-conf", type=float, default=0.4, help="Review hint for counted boxes")
    parser.add_argument("--review-sample", type=float, default=0.05, help="Deterministic random audit fraction")
    parser.add_argument("--cameras", nargs="+", help="Optional camera IDs")
    parser.add_argument("--limit", type=int, help="Evenly spaced sample of the selected index")
    parser.add_argument("--reviews", type=Path, help="Merge completed reviews.csv during export")
    args = parser.parse_args(argv)
    if not (0 < args.conf <= 1 and 0 < args.motorcycle_conf <= 1
            and 0 <= args.review_conf <= 1 and 0 <= args.review_sample <= 1):
        parser.error("Confidence and sample fractions must be in range 0..1 (conf > 0)")
    if not (math.isfinite(args.gamma) and math.isfinite(args.clip_limit)
            and args.gamma > 0 and args.clip_limit > 0 and args.imgsz > 0):
        parser.error("gamma, clip-limit, and imgsz must be positive")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    settings = {key: getattr(args, key) for key in ["quality_only", "model", "conf", "motorcycle_conf", "imgsz", "device",
                "preprocess", "gamma", "clip_limit", "enhance_flagged_only", "review_conf", "review_sample"]}
    try:
        from bkkcctv.vision.pipeline import run_pipeline
        run_pipeline(images_root=args.images, index_path=args.index, roi_path=args.rois, output=args.out,
                     settings=settings, config_path=args.quality_config, cameras=args.cameras,
                     limit=args.limit, reviews_path=args.reviews)
    except (ImportError, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Error: {error}\nInstall quality dependencies with requirements-cv.txt; "
                       "YOLO dependencies with requirements-yolo.txt.\n")


if __name__ == "__main__":
    main()
