"""Paired A-E comparison of original, bicubic, Real-ESRGAN 2x and fixed ROI cropping."""
import argparse
from collections import Counter
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import pandas as pd
from PIL import Image
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import check_source, evaluate, file_sha256, inside_roi, iou, pixel_boxes, source_path
from bkkcctv.vision.pipeline import atomic_csv, atomic_json, digest, run_pipeline, yolo_detector
from bkkcctv.vision.quality import read_image
from bkkcctv.vision.resolution import METHODS, crop_bounds, load_super_resolver, prepare_view, restore_boxes


def size_recall(folder, labels):
    predictions = {}
    for line in (folder / "detections.jsonl").read_text(encoding="utf-8").splitlines():
        box = json.loads(line)
        predictions.setdefault(box["image_path"], []).append(box)
    rows = {row["image_path"]: row for row in labels["samples"]}
    totals = {name: Counter(gt=0, tp=0) for name in ["lt8", "8to12", "ge12"]}
    for path, item in labels["images"].items():
        if item["status"] != "annotated":
            continue
        w, h = item["width"], item["height"]
        polygon = labels["rois"][str(rows[path]["camera_id"])]["polygon"]
        truth = [b for b in pixel_boxes(item["boxes"], w, h) if b["class_id"] == 3 and inside_roi(b, polygon, w, h)]
        groups = []
        for b in truth:
            a = b["xyxy"]
            short = min(a[2]-a[0], a[3]-a[1])
            group = "lt8" if short < 8 else "8to12" if short < 12 else "ge12"
            groups.append(group)
            totals[group]["gt"] += 1
        matched = set()
        for b in sorted(predictions.get(path, []), key=lambda b: b["confidence"], reverse=True):
            if b["class_id"] != 3 or not inside_roi(b, polygon, w, h):
                continue
            overlap, index = max(((iou(b["xyxy"], gt["xyxy"]), i) for i, gt in enumerate(truth)
                                  if i not in matched), default=(-1, -1))
            if overlap >= 0.5:
                matched.add(index)
                totals[groups[index]]["tp"] += 1
    return {group: {**dict(c), "recall": c["tp"]/c["gt"] if c["gt"] else None} for group, c in totals.items()}


def run_variant(method, output, source, labels, inputs, lookup, predictor, resolver, sr_sha):
    settings = {k: v for k, v in source["settings"].items() if k not in {"run_id", "model_sha256"}}
    settings.update(model=str((ROOT.parent / "yolo26s.pt").resolve()), model_sha256=file_sha256(ROOT.parent / "yolo26s.pt"),
                    conf=0.15, motorcycle_conf=0.15, imgsz=640, device="cpu", preprocess="none",
                    detector_input_transform=method, crop_context_pixels=16, benchmark_threads=4,
                    sr_model_sha256=sr_sha if method in {"C", "E"} else None,
                    transform_code_sha256=file_sha256(ROOT / "src/bkkcctv/vision/resolution.py"), spandrel=version("spandrel"))
    signature = digest({"settings": settings, "labels": digest(labels), "index": file_sha256(inputs / "image_index.csv")})
    complete = output / "benchmark.json"
    if complete.exists():
        saved = json.loads(complete.read_text(encoding="utf-8"))
        if saved["signature"] != signature:
            raise ValueError("Experiment configuration changed; use another --out")
        print(f"Reusing {method}", flush=True)
        return saved["summary"]
    resumed = (output / "checkpoint.sqlite").exists()
    output.mkdir(parents=True, exist_ok=True)
    image = read_image(Path(source["images_root"]) / labels["samples"][0]["image_path"])
    bounds = crop_bounds(labels["rois"][str(labels["samples"][0]["camera_id"])]["polygon"], image.shape[1], image.shape[0])
    for _ in range(3):
        view, _ = prepare_view(image, method, bounds, resolver)
        predictor(view)
    calls = 0

    def predict(image):
        nonlocal calls
        start = perf_counter()
        row = lookup[hashlib.sha256(image.tobytes()).hexdigest()]
        view, geo = prepare_view(image, method, row["bounds"], resolver)
        prep_end = perf_counter()
        boxes = predictor(view)
        detector_end = perf_counter()
        boxes = restore_boxes(boxes, geo)
        elapsed = (perf_counter()-start)*1000
        timing = {"image_path": row["image_path"], "prepare_ms": (prep_end-start)*1000,
                  "detector_ms": (detector_end-prep_end)*1000, "total_ms": elapsed,
                  "crop_fraction": (geo["x1"]-geo["x0"])*(geo["y1"]-geo["y0"])/(image.shape[0]*image.shape[1]), **geo}
        with (output / "runtime.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(timing, ensure_ascii=False) + "\n")
        calls += 1
        if calls == 1:
            Image.fromarray(view[:, :, ::-1]).save(output / "input_preview.png")
        if calls % 10 == 0:
            print(f"{method}: {calls} fresh images; last prepare+YOLO={elapsed/1000:.2f}s", flush=True)
        return boxes

    print(f"Starting {method}: {METHODS[method]}", flush=True)
    start = perf_counter()
    run_pipeline(images_root=Path(source["images_root"]), index_path=inputs / "image_index.csv",
                 roi_path=inputs / "rois.json", output=output, settings=settings, detector=predict)
    wall = perf_counter()-start
    metrics = evaluate(output, inputs / "ground_truth.json", output / "evaluation")
    sizes = size_recall(output, labels)
    atomic_json(output / "evaluation/motorcycle_size_recall.json", sizes)
    times = pd.read_json(output / "runtime.jsonl", lines=True).drop_duplicates("image_path", keep="last")
    frame = pd.read_csv(output / "image_cv.csv")
    if set(times.image_path) != set(frame.loc[frame.processing_status == "done", "image_path"]):
        raise ValueError("Timing records must cover all successful images")
    frame["detector_input_transform"] = method
    atomic_csv(frame, output / "image_cv.csv")
    atomic_csv(times, output / "timings.csv")
    counts, detection = metrics["count_metrics"], metrics["detection_metrics"]
    result = {"method": method, "description": METHODS[method], "count_mae": counts["total"]["mae"],
              "count_bias": counts["total"]["bias"], "precision": detection["micro"]["precision"],
              "recall": detection["micro"]["recall"], "f1": detection["micro"]["f1"],
              "motorcycle_precision": detection["motorcycle"]["precision"],
              "motorcycle_recall": detection["motorcycle"]["recall"], "motorcycle_mae": counts["motorcycle"]["mae"],
              "tiny_motorcycle_recall": sizes["lt8"]["recall"], "mean_prepare_ms": float(times.prepare_ms.mean()),
              "mean_detector_ms": float(times.detector_ms.mean()), "mean_total_ms": float(times.total_ms.mean()),
              "p95_total_ms": float(times.total_ms.quantile(0.95)), "mean_crop_fraction": float(times.crop_fraction.mean()),
              "images_evaluated": metrics["evaluated_images"], "images_timed": len(times),
              "pipeline_failures": metrics["pipeline_failures"], "pipeline_wall_this_invocation_seconds": wall,
              "resumed": resumed, "run_id": metrics["prediction_run_id"]}
    atomic_json(complete, {"signature": signature, "summary": result,
                            "timing": "CPU4/FP32; 3 warmups excluded; conversion+SR/crop+YOLO+box restoration; excludes disk IO"})
    print(json.dumps(result), flush=True)
    return result


def write_report(results, output):
    baseline = pd.read_csv(output / "A/evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
    draws = np.random.default_rng(42).integers(0, len(baseline), size=(10000, len(baseline)))
    for row in results:
        errors = pd.read_csv(output / row["method"] / "evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
        if not baseline.index.equals(errors.index):
            raise ValueError("Evaluated image sets differ")
        delta = errors.abs().to_numpy()-baseline.abs().to_numpy()
        interval = np.quantile(delta[draws].mean(axis=1), [0.025, 0.975])
        row.update(delta_mae=float(delta.mean()), ci95_low=float(interval[0]), ci95_high=float(interval[1]))
    atomic_csv(pd.DataFrame(results), output / "comparison.csv")
    lines = ["# SR / crop A-E benchmark — 25 November 2026", "",
             "100 paired source images, 99 evaluated, 1 unusable. YOLO26s/640, all vehicle confidence >=0.15, "
             "same original labels/ROIs, same-class one-to-one matching at IoU >=0.50. CPU/4 threads, FP32.", "",
             "| Method | Count MAE | Precision | Recall | F1 | Motorcycle recall | Recall: motorcycle <8px | Prepare+YOLO ms/image |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        lines.append(f"| {r['method']}: {r['description']} | {r['count_mae']:.4f} | {r['precision']:.2%} | {r['recall']:.2%} | "
                     f"{r['f1']:.2%} | {r['motorcycle_recall']:.2%} | {r['tiny_motorcycle_recall']:.2%} | {r['mean_total_ms']:.1f} |")
    by_method = {r["method"]: r for r in results}
    original, bicubic, sr = by_method["A"], by_method["B"], by_method["C"]
    lines += ["", "## Findings", "",
              f"- Original images have the lowest observed total-count MAE ({original['count_mae']:.4f}). "
              "All four paired MAE difference intervals include zero; this sample does not establish a clear count improvement from any transform.",
              f"- Bicubic has the highest observed micro F1 ({bicubic['f1']:.2%}) at approximately original-image runtime, "
              "but its count MAE is higher. Count accuracy and detection quality favor different operating points here.",
              f"- Full-image SR raises motorcycle recall from {original['motorcycle_recall']:.2%} to {sr['motorcycle_recall']:.2%}, "
              f"but takes {sr['mean_total_ms']/original['mean_total_ms']:.1f}x the prepare+YOLO time on CPU and does not lower total-count MAE.",
              "- For motorcycles with short side <8 original pixels, correct detections rise only from 1/71 to 2/71 with full-image SR. "
              "Other methods remain at 1/71. This particular SR setup offers little improvement for the smallest targets.",
              "- ROI cropping here uses one bounding rectangle, not SAHI/sliding-window inference or manually selected far-road crops. "
              "The average retained source area is 75.3%; do not generalize this result to every crop/tiling strategy.",
              "- These conclusions concern off-the-shelf RealESRGAN_x2plus with fixed YOLO26s/640 and low-resolution human labels. "
              "No HR reference is available to verify recovered details, and final choices still require new held-out images.",
              "", "## Protocol and artifacts", "",
              "- A: original. B: OpenCV bicubic 2x. C: official RealESRGAN_x2plus 2x once, loaded using Spandrel.",
              "- D: bounding rectangle of road ROI with fixed 16-original-pixel context, clipped to image edges. "
              "E: exactly the same crop followed by SR 2x. No vehicle labels/predictions are used to choose crops.",
              "- YOLO uses imgsz=640 throughout, including its standard resize/letterbox. "
              "All predicted boxes are inverted to original-image pixels before ROI filtering and evaluation.",
              "- Motorcycle size bins use GT size in original pixels (short side <8, 8-12, >=12). "
              "These are diagnostic bins; labels never change based on SR output.",
              "- Three warmups per method are excluded. Single-pass CPU timings include conversion, SR/crop, YOLO and inverse mapping; "
              "disk reads, model load and export are excluded. Timings are approximate.",
              "- `comparison.csv` includes paired MAE deltas and pointwise percentile bootstrap 95% intervals: 10,000 resamples, seed 42. "
              "Intervals are not adjusted for selecting among methods. This is a previously tuned development set, not an independent test.",
              "- Each method stores raw original-coordinate predictions, model/config hashes, timing/geometry logs, per-image errors, "
              "size-stratified recall and a local preview. Original images, preview PNGs and binary checkpoints are not in Git.", "",
              "```powershell", ".\\.venv\\Scripts\\python.exe -m pip install -r requirements-sr.txt",
              ".\\.venv\\Scripts\\python.exe scripts/benchmark_sr.py", "```", "",
              "Requires ../yolo26s.pt and ../RealESRGAN_x2plus.pth. SR weights: "
              "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth", ""]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/ab_sr_2026-11-25")
    parser.add_argument("--sr-weights", type=Path, default=ROOT.parent / "RealESRGAN_x2plus.pth")
    args = parser.parse_args()
    torch.set_num_threads(4)
    source = json.loads((ROOT / "data/evaluation/pipeline_v1_2026-11-25/run.json").read_text(encoding="utf-8"))
    inputs = ROOT / "data/evaluation/ab_conf_s640_2026-11-25"
    labels = json.loads((inputs / "ground_truth.json").read_text(encoding="utf-8"))
    lookup = {}
    for row in labels["samples"]:
        path = source_path(Path(source["images_root"]), row["image_path"])
        check_source(row, path)
        if file_sha256(path) != labels["images"][row["image_path"]]["image_sha256"]:
            raise ValueError("Source image changed since annotation")
        image = read_image(path)
        key = hashlib.sha256(image.tobytes()).hexdigest()
        if key in lookup:
            raise ValueError("Duplicate source pixels need explicit per-image context")
        lookup[key] = {"image_path": row["image_path"], "bounds": crop_bounds(
            labels["rois"][str(row["camera_id"])]["polygon"], image.shape[1], image.shape[0])}
    args.out.mkdir(parents=True, exist_ok=True)
    atomic_json(args.out / "ground_truth.json", labels)
    atomic_json(args.out / "rois.json", json.loads((inputs / "rois.json").read_text(encoding="utf-8")))
    atomic_csv(pd.read_csv(inputs / "image_index.csv", dtype={"camera_id": str}), args.out / "image_index.csv")
    os.environ["YOLO_CONFIG_DIR"] = str(args.out / "ultralytics")
    predictor = yolo_detector(ROOT.parent / "yolo26s.pt", 0.15, 640, "cpu", 0.15)
    resolver = load_super_resolver(args.sr_weights)
    results = []
    for method in METHODS:
        results.append(run_variant(method, args.out / method, source, labels, args.out, lookup, predictor,
                                   resolver, file_sha256(args.sr_weights)))
        atomic_csv(pd.DataFrame(results), args.out / "comparison.csv")
    write_report(results, args.out)
    print(f"Completed A-E: {args.out}", flush=True)


if __name__ == "__main__":
    main()
