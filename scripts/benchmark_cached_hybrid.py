"""Cached class-selective SAHI and exploratory bicubic motorcycle fusion."""
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from benchmark_sr import ROOT, size_recall
from bkkcctv.vision.evaluation import evaluate, file_sha256, inside_roi, iou, pixel_boxes
from bkkcctv.vision.pipeline import VEHICLES, atomic_csv, atomic_json


def load(folder):
    return [json.loads(line) for line in (folder / "detections.jsonl").read_text(encoding="utf-8").splitlines()]


def motorcycle_nms(boxes):
    """Fixed confidence-descending, same-class NMS IoU 0.5; no development-set search."""
    kept = []
    for box in sorted(boxes, key=lambda b: b["confidence"], reverse=True):
        if all(box["image_path"] != other["image_path"] or iou(box["xyxy"], other["xyxy"]) <= .5
               for other in kept):
            kept.append(box)
    return kept


def duplicate_motorcycle_fp(boxes, labels):
    samples = {r["image_path"]: r for r in labels["samples"]}
    duplicates = 0
    for path, item in labels["images"].items():
        if item["status"] != "annotated":
            continue
        w, h = item["width"], item["height"]
        polygon = labels["rois"][str(samples[path]["camera_id"])]["polygon"]
        truth = [b for b in pixel_boxes(item["boxes"], w, h) if b["class_id"] == 3 and inside_roi(b, polygon, w, h)]
        matched = set()
        for b in sorted((b for b in boxes if b["image_path"] == path and b["class_id"] == 3
                         and inside_roi(b, polygon, w, h)), key=lambda b: b["confidence"], reverse=True):
            overlaps = [iou(b["xyxy"], gt["xyxy"]) for gt in truth]
            score, idx = max(((v, i) for i, v in enumerate(overlaps) if i not in matched), default=(-1, -1))
            if score >= .5:
                matched.add(idx)
            elif max(overlaps, default=0) >= .5:
                duplicates += 1
    return duplicates


def main():
    output = ROOT / "data/evaluation/cached_hybrid_2026-11-26"
    output.mkdir(parents=True, exist_ok=True)
    sahi = ROOT / "data/evaluation/ab_sahi_2026-11-26"
    sr = ROOT / "data/evaluation/ab_sr_2026-11-25"
    labels_path = sr / "ground_truth.json"
    labels = json.loads(labels_path.read_text(encoding="utf-8"))
    folders = {"A": sahi / "A", "B": sahi / "B", "bicubic": sr / "B"}
    saved = {key: load(folder) for key, folder in folders.items()}
    reference = pd.read_csv(folders["A"] / "image_cv.csv")
    assert len(reference) == 100 and len({p for p, i in labels["images"].items() if i["status"] == "annotated"}) == 99
    for folder in folders.values():
        frame = pd.read_csv(folder / "image_cv.csv")
        assert reference[["image_path", "input_fingerprint"]].equals(frame[["image_path", "input_fingerprint"]])
    manifest = json.loads((folders["A"] / "run.json").read_text(encoding="utf-8"))
    start = perf_counter()
    non_moto = [b for b in saved["A"] if b["class_id"] != 3]
    variants = {
        "H_sahi_motorcycle": non_moto + [b for b in saved["B"] if b["class_id"] == 3],
        "X_bicubic_motorcycle_union": non_moto + motorcycle_nms(
            [b for key in ["A", "bicubic"] for b in saved[key] if b["class_id"] == 3]),
    }
    fusion_seconds = perf_counter() - start
    assert motorcycle_nms([dict(image_path="test", confidence=.9, xyxy=[0, 0, 10, 10]),
                           dict(image_path="test", confidence=.8, xyxy=[0, 0, 10, 10])]) == [dict(image_path="test", confidence=.9, xyxy=[0, 0, 10, 10])]
    metrics, errors, summary = {}, {}, []
    for name, boxes in variants.items():
        folder = output / name
        folder.mkdir(exist_ok=True)
        frame = reference.copy()
        frame["run_id"] = name
        for idx, row in frame.iterrows():
            polygon = manifest["rois"][str(row.camera_id)]["polygon"]
            counts = Counter(b["class_id"] for b in boxes if b["image_path"] == row.image_path
                             and inside_roi(b, polygon, row.width, row.height))
            for cls, cls_name in VEHICLES.items():
                frame.loc[idx, [f"n_{cls_name}", f"final_n_{cls_name}"]] = counts[cls]
                frame.loc[idx, f"corrected_n_{cls_name}"] = np.nan
            frame.loc[idx, ["n_vehicle", "final_n_vehicle"]] = sum(counts.values())
            frame.loc[idx, "corrected_n_vehicle"] = np.nan
        frame.to_csv(folder / "image_cv.csv", index=False)
        atomic_json(folder / "run.json", {**manifest, "run_id": name, "cached_fusion": True})
        (folder / "detections.jsonl").write_text("".join(json.dumps(b) + "\n" for b in boxes), encoding="utf-8")
        folders[name] = folder
    for name, folder in folders.items():
        m = evaluate(folder, labels_path, output / name / "evaluation")
        assert m["evaluated_images"] == 99 and m["pipeline_failures"] == 0
        metrics[name] = m
        sizes = size_recall(folder, labels)
        assert sum(v["tp"] for v in sizes.values()) == m["detection_metrics"]["motorcycle"]["tp"]
        atomic_json(output / name / "evaluation/motorcycle_size_recall.json", sizes)
        errors[name] = pd.read_csv(output / name / "evaluation/per_image.csv").set_index("image_path").error_total.sort_index()
        counts, detection = m["count_metrics"], m["detection_metrics"]
        summary.append(dict(variant=name, count_mae=counts["total"]["mae"], bias=counts["total"]["bias"],
                            motorcycle_duplicate_fp=duplicate_motorcycle_fp(load(folder), labels),
                            micro_f1=detection["micro"]["f1"], **{f"motorcycle_{k}": v for k, v in detection["motorcycle"].items()},
                            **{f"motorcycle_recall_{k}": v["recall"] for k, v in sizes.items()}))
    for cls in ["car", "bus", "truck"]:
        assert metrics["H_sahi_motorcycle"]["detection_metrics"][cls] == metrics["A"]["detection_metrics"][cls]
        assert metrics["H_sahi_motorcycle"]["count_metrics"][cls] == metrics["A"]["count_metrics"][cls]
    assert metrics["H_sahi_motorcycle"]["detection_metrics"]["motorcycle"] == metrics["B"]["detection_metrics"]["motorcycle"]
    paired = []
    draws = np.random.default_rng(42).integers(0, 99, size=(10000, 99))
    for name in variants:
        for baseline in ["A", "B", "bicubic"]:
            assert errors[name].index.equals(errors[baseline].index)
            delta = (errors[name].abs() - errors[baseline].abs()).to_numpy()
            lo, hi = np.quantile(delta[draws].mean(axis=1), [.025, .975])
            paired.append(dict(variant=name, baseline=baseline, delta_mae=delta.mean(), ci95_low=lo, ci95_high=hi,
                               improved=int((delta < 0).sum()), equal=int((delta == 0).sum()), worse=int((delta > 0).sum())))
    atomic_csv(pd.DataFrame(summary), output / "comparison.csv")
    atomic_csv(pd.DataFrame([dict(variant=name, vehicle=cls, **m["detection_metrics"][cls],
        **{f"count_{k}": v for k, v in m["count_metrics"][cls].items()})
        for name, m in metrics.items() for cls in VEHICLES.values()]), output / "class_metrics.csv")
    atomic_csv(pd.DataFrame(paired), output / "paired_comparison.csv")
    atomic_csv(pd.DataFrame(errors).reset_index(), output / "paired_errors.csv")
    atomic_json(output / "provenance.json", dict(labels_sha256=file_sha256(labels_path),
        source_detections_sha256={k: file_sha256(v / "detections.jsonl") for k, v in folders.items()},
        fusion_seconds_both_variants=fusion_seconds, bootstrap_draws=10000, bootstrap_seed=42,
        exploratory_nms_input_motorcycles=sum(b["class_id"] == 3 for key in ["A", "bicubic"] for b in saved[key]),
        exploratory_nms_output_motorcycles=sum(b["class_id"] == 3 for b in variants["X_bicubic_motorcycle_union"]),
        timing_scope="Cached accuracy only. Fusion time excludes reads, evaluation and inference. H retains all B slices and costs historical B inference plus negligible class selection; no speedup claim."))
    print(pd.DataFrame(summary).to_string(index=False))
    print(pd.DataFrame(paired).to_string(index=False))


if __name__ == "__main__":
    main()
