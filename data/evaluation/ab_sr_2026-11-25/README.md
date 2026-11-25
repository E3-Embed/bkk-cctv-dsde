# SR / crop A-E benchmark — 25 November 2026

100 paired source images, 99 evaluated, 1 unusable. YOLO26s/640, all vehicle confidence >=0.15, same original labels/ROIs, same-class one-to-one matching at IoU >=0.50. CPU/4 threads, FP32.

| Method | Count MAE | Precision | Recall | F1 | Motorcycle recall | Recall: motorcycle <8px | Prepare+YOLO ms/image |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: Original | 2.3939 | 64.37% | 55.69% | 59.72% | 16.37% | 1.41% | 58.6 |
| B: Bicubic 2x | 2.5556 | 69.46% | 55.28% | 61.56% | 20.80% | 1.41% | 59.1 |
| C: Real-ESRGAN 2x | 2.4141 | 60.75% | 58.47% | 59.59% | 21.68% | 2.82% | 2409.7 |
| D: ROI crop + context | 2.4040 | 64.03% | 53.89% | 58.52% | 18.58% | 1.41% | 51.7 |
| E: ROI crop + context + Real-ESRGAN 2x | 2.5051 | 59.33% | 56.53% | 57.89% | 19.03% | 1.41% | 1691.4 |

## Findings

- Original images have the lowest observed total-count MAE (2.3939). All four paired MAE difference intervals include zero; this sample does not establish a clear count improvement from any transform.
- Bicubic has the highest observed micro F1 (61.56%) at approximately original-image runtime, but its count MAE is higher. Count accuracy and detection quality favor different operating points here.
- Full-image SR raises motorcycle recall from 16.37% to 21.68%, but takes 41.1x the prepare+YOLO time on CPU and does not lower total-count MAE.
- For motorcycles with short side <8 original pixels, correct detections rise only from 1/71 to 2/71 with full-image SR. Other methods remain at 1/71. This particular SR setup offers little improvement for the smallest targets.
- ROI cropping here uses one bounding rectangle, not SAHI/sliding-window inference or manually selected far-road crops. The average retained source area is 75.3%; do not generalize this result to every crop/tiling strategy.
- These conclusions concern off-the-shelf RealESRGAN_x2plus with fixed YOLO26s/640 and low-resolution human labels. No HR reference is available to verify recovered details, and final choices still require new held-out images.

## Protocol and artifacts

- A: original. B: OpenCV bicubic 2x. C: official RealESRGAN_x2plus 2x once, loaded using Spandrel.
- D: bounding rectangle of road ROI with fixed 16-original-pixel context, clipped to image edges. E: exactly the same crop followed by SR 2x. No vehicle labels/predictions are used to choose crops.
- YOLO uses imgsz=640 throughout, including its standard resize/letterbox. All predicted boxes are inverted to original-image pixels before ROI filtering and evaluation.
- Motorcycle size bins use GT size in original pixels (short side <8, 8-12, >=12). These are diagnostic bins; labels never change based on SR output.
- Three warmups per method are excluded. Single-pass CPU timings include conversion, SR/crop, YOLO and inverse mapping; disk reads, model load and export are excluded. Timings are approximate.
- `comparison.csv` includes paired MAE deltas and pointwise percentile bootstrap 95% intervals: 10,000 resamples, seed 42. Intervals are not adjusted for selecting among methods. This is a previously tuned development set, not an independent test.
- Each method stores raw original-coordinate predictions, model/config hashes, timing/geometry logs, per-image errors, size-stratified recall and a local preview. Original images, preview PNGs and binary checkpoints are not in Git.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-sr.txt
.\.venv\Scripts\python.exe scripts/benchmark_sr.py
```

Requires ../yolo26s.pt and ../RealESRGAN_x2plus.pth. SR weights: https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.1/RealESRGAN_x2plus.pth
