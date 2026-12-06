# Developer guide

Details of the data, vehicle counts, how to run each component, annotation, baseline results and repo layout.
The project overview and results are in the [README](../README.md).

## Data

- Images: `cctv_images.zip` from the course Drive (61,319 frames, 25–31 August 2026, 06:00–21:00), not stored in git
- Camera metadata: `data/raw/cctv_info.csv`
- Joined external data: `data/external/image_external.csv.gz` (one row per frame); see [external_data.md](external_data.md)
- Analysis-ready (gold) tables: `data/processed/{images,camera_hour,cameras}.parquet`, built with `make data` from the data in the repo,
  or download the prebuilt set from [release `data-v1`](https://github.com/E3-Embed/bkk-cctv-dsde/releases/tag/data-v1); see [data_engineering.md](data_engineering.md)
- Counting regions: `data/annotations/camera_rois.json`, ROI polygons for all 100 cameras
- Ground truth: `data/annotations/eval_yolo_motorcycle015.json`, 100 annotated frames, one from each camera
- Frozen baseline results: [data/evaluation/pipeline_v1_2026-11-25](../data/evaluation/pipeline_v1_2026-11-25/README.md)

The original images and model weights live outside git and must be on your machine before running the CV pipeline.
By default, images are read from `../Datasets/CCTV/cctv_images` and the model from `../yolo26s.pt`.
Use `--images` and `--model` to point elsewhere.

## Vehicle counts for analysis

The results in [`data/processed/yolo26s_finetuned_gpu/`](../data/processed/yolo26s_finetuned_gpu)
come from running the fine-tuned YOLO26s (`best.pt`) on a GPU on the original images
(`preprocess=none`, `imgsz=640`). Confidence thresholds are `0.25` for motorcycles
and `0.10` for cars, buses and trucks.
A box is counted when the midpoint of its bottom edge lies inside or on the ROI boundary.

| File | Purpose |
|---|---|
| [`image_cv.csv.gz`](../data/processed/yolo26s_finetuned_gpu/image_cv.csv.gz) | One row per frame. Joins to `data/external/image_external.csv.gz` on `image_path`; `pandas.read_csv` reads the gzip directly |
| [`camera_hour_cv.csv`](../data/processed/yolo26s_finetuned_gpu/camera_hour_cv.csv) | One row per camera and hour. Joins to `data/external/camera_hour_external.csv` on `camera_id` and `time`; align data types and time formats before joining |
| [`run.json`](../data/processed/yolo26s_finetuned_gpu/run.json) · [`summary.json`](../data/processed/yolo26s_finetuned_gpu/summary.json) | Model and ROI settings plus frame counts by status, for traceability |

This run covers **60,704 frames from 99 cameras** after excluding camera `1815`.
**60,204 frames** were processed successfully, and **500 frames** have status `roi_mismatch`
because their aspect ratio does not match the reference ROI. Treat their counts as missing.
A `0` means the frame was processed successfully and the model counted zero vehicles.

- **Per frame:** use `final_n_vehicle` or `final_n_car`, `final_n_motorcycle`, `final_n_bus`, `final_n_truck` for results, and `n_*` for raw predictions. Check `processing_status` and `review_status` before filtering.
- **Per hour:** `mean_n_vehicle` and `mean_n_*` are the average vehicles per counted frame. Use `n_counted` together with `n_images` to check a camera's coverage in that hour. Hours with no counted frames have an empty mean.
- **Human review:** the run queued **41,797 frames**, of which **40,802** were flagged and **995** were random spot checks. The published values are still model predictions, even though the column names start with `final_`.

## Getting started

For data science, install `requirements.txt` and Jupyter, then run `python scripts/build_dataset.py`
from the repo root to build the gold tables from committed files. Open
[`notebooks/traffic_data_science.ipynb`](../notebooks/traffic_data_science.ipynb) and choose **Run All**.
Each run writes summary CSVs and figures to a subfolder of `data/interim/traffic_analysis/`.

Ready-made summaries for the dashboard are in [`data/processed/traffic_analysis/`](../data/processed/traffic_analysis).
They were computed from frames taken on 25–31 August 2026 and from gold tables built at commit `aefa64c`. Times are Thai time (ICT).

| Analysis | Ready-made CSV | Grain |
|---|---|---|
| Q1 direction | [tidal_hour_profiles.csv](../data/processed/traffic_analysis/tidal_hour_profiles.csv) · [tidal_swing.csv](../data/processed/traffic_analysis/tidal_swing.csv) | Camera pair × hour of day, with the index scaled by each camera's mean (`mean_imbalance`) and the raw index · one row per pair with peak/trough hours, swing and p-value |
| Q2 rain | [rain_camera_effect.csv](../data/processed/traffic_analysis/rain_camera_effect.csv) | One row per camera with rain and dry means, the difference, the leave-one-day-out range and permutation p-values (`p_camera`, `p_family`) |
| Q3 Ratchadaphisek | [ratchada_lag_peaks.csv](../data/processed/traffic_analysis/ratchada_lag_peaks.csv) | One row per camera pair with the peak correlation and the correlation at zero lag |
| Q4 daily patterns | [cluster_profiles.csv](../data/processed/traffic_analysis/cluster_profiles.csv) · [cluster_members.csv](../data/processed/traffic_analysis/cluster_members.csv) | Hourly profile of each group, and `camera_id` keys linking cameras to groups |
| Traffy supplement | [traffy_cluster_summary.csv](../data/processed/traffic_analysis/traffy_cluster_summary.csv) · [traffy_tests.csv](../data/processed/traffic_analysis/traffy_tests.csv) | Traffic complaints within 500 m by daily-pattern group · tests between groups and Spearman against vehicle counts |

Example for PowerShell on Windows, run from the repo root:

```powershell
git clone https://github.com/E3-Embed/bkk-cctv-dsde.git
cd bkk-cctv-dsde
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-cv.txt
```

`requirements-cv.txt` covers the ROI editor, quality audit, annotation and evaluation.
To run YOLO, also install:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-yolo.txt
```

External-data work only needs `requirements.txt`. The GUI tools need Tkinter.
On macOS/Linux, replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

## BI dashboard

[dashboard/](../dashboard/) is a Next.js app that reads the gold tables and analysis outputs in the repo directly.
It has 5 pages (overview, map of 99 cameras, camera detail, the 4 findings, data notes) plus a camera comparison page,
in Thai and English.

```powershell
cd dashboard
npm install
npm run data
npm run dev
```

Open <http://localhost:3000>. More detail in [dashboard/README.md](../dashboard/README.md).

## Computer vision pipeline v1

```text
original frame + ROI → quality check → original / Gamma / CLAHE
  → YOLO → ROI filter → counts by vehicle type → human review → output
```

| Default setting | Value |
|---|---|
| Model | YOLO26s, `imgsz=640`, CPU |
| Confidence: motorcycle | ≥ 0.15 (`--motorcycle-conf`) |
| Confidence: car / bus / truck | ≥ 0.25 (`--conf`) |
| Preprocessing | `none`, original frames |
| Counting rule | Midpoint of the bounding box's bottom edge lies inside or on the ROI boundary |
| Human review | Counted boxes with confidence < 0.40, quality flags, plus a 5% random sample |

Frames that cannot be decoded or are a single colour are not counted. Blur, darkness and brightness are recorded as flags.
Once quality thresholds are set, frames that cannot be processed have empty counts; frames processed with no vehicles get `0`.
This version does not correct blur or glare automatically and does not track vehicles across frames.

Quality-check a sample of 1,000 frames spread across cameras and times:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --quality-only --limit 1000 --out data/interim/cv/my_quality_audit
```

Run YOLO on a sample of 100 frames with weights on your machine, then build a preview:

```powershell
.\.venv\Scripts\python.exe scripts/process_images.py --model ../yolo26s.pt --limit 100 --out data/interim/cv/my_sample
.\.venv\Scripts\python.exe scripts/preview_cv.py --out data/interim/cv/my_sample --limit 100
```

Open `review.html` in the output folder to inspect frames and boxes. The main outputs are `image_cv.csv`,
`camera_hour_cv.csv`, `detections.jsonl` and `review_queue.csv`.
Rerun the same command to resume. When you change the model, thresholds, ROI or preprocessing, use a new output folder.
Remove `--limit` to process the full set.

ROI editor, quality thresholds, preprocessing and human review:
[computer_vision.md](computer_vision.md)

## Annotation and evaluation

Build ground truth for a new sample by drawing boxes for the 4 vehicle types, with the ROI shown and zoom/edit tools:

```powershell
.\.venv\Scripts\python.exe scripts/annotate_vehicles.py --run data/interim/cv/my_sample --labels data/annotations/eval_my_sample.json
.\.venv\Scripts\python.exe scripts/evaluate_cv.py --run data/interim/cv/my_sample --labels data/annotations/eval_my_sample.json
```

Enter the annotator name and press **Save completed** for every frame you finish, including frames with no vehicles.
Vehicles outside the ROI do not need boxes. For vehicles crossing the boundary, box the visible part and let the bottom-edge midpoint decide.
Mark frames a person cannot read as **unusable** with a reason. Frames not yet annotated are not treated as zero vehicles.

Results go to `<output>/evaluation/metrics.json` and `per_image.csv`: MAE/RMSE/bias of vehicle counts,
and precision/recall/F1 of raw predictions against human boxes.
Details: [annotation_evaluation.md](annotation_evaluation.md)

## Baseline results (25 November 2026)

All 100 frames were annotated: **99 evaluated, 1 unusable, no pipeline failures**.
YOLO used the defaults in the table above, and boxes of the same class were matched at IoU ≥ 0.50 inside the ROI.

| Vehicle type | Count MAE (vehicles/frame) | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Car | 1.7374 | 82.04% | 62.92% | 71.22% |
| Motorcycle | 1.5556 | 48.68% | 16.37% | 24.50% |
| Bus | 0.0606 | 84.62% | 73.33% | 78.57% |
| Truck | 0.3333 | 13.16% | 71.43% | 22.22% |
| Total / micro detection | **2.7980** | **71.57%** | **48.61%** | **57.90%** |

Total counts have a bias of **−2.3333 vehicles/frame** and RMSE of **4.1935 vehicles/frame**.
The areas to improve were motorcycle recall and truck precision, which the fine-tuned model later addressed for motorcycles.
This set was used to inspect and tune settings, so it is a development baseline, not mAP or a held-out test score.
Buses and trucks have only 15 and 7 ground-truth vehicles, so more examples are needed before drawing conclusions for those classes.

The [baseline snapshot](../data/evaluation/pipeline_v1_2026-11-25/README.md) stores labels, predictions,
config, metrics, per-frame results and checksums for comparing later runs.

## Using the results responsibly

- **What a count means:** each frame is a snapshot. The same vehicle can appear in several frames, so analysis should use visible vehicles per frame or averages over time. These results cover 25–31 August 2026 and only the hours with recorded frames.
- **Comparing cameras:** viewing angle, road length and ROI size differ, so trends over time within a camera are more directly comparable. Check the ROI and the number of frames behind each value before comparing across cameras. A changed angle or zoom can misalign the ROI even when the aspect ratio stays the same.
- **Model accuracy:** on the [98-frame labelled test set](../data/evaluation/finetune_yolo26s_cctv_v1/comparison.csv), the fine-tuned model has an in-ROI count MAE of **2.51 vehicles/frame** and a bias of **−1.69 vehicles/frame**. For motorcycles, precision is **76.3%** and recall **48.3%** at IoU ≥ 0.50. These figures refer to the test set and may vary by camera, lighting, image resolution and occlusion.
- **Missing data and the review queue:** keep `roi_mismatch` as missing and report the share of counted frames when summarising over time. Frames in the review queue are those the pipeline rules mark for extra checking, including random spot checks.

## Tests and repo layout

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Last run (6 December 2026): **88 tests passed**, 1 skipped (it needs torch). The tests cover external data, ETL, quality freeze, coverage policy, the ROI editor, the pipeline, annotation and evaluation.
GUI tests open a window briefly to test drawing and editing.

```text
configs/        example quality thresholds
data/
  raw/          source data, image index and API cache
  external/     ready-to-use external data tables
  annotations/  ROIs and ground-truth labels
  evaluation/   evaluation snapshots kept in git
  processed/    per-frame and per-camera-hour vehicle counts for analysis
  interim/      local run outputs and checkpoints (not in git)
docs/           guides for each component
scripts/        commands for indexing, fetching, processing, annotating and evaluating
src/bkkcctv/
  external/     external data pipeline
  vision/       quality, ROI, inference and evaluation
tests/
```

To package the source code for submission: `bash scripts/package_submission.sh` writes `dist/bkk-cctv-dsde-source.zip` (committed files only, no CCTV images, `node_modules` or `.next`).
