# Cached class-selective fusion — 26 November 2026

H keeps original whole-frame SAHI-run A predictions for car/bus/truck and takes motorcycle predictions from SAHI-run B (whole frame + 192px slices, 20% overlap, classwise GreedyNMM IOS .5). This is a class-selective ablation motivated by SAHI (https://arxiv.org/abs/2202.06934), not a new training result.

Frozen 100 images; 99 annotated images evaluated, one unusable excluded. Exact saved predictions, original labels and road ROIs; bottom-center ROI inclusion and confidence-descending same-class one-to-one IoU >= .5 matching. YOLO26s/640, confidence .15 for every class. No threshold search. This previously tuned development set is not an independent test.

| Variant | Count MAE | Bias | Micro F1 | Motorcycle precision | Motorcycle recall |
|---|---:|---:|---:|---:|---:|
| A: whole frame | 2.3939 | -0.9798 | .5972 | .4868 | .1637 |
| B: whole frame + slices | 2.7677 | 1.1717 | .5707 | .5591 | .2301 |
| H: A other classes + B motorcycles | 2.3434 | -0.8081 | .6118 | .5591 | .2301 |
| Bicubic alone | 2.5556 | -1.4848 | .6156 | .6267 | .2080 |
| X: exploratory A + bicubic motorcycle NMS union | 2.3939 | -0.9192 | .6004 | .5000 | .1814 |

H vs A: paired MAE difference -0.0505, percentile bootstrap 95% CI [-0.1515, 0.0505]; 10 images improve, 83 tie, 6 worsen. H vs B: -0.4242 [-0.8283, -0.0303]; 44 improve, 30 tie, 25 worsen. These are 10,000 image-level paired resamples, seed 42, unadjusted pointwise intervals. H improves observed MAE relative to A only slightly, with an interval crossing zero. H retains A's exact non-motorcycle metrics and B's exact motorcycle metrics by construction.

Motorcycle GT-size recall (short side in original pixels): H has 1/71 below 8px, 13/56 at 8–12px, and 38/99 at least 12px; A has 1/71, 12/56, 24/99. The added SAHI true positives are mostly larger motorcycles; there is no smallest-bin improvement.

X is a fixed exploratory union of A and saved bicubic 2x motorcycle boxes with confidence-descending NMS IoU > .5 suppression; other classes use A. NMS removes 84 of 183 candidate motorcycle boxes over all 100 images, leaving 99 before ROI filtering. Its evaluated motorcycle TP/FP are 41/41, versus bicubic alone 47/28. Confidence ordering across transformed branches can suppress better-localized boxes; this simple union does not improve A's total-count MAE. Duplicate FP diagnostics (unmatched prediction overlaps an already-matched same-class GT at IoU >= .5) are A=0, B=0, bicubic=1, H=0, X=1. NMS candidate removal counts are not GT duplicate counts.

Accuracy is computed from caches; no new inference timing was measured. H retains every B slice and can reuse B's whole-frame call, so its inference workload is the same as B plus class selection, not faster. Historical B mean inference+merge was 518.8ms/image (p95 546.4ms), 7 YOLO calls/image; A was 68.5ms/image (p95 81.1ms), 1 call. CPU4/FP32, three warmups excluded, disk/model load excluded. A deployed X would need both original and bicubic inference; no runtime benefit is claimed. `provenance.json` records a tiny cached fusion-only duration for both variants; it is not inference latency.

Run from repository root:

```powershell
rtk proxy .venv/Scripts/python.exe scripts/benchmark_cached_hybrid.py
```

`comparison.csv`, `class_metrics.csv`, `paired_comparison.csv`, and `paired_errors.csv` contain compact numerical results. Each variant has evaluation metrics, per-image errors and motorcycle-size recall. H and X also store fused predictions, run manifests and image tables whose raw/final counts are recomputed from their fused ROI predictions. Source detections and labels are SHA256-recorded in `provenance.json`. The evaluator rechecks image hashes, input fingerprints and ROI equality. Script assertions verify 99 evaluated images, no pipeline failures, unchanged component-class metrics, paired image identities, NMS duplicate suppression and size-TP reconciliation.
