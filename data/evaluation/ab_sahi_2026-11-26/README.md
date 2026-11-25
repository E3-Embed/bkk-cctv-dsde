# SAHI slicing on Bangkok CCTV, 26 November 2026

Full-frame YOLO26s remains the preferred configuration for total vehicle counts on this development set. Adding SAHI recovered more motorcycles at a cost of 7.6× the CPU inference time.

| Metric | A · Full frame | B · Full frame and SAHI |
|---|---:|---:|
| Count MAE in ROI, vehicles/image | 2.394 | 2.768 |
| Count bias, predicted minus labeled | −0.980 | +1.172 |
| Overall detection F1 | 59.72% | 57.07% |
| Motorcycle precision | 48.68% | 55.91% |
| Motorcycle recall | 37/226 | 52/226 |
| Motorcycle count MAE | 1.556 | 1.485 |
| Mean inference time on CPU | 68.5 ms | 518.8 ms |

B recovered 1/71, 13/56 and 38/99 labeled motorcycles with original short sides <8, 8–<12 and ≥12 pixels. A recovered 1/71, 12/56 and 24/99. Across all classes, false positives increased from 222 to 392, including 81 additional truck and 60 additional car false positives.

Paired total-count MAE difference (B minus A) was +0.374 vehicles/image with a 95% image-bootstrap interval of [−0.051, +0.808] (10,000 paired resamples, seed 42). B improved 27 images, tied on 30 and worsened 42. The interval includes zero. The 99 scored images belong to the previously used development set.

## Protocol

Both arms used the same weights, frozen input list, annotations, original ROIs, BGR images, YOLO input size 640, and threshold 0.15 for each vehicle class. Both reran inference on all 100 images. One image marked unusable was excluded from both evaluations. A reproduced the previous full-frame result on every scored image.

B used SAHI 0.14.1 to generate 192×192 slices with requested overlap 0.20 on each axis. SAHI aligns edge slices to the source boundary, so actual overlap can be larger. Each image required one full-frame and six slice predictions, run serially. Boxes were restored to original coordinates and merged with class-aware GreedyNMM using intersection over smaller area at threshold 0.50. ROI counting used the bottom center after merging. Evaluation matched same-class predictions one-to-one at IoU ≥0.50.

Timing covers YOLO calls and, for B, slicing, coordinate restoration and merging. Each arm had three untimed warmups and one measured pass on CPU with four PyTorch threads. Model loading, disk I/O, quality checks, ROI counting and export are outside the timed region.

## Reproduce

From the repository root with the project environment, local weights and frozen inputs in place, run the following into a fresh folder.

```powershell
.\.venv\Scripts\python.exe -m pip install sahi==0.14.1
.\.venv\Scripts\python.exe scripts/benchmark_sahi.py --out data/evaluation/ab_sahi_rerun
```

`comparison.csv` contains both configurations. `paired.csv` gives the signed count error and the change in absolute error for each image. In `motorcycle_sizes.csv`, recall is grouped by ground-truth size and precision by predicted size. Each variant directory contains the full predictions, run settings, timing records and evaluator output.
