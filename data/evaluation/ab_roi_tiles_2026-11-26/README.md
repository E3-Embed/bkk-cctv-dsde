# Selective ROI motorcycle slices (26 November 2026)

Fresh paired development-set comparison: 100 frozen frames, 99 scored, one unusable; all 100 original source checksums verified. YOLO26s, imgsz 640, CPU, confidence 0.15 for every vehicle class. No main-pipeline changes.

A uses one full-frame prediction. B retains full-frame predictions for every class and adds only motorcycle predictions from 1–2 fixed 192px square crops. Crops depend only on the original road ROI: rasterize it, take its top quarter, find that band's horizontal extent, then center one crop at its midpoint if narrower than 192px, otherwise two at its quarter and three-quarter positions. Vertical center is 12.5% down the ROI bounding height; crop coordinates are clamped to the image. Deduplicate identical crops. This is a top-of-image heuristic, not calibrated road depth: some old cameras face a different direction or have distant road elsewhere. Labels never choose crops. Each crop is processed by YOLO at imgsz 640 (approximately 3.33x fixed crop enlargement).

B merges full-frame and slice motorcycle candidates with class-aware GreedyNMM, IOS 0.5; other classes remain byte-for-byte identical after removing run IDs. The existing original ROI test is applied after merging by the pipeline. This is inspired by selective slicing, not a reproduction of any proposed paper model or training procedure.

| Measure | A full frame | B selective slices |
|---|---:|---:|
| Total count MAE | 2.3939 | 2.4141 |
| Total count bias (prediction minus GT) | -0.9798 | -0.8586 |
| Motorcycle precision | 48.68% | 53.41% |
| Motorcycle recall | 16.37% | 20.80% |
| Motorcycle TP / FP | 37 / 39 | 47 / 41 |
| Mean detector ms/frame | 113.85 | 269.20 |
| P95 detector ms/frame | 126.83 | 382.16 |
| Actual YOLO passes, 100 timed frames | 100 | 225 |

Paired delta MAE B−A = +0.0202; percentile bootstrap 95% interval [-0.0606, +0.1111], 10,000 frame resamples, seed 42. Six images improve, six worsen, 87 tie. Extra motorcycle recall does not improve total count MAE here. This interval reflects image-sample uncertainty, not an independent held-out evaluation.

| Motorcycle GT short side | GT | A TP / recall | B TP / recall |
|---|---:|---:|---:|
| <8px | 71 | 1 / 1.41% | 2 / 2.82% |
| 8–<12px | 56 | 12 / 21.43% | 13 / 23.21% |
| ≥12px | 99 | 24 / 24.24% | 32 / 32.32% |

Precision uses predicted short-side bins (which differ from matched GT size bins): <8px 55.56%→37.50%, 8–<12px 50.00%→50.00%, ≥12px 46.67%→60.42%. Both variants have zero duplicate FP at matching IoU 0.5. Full values are in `motorcycle_sizes.csv`.

One fresh timed pass for A then B in the same process, no cache hits, three warmup frames per variant excluded. Actual PyTorch intra-op threads recorded as 2 on every timed frame. B uses two passes on 75 frames and three on 25 frames, averaging 2.25. Wall time includes crop geometry, detector preprocessing/inference/postprocessing, and merge; excludes load/read, warmup, ROI counting, quality, and export. Other agents ran CPU benchmarks concurrently, so absolute timing is machine-load-sensitive. B is about 2.36x A's mean latency in this session. Matching is confidence-descending same-class one-to-one IoU 0.5, not mAP.

Reproduce from repository root with a fresh output directory:

```powershell
rtk proxy .venv\Scripts\python.exe scripts\benchmark_roi_tiles.py --out data/evaluation/ab_roi_tiles_fresh
```

Inputs reuse the frozen `../ab_sr_2026-11-25/{ground_truth.json,image_index.csv,rois.json}` and local original frames/weights. Each variant saves raw predictions, run/model hash, per-image counts/errors, and timings with exact crop boxes and pass counts. SQLite checkpoints and local Ultralytics settings are ignored. Source-hash validation was also run independently on the completed experiment.
