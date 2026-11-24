"""Independent box labels and ROI-scoped evaluation at the saved operating thresholds."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import cv2
import pandas as pd

from .pipeline import VEHICLES, atomic_csv, atomic_json, digest
from .quality import roi_contour


def load_run(folder):
    manifest = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    frame = pd.read_csv(folder / "image_cv.csv", dtype={"camera_id": str}, keep_default_na=False)
    if frame.image_path.duplicated().any():
        raise ValueError("Run contains duplicate image paths")
    return manifest, frame


def source_path(root, relative):
    path = (root / relative).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Image must be inside the source image folder")
    return path


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_source(row, path):
    """The index's blank hint is not exported; try its supported original encodings."""
    stat = path.stat()
    candidates = [digest([str(path.resolve()), [stat.st_size, stat.st_mtime_ns], str(row["camera_id"]),
                          str(row["captured_at"]), hint]) for hint in ["False", "True", "", "0", "1"]]
    if row["input_fingerprint"] not in candidates:
        raise ValueError("Source image changed since inference. Rerun the pipeline before labeling.")


def open_labels(run_folder, labels_path):
    manifest, frame = load_run(run_folder)
    if labels_path.exists():
        labels = json.loads(labels_path.read_text(encoding="utf-8"))
        if labels.get("version") != 1 or labels.get("box_coordinates") != "normalized_xyxy":
            raise ValueError("Unsupported ground-truth format")
        if labels["source_run_id"] != manifest["run_id"]:
            raise ValueError("Labels belong to another source run; choose the original --run or a new --labels file")
        columns = ["image_path", "camera_id", "captured_at", "input_fingerprint", "width", "height"]
        if digest(labels["samples"]) != digest(frame[columns].to_dict("records")):
            raise ValueError("Source run selection changed. Use a new label file.")
    else:
        columns = ["image_path", "camera_id", "captured_at", "input_fingerprint", "width", "height"]
        labels = {"version": 1, "box_coordinates": "normalized_xyxy", "source_run_id": manifest["run_id"],
                  "classes": {str(key): value for key, value in VEHICLES.items()}, "rois": manifest["rois"],
                  "samples": frame[columns].to_dict("records"), "images": {}}
    return manifest, labels


def validate_boxes(boxes):
    for box in boxes:
        if box["class_id"] not in VEHICLES:
            raise ValueError("Unknown vehicle class")
        x1, y1, x2, y2 = box["xyxy"]
        if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
            raise ValueError("Boxes must have positive area and coordinates within 0..1")


def save_annotation(labels, destination, row, path, width, height, boxes, status, annotator, notes):
    if status not in {"annotated", "unusable"}:
        raise ValueError("Choose annotated or unusable")
    if not annotator.strip():
        raise ValueError("Enter your annotator name")
    if status == "unusable" and not notes.strip():
        raise ValueError("Explain why the image is unusable in Notes")
    validate_boxes(boxes)
    check_source(row, path)
    item = {"status": status, "width": width, "height": height,
            "boxes": boxes if status == "annotated" else [], "image_sha256": file_sha256(path),
            "annotator": annotator.strip(), "notes": notes.strip(),
            "updated_at": datetime.now(timezone.utc).isoformat()}
    updated = {**labels, "images": {**labels["images"], row["image_path"]: item}}
    destination.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(destination, updated)
    return updated


def pixel_boxes(boxes, width, height):
    return [{**box, "xyxy": [v * (width if i % 2 == 0 else height) for i, v in enumerate(box["xyxy"])]}
            for box in boxes]


def inside_roi(box, polygon, width, height):
    x1, _, x2, y2 = box["xyxy"]
    return cv2.pointPolygonTest(roi_contour(polygon, width, height), ((x1+x2)/2, y2), False) >= 0


def iou(a, b):
    intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - intersection
    return intersection / union if union > 0 else 0.0


def match_boxes(ground_truth, predictions, threshold):
    """Confidence-descending, same-class, one-to-one greedy IoU matching."""
    totals = {key: {"tp": 0, "fp": 0, "fn": 0} for key in VEHICLES}
    matched = set()
    for prediction in sorted(predictions, key=lambda box: box["confidence"], reverse=True):
        cls = prediction["class_id"]
        candidates = [(iou(prediction["xyxy"], truth["xyxy"]), i)
                      for i, truth in enumerate(ground_truth)
                      if i not in matched and truth["class_id"] == cls]
        overlap, index = max(candidates, default=(-1, -1))
        if overlap >= threshold:
            matched.add(index)
            totals[cls]["tp"] += 1
        else:
            totals[cls]["fp"] += 1
    for index, truth in enumerate(ground_truth):
        if index not in matched:
            totals[truth["class_id"]]["fn"] += 1
    return totals


def evaluate(run_folder, labels_path, output, iou_threshold=0.5, images_root=None):
    if not 0 < iou_threshold <= 1:
        raise ValueError("IoU threshold must be in (0, 1]")
    manifest, frame = load_run(run_folder)
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    if labels.get("version") != 1 or labels.get("box_coordinates") != "normalized_xyxy":
        raise ValueError("Unsupported ground-truth format")
    source_rows = {row["image_path"]: row for row in labels["samples"]}
    rows = {row["image_path"]: row for row in frame.to_dict("records")}
    completed = {path: item for path, item in labels["images"].items() if item["status"] == "annotated"}
    if not completed:
        raise ValueError("No completed annotations yet. Label and save images before evaluating.")
    if not set(completed) <= set(rows) or not set(completed) <= set(source_rows):
        raise ValueError("Prediction run must include every completed annotated image")
    predictions = {path: [] for path in completed}
    with (run_folder / "detections.jsonl").open(encoding="utf-8") as file:
        for line in file:
            box = json.loads(line)
            if box["image_path"] in predictions:
                predictions[box["image_path"]].append(box)
    root = images_root or Path(manifest["images_root"])
    per_image, detection_totals = [], {cls: Counter(tp=0, fp=0, fn=0) for cls in VEHICLES}
    failures = 0
    for relative, item in completed.items():
        row, source = rows[relative], source_rows[relative]
        if row["input_fingerprint"] != source["input_fingerprint"]:
            raise ValueError(f"Prediction input differs from labeled source: {relative}")
        path = source_path(root, relative)
        if file_sha256(path) != item["image_sha256"]:
            raise ValueError(f"Image changed after annotation: {relative}")
        camera = str(row["camera_id"])
        if labels["rois"].get(camera) != manifest["rois"].get(camera):
            raise ValueError(f"ROI changed for camera {camera}; compare runs with identical ROIs")
        polygon = labels["rois"][camera]["polygon"]
        width, height = item["width"], item["height"]
        validate_boxes(item["boxes"])
        truth = [box for box in pixel_boxes(item["boxes"], width, height)
                 if inside_roi(box, polygon, width, height)]
        failed = row["processing_status"] != "done"
        failures += int(failed)
        detected = [] if failed else [box for box in predictions[relative]
                                      if inside_roi(box, polygon, width, height)]
        matched = match_boxes(truth, detected, iou_threshold)
        counts_gt = Counter(box["class_id"] for box in truth)
        counts_pred = Counter(box["class_id"] for box in detected)
        result = {"image_path": relative, "camera_id": camera, "pipeline_failed": failed}
        for cls, name in VEHICLES.items():
            detection_totals[cls].update(matched[cls])
            result.update({f"gt_{name}": counts_gt[cls], f"pred_{name}": counts_pred[cls],
                           f"error_{name}": counts_pred[cls]-counts_gt[cls]})
        result.update(gt_total=len(truth), pred_total=len(detected), error_total=len(detected)-len(truth))
        per_image.append(result)
    table = pd.DataFrame(per_image)
    count_metrics = {}
    for name in [*VEHICLES.values(), "total"]:
        errors = table[f"error_{name}"]
        count_metrics[name] = {"mae": float(errors.abs().mean()), "rmse": float((errors**2).mean()**0.5),
                               "bias": float(errors.mean()), "exact_count_rate": float((errors == 0).mean())}
    detection_metrics = {}
    overall = Counter(tp=0, fp=0, fn=0)
    for cls in VEHICLES:
        overall.update(detection_totals[cls])
    for name, totals in [(VEHICLES[cls], detection_totals[cls]) for cls in VEHICLES] + [("micro", overall)]:
        tp, fp, fn = totals["tp"], totals["fp"], totals["fn"]
        detection_metrics[name] = {**dict(totals), "precision": tp/(tp+fp) if tp+fp else None,
                                   "recall": tp/(tp+fn) if tp+fn else None,
                                   "f1": 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    summary = {"prediction_run_id": manifest["run_id"], "label_source_run_id": labels["source_run_id"],
               "sample_images": len(labels["samples"]), "evaluated_images": len(completed),
               "unusable_images": sum(item["status"] == "unusable" for item in labels["images"].values()),
               "unannotated_images": len(labels["samples"])-len(labels["images"]),
               "pipeline_failures": failures, "failure_policy": "no predictions; GT vehicles become false negatives",
               "iou_threshold": iou_threshold, "matching": "confidence-descending same-class greedy one-to-one",
               "scope": "ROI; raw predictions at saved thresholds; no human corrections; not mAP",
               "count_metrics": count_metrics, "detection_metrics": detection_metrics}
    output.mkdir(parents=True, exist_ok=True)
    atomic_csv(table, output / "per_image.csv")
    atomic_json(output / "metrics.json", summary)
    return summary
