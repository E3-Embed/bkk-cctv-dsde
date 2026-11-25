"""Paired full-frame vs full-frame plus SAHI benchmark on frozen CCTV inputs."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sahi.postprocess.combine import GreedyNMMPostprocess
from sahi.prediction import ObjectPrediction
from sahi.slicing import get_slice_bboxes
import torch

from benchmark_sr import ROOT, size_recall
from bkkcctv.vision.evaluation import evaluate, file_sha256, inside_roi, iou, pixel_boxes
from bkkcctv.vision.pipeline import atomic_csv, atomic_json, run_pipeline, yolo_detector
from bkkcctv.vision.quality import read_image


def sliced_predict(image, predictor, merge):
    h, w = image.shape[:2]
    tiles = get_slice_bboxes(h, w, slice_height=192, slice_width=192,
                             overlap_height_ratio=0.2, overlap_width_ratio=0.2)
    candidates = []
    for x, y, right, bottom in [(0, 0, w, h), *tiles]:
        for box in predictor(image[y:bottom, x:right]):
            x1, y1, x2, y2 = box["xyxy"]
            candidates.append(ObjectPrediction(bbox=[x+x1, y+y1, x+x2, y+y2],
                                               category_id=box["class_id"], score=box["confidence"]))
    merged = merge(candidates) if candidates else []
    boxes = [{"class_id": p.category.id, "confidence": p.score.value, "xyxy": p.bbox.to_xyxy()}
             for p in merged]
    return boxes, len(tiles) + 1


def write_motorcycle_diagnostics(output, labels):
    """Recall bins use GT size. Precision bins use predicted size, including unmatched predictions."""
    sample = {row["image_path"]: row for row in labels["samples"]}
    rows = []
    for variant in ["A", "B"]:
        folder = output / variant
        bins = size_recall(folder, labels)
        for group in bins.values():
            group.update(predictions=0, matched_predictions=0, duplicate_fp=0)
        predictions = {}
        for line in (folder / "detections.jsonl").read_text(encoding="utf-8").splitlines():
            box = json.loads(line)
            if box["class_id"] == 3:
                predictions.setdefault(box["image_path"], []).append(box)
        for path, item in labels["images"].items():
            if item["status"] != "annotated":
                continue
            width, height = item["width"], item["height"]
            polygon = labels["rois"][str(sample[path]["camera_id"])]["polygon"]
            truth = [b for b in pixel_boxes(item["boxes"], width, height)
                     if b["class_id"] == 3 and inside_roi(b, polygon, width, height)]
            matched = set()
            for box in sorted(predictions.get(path, []), key=lambda b: b["confidence"], reverse=True):
                if not inside_roi(box, polygon, width, height):
                    continue
                x1, y1, x2, y2 = box["xyxy"]
                short = min(x2-x1, y2-y1)
                group = bins["lt8" if short < 8 else "8to12" if short < 12 else "ge12"]
                group["predictions"] += 1
                overlaps = [iou(box["xyxy"], b["xyxy"]) for b in truth]
                score, idx = max(((v, i) for i, v in enumerate(overlaps) if i not in matched), default=(-1, -1))
                if score >= .5:
                    matched.add(idx)
                    group["matched_predictions"] += 1
                elif max(overlaps, default=0) >= .5:
                    group["duplicate_fp"] += 1
        official = json.loads((folder / "evaluation/metrics.json").read_text())["detection_metrics"]["motorcycle"]
        assert sum(g["matched_predictions"] for g in bins.values()) == official["tp"]
        assert sum(g["predictions"] for g in bins.values()) == official["tp"] + official["fp"]
        for size, group in bins.items():
            rows.append(dict(variant=variant, short_side=size, **group,
                             precision=group["matched_predictions"]/group["predictions"] if group["predictions"] else None))
    atomic_csv(pd.DataFrame(rows), output / "motorcycle_sizes.csv")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/ab_sahi_2026-11-26")
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=False)  # Timing requires fresh predictions.
    os.environ["YOLO_CONFIG_DIR"] = str(output.resolve() / "ultralytics")
    inputs = ROOT / "data/evaluation/ab_sr_2026-11-25"
    source = json.loads((inputs / "A/run.json").read_text(encoding="utf-8"))
    original = json.loads((ROOT / "data/evaluation/pipeline_v1_2026-11-25/run.json").read_text(encoding="utf-8"))
    labels_path = inputs / "ground_truth.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    images = Path(source["images_root"])
    warmup = read_image(images / labels["samples"][0]["image_path"])
    weights = ROOT.parent / "yolo26s.pt"
    assert file_sha256(weights) == source["settings"]["model_sha256"]
    settings = dict(original["settings"], model=str(weights.resolve()), conf=0.15, motorcycle_conf=0.15,
                    benchmark_threads=4)
    settings.pop("run_id")
    torch.set_num_threads(4)
    predictor = yolo_detector(weights, 0.15, 640, "cpu", 0.15)
    merge = GreedyNMMPostprocess(match_threshold=0.5, match_metric="IOS", class_agnostic=False)
    summary = []
    paired_errors = {}
    for variant in ["A", "B"]:
        folder = output / variant
        def infer(image):
            if variant == "A":
                return predictor(image), 1
            return sliced_predict(image, predictor, merge)

        for _ in range(3):
            infer(warmup)
        torch.set_num_threads(4)
        timings = []
        def timed(image):
            start = perf_counter()
            boxes, calls = infer(image)
            timings.append({"inference_ms": (perf_counter()-start)*1000, "yolo_calls": calls})
            return boxes

        config = dict(settings, variant=variant)
        if variant == "B":
            config.update(slice_size=192, overlap=0.2, full_frame=True, merge="classwise GreedyNMM IOS 0.5",
                          sahi_version=version("sahi"))
        run_pipeline(images_root=images, index_path=inputs / "image_index.csv", roi_path=inputs / "rois.json",
                     output=folder, settings=config, detector=timed)
        frame = pd.read_csv(folder / "image_cv.csv")
        assert len(timings) == len(frame) == len(labels["samples"]) and frame.processing_status.eq("done").all()
        times = pd.DataFrame(timings)
        atomic_csv(times, folder / "timings.csv")
        metrics = evaluate(folder, labels_path, folder / "evaluation")
        sizes = size_recall(folder, labels)
        atomic_json(folder / "evaluation/motorcycle_size_recall.json", sizes)
        detection = metrics["detection_metrics"]
        moto = detection["motorcycle"]
        assert sum(group["tp"] for group in sizes.values()) == moto["tp"]
        summary.append(dict(variant=variant, count_mae=metrics["count_metrics"]["total"]["mae"],
                            bias=metrics["count_metrics"]["total"]["bias"], f1=detection["micro"]["f1"],
                            motorcycle_precision=moto["precision"], motorcycle_recall=moto["recall"],
                            motorcycle_tp=moto["tp"], motorcycle_fp=moto["fp"],
                            mean_ms=times.inference_ms.mean(), p95_ms=times.inference_ms.quantile(.95),
                            mean_yolo_calls=times.yolo_calls.mean()))
        paired_errors[variant] = pd.read_csv(folder / "evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
        print(summary[-1], flush=True)
    a, b = paired_errors["A"], paired_errors["B"]
    assert a.index.equals(b.index) and a.index.is_unique
    delta = (b.abs() - a.abs()).rename("delta_abs_error")
    draws = np.random.default_rng(42).choice(delta.to_numpy(), (10000, len(delta)))
    atomic_csv(pd.DataFrame(summary), output / "comparison.csv")
    atomic_csv(pd.concat([a.rename("error_A"), b.rename("error_B"), delta], axis=1).reset_index(), output / "paired.csv")
    atomic_json(output / "paired_summary.json", dict(delta_mae=delta.mean(), ci95=np.quantile(draws.mean(axis=1), [.025,.975]).tolist(),
                improved=int((delta < 0).sum()), equal=int((delta == 0).sum()), worse=int((delta > 0).sum())))
    write_motorcycle_diagnostics(output, labels)


if __name__ == "__main__":
    main()
