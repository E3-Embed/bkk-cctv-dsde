"""Paired 2x3 benchmark: YOLO26s/m at 640/960/1280 on the frozen v1 image set."""
import argparse
import gc
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import check_source, evaluate, file_sha256, source_path
from bkkcctv.vision.pipeline import atomic_csv, atomic_json, digest, run_pipeline, yolo_detector
from bkkcctv.vision.quality import read_image


def write_report(results, output):
    best_mae = min(results, key=lambda row: row["count_mae"])
    best_f1 = max(results, key=lambda row: row["f1"])
    baseline_errors = pd.read_csv(output / "yolo26s_640/evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
    resamples = np.random.default_rng(42).integers(0, len(baseline_errors), size=(10000, len(baseline_errors)))
    paired = []
    for row in results:
        errors = pd.read_csv(output / f"{row['model']}_{row['imgsz']}/evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
        if not errors.index.equals(baseline_errors.index):
            raise ValueError("Paired comparison requires identical evaluated images")
        differences = errors.abs().to_numpy() - baseline_errors.abs().to_numpy()
        interval = np.quantile(differences[resamples].mean(axis=1), [0.025, 0.975])
        paired.append({"model": row["model"], "imgsz": row["imgsz"],
                       "delta_mae_vs_s640": float(differences.mean()),
                       "bootstrap_ci95_low": float(interval[0]), "bootstrap_ci95_high": float(interval[1])})
    atomic_csv(pd.DataFrame(paired), output / "paired_mae_comparison.csv")
    best_interval = next(row for row in paired if row["model"] == best_mae["model"] and row["imgsz"] == best_mae["imgsz"])
    lines = ["# YOLO26s vs YOLO26m — paired 2×3 benchmark (25 November 2026)", "",
             "Same frozen v1 set: 100 images from 100 cameras, 99 evaluated, 1 unusable.",
             "This is a development-set comparison, not a randomized statistical A/B trial or held-out test.", "",
             "## Controls and timing", "",
             "- Original images, identical ROIs and ground truth; motorcycle confidence >= 0.15, others >= 0.25.",
             "- Same-class, confidence-descending one-to-one matching at IoU >= 0.50. Scores are not mAP.",
             f"- CPU, {results[0]['cpu_threads']} PyTorch intra-op threads, one image at a time, three warmup calls per configuration.",
             "- Detector wall time includes YOLO preprocessing/inference/postprocessing and excludes image reading, model loading and warmup.",
             "- Timing uses all 100 images; accuracy excludes the same one unusable image in every configuration.",
             "- One timed pass per configuration, in table order. Latency is approximate and sensitive to machine load and thermal state.",
             "- Pipeline time additionally includes quality measurement, ROI counting and output export; evaluation is excluded.", "",
             "## Results", "",
             "| Model | imgsz | Count MAE | Count bias | Precision | Recall | F1 | Motorcycle recall | Truck precision | Mean detector ms/image |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in results:
        lines.append(f"| {row['model']} | {row['imgsz']} | {row['count_mae']:.4f} | {row['count_bias']:+.4f} | "
                     f"{row['precision']:.2%} | {row['recall']:.2%} | {row['f1']:.2%} | "
                     f"{row['motorcycle_recall']:.2%} | {row['truck_precision']:.2%} | {row['detector_mean_ms']:.2f} |")
    lines += ["", f"Lowest count MAE on this set: **{best_mae['model']} / {best_mae['imgsz']}** ({best_mae['count_mae']:.4f}).",
              f"Highest micro F1 on this set: **{best_f1['model']} / {best_f1['imgsz']}** ({best_f1['f1']:.2%}).", "",
              "Compare accuracy and runtime together before selecting a production configuration. "
              "Bus/truck have only 15/7 labeled instances; do not generalize from those small samples.", "",
              "`paired_mae_comparison.csv` gives MAE differences vs s/640 (negative is better) and paired percentile bootstrap 95% intervals "
              "using 10,000 resamples, seed 42. These describe image-sample uncertainty only, not timing uncertainty or an independent held-out test.", "",
              f"For the lowest-MAE configuration, delta MAE = {best_interval['delta_mae_vs_s640']:+.4f} "
              f"with 95% interval [{best_interval['bootstrap_ci95_low']:+.4f}, {best_interval['bootstrap_ci95_high']:+.4f}]. "
              "An interval containing zero does not establish a clear improvement over s/640 on this sample.", "",
              "## Reproduce and inspect", "",
              "```powershell", ".\\.venv\\Scripts\\python.exe scripts/benchmark_cv.py", "```", "",
              "Requires local ../yolo26s.pt and ../yolo26m.pt weights and the original images. "
              "YOLO26m was downloaded from https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt .", "",
              "- `comparison.csv`: full-precision metrics and timings for all six configurations.",
              "- `ground_truth.json`, `image_index.csv`, `rois.json`: frozen paired inputs.",
              "- Each configuration folder contains raw predictions, run config/model hash, per-image errors, metrics, timings and benchmark metadata.",
              "- Completed configurations can be reused; an incomplete timed configuration requires a new --out to avoid cached timing bias.",
              "- Original v1 baseline is preserved in `../pipeline_v1_2026-11-25/`.", ""]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")


def run_variant(model_path, imgsz, output, source, labels_path, index_path, roi_path, threads):
    settings = {key: value for key, value in source["settings"].items()
                if key not in {"run_id", "model_sha256"}}
    settings.update(model=str(model_path.resolve()), model_sha256=file_sha256(model_path), imgsz=imgsz,
                    device="cpu", preprocess="none", benchmark_threads=threads)
    signature = digest({"settings": settings, "labels": file_sha256(labels_path),
                        "index": file_sha256(index_path), "rois": file_sha256(roi_path)})
    completed = output / "benchmark.json"
    if completed.exists():
        saved = json.loads(completed.read_text(encoding="utf-8"))
        if saved["signature"] != signature:
            raise ValueError("Completed benchmark config changed; select a new --out folder")
        print(f"Reusing completed {model_path.stem}/{imgsz}", flush=True)
        return saved["summary"]
    if (output / "checkpoint.sqlite").exists():
        raise ValueError(f"Incomplete timed run at {output}. Use a new --out for an uncached timing run.")
    output.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(output / "ultralytics")
    predictor = yolo_detector(model_path, settings["conf"], imgsz, "cpu", settings["motorcycle_conf"])
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    root = Path(source["images_root"])
    warmup_image = read_image(source_path(root, labels["samples"][0]["image_path"]))
    for _ in range(3):
        predictor(warmup_image)
    times = []

    def timed_predict(image):
        start = perf_counter()
        result = predictor(image)
        times.append((perf_counter()-start)*1000)
        return result

    print(f"Starting {model_path.stem}, imgsz={imgsz}, CPU threads={threads}", flush=True)
    start = perf_counter()
    run_pipeline(images_root=root, index_path=index_path, roi_path=roi_path, output=output,
                 settings=settings, detector=timed_predict)
    pipeline_seconds = perf_counter()-start
    metrics = evaluate(output, labels_path, output / "evaluation")
    frame = pd.read_csv(output / "image_cv.csv", dtype={"camera_id": str})
    processed = frame[frame.processing_status == "done"]
    if len(times) != len(processed):
        raise ValueError("Timing count mismatch; cached runs cannot be compared as fresh inference")
    latency = pd.Series(times, dtype=float)
    atomic_csv(pd.DataFrame({"image_path": processed.image_path.to_list(), "detector_ms": times}), output / "timings.csv")
    counts, detection = metrics["count_metrics"], metrics["detection_metrics"]
    summary = {"model": model_path.stem, "imgsz": imgsz, "count_mae": counts["total"]["mae"],
               "count_rmse": counts["total"]["rmse"], "count_bias": counts["total"]["bias"],
               "precision": detection["micro"]["precision"], "recall": detection["micro"]["recall"],
               "f1": detection["micro"]["f1"], "motorcycle_recall": detection["motorcycle"]["recall"],
               "truck_precision": detection["truck"]["precision"], "images_timed": len(times),
               "images_evaluated": metrics["evaluated_images"], "pipeline_failures": metrics["pipeline_failures"],
               "detector_mean_ms": float(latency.mean()), "detector_median_ms": float(latency.median()),
               "detector_p95_ms": float(latency.quantile(0.95)), "pipeline_seconds": pipeline_seconds,
               "cpu_threads": threads, "warmup_predictions": 3, "run_id": metrics["prediction_run_id"]}
    atomic_json(completed, {"signature": signature, "summary": summary,
                            "timing_scope": "CPU wall time for detector call incl preprocessing, inference and postprocessing; "
                                            "excludes model load and three warmups; pipeline_seconds includes quality and export"})
    del predictor, timed_predict
    gc.collect()
    print(json.dumps(summary), flush=True)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=ROOT / "data/evaluation/pipeline_v1_2026-11-25")
    parser.add_argument("--index", type=Path, default=ROOT / "data/raw/image_index.csv.gz")
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/ab_yolo26_2026-11-25")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("--threads must be positive")
    torch.set_num_threads(args.threads)
    source = json.loads((args.baseline / "run.json").read_text(encoding="utf-8"))
    labels = json.loads((args.baseline / "ground_truth.json").read_text(encoding="utf-8"))
    images_root = Path(source["images_root"])
    for row in labels["samples"]:
        path = source_path(images_root, row["image_path"])
        check_source(row, path)
        if row["image_path"] in labels["images"]:
            if file_sha256(path) != labels["images"][row["image_path"]]["image_sha256"]:
                raise ValueError("A labeled source image changed")
    frame = pd.read_csv(args.index, dtype={"camera_id": str})
    subset = frame[frame.image_path.isin({row["image_path"] for row in labels["samples"]})]
    if len(subset) != len(labels["samples"]) or subset.image_path.duplicated().any():
        raise ValueError("Source index must contain each frozen image exactly once")
    args.out.mkdir(parents=True, exist_ok=True)
    labels_path, index_path, roi_path = args.out / "ground_truth.json", args.out / "image_index.csv", args.out / "rois.json"
    atomic_json(labels_path, labels)
    atomic_csv(subset, index_path)
    atomic_json(roi_path, {"version": 1, "coordinate_system": "normalized_xy", "cameras": labels["rois"]})
    results = []
    for model in ["yolo26s", "yolo26m"]:
        model_path = ROOT.parent / f"{model}.pt"
        if not model_path.is_file():
            raise ValueError(f"Missing weights: {model_path}")
        for imgsz in [640, 960, 1280]:
            result = run_variant(model_path, imgsz, args.out / f"{model}_{imgsz}", source,
                                 labels_path, index_path, roi_path, args.threads)
            results.append(result)
            atomic_csv(pd.DataFrame(results), args.out / "comparison.csv")
    write_report(results, args.out)
    print(f"Completed all six configurations: {args.out / 'comparison.csv'}", flush=True)


if __name__ == "__main__":
    main()
