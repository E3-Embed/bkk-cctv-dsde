"""Paired Qwen Image Edit 2509 Lightning 4/8-step test on annotated CCTV images."""
import argparse
import asyncio
import json
import logging
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

from PIL import Image

from run_upscale import PROJECT, REPO, configure_runtime, execute_graph, make_executor, workflow

DATASET = PROJECT / "cctv_label_600_2026-11-25"
OUT = PROJECT / "output/qwen-lightning-ab-2026-11-29"
SEED = 42
STRATA = ("0", "1-2", "3-5", "6+")
MOTO_CLASS = 3


def preparing():
    sys.path.insert(0, str(REPO / "src"))
    from bkkcctv.vision.evaluation import file_sha256, inside_roi, pixel_boxes

    manifest = OUT / "sample.json"
    if manifest.exists():
        raise SystemExit(f"Sample already frozen at {manifest}")
    truth = json.loads((REPO / "data/evaluation/finetune_yolo26s_cctv_v1/test/ground_truth.json").read_text(encoding="utf-8"))
    source = PROJECT / "Datasets/CCTV/cctv_images"
    groups = defaultdict(list)
    for item in truth["samples"]:
        cam = item["camera_id"]
        if cam == "1815" or (item["width"], item["height"]) != (352, 288):
            continue
        polygon = truth["rois"][cam]["polygon"]
        label = truth["images"][item["image_path"]]
        gt = [box for box in pixel_boxes(label["boxes"], 352, 288)
              if inside_roi(box, polygon, 352, 288)]
        n = sum(b["class_id"] == MOTO_CLASS for b in gt)
        group = "0" if n == 0 else "1-2" if n <= 2 else "3-5" if n <= 5 else "6+"
        groups[group].append({
            **item, "polygon": polygon, "ground_truth_in_roi": gt,
            "gt_motorcycles": n, "stratum": group,
        })

    rng = random.Random(SEED)
    sample = [row for stratum in STRATA for row in rng.sample(groups[stratum], 3)]
    rng.shuffle(sample)
    assert len({row["camera_id"] for row in sample}) == len(sample) == 12
    inputs = OUT / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    for row in sample:
        image = source / row["image_path"]
        assert file_sha256(image) == row["input_fingerprint"]
        timestamp = row["captured_at"].replace("-", "").replace(" ", "_").replace(":", "")
        row["filename"] = f"cam{row['camera_id']}_{timestamp}.jpg"
        dest = inputs / row["filename"]
        shutil.copyfile(image, dest)
        assert file_sha256(dest) == row["input_fingerprint"]
        print(row["filename"], row["stratum"], len(row["ground_truth_in_roi"]), row["gt_motorcycles"])
    manifest.write_text(json.dumps(sample, ensure_ascii=False, indent=2), encoding="utf-8")


def read_sample():
    return json.loads((OUT / "sample.json").read_text(encoding="utf-8"))


async def upscale(steps):
    sample = read_sample()
    out = OUT / f"steps_{steps}"
    out.mkdir(exist_ok=True)
    progress = out / "timings.jsonl"
    completed = {entry["filename"]: entry for entry in
                 (json.loads(line) for line in progress.read_text(encoding="utf-8").splitlines())} if progress.exists() else {}
    previous = len(completed)
    assert previous <= len(sample)
    if previous == len(sample):
        print(f"{steps} steps already complete", flush=True)
        return

    executor, device = await make_executor(OUT / "inputs", out)
    for i, row in enumerate(sample, start=1):
        name = row["filename"]
        if name in completed:
            with Image.open(out / completed[name]["output"]) as image:
                assert image.size == (704, 576)
            continue
        graph = workflow(name, 704, 576, steps)
        graph["17"]["inputs"]["filename_prefix"] = Path(name).stem
        print(f"START {steps} steps {i}/{len(sample)} {name}", flush=True)
        filename, elapsed = await execute_graph(executor, graph, f"{steps}_{i}")
        with Image.open(out / filename) as image:
            assert image.size == (704, 576)
            image.verify()
        entry = {"filename": name, "output": filename, "seconds": elapsed,
                 "cold": len(completed) == previous, "device": device}
        with progress.open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry) + "\n")
        completed[name] = entry
        print(f"DONE {steps} steps {i}/{len(sample)} in {elapsed:.1f} seconds", flush=True)


def score():
    sys.path.insert(0, str(REPO / "src"))
    from bkkcctv.vision.evaluation import inside_roi, match_boxes
    from bkkcctv.vision.pipeline import yolo_vehicle_predictor
    from bkkcctv.vision.quality import read_image
    from ultralytics import YOLO

    import csv

    sample = read_sample()
    timing = {
        steps: {row["filename"]: row for row in map(json.loads,
                (OUT / f"steps_{steps}/timings.jsonl").read_text(encoding="utf-8").splitlines())}
        for steps in (4, 8)
    }
    assert all(set(entries) == {r["filename"] for r in sample} for entries in timing.values())
    weights = DATASET / "training_runs/yolo26s_cctv_v1/weights/best.pt"
    detector = yolo_vehicle_predictor(YOLO(str(weights)), .10, 640, "cpu", .25)
    per_image = []
    summary = {}
    for arm, steps in (("original", None), ("lightning_4", 4), ("lightning_8", 8)):
        results = []
        for row in sample:
            name = row["filename"]
            entry = timing[steps][name] if steps is not None else {}
            path = OUT / f"steps_{steps}" / entry["output"] if entry else OUT / "inputs" / name
            img = read_image(path)
            height, width = img.shape[:2]
            scale = 2 if entry else 1
            assert (width, height) == (row["width"]*scale, row["height"]*scale)
            pred = detector(img)
            for detection in pred:
                detection["xyxy"] = [v/scale for v in detection["xyxy"]]
            pred = [box for box in pred if inside_roi(box, row["polygon"], row["width"], row["height"])]
            gt = row["ground_truth_in_roi"]
            moto = match_boxes(gt, pred, .5)[MOTO_CLASS]
            assert moto["tp"] + moto["fn"] == row["gt_motorcycles"]
            result = {
                "arm": arm, "file": name, "camera_id": row["camera_id"],
                "motorcycle_stratum": row["stratum"], "gt_count_in_roi": len(gt),
                "pred_count_in_roi": len(pred), "error": len(pred)-len(gt),
                "abs_error": abs(len(pred)-len(gt)),
                "gt_motorcycles_in_roi": row["gt_motorcycles"], **{f"moto_{k}": n for k,n in moto.items()},
                "upscale_seconds": entry.get("seconds"), "cold_timing": entry.get("cold"),
            }
            results.append(result)
        per_image.extend(results)
        totals = {k: sum(r[f"moto_{k}"] for r in results) for k in ("tp","fp","fn")}
        p_div, r_div = totals["tp"]+totals["fp"], totals["tp"]+totals["fn"]
        summary[arm] = {
            "images": len(results), "count_mae_roi": mean(r["abs_error"] for r in results),
            "count_bias_roi": mean(r["error"] for r in results),
            "motorcycle_precision_iou_0_5": totals["tp"]/p_div if p_div else None,
            "motorcycle_recall_iou_0_5": totals["tp"]/r_div if r_div else None,
            "gt_motorcycles": r_div, **totals,
        }
        if steps is not None:
            cold = [r["upscale_seconds"] for r in results if r["cold_timing"]]
            warm = [r["upscale_seconds"] for r in results if not r["cold_timing"]]
            summary[arm].update(cold_seconds=cold, warm_images=len(warm),
                                warm_median_seconds=median(warm) if warm else None)
    with (OUT / "per-image.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(per_image[0]))
        writer.writeheader()
        writer.writerows(per_image)
    assert len(per_image) == 36
    (OUT / "metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare","4","8","score"))
    mode = parser.parse_args().mode
    if mode == "prepare":
        preparing()
    elif mode == "score":
        score()
    else:
        configure_runtime()
        asyncio.run(upscale(int(mode)))
