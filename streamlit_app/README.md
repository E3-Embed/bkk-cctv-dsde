# BKK CCTV — Streamlit dashboard

Interactive BI dashboard for the BKK CCTV DSDE project, built with **Streamlit**.
It reads the same committed gold tables exported for the web dashboard
(`dashboard/src/data/dashboard.json`, `hours.json`), so every number traces back to
`data/processed/`.

## Run

```powershell
pip install -r requirements-streamlit.txt
streamlit run streamlit_app/app.py
```

Open <http://localhost:8501>. The app ships the dark (Obsidian) theme with a
Newsreader/Trirong serif display and JetBrains Mono metrics.

If `dashboard/src/data/*.json` is missing, regenerate it once from the dashboard
folder:

```powershell
cd dashboard
npm run data
```

## Pages

| Page | What it shows |
|---|---|
| ภาพรวม | 60,204 counted frames, day × hour density, hourly rhythm, vehicle mix, daily bars, top-5 cameras |
| แผนที่กล้อง | All 99 cameras on a CARTO map, cluster filter + search, camera table |
| เทียบกล้อง | Two cameras overlaid hour by hour, with per-camera summaries |
| ข้อค้นพบ | The four findings: direction flip, rain, travel lag, daily clusters |
| รายละเอียดกล้อง | One camera: weekly series, hourly profile, rain vs dry, surroundings |
| ที่มาข้อมูล | Pipeline, key numbers, limitations, source documents |

## Data truth

- 99 cameras, 60,204 counted frames from 60,704
- 25–31 Aug 2026, 06:00–21:00 ICT; 21:00 excluded from hourly charts
- Counts are YOLO26s predictions; human review is incomplete
- Camera 1815 excluded; camera names are truncated upstream
