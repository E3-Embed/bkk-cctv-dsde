# BKK CCTV Dashboard

Interactive BI dashboard for the [BKK CCTV DSDE project](../README.md).
It reads the committed gold tables and analysis outputs and turns them into five views:

| Route | What it shows |
|---|---|
| `/` | Week overview: 60,204 counted frames, hourly rhythm, vehicle mix, daily totals, top cameras, clusters, data quality |
| `/map` | Map of 99 cameras, filterable by daily pattern, with search and a camera side panel |
| `/camera/[id]` | One camera across the week: hourly series with PM2.5, vehicle mix, rain vs dry, surroundings, Traffy reports and vehicles–PM2.5 ρ, cluster |
| `/insights` | The four findings from `reports/traffic_insights.md` as interactive charts, plus a supplementary section on traffic, PM2.5 and Traffy complaints |
| `/about` | Data provenance, processing method, key numbers and limitations |

The UI is bilingual (ไทย / English). Language choice is stored in `localStorage`.
It ships two fully checked themes sharing one layout, type system and chart language:

- **Obsidian** (default) — dark charcoal/obsidian surfaces, champagne accent, hairline borders
- **Daylight Glass** — white-blue glass, cool mineral surfaces, petrol-blue interaction

The theme is toggled from the sidebar (desktop) or the mobile header and persisted in
`localStorage` under `bkk-theme` (`obsidian` | `daylight`). An inline script in the root
layout applies `data-theme` before first paint, so reloading never flashes the wrong
theme. The map swaps Esri tiles with the theme: World Light Gray (daylight) and
World Dark Gray (obsidian).

The desktop sidebar collapses to a 66px icon rail (state persisted as `bkk-sidebar`,
applied before paint). Map markers show a hover tooltip, and `/` focuses the map
search. Peak/quiet hours are called out under the hourly chart, and the app ships a
styled 404 and error boundary.

A command palette (⌘K / Ctrl+K, or the search button in the sidebar and mobile header)
searches pages and all 99 cameras by name or id. Theme changes animate with a circular
reveal from the toggle (View Transitions API, falls back to an instant switch and is
skipped under reduced motion).

## Run

```powershell
cd dashboard
npm install
npm run dev
```

Open <http://localhost:3000>. For a production build:

```powershell
npm run build
npm start
```

## Data pipeline

`src/data/dashboard.json` and `src/data/hours.json` are generated from the parent repository:

```powershell
npm run data
```

The script `scripts/build-data.mjs` reads:

- `../data/processed/yolo26s_finetuned_gpu/camera_hour_cv.csv`
- `../data/raw/cctv_info.csv`
- `../data/processed/camera_hour_coverage.csv`
- `../data/processed/traffic_analysis/*.csv`
- `../data/external/camera_hour_external.csv` — PM2.5 and rain (Open-Meteo) plus Traffy Fondue
  report counts within 500 m, joined to the vehicle counts on `camera_id` + `time`

### ข้อมูลภายนอกบน dashboard

`build-data.mjs` join ผลนับรถรายกล้อง×ชั่วโมงกับ `camera_hour_external.csv` แล้วคำนวณ:

- ต่อกล้อง×ชั่วโมง: PM2.5 และฝน เพิ่มลงใน `hours.json` (ใช้กับกราฟสัปดาห์ในหน้า `/camera/[id]`)
- ต่อกล้อง: Spearman ρ ระหว่างรถต่อภาพกับ PM2.5 (เฉพาะชั่วโมงที่มีทั้งสองค่า และต้องมีอย่างน้อย 30 ชั่วโมง)
  และจำนวนเรื่อง Traffy ในรัศมี 500 ม. ทั้งสัปดาห์ แยกหมวดจราจร
- ระดับเมือง: ค่าเฉลี่ยรายชั่วโมงของวัน (06–21) ของรถและ PM2.5, ค่ากลาง ρ และจำนวนกล้องที่ ρ > 0
  แสดงในส่วน "จราจรกับ PM2.5 และเรื่องร้องเรียน" ของหน้า `/insights`

PM2.5 เป็นค่ากริดจากโมเดล Open-Meteo ไม่ใช่เซ็นเซอร์ริมถนน ความสัมพันธ์จึงเป็นเชิงพรรณนา เทียบภายในกล้องเดียวกัน
ตรวจตัวเลขซ้ำด้วย pandas ได้จากโฟลเดอร์ repo:

```powershell
python scripts/check_dashboard_external.py
```

Run `npm run data` again whenever those files change, then rebuild.

## Stack

- Next.js 16 (App Router, TypeScript)
- Tailwind CSS 4
- Recharts for charts
- Leaflet + Esri World Gray Canvas tiles (Light/Dark swapped by theme)
- NumberFlow + Motion for counters, scroll progress and route transitions

## Design system

The visual system is documented in [DESIGN.md](DESIGN.md): one shared layout, type
system, chart language and interaction model across two themes — **Daylight Glass**
(white-blue glass, 10px cards, 1px hairlines, petrol-blue interaction, brass/sage/brick
only where data means something) and **Obsidian** (dark charcoal surfaces, champagne
accent, opaque cards, glass only on floating layers). Obsidian is the default theme.

QA against both themes at 1440 / 1024 / 768 / 390 / 320 is recorded in
[QA.md](QA.md).

## Notes

- Source images are not in git, so the dashboard does not show camera thumbnails.
- Counts are model predictions (YOLO26s fine-tuned); human review is not complete.
- Times are Thai local time (ICT). 21:00 is excluded from hourly charts because only one frame per camera exists in that hour.
- Map tiles load from Esri; the rest of the dashboard works offline.
