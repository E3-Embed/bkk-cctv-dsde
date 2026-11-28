"""Calibrate confidence on validation, then compare two YOLO26s checkpoints on test."""
import argparse
import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from bkkcctv.vision.evaluation import evaluate, file_sha256, inside_roi, pixel_boxes, source_path, validate_boxes
from bkkcctv.vision.pipeline import VEHICLES, atomic_csv, atomic_json, digest, process_image

THRESHOLDS = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60)
MOTORCYCLE = 3
ID_BY_NAME = {name: key for key, name in VEHICLES.items()}


def load_split(split, dataset, config, images_root, manifest, rois):
    images, samples = {}, []
    for line in (dataset / config[split]).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        relative = Path(line).as_posix()
        row = manifest.loc[relative]
        source = row.source_image_path
        source_sha = file_sha256(source_path(images_root, source))
        if (row.split != split or source in images or source_sha != row.sha256
                or str(row.camera_id) not in rois):
            raise ValueError(f"Split, SHA or ROI mismatch for {relative}")
        label_path = dataset / "labels" / split / Path(relative).with_suffix(".txt").name
        boxes = []
        for label in label_path.read_text(encoding="utf-8-sig").splitlines():
            if not label.strip():
                continue
            cls, cx, cy, w, h = map(float, label.split())
            if cls not in config["names"] or not np.isfinite([cx, cy, w, h]).all():
                raise ValueError(f"Invalid label in {label_path}")
            xyxy = [cx-w/2, cy-h/2, cx+w/2, cy+h/2]
            if min(xyxy) < -1e-5 or max(xyxy) > 1+1e-5:
                raise ValueError(f"Box outside frame in {label_path}")
            boxes.append({"class_id": ID_BY_NAME[config["names"][cls]],
                          "xyxy": np.clip(xyxy, 0, 1).tolist()})
        validate_boxes(boxes)
        width, height = int(row.width), int(row.height)
        samples.append({"image_path": source, "camera_id": str(row.camera_id), "captured_at": row.captured_at,
                        "input_fingerprint": source_sha, "width": width, "height": height})
        images[source] = {"status": "annotated", "width": width, "height": height, "boxes": boxes,
                          "image_sha256": source_sha, "label_sha256": file_sha256(label_path)}
    camera_rois = {r["camera_id"]: rois[r["camera_id"]] for r in samples}
    return {"version": 1, "box_coordinates": "normalized_xyxy", "samples": samples, "images": images,
            "rois": camera_rois, "source_run_id": digest({"images": images, "rois": camera_rois})}


def vehicle_detector(model, motorcycle_conf, other_conf):
    class_ids = {key: ID_BY_NAME[name] for key, name in model.names.items() if name in ID_BY_NAME}
    if sorted(class_ids.values()) != sorted(VEHICLES):
        raise ValueError(f"Unexpected model classes: {model.names}")
    candidate_conf = float(np.nextafter(np.float32(min(motorcycle_conf, other_conf)), np.float32(0)))

    def detect(image):
        output = model.predict(image, classes=list(class_ids), conf=candidate_conf,
                               imgsz=640, device="cpu", verbose=False)[0].boxes
        detections = []
        for box, native_id, confidence in zip(output.xyxy.tolist(), output.cls.tolist(), output.conf.tolist()):
            class_id = class_ids[int(native_id)]
            cutoff = motorcycle_conf if class_id == MOTORCYCLE else other_conf
            if confidence >= cutoff:
                detections.append({"class_id": class_id, "confidence": confidence, "xyxy": box})
        return detections

    return detect


def predict_split(model, labels, images_root, motorcycle_conf, other_conf, wrap_detector=None):
    detect = vehicle_detector(model, motorcycle_conf, other_conf)
    if wrap_detector is not None:
        detect = wrap_detector(detect)
    settings = {"quality_only": False, "preprocess": "none", "gamma": 0.8, "clip_limit": 2.0,
                "enhance_flagged_only": False, "review_conf": 0.4}
    records = []
    for row in labels["samples"]:
        camera = row["camera_id"]
        source = source_path(images_root, row["image_path"])
        record = process_image(row, source, labels["rois"][camera], {}, settings, detect)
        if (record.get("width"), record.get("height")) != (row["width"], row["height"]):
            raise ValueError(f"Decoded size differs from source manifest: {source}")
        records.append({**record, "input_fingerprint": row["input_fingerprint"]})
    return records


def select_thresholds(records, labels):
    gt_total, gt_moto, moto_scores, other_scores = [], [], [], []
    for row in records:
        label = labels["images"][row["image_path"]]
        polygon = labels["rois"][row["camera_id"]]["polygon"]
        truth = [b for b in pixel_boxes(label["boxes"], label["width"], label["height"])
                 if inside_roi(b, polygon, label["width"], label["height"])]
        gt_total.append(len(truth))
        gt_moto.append(sum(b["class_id"] == MOTORCYCLE for b in truth))
        inside = [b for b in row["detections"] if b["inside_roi"]]
        moto_scores.append(np.array([b["confidence"] for b in inside if b["class_id"] == MOTORCYCLE]))
        other_scores.append(np.array([b["confidence"] for b in inside if b["class_id"] != MOTORCYCLE]))
    sweep = []
    for motorcycle_conf in THRESHOLDS:
        moto = np.array([(scores >= motorcycle_conf).sum() for scores in moto_scores])
        for other_conf in THRESHOLDS:
            others = np.array([(scores >= other_conf).sum() for scores in other_scores])
            error = moto + others - gt_total
            sweep.append({"motorcycle_conf": motorcycle_conf, "other_conf": other_conf,
                          "count_mae": float(abs(error).mean()), "bias": float(error.mean()),
                          "motorcycle_mae": float(abs(moto-gt_moto).mean())})
    sweep.sort(key=lambda row: (row["count_mae"], row["motorcycle_mae"], abs(row["bias"]),
                                -row["motorcycle_conf"], -row["other_conf"]))
    return sweep


def score(folder, model, labels, label_path, images_root, operating, model_sha):
    records = predict_split(model, labels, images_root, operating["motorcycle_conf"], operating["other_conf"])
    return score_records(folder, records, labels, label_path, images_root, operating, model_sha)


def score_records(folder, records, labels, label_path, images_root, operating, model_sha, **run_settings):
    folder.mkdir()
    atomic_csv(pd.DataFrame([{k: v for k, v in row.items() if k not in {"detections", "pixel_hash"}}
                            for row in records]), folder / "image_cv.csv")
    detections = (json.dumps({"image_path": r["image_path"], **box}, ensure_ascii=False) + "\n"
                  for r in records for box in r["detections"])
    (folder / "detections.jsonl").write_text("".join(detections), encoding="utf-8")
    run = {"images_root": str(images_root), "rois": labels["rois"], "model_sha256": model_sha,
           "imgsz": 640, "device": "cpu", **{k: operating[k] for k in ("motorcycle_conf", "other_conf")},
           **run_settings}
    atomic_json(folder / "run.json", {**run, "run_id": digest(run)})
    metrics = evaluate(folder, label_path, folder / "evaluation")
    if metrics["evaluated_images"] != len(labels["samples"]):
        raise ValueError("Evaluation coverage changed")
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT.parent / "cctv_label_600_2026-11-25")
    parser.add_argument("--images", type=Path, default=ROOT.parent / "Datasets/CCTV/cctv_images")
    parser.add_argument("--out", type=Path, default=ROOT / "data/evaluation/finetune_yolo26s_cctv_v1")
    args = parser.parse_args()
    dataset, images, out = args.dataset.resolve(), args.images.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / ".gitignore").write_text("ultralytics/\n", encoding="utf-8")
    os.environ["YOLO_CONFIG_DIR"] = str(out / "ultralytics")
    from ultralytics import YOLO

    config = yaml.safe_load((dataset / "dataset.yaml").read_text(encoding="utf-8"))
    manifest = pd.read_csv(dataset / "manifest.csv", dtype={"camera_id": str}).set_index("image_path")
    rois = json.loads((ROOT / "data/annotations/camera_rois.json").read_text(encoding="utf-8"))["cameras"]
    train_run = dataset / "training_runs/yolo26s_cctv_v1"
    weights = {"baseline": ROOT.parent / "yolo26s.pt", "finetuned": train_run / "weights/best.pt"}
    torch.set_num_threads(4)
    models = {name: YOLO(str(path)) for name, path in weights.items()}
    hashes = {name: file_sha256(path) for name, path in weights.items()}
    training = pd.read_csv(train_run / "results.csv")
    atomic_csv(training, out / "training_results.csv")
    print(f"Found {len(training)} training epochs", flush=True)

    selected, summaries = {}, []
    for split in ("val", "test"):
        labels = load_split(split, dataset, config, images, manifest, rois)
        expected = {"val": 95, "test": 98}[split]
        if len(labels["samples"]) != expected:
            raise ValueError(f"Expected {expected} labeled {split} images")
        split_dir = out / split
        split_dir.mkdir()
        label_path = split_dir / "ground_truth.json"
        atomic_json(label_path, labels)
        for name, model in models.items():
            if split == "val":
                records = predict_split(model, labels, images, min(THRESHOLDS), min(THRESHOLDS))
                sweep = select_thresholds(records, labels)
                atomic_csv(pd.DataFrame(sweep), split_dir / f"{name}_confidence_sweep.csv")
                selected[name] = sweep[0]
            metrics = score(split_dir / name, model, labels, label_path, images, selected[name], hashes[name])
            counts, moto = metrics["count_metrics"], metrics["detection_metrics"]["motorcycle"]
            if split == "val" and abs(counts["total"]["mae"]-selected[name]["count_mae"]) > 1e-9:
                raise ValueError("Direct validation at selected thresholds disagrees with the sweep")
            summary = {"split": split, "model": name, "images": metrics["evaluated_images"],
                       "failures": metrics["pipeline_failures"],
                       **{k: selected[name][k] for k in ("motorcycle_conf", "other_conf")},
                       "count_mae": counts["total"]["mae"], "count_bias": counts["total"]["bias"],
                       "motorcycle_count_mae": counts["motorcycle"]["mae"],
                       **{f"motorcycle_{k}": v for k, v in moto.items()}}
            summaries.append(summary)
            print(summary, flush=True)
        if split == "val":
            atomic_json(out / "selected_thresholds.json", selected)
        atomic_csv(pd.DataFrame(summaries), out / "comparison.csv")

    test = out / "test"
    a, b = (pd.read_csv(test / name / "evaluation/per_image.csv").set_index("image_path").sort_index()
            for name in ("baseline", "finetuned"))
    if not a.index.equals(b.index) or not a.gt_total.equals(b.gt_total):
        raise ValueError("Paired test samples differ")
    delta = b.error_total.abs() - a.error_total.abs()
    boots = np.random.default_rng(42).choice(delta.to_numpy(), (10000, len(delta))).mean(axis=1)
    atomic_csv(pd.DataFrame({"error_baseline": a.error_total, "error_finetuned": b.error_total,
                            "delta_abs_error": delta}).reset_index(), out / "paired_test.csv")
    atomic_json(out / "paired_test.json", {"delta_mae": float(delta.mean()),
                "bootstrap_ci95": np.quantile(boots, [.025, .975]).tolist(),
                "improved": int((delta < 0).sum()), "equal": int((delta == 0).sum()),
                "worse": int((delta > 0).sum())})


if __name__ == "__main__":
    main()
