# Pipeline v1 evaluation baseline — 25 November 2026

Snapshot of the first completed human annotation round by Totti. Preserve this folder;
save subsequent experiments under a new folder to retain the comparison baseline.

100 images from 100 cameras: **99 evaluated, 1 marked unusable, 0 unannotated**.
There were **0 pipeline failures** on the 99 evaluated images.

## Configuration

- YOLO26s, `imgsz=640`, CPU, original images (`preprocess=none`).
- Confidence: motorcycle >= 0.15; car/bus/truck >= 0.25.
- Count vehicles whose bounding-box bottom-center lies inside/on the camera ROI.
- Detection matching: confidence-descending, same-class, greedy one-to-one; IoU >= 0.50.
- Prediction run and label source: `8724a44e0c4b58850fa8170acea29888881fd64ad264c0435d1acf0bc291c4f4`.

## Results

| Class | Count MAE (vehicles/image) | Count bias (prediction − truth) | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| Car | 1.7374 | -1.1111 | 82.04% | 62.92% | 71.22% |
| Motorcycle | 1.5556 | -1.5152 | 48.68% | 16.37% | 24.50% |
| Bus | 0.0606 | -0.0202 | 84.62% | 73.33% | 78.57% |
| Truck | 0.3333 | +0.3131 | 13.16% | 71.43% | 22.22% |
| Total / micro detection | **2.7980** | **-2.3333** | **71.57%** | **48.61%** | **57.90%** |

Total count RMSE: **4.1935**. Exact total count: **25.25%** of evaluated images.
Detection micro totals: **TP 350, FP 139, FN 370**.
There are 720 ground-truth vehicles inside ROI: car 472, motorcycle 226, bus 15, truck 7.
The small bus/truck sample sizes limit conclusions about those classes.

This round undercounts by 2.33 vehicles/image on average. Motorcycle recall is 16.37%,
and truck precision is 13.16%; these are useful comparison targets for future work.
These scores describe this development set, which has already been inspected for threshold
tuning. They are not held-out test scores and are not mAP. Unusable images are excluded;
image coverage must accompany the reported metrics.

## Saved evidence

- `metrics.json`: full-precision aggregate results.
- `per_image.csv`: count errors and failure status per evaluated image.
- `ground_truth.json`: frozen labels, annotation decisions, source checksums, sample list and ROIs.
- `image_cv.csv`, `detections.jsonl`: raw run output used for evaluation.
- `run.json`: model hash, settings, package versions and camera ROIs.
- `snapshot.json`: file checksums, evaluator source hashes and capture timestamp.

The working annotation file remains at `../../annotations/eval_yolo_motorcycle015.json`.
Original images and model weights remain outside Git. The absolute `images_root` in
`run.json` refers to the source machine; evaluating requires access to those same images.

To reproduce locally from the repo root without changing this frozen snapshot:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_cv.py --run data/evaluation/pipeline_v1_2026-11-25 --labels data/evaluation/pipeline_v1_2026-11-25/ground_truth.json --out data/interim/cv/recheck_v1
```
