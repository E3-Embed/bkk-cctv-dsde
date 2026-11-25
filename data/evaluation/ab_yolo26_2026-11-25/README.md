# YOLO26s vs YOLO26m — paired 2×3 benchmark (25 November 2026)

Same frozen v1 set: 100 images from 100 cameras, 99 evaluated, 1 unusable.
This is a development-set comparison, not a randomized statistical A/B trial or held-out test.

## Controls and timing

- Original images, identical ROIs and ground truth; motorcycle confidence >= 0.15, others >= 0.25.
- Same-class, confidence-descending one-to-one matching at IoU >= 0.50. Scores are not mAP.
- CPU, 4 PyTorch intra-op threads, one image at a time, three warmup calls per configuration.
- Detector wall time includes YOLO preprocessing/inference/postprocessing and excludes image reading, model loading and warmup.
- Timing uses all 100 images; accuracy excludes the same one unusable image in every configuration.
- One timed pass per configuration, in table order. Latency is approximate and sensitive to machine load and thermal state.
- Pipeline time additionally includes quality measurement, ROI counting and output export; evaluation is excluded.

## Results

| Model | imgsz | Count MAE | Count bias | Precision | Recall | F1 | Motorcycle recall | Truck precision | Mean detector ms/image |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| yolo26s | 640 | 2.7980 | -2.3333 | 71.57% | 48.61% | 57.90% | 16.37% | 13.16% | 65.56 |
| yolo26s | 960 | 2.8788 | -1.9899 | 69.22% | 50.28% | 58.25% | 16.37% | 15.79% | 129.36 |
| yolo26s | 1280 | 3.1818 | -2.1717 | 59.41% | 41.67% | 48.98% | 11.06% | 5.49% | 226.84 |
| yolo26m | 640 | 2.6566 | -1.5253 | 65.55% | 51.81% | 57.87% | 21.24% | 8.00% | 167.57 |
| yolo26m | 960 | 2.5354 | -1.5455 | 65.96% | 51.94% | 58.12% | 17.26% | 9.80% | 364.10 |
| yolo26m | 1280 | 2.8485 | -1.9596 | 60.27% | 44.03% | 50.88% | 11.50% | 4.11% | 685.18 |

Lowest count MAE on this set: **yolo26m / 960** (2.5354).
Highest micro F1 on this set: **yolo26s / 960** (58.25%).

Compare accuracy and runtime together before selecting a production configuration. Bus/truck have only 15/7 labeled instances; do not generalize from those small samples.

`paired_mae_comparison.csv` gives MAE differences vs s/640 (negative is better) and paired percentile bootstrap 95% intervals using 10,000 resamples, seed 42. These describe image-sample uncertainty only, not timing uncertainty or an independent held-out test.

For the lowest-MAE configuration, delta MAE = -0.2626 with 95% interval [-0.6465, +0.1010]. An interval containing zero does not establish a clear improvement over s/640 on this sample.

## Reproduce and inspect

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_cv.py
```

Requires local ../yolo26s.pt and ../yolo26m.pt weights and the original images. YOLO26m was downloaded from https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt .

- `comparison.csv`: full-precision metrics and timings for all six configurations.
- `ground_truth.json`, `image_index.csv`, `rois.json`: frozen paired inputs.
- Each configuration folder contains raw predictions, run config/model hash, per-image errors, metrics, timings and benchmark metadata.
- Completed configurations can be reused; an incomplete timed configuration requires a new --out to avoid cached timing bias.
- Original v1 baseline is preserved in `../pipeline_v1_2026-11-25/`.
