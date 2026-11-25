# Original-frame enhancement trial — 26 November 2026

Frozen 100 original frames / 99 scored / 1 unusable, identical labels and road ROIs from `../ab_sr_2026-11-25`. YOLO26s, imgsz 640, CPU FP32, all four vehicle classes >=0.15, original-coordinate bottom-center ROI membership and existing same-class greedy one-to-one IoU >=0.50 evaluator. No labels, crops, model, or production defaults changed.

| Method | Count MAE | Bias | Motorcycle P / R | Preprocess+YOLO mean / p95 ms |
|---|---:|---:|---:|---:|
| A: none | 2.39394 | -0.97980 | 48.68% / 16.37% | 107.79 / 122.29 |
| B: CLAHE | 2.49495 | -1.34343 | 61.43% / 19.03% | 114.68 / 126.66 |
| C: gamma 0.8 | 2.35354 | -1.08081 | 44.16% / 15.04% | 117.72 / 134.92 |

CLAHE uses existing `quality.improve`: LAB L channel, clip limit 2.0, 8x8 grid, consistent with the [OpenCV CLAHE tutorial](https://docs.opencv.org/4.x/d5/daf/tutorial_py_histogram_equalization.html). Gamma uses the existing per-channel uint8 lookup table, output = input ** 0.8. Every frame is enhanced; no quality-flag gating. Geometry and source files stay fixed. Run settings record `preprocess=none` because the timed detector wrapper performs the transform, named in `detector_input_transform`; this ensures timing includes enhancement.

Paired image bootstrap (10,000 draws, seed 42): CLAHE count MAE delta vs none +0.10101, 95% CI [-0.14141, 0.36364]; gamma -0.04040 [-0.15152, 0.08081]. Neither establishes a count benefit. CLAHE motorcycle precision improves by 12.74 percentage points [4.45, 19.86], recall by 2.65 [-1.37, 6.49]. Gamma precision changes -4.53 [-10.16, -0.54], recall -1.33 [-3.09, 0.00]. These pointwise exploratory intervals are unadjusted for multiple comparisons, and images share cameras; image bootstrap may understate camera-correlated uncertainty. This previously used development set cannot establish generalization.

Motorcycle GT short-side recall bins in original pixels:

| Method | <8px (71 GT) | 8–<12px (56 GT) | >=12px (99 GT) |
|---|---:|---:|---:|
| None | 1/71 | 12/56 | 24/99 |
| CLAHE | 1/71 | 11/56 | 31/99 |
| Gamma | 1/71 | 9/56 | 24/99 |

`motorcycle_sizes.csv` additionally reports precision by **predicted** short side. Recall bins use GT sizes, so precision and recall bin TP counts intentionally differ. All bins reconcile with the evaluator's overall TP counts. CLAHE's extra recall comes from >=12px motorcycles; the smallest group is unchanged.

Original-ROI brightness median 122.09 splits darker 49 scored frames from brighter 50 (median chosen from all 100 original inputs, without outcomes). Darker MAE: none 3.14286, CLAHE 3.20408, gamma 3.06122; brighter 1.66, 1.80, 1.66. These are relative brightness groups, not verified day/night categories. No robust brightness-specific recommendation follows.

Timing: one fresh pass each, 3 excluded warmups per method, 100 timed frames, actual PyTorch 2 threads asserted throughout, OpenCV 1 thread. Includes enhancement and existing YOLO call/postprocessing; excludes file reads, quality measurement, exports, model load. Mean enhancement alone: none 0.00035ms, CLAHE 1.23959ms, gamma 0.11752ms. Concurrent CPU experiments and method order can affect wall timings; the ~7–10ms end-to-end differences exceed transform cost and should not be attributed entirely to preprocessing. Binary checkpoints and Ultralytics settings are ignored by the local `.gitignore`.

Reproduce from project root with local weights/dependencies already installed (fresh output required):

```powershell
rtk proxy .venv/Scripts/python.exe scripts/benchmark_enhance.py --out data/evaluation/abc_enhance_repeat
```

`comparison.csv`, `paired.csv`, `motorcycle_paired_uncertainty.csv`, `motorcycle_sizes.csv`, and `exploratory_brightness.csv` contain the summaries. Each A/B/C folder contains original-coordinate predictions, run/model/code hashes, timings, and existing evaluator metrics/per-image errors. Ground truth/index/ROIs are reused from the frozen SR input directory.
