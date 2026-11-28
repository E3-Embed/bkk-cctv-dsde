"""Frozen original-frame none/CLAHE/gamma comparison; no pipeline defaults changed."""
import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd
import torch

from benchmark_sr import ROOT, size_recall
from bkkcctv.vision.evaluation import evaluate, file_sha256, inside_roi, iou, pixel_boxes
from bkkcctv.vision.pipeline import atomic_csv, atomic_json, run_pipeline, yolo_detector
from bkkcctv.vision.quality import improve, read_image


def diagnostics(output, labels):
    """GT bins for recall, prediction bins for precision, all in original pixels."""
    samples = {r['image_path']: r for r in labels['samples']}
    rows, totals = [], {}
    for variant in ['A', 'B', 'C']:
        folder = output / variant
        bins = size_recall(folder, labels)
        for group in bins.values():
            group.update(predictions=0, matched_predictions=0)
        predictions = {}
        for line in (folder / 'detections.jsonl').read_text(encoding='utf-8').splitlines():
            box = json.loads(line)
            if box['class_id'] == 3:
                predictions.setdefault(box['image_path'], []).append(box)
        per_image = []
        for path, item in sorted(labels['images'].items()):
            if item['status'] != 'annotated':
                continue
            w, h = item['width'], item['height']
            polygon = labels['rois'][str(samples[path]['camera_id'])]['polygon']
            truth = [b for b in pixel_boxes(item['boxes'], w, h)
                     if b['class_id'] == 3 and inside_roi(b, polygon, w, h)]
            matched, count = set(), 0
            for box in sorted(predictions.get(path, []), key=lambda b: b['confidence'], reverse=True):
                if not inside_roi(box, polygon, w, h):
                    continue
                count += 1
                x1, y1, x2, y2 = box['xyxy']
                short = min(x2-x1, y2-y1)
                group = bins['lt8' if short < 8 else '8to12' if short < 12 else 'ge12']
                group['predictions'] += 1
                overlap, idx = max(((iou(box['xyxy'], gt['xyxy']), i) for i, gt in enumerate(truth)
                                    if i not in matched), default=(-1, -1))
                if overlap >= .5:
                    matched.add(idx)
                    group['matched_predictions'] += 1
            per_image.append([len(matched), count, len(truth)])
        totals[variant] = np.asarray(per_image)
        official = json.loads((folder / 'evaluation/metrics.json').read_text())['detection_metrics']['motorcycle']
        assert totals[variant][:, 0].sum() == official['tp']
        for size, group in bins.items():
            rows.append(dict(variant=variant, short_side=size, **group,
                             precision=group['matched_predictions']/group['predictions'] if group['predictions'] else None))
    atomic_csv(pd.DataFrame(rows), output / 'motorcycle_sizes.csv')
    draws = np.random.default_rng(42).integers(0, 99, (10000, 99))
    boot = {v: counts[draws].sum(axis=1) for v, counts in totals.items()}
    intervals = []
    for variant in ['B', 'C']:
        for metric, denominator in [('precision', 1), ('recall', 2)]:
            delta = boot[variant][:, 0]/boot[variant][:, denominator] - boot['A'][:, 0]/boot['A'][:, denominator]
            a, b = totals['A'].sum(axis=0), totals[variant].sum(axis=0)
            intervals.append(dict(variant=variant, metric=metric, delta=b[0]/b[denominator]-a[0]/a[denominator],
                                  ci95_low=float(np.quantile(delta, .025)), ci95_high=float(np.quantile(delta, .975))))
    atomic_csv(pd.DataFrame(intervals), output / 'motorcycle_paired_uncertainty.csv')
    baseline = pd.read_csv(output / 'A/image_cv.csv').set_index('image_path')
    cutoff = baseline.brightness_mean.median()  # Original pixels only; no outcome-based threshold.
    exploratory = []
    for variant in ['A', 'B', 'C']:
        frame = pd.read_csv(output / variant / 'evaluation/per_image.csv').set_index('image_path')
        frame['darker'] = baseline.brightness_mean < cutoff
        for darker, group in frame.groupby('darker'):
            exploratory.append(dict(variant=variant, darker=bool(darker), images=len(group),
                                    brightness_cutoff=cutoff, count_mae=group.error_total.abs().mean(),
                                    bias=group.error_total.mean()))
    atomic_csv(pd.DataFrame(exploratory), output / 'exploratory_brightness.csv')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'data/evaluation/abc_enhance_2026-11-26')
    output = parser.parse_args().out
    output.mkdir(parents=True, exist_ok=False)
    (output / '.gitignore').write_text('*/checkpoint.sqlite*\nultralytics/\n', encoding='utf-8')
    inputs = ROOT / 'data/evaluation/ab_sr_2026-11-25'
    source = json.loads((inputs / 'A/run.json').read_text(encoding='utf-8'))
    labels_path = inputs / 'ground_truth.json'
    labels = json.loads(labels_path.read_text(encoding='utf-8'))
    images = Path(source['images_root'])
    weights = ROOT.parent / 'yolo26s.pt'
    assert file_sha256(weights) == source['settings']['model_sha256']
    settings = {k: v for k, v in source['settings'].items() if k != 'run_id'}
    settings.update(model=str(weights.resolve()), conf=.15, motorcycle_conf=.15, imgsz=640,
                    device='cpu', preprocess='none', enhance_flagged_only=False, gamma=.8, clip_limit=2.,
                    benchmark_threads=2, benchmark_opencv_threads=1)
    os.environ['YOLO_CONFIG_DIR'] = str(output.resolve() / 'ultralytics')
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    predictor = yolo_detector(weights, .15, 640, 'cpu', .15)
    warmup = read_image(images / labels['samples'][0]['image_path'])
    summary, errors = [], {}
    for variant, method in [('A', 'none'), ('B', 'clahe'), ('C', 'gamma')]:
        folder = output / variant
        for _ in range(3):
            predictor(improve(warmup, method, .8, 2.))
        # Ultralytics initializes its backend on first call and may reset the pool.
        torch.set_num_threads(2)
        times = []
        def timed(image):
            start = perf_counter()
            prepared = improve(image, method, .8, 2.)
            split = perf_counter()
            boxes = predictor(prepared)
            end = perf_counter()
            times.append(dict(prepare_ms=(split-start)*1000, detector_ms=(end-split)*1000,
                              total_ms=(end-start)*1000, torch_threads=torch.get_num_threads()))
            return boxes
        config = dict(settings, detector_input_transform=method,
                      enhancement_code_sha256=file_sha256(ROOT / 'src/bkkcctv/vision/quality.py'))
        run_pipeline(images_root=images, index_path=inputs / 'image_index.csv', roi_path=inputs / 'rois.json',
                     output=folder, settings=config, detector=timed)
        frame = pd.read_csv(folder / 'image_cv.csv')
        assert len(times) == len(frame) == 100 and frame.processing_status.eq('done').all()
        assert {t['torch_threads'] for t in times} == {2}
        times = pd.DataFrame(times)
        times.insert(0, 'image_path', frame.image_path)
        atomic_csv(times, folder / 'timings.csv')
        metrics = evaluate(folder, labels_path, folder / 'evaluation')
        assert metrics['evaluated_images'] == 99 and metrics['pipeline_failures'] == 0
        sizes = size_recall(folder, labels)
        atomic_json(folder / 'evaluation/motorcycle_size_recall.json', sizes)
        moto = metrics['detection_metrics']['motorcycle']
        assert sum(g['tp'] for g in sizes.values()) == moto['tp']
        summary.append(dict(variant=variant, method=method, count_mae=metrics['count_metrics']['total']['mae'],
                            bias=metrics['count_metrics']['total']['bias'], motorcycle_precision=moto['precision'],
                            motorcycle_recall=moto['recall'], motorcycle_tp=moto['tp'], motorcycle_fp=moto['fp'],
                            motorcycle_mae=metrics['count_metrics']['motorcycle']['mae'],
                            mean_prepare_ms=times.prepare_ms.mean(), mean_total_ms=times.total_ms.mean(),
                            p95_total_ms=times.total_ms.quantile(.95)))
        errors[variant] = pd.read_csv(folder / 'evaluation/per_image.csv').set_index('image_path').sort_index()
        print(summary[-1], flush=True)
        atomic_csv(pd.DataFrame(summary), output / 'comparison.csv')
    draws = np.random.default_rng(42).integers(0, 99, (10000, 99))
    paired = pd.DataFrame(index=errors['A'].index)
    for row in summary:
        variant = row['variant']
        assert errors[variant].index.equals(paired.index)
        delta = errors[variant].error_total.abs() - errors['A'].error_total.abs()
        interval = np.quantile(delta.to_numpy()[draws].mean(axis=1), [.025, .975])
        row.update(delta_mae=delta.mean(), ci95_low=interval[0], ci95_high=interval[1],
                   improved=int((delta < 0).sum()), equal=int((delta == 0).sum()), worse=int((delta > 0).sum()))
        paired[f'error_{variant}'] = errors[variant].error_total
        paired[f'delta_abs_error_{variant}'] = delta
    atomic_csv(pd.DataFrame(summary), output / 'comparison.csv')
    atomic_csv(paired.reset_index(), output / 'paired.csv')
    diagnostics(output, labels)
    print('Completed:', output, flush=True)


if __name__ == '__main__':
    main()
