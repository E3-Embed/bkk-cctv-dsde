"""Run the 3x3 confidence grid on the frozen paired benchmark inputs."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from benchmark_cv import ROOT, run_variant
from bkkcctv.vision.evaluation import check_source, file_sha256, source_path
from bkkcctv.vision.pipeline import atomic_csv, atomic_json


def variant_name(motorcycle, other):
    return f"moto{round(motorcycle*100):03d}_other{round(other*100):03d}"


def write_report(results, output, model, imgsz):
    baseline_path = output / variant_name(0.15, 0.25) / "evaluation/per_image.csv"
    baseline = pd.read_csv(baseline_path).set_index("image_path").error_total.sort_index()
    resamples = np.random.default_rng(42).integers(0, len(baseline), size=(10000, len(baseline)))
    for row in results:
        path = output / variant_name(row["motorcycle_conf"], row["other_conf"]) / "evaluation/per_image.csv"
        errors = pd.read_csv(path).set_index("image_path").error_total.sort_index()
        if not errors.index.equals(baseline.index):
            raise ValueError("Confidence sweep must use identical evaluated images")
        delta = errors.abs().to_numpy() - baseline.abs().to_numpy()
        interval = np.quantile(delta[resamples].mean(axis=1), [0.025, 0.975])
        row.update(delta_mae=float(delta.mean()), ci95_low=float(interval[0]), ci95_high=float(interval[1]))
    table = pd.DataFrame(results)
    atomic_csv(table, output / "comparison.csv")
    for metric in ["count_mae", "f1", "motorcycle_recall"]:
        matrix = table.pivot(index="motorcycle_conf", columns="other_conf", values=metric).reset_index()
        atomic_csv(matrix, output / f"matrix_{metric}.csv")
    best_mae = min(results, key=lambda row: row["count_mae"])
    best_f1 = max(results, key=lambda row: row["f1"])
    lines = [f"# Confidence sweep: {model}, imgsz={imgsz} — 25 November 2026", "",
             "Nine paired runs on the frozen v1 development set: 100 source images, 99 evaluated, 1 unusable.",
             "Identical model, input size, images, ROIs and labels; original pixels, CPU/4 threads. "
             "Only motorcycle and car/bus/truck confidence thresholds change.",
             "Same-class one-to-one detection matching at IoU >= 0.50. These are operating-point scores, not mAP.", "",
             "| Motorcycle conf | Other conf | Count MAE | Count bias | Precision | Recall | F1 | Motorcycle recall | Truck precision |",
             "|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in results:
        lines.append(f"| {row['motorcycle_conf']:.2f} | {row['other_conf']:.2f} | {row['count_mae']:.4f} | "
                     f"{row['count_bias']:+.4f} | {row['precision']:.2%} | {row['recall']:.2%} | "
                     f"{row['f1']:.2%} | {row['motorcycle_recall']:.2%} | {row['truck_precision']:.2%} |")
    lines += ["", f"Lowest observed count MAE: motorcycle={best_mae['motorcycle_conf']:.2f}, "
              f"others={best_mae['other_conf']:.2f}: **{best_mae['count_mae']:.4f} vehicles/image**.",
              f"Highest observed micro F1: motorcycle={best_f1['motorcycle_conf']:.2f}, "
              f"others={best_f1['other_conf']:.2f}: **{best_f1['f1']:.2%}**.", "",
              f"Lowest-MAE delta vs original motorcycle=0.15 / others=0.25: {best_mae['delta_mae']:+.4f}, "
              f"paired bootstrap 95% CI [{best_mae['ci95_low']:+.4f}, {best_mae['ci95_high']:+.4f}] "
              "(10,000 image resamples, seed 42). Intervals are pointwise, not adjusted for searching nine pairs. "
              "An interval crossing zero does not establish clear improvement.", "",
              "Lower thresholds may reduce count underestimation while increasing false detections; examine both count and detection metrics. "
              "This set has been used for tuning, so validate a selected threshold on new held-out images. "
              "Bus/truck contain only 15/7 ground-truth instances. Pipeline defaults are not changed by this experiment.", "",
              "## Artifacts and reproduction", "",
              "- `comparison.csv`: full metrics, paired MAE intervals and single-pass approximate timings.",
              "- `matrix_count_mae.csv`, `matrix_f1.csv`, `matrix_motorcycle_recall.csv`: 3x3 grids.",
              "- Each configuration has raw predictions, manifest, per-image errors, evaluation metrics and timing metadata.",
              "- `ground_truth.json`, `image_index.csv`, `rois.json`, `source_run.json`: frozen experiment inputs.", "",
              "```powershell", ".\\.venv\\Scripts\\python.exe scripts/sweep_conf.py", "```", "",
              "The default inputs reuse `data/evaluation/ab_yolo26_2026-11-25`. "
              "Requires original source images and local model weights; --model, --imgsz and --out select another controlled sweep.", ""]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=ROOT / "data/evaluation/ab_yolo26_2026-11-25")
    parser.add_argument("--baseline", type=Path, default=ROOT / "data/evaluation/pipeline_v1_2026-11-25")
    parser.add_argument("--model", type=Path, default=ROOT.parent / "yolo26s.pt")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/ab_conf_s640_2026-11-25")
    args = parser.parse_args()
    if args.imgsz < 1 or not args.model.is_file():
        parser.error("Provide a positive --imgsz and an existing local --model")
    torch.set_num_threads(4)
    source = json.loads((args.baseline / "run.json").read_text(encoding="utf-8"))
    labels = json.loads((args.inputs / "ground_truth.json").read_text(encoding="utf-8"))
    for row in labels["samples"]:
        path = source_path(Path(source["images_root"]), row["image_path"])
        check_source(row, path)
        if file_sha256(path) != labels["images"][row["image_path"]]["image_sha256"]:
            raise ValueError("Source pixels changed since annotation")
    args.out.mkdir(parents=True, exist_ok=True)
    atomic_json(args.out / "ground_truth.json", labels)
    atomic_json(args.out / "source_run.json", source)
    atomic_json(args.out / "rois.json", json.loads((args.inputs / "rois.json").read_text(encoding="utf-8")))
    atomic_csv(pd.read_csv(args.inputs / "image_index.csv", dtype={"camera_id": str}), args.out / "image_index.csv")
    results = []
    for motorcycle in [0.10, 0.15, 0.20]:
        for other in [0.15, 0.20, 0.25]:
            variant = {**source, "settings": {**source["settings"], "motorcycle_conf": motorcycle, "conf": other}}
            result = run_variant(args.model, args.imgsz, args.out / variant_name(motorcycle, other), variant,
                                 args.out / "ground_truth.json", args.out / "image_index.csv", args.out / "rois.json", 4)
            metrics_path = args.out / variant_name(motorcycle, other) / "evaluation/metrics.json"
            metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
            result = {**result, **{f"mae_{name}": value["mae"] for name, value in metrics["count_metrics"].items()}}
            result["motorcycle_precision"] = metrics["detection_metrics"]["motorcycle"]["precision"]
            result["motorcycle_f1"] = metrics["detection_metrics"]["motorcycle"]["f1"]
            results.append({**result, "motorcycle_conf": motorcycle, "other_conf": other})
            atomic_csv(pd.DataFrame(results), args.out / "comparison.csv")
    write_report(results, args.out, args.model.stem, args.imgsz)
    print(f"Completed nine threshold pairs: {args.out}", flush=True)


if __name__ == "__main__":
    main()
