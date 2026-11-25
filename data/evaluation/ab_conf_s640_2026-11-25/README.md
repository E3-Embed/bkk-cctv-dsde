# Confidence sweep: yolo26s, imgsz=640 — 25 November 2026

Nine paired runs on the frozen v1 development set: 100 source images, 99 evaluated, 1 unusable.
Identical model, input size, images, ROIs and labels; original pixels, CPU/4 threads. Only motorcycle and car/bus/truck confidence thresholds change.
Same-class one-to-one detection matching at IoU >= 0.50. These are operating-point scores, not mAP.

| Motorcycle conf | Other conf | Count MAE | Count bias | Precision | Recall | F1 | Motorcycle recall | Truck precision |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.10 | 0.15 | 2.4040 | -0.7879 | 63.08% | 56.25% | 59.47% | 18.14% | 10.53% |
| 0.10 | 0.20 | 2.5758 | -1.5455 | 66.49% | 52.36% | 58.59% | 18.14% | 13.04% |
| 0.10 | 0.25 | 2.7677 | -2.1414 | 69.69% | 49.17% | 57.65% | 18.14% | 13.16% |
| 0.15 | 0.15 | 2.3939 | -0.9798 | 64.37% | 55.69% | 59.72% | 16.37% | 10.53% |
| 0.15 | 0.20 | 2.5657 | -1.7374 | 68.07% | 51.81% | 58.83% | 16.37% | 13.04% |
| 0.15 | 0.25 | 2.7980 | -2.3333 | 71.57% | 48.61% | 57.90% | 16.37% | 13.16% |
| 0.20 | 0.15 | 2.4343 | -1.0606 | 64.88% | 55.42% | 59.78% | 15.49% | 10.53% |
| 0.20 | 0.20 | 2.6061 | -1.8182 | 68.70% | 51.53% | 58.89% | 15.49% | 13.04% |
| 0.20 | 0.25 | 2.8788 | -2.4141 | 72.35% | 48.33% | 57.95% | 15.49% | 13.16% |

Lowest observed count MAE: motorcycle=0.15, others=0.15: **2.3939 vehicles/image**.
Highest observed micro F1: motorcycle=0.20, others=0.15: **59.78%**.

Lowest-MAE delta vs original motorcycle=0.15 / others=0.25: -0.4040, paired bootstrap 95% CI [-0.7881, -0.0303] (10,000 image resamples, seed 42). Intervals are pointwise, not adjusted for searching nine pairs. An interval crossing zero does not establish clear improvement.

Lower thresholds may reduce count underestimation while increasing false detections; examine both count and detection metrics. This set has been used for tuning, so validate a selected threshold on new held-out images. Bus/truck contain only 15/7 ground-truth instances. Pipeline defaults are not changed by this experiment.

## Artifacts and reproduction

- `comparison.csv`: full metrics, paired MAE intervals and single-pass approximate timings.
- `matrix_count_mae.csv`, `matrix_f1.csv`, `matrix_motorcycle_recall.csv`: 3x3 grids.
- Each configuration has raw predictions, manifest, per-image errors, evaluation metrics and timing metadata.
- `ground_truth.json`, `image_index.csv`, `rois.json`, `source_run.json`: frozen experiment inputs.

```powershell
.\.venv\Scripts\python.exe scripts/sweep_conf.py
```

The default inputs reuse `data/evaluation/ab_yolo26_2026-11-25`. Requires original source images and local model weights; --model, --imgsz and --out select another controlled sweep.
