"""Compare fine-tuned YOLO26s with full-frame and class-selective SAHI."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sahi.postprocess.combine import GreedyNMMPostprocess
import torch

from benchmark_sahi import sliced_predict
from benchmark_sr import size_recall
from evaluate_finetuned import (MOTORCYCLE, ROOT, atomic_csv, atomic_json, file_sha256,
                               predict_split, score_records, source_path, vehicle_detector)
from bkkcctv.vision.quality import read_image


def motorcycle_only(full, sahi):
    rows = []
    for a, b in zip(full, sahi, strict=True):
        if a["image_path"] != b["image_path"] or a["processing_status"] != b["processing_status"]:
            raise ValueError("Comparison requires the same input image and quality result")
        detections = ([box for box in a["detections"] if box["class_id"] != MOTORCYCLE]
                      + [box for box in b["detections"] if box["class_id"] == MOTORCYCLE])
        flags = set(a["quality_flags"]) - {"low_detection_confidence"}
        if any(box["inside_roi"] and box["confidence"] < 0.4 for box in detections):
            flags.add("low_detection_confidence")
        rows.append({**a, "detections": detections, "n_motorcycle": b["n_motorcycle"],
                     "n_vehicle": sum(box["inside_roi"] for box in detections),
                     "quality_flags": sorted(flags), "quality_status": "needs_review" if flags else "valid"})
    return rows


def timed_split(model, labels, images, cutoffs, use_sahi, merge):
    times = []

    def wrap(predict):
        def detect(image):
            start = perf_counter()
            boxes, calls = sliced_predict(image, predict, merge) if use_sahi else (predict(image), 1)
            times.append({"inference_ms": 1000*(perf_counter()-start), "yolo_calls": calls})
            return boxes
        return detect

    records = predict_split(model, labels, images, *cutoffs, wrap_detector=wrap)
    if len(times) != len(records) or any(r["processing_status"] != "done" for r in records):
        raise ValueError("Every frame must run inference for the timing comparison")
    timings = pd.DataFrame(times)
    timings.insert(0, "image_path", [r["image_path"] for r in records])
    return records, timings


def paired_result(folder, variant):
    def errors(name):
        table = pd.read_csv(folder / name / "evaluation/per_image.csv").set_index("image_path").sort_index()
        return table.error_total.abs()

    baseline, candidate = errors("full"), errors(variant)
    if not baseline.index.equals(candidate.index):
        raise ValueError("Paired comparison requires identical frames")
    delta = candidate - baseline
    samples = np.random.default_rng(42).choice(delta.to_numpy(), (10000, len(delta)))
    lo, hi = np.quantile(samples.mean(axis=1), [.025, .975])
    return {"delta_mae": float(delta.mean()), "ci95_low": float(lo), "ci95_high": float(hi),
            "improved": int((delta < 0).sum()), "tied": int((delta == 0).sum()), "worse": int((delta > 0).sum())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=ROOT / "data/evaluation/finetune_yolo26s_cctv_v1")
    parser.add_argument("--weights", type=Path, default=ROOT.parent /
                        "cctv_label_600_2026-11-25/training_runs/yolo26s_cctv_v1/weights/best.pt")
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/finetune_yolo26s_sahi")
    args = parser.parse_args()
    model_sha = file_sha256(args.weights)
    operating = json.loads((args.reference / "selected_thresholds.json").read_text(encoding="utf-8"))["finetuned"]
    cutoffs = (operating["motorcycle_conf"], operating["other_conf"])
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out / ".gitignore").write_text("ultralytics/\n", encoding="utf-8")
    os.environ["YOLO_CONFIG_DIR"] = str(args.out.resolve() / "ultralytics")
    from ultralytics import YOLO

    torch.set_num_threads(4)
    model = YOLO(str(args.weights))
    merge = GreedyNMMPostprocess(match_threshold=0.5, match_metric="IOS", class_agnostic=False)
    sahi_settings = {"sahi": version("sahi"), "slice_px": 192, "overlap_requested": 0.2,
                     "full_frame": True, "merge": "class-aware GreedyNMM IoS 0.50"}
    summary, pairs, sizes = [], [], []
    for split, expected in (("val", 95), ("test", 98)):
        reference = args.reference / split
        run = json.loads((reference / "finetuned/run.json").read_text(encoding="utf-8"))
        if model_sha != run["model_sha256"]:
            raise ValueError("best.pt differs from the previously evaluated checkpoint")
        images = Path(run["images_root"])
        labels = json.loads((reference / "ground_truth.json").read_text(encoding="utf-8"))
        if len(labels["samples"]) != expected:
            raise ValueError(f"Unexpected size of {split} split")
        folder = args.out / split
        folder.mkdir()
        labels_path = folder / "ground_truth.json"
        atomic_json(labels_path, labels)
        warmup = read_image(source_path(images, labels["samples"][0]["image_path"]))
        predict = vehicle_detector(model, *cutoffs)
        predict(warmup)  # Initialize the model backend before forcing the thread setting.
        torch.set_num_threads(4)
        for _ in range(3):
            sliced_predict(warmup, predict, merge)
        variants = {}
        for name in ("full", "sahi_all"):
            records, times = timed_split(model, labels, images, cutoffs, name == "sahi_all", merge)
            variants[name] = (records, times)
            print(f"{split}/{name}: {len(records)} images inferred", flush=True)
        baseline, _ = variants["full"]
        sliced, sliced_times = variants["sahi_all"]
        variants["sahi_motorcycle"] = (motorcycle_only(baseline, sliced), sliced_times)
        for name, (records, times) in variants.items():
            location = folder / name
            config = sahi_settings if name != "full" else {}
            metrics = score_records(location, records, labels, labels_path, images, operating, model_sha,
                                    transform=name, torch_threads=torch.get_num_threads(), **config)
            if name == "full":
                columns = [pd.read_csv(p / "evaluation/per_image.csv")
                           for p in (reference / "finetuned", location)]
                pd.testing.assert_frame_equal(*columns)
            else:
                pairs.append({"split": split, "method": name, **paired_result(folder, name)})
            if name != "sahi_motorcycle":
                atomic_csv(times, location / "timings.csv")
            recall = size_recall(location, labels)
            counts, detection = metrics["count_metrics"], metrics["detection_metrics"]
            moto = detection["motorcycle"]
            if sum(x["tp"] for x in recall.values()) != moto["tp"]:
                raise ValueError("Size strata do not reconcile with all motorcycle matches")
            for group, result in recall.items():
                sizes.append({"split": split, "method": name, "short_side_px": group, **result})
            row = {"split": split, "method": name, "images": expected, "count_mae": counts["total"]["mae"],
                   "bias": counts["total"]["bias"], "motorcycle_mae": counts["motorcycle"]["mae"],
                   "micro_f1": detection["micro"]["f1"], **{f"moto_{k}": v for k, v in moto.items()},
                   "mean_ms": float(times.inference_ms.mean()), "yolo_calls_mean": float(times.yolo_calls.mean()),
                   "timing_source": "shared_sahi_all" if name == "sahi_motorcycle" else name}
            summary.append(row)
            print(row, flush=True)
        atomic_csv(pd.DataFrame(summary), args.out / "comparison.csv")
        atomic_csv(pd.DataFrame(pairs), args.out / "paired_mae.csv")
        atomic_csv(pd.DataFrame(sizes), args.out / "motorcycle_sizes.csv")


if __name__ == "__main__":
    main()
