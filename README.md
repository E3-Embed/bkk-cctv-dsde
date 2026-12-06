<div align="center">

# Bangkok CCTV Image Analysis

**Turning 60,000+ Bangkok traffic-camera frames into vehicle counts, statistically tested insights and an interactive BI dashboard.**

![Python](https://img.shields.io/badge/Python-pandas%20%C2%B7%20numpy-3776AB?logo=python&logoColor=white)
![YOLO](https://img.shields.io/badge/YOLO26s-fine--tuned-111111)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![Tests](https://img.shields.io/badge/tests-88%20passed-2ea44f)
![Data sources](https://img.shields.io/badge/external%20data-5%20APIs-0077d4)

[![Watch the video](https://img.shields.io/badge/%E2%96%B6%20Watch%20the%20presentation-YouTube-FF0000?logo=youtube&logoColor=white)](https://youtu.be/kpbQz4qA5GY)
[![Live dashboard](https://img.shields.io/badge/Live%20dashboard-e3--dsde--bi.vercel.app-000000?logo=vercel&logoColor=white)](https://e3-dsde-bi.vercel.app/)

Group **e3bandonkhumueangv2** · DSDE 2110403 Data Science and Data Engineering · Chulalongkorn University · Semester 1, 2026

**[▶ Video presentation](https://youtu.be/kpbQz4qA5GY)** · **[Live dashboard](https://e3-dsde-bi.vercel.app/)**

<img src="docs/assets/dashboard_demo.gif" alt="Dashboard demo: filtering to weekends 16:00–20:00 recomputes every number and chart, then the Sao Chingcha camera page, the camera comparison and the findings page" width="100%">

</div>

## At a glance

The brief gave us still images from **100 Bangkok Metropolitan Administration (BMA) traffic cameras, 61,319 frames** taken on 25–31 August 2026. They were only pictures, with no numbers to analyse.
We built the whole system end to end:

1. **Count vehicles** with a YOLO26s model we fine-tuned, counting only inside a hand-drawn road region (ROI) for each of the 100 cameras.
2. **Scrape 5 external sources** (rain, PM2.5, OpenStreetMap, sunrise/sunset times, Traffy Fondue citizen reports) and join them to every frame.
3. **Clean the data and build one central table** of 11,200 camera-hours, with QC rules that flag bad data instead of deleting it.
4. **Answer 4 questions** with statistical tests (permutation tests, K-means), reporting both the findings and the questions the data cannot answer yet.
5. **Present everything in a BI dashboard** in Thai and English, filterable by day and hour, with a drill-down page for every camera.

The whole pipeline reruns with one command, `make pipeline`, and 88 tests guard it.

| Cameras analysed | Frames counted | Camera-hours | External sources | Traffy reports | Tests |
|:---:|:---:|:---:|:---:|:---:|:---:|
| **99** | **60,204** | **11,200** | **5** | **1,127** | **88** |

## Results

The numbers below come from the [findings report](reports/traffic_insights.md) and the [analysis notebook](notebooks/traffic_data_science.ipynb).
Each camera sees a different amount of road, so every comparison is made within the same camera first.

### 1. Opposite directions of the same road peak at different times

In **5 of 6 camera pairs**, the gap between the two directions swings across the day by more than chance would allow (permutation test shuffling hours 1,000 times, p < 0.05).
The clearest case is **in front of Big C Lat Phrao**: the direction index moves from **−0.36 at 06:00** (the side heading to Lat Phrao is busier) to **+0.26 at 20:00** (the reverse),
and the pattern holds on **every day** with data (swing 0.62, p = 0.001).

<img src="docs/figures/traffic_tidal.png" alt="Direction index scaled by each camera's mean; pair 136/137 swings from −0.36 at 06:00 to +0.26 at 20:00" width="85%">

### 2. Rain barely changes the number of vehicles, except at Sao Chingcha

Across 99 cameras, the median rain-minus-dry difference is only **−0.04 vehicles per frame (−0.7%)**.
After a test that accounts for picking the most extreme camera out of 99, one camera remains: **Sao Chingcha Intersection**, where vehicles per frame drop from **11.67 to 7.00 (−40%)** when it rains (family-wise p = 0.029).
The camera near Samsenwittayalai School, which appears to gain 24% in the rain, does not pass the test (p = 0.625), so we draw no conclusion there.

<img src="docs/figures/traffic_rain.png" alt="Rain-minus-dry difference for the 10 cameras with the largest gaps; camera 395 passes the test" width="85%">

### 3. Does congestion on Ratchadaphisek Road spread downstream? This data cannot tell

If congestion spread along the road, the downstream camera should follow the upstream one after a delay. Instead, **all 5 pairs** peak at zero or negative lag (best r = 0.34 at −15 minutes).
Frames arrive roughly every 15 minutes, which is too coarse for cameras less than 2 km apart, so we report this question as unresolved.

<img src="docs/figures/traffic_ratchada.png" alt="Pearson r at different lags for camera pairs on Ratchadaphisek Road" width="85%">

### 4. Daily traffic rhythms fall into 3 groups

K-means on the shape of each camera's hourly profile finds a **morning-peak group of 25 cameras** (1.41× the camera mean at 07:00), a **strong evening-peak group of 21** (1.57× at 17:00) and a **mild evening-peak group of 53** (1.19×).
Strong-evening cameras have on average **0.48 rail stations within 300 m**, against 0.12 and 0.17 for the other groups (a descriptive statistic).
Silhouette is highest with 2 groups (0.28), but we keep 3 (0.20) because the third group separates the strong evening peak, which is more useful in practice.

<img src="docs/figures/traffic_clusters.png" alt="Daily profiles of the three camera groups" width="85%">

### Supplementary results from the scraped data

- **PM2.5 vs vehicles:** the median within-camera Spearman ρ is **0.00**, positive at only **51 of 99 cameras**, so PM2.5 does not track vehicle counts this week.
- **Traffy Fondue:** traffic complaints around cameras do not differ clearly between the 3 groups (p = 0.275).
- **Weekdays vs weekends:** on weekends the average falls from 8.7 to **7.3 vehicles per frame**, and the busiest hour moves from **17:00 to 12:00**.

### Vehicle-counting model

Evaluated on 98 hand-labelled test images ([comparison](data/evaluation/finetune_yolo26s_cctv_v1/comparison.csv)).

| | Base YOLO26s | Fine-tuned |
|---|:---:|:---:|
| Motorcycle recall | 14.0% | **48.3%** |
| Mean absolute counting error | 3.19 vehicles/frame | **2.51 vehicles/frame** |

The model still undercounts by 1.69 vehicles per frame on average. This is why the analysis compares within cameras and never compares raw counts across cameras.

## BI dashboard

**Try it live: [e3-dsde-bi.vercel.app](https://e3-dsde-bi.vercel.app/)**

Built with Next.js 16, Recharts and Leaflet and deployed on Vercel. It reads the data committed in this repo and has dark and light themes in Thai and English.

| Page | What you can do |
|---|---|
| Overview | Filter by day and hour range; the KPIs, day × hour heatmap, hourly chart, vehicle mix and daily chart recompute instantly |
| Camera map | See all 99 cameras, filter them by daily-pattern group and search by name |
| Camera detail | Follow one camera through the week: rain vs dry, surroundings, vehicles vs PM2.5 and Traffy reports |
| Compare | Put two cameras side by side, hour by hour |
| Findings | Explore the 4 results as interactive charts, plus the PM2.5 and Traffy supplement |

<table>
  <tr>
    <td width="50%"><img src="docs/figures/slides/dashboard_overview_filter_en.png" alt="Overview filtered to weekends 16:00–20:00"><br><sub>Overview filtered to weekends, 16:00–20:00</sub></td>
    <td width="50%"><img src="docs/figures/slides/dashboard_camera_395_en.png" alt="Sao Chingcha camera page"><br><sub>Sao Chingcha camera: hourly vehicles against PM2.5</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/figures/slides/dashboard_compare_en.png" alt="Comparing the two directions in front of Big C Lat Phrao"><br><sub>Compare: the two directions in front of Big C Lat Phrao</sub></td>
    <td width="50%"><img src="docs/figures/slides/dashboard_insights_pm25_en.png" alt="Findings page, PM2.5 and Traffy section"><br><sub>Findings: traffic, PM2.5 and complaints</sub></td>
  </tr>
</table>

## Architecture

```mermaid
flowchart LR
    A[CCTV frames<br/>100 cameras · 61,319 frames] --> B[Image quality checks<br/>blank · distorted frames]
    A --> C[Computer vision<br/>ROI + fine-tuned YOLO26s]
    D[Web scraping, 5 sources<br/>Open-Meteo · Air Quality<br/>OSM Overpass · Sunrise-Sunset<br/>Traffy Fondue] --> E
    B --> E[Data engineering<br/>gold tables<br/>images · camera_hour · cameras]
    C --> E
    E --> F[Data science<br/>permutation tests · K-means]
    E --> G[BI dashboard<br/>Next.js]
    F --> H[4 insights]
    F --> G
```

| Component | Details | Docs |
|---|---|---|
| Web scraping | 5 sources, above the brief's minimum of 3. Every request goes through `CachedClient`, which retries and stores raw responses, so runs are reproducible offline | [external_data.md](docs/external_data.md) |
| Data engineering | Bad frames are flagged, not deleted; hours without frames stay empty instead of becoming zero; 3 gold tables | [data_engineering.md](docs/data_engineering.md) |
| Computer vision | ROIs for all 100 cameras, a fine-tuned YOLO26s and a human-review queue for low-confidence frames | [computer_vision.md](docs/computer_vision.md) |
| Data science | 4 questions tested with permutation tests; the number of groups chosen with silhouette | [notebook](notebooks/traffic_data_science.ipynb) |
| BI dashboard | 5 pages; a script checks the numbers on screen against pandas | [dashboard/README.md](dashboard/README.md) |

## Data engineering, step by step

These are the slides from our presentation, made from the real code, data and frames in this repo.

**1. One cached HTTP client feeds five source modules.** Each scraper writes to the same per-frame table, keyed by `image_path`.

<img src="docs/figures/slides/de/01_scraper_wiring.jpg" alt="Scraper wiring: cctv_info.csv to cameras.py, five source modules, pipeline.py to camera_hour_external.csv">

**2. Every request is cached and retried,** so the whole pipeline reruns offline and gives identical results.

<img src="docs/figures/slides/de/02_cached_client.jpg" alt="CachedClient code: cache first, offline mode, polite retries with exponential backoff">

**3. The five sources we scraped**

<table>
  <tr>
    <td width="33%"><img src="docs/figures/slides/de/src_open_meteo.jpg" alt="Open-Meteo historical forecast API"><br><sub>Open-Meteo: hourly rain, temperature, humidity and wind</sub></td>
    <td width="33%"><img src="docs/figures/slides/de/src_air_quality.jpg" alt="Open-Meteo air quality API"><br><sub>Air quality: PM2.5, PM10, CO, NO₂ and US AQI</sub></td>
    <td width="33%"><img src="docs/figures/slides/de/src_overpass.jpg" alt="OpenStreetMap Overpass turbo"><br><sub>OpenStreetMap: roads, lanes and POIs within 300 m</sub></td>
  </tr>
  <tr>
    <td width="33%"><img src="docs/figures/slides/de/src_sunrise_sunset.jpg" alt="Sunrise-Sunset API"><br><sub>Sunrise-Sunset: day and night label for every frame</sub></td>
    <td width="33%"><img src="docs/figures/slides/de/src_traffy.jpg" alt="Traffy Fondue"><br><sub>Traffy Fondue: 1,127 citizen reports within 500 m</sub></td>
    <td width="33%"></td>
  </tr>
</table>

**4. The result is one row per frame, 61,319 rows × 58 columns,** ready to join with the vehicle counts.

<img src="docs/figures/slides/de/03_external_rows.jpg" alt="Rows of image_external.csv for camera 395, wettest frames and dry frames">

**5. Data engineering flags bad data instead of deleting rows.**

<img src="docs/figures/slides/de/05_qc_rules.jpg" alt="QC rules table: blank frames, corrupted frames, near-duplicates, operating window, coverage, missing values">

**6. Vehicles are counted only inside each camera's road region (ROI).**

<img src="docs/figures/slides/de/06_roi_counting.jpg" alt="ROI counting on real frames from camera 136 and camera 395">

**7. Everything connects end to end,** and `make pipeline` reruns it with 88 automated tests.

<img src="docs/figures/slides/de/04_architecture.jpg" alt="End-to-end architecture from CCTV frames and 5 public APIs to data engineering, data science, BI dashboard and insights">

## Getting started

```bash
git clone https://github.com/E3-Embed/bkk-cctv-dsde.git
cd bkk-cctv-dsde
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

make pipeline          # external data (cache) → gold tables → notebook → dashboard → tests → check the numbers are unchanged
```

Run the dashboard:

```bash
cd dashboard
npm ci
npm run dev            # http://localhost:3000
```

The original CCTV frames and model weights are not stored in git. `make pipeline` does not need them, because the vehicle counts are committed.
Running the model on images yourself, annotation and every table are covered in the [developer guide](docs/developer_guide.md).

## Team

Group **e3bandonkhumueangv2**

| Name | Role |
|---|---|
| นรินธร ยางงาม | Project lead · web scraping and the 5 external sources · integration of all components |
| รชาทัช บุญพัฒน์ | Data cleaning |
| กษิดิศ ประจงการ | Data engineering · computer vision |
| ฐากูร นันตสุวรรณ | Data science · insights |
| อธิปัตย์ สาระมาศ | Data science · insights |
| ปุณยวีร์ พัฒนประดิษฐ์ | BI dashboard UI |

## Limitations

- A still frame shows how many vehicles are visible at that moment, not their speed or how many pass per hour.
- Camera angles and the amount of road in view differ, so comparisons are mainly made within the same camera.
- The data covers one week, and PM2.5 and rain are gridded model values for the area, not roadside sensors.

## Further reading

- [Full findings report](reports/traffic_insights.md) (in Thai): methods, interpretation and next steps
- [Developer guide](docs/developer_guide.md): data, vehicle counts, the CV pipeline, annotation, baseline results and repo layout
- Component docs (in Thai): [external data](docs/external_data.md) · [data engineering](docs/data_engineering.md) · [computer vision](docs/computer_vision.md) · [annotation and evaluation](docs/annotation_evaluation.md)
