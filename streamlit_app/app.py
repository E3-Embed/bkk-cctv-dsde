"""BKK CCTV — Traffic observatory (Streamlit edition).

Reads the committed gold tables exported for the dashboard
(`dashboard/src/data/dashboard.json` and `hours.json`).

Run:
    streamlit run streamlit_app/app.py
"""

from __future__ import annotations

import json
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "dashboard" / "src" / "data"

st.set_page_config(
    page_title="BKK CCTV · Traffic observatory",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_data(show_spinner=False)
def load_data():
    with open(DATA_DIR / "dashboard.json", encoding="utf-8") as f:
        dash = json.load(f)
    with open(DATA_DIR / "hours.json", encoding="utf-8") as f:
        hours = json.load(f)
    return dash, hours


if not DATA_DIR.exists():
    st.error("ไม่พบข้อมูล — รัน `npm run data` ในโฟลเดอร์ dashboard ก่อน")
    st.stop()

DASH, HOURS = load_data()

# --------------------------------------------------------------------------
# Palette & theme
# --------------------------------------------------------------------------

DARK = {
    "bg": "#08090A",
    "panel": "#0F1012",
    "panel2": "#17181B",
    "line": "#22242A",
    "ink": "#F7F8F8",
    "muted": "#8A8F98",
    "faint": "#6B7078",
    "accent": "#4EA1FF",
    "steel1": "#CFD3D9",
    "steel2": "#9AA0A8",
    "steel3": "#6B7078",
    "weekend": "#3F4348",
    "sage": "#63C98E",
    "honey": "#E0A85E",
    "map": "https://basemaps.cartocdn.com/gl/voyager-gl-style/style.json",
}
LIGHT = {
    "bg": "#FAFAFA",
    "panel": "#FFFFFF",
    "panel2": "#F1F2F4",
    "line": "#E6E7E9",
    "ink": "#0A0A0B",
    "muted": "#5F6368",
    "faint": "#6E7379",
    "accent": "#0077D4",
    "steel1": "#3B4048",
    "steel2": "#6A7078",
    "steel3": "#A6ACB4",
    "weekend": "#C9CCD1",
    "sage": "#2E7D52",
    "honey": "#B07A3C",
    "map": "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json",
}

if "dark" not in st.session_state:
    st.session_state.dark = True

P = DARK if st.session_state.dark else LIGHT

CLUSTER_COLORS = {1: P["accent"], 2: P["honey"], 3: P["sage"]}
CLUSTER_LABEL = {c["id"]: c["labelTh"] for c in DASH["clusters"]}
CAM_BY_ID = {c["id"]: c for c in DASH["cameras"]}
CLUSTER_BY_ID = {c["id"]: c for c in DASH["clusters"]}

TH_MONTHS = ["ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
TH_DAYS = ["อา.", "จ.", "อ.", "พ.", "พฤ.", "ศ.", "ส."]


def fmt(v, digits=1):
    if v is None:
        return "–"
    return f"{v:,.{digits}f}"


def th_date(iso: str) -> str:
    y, m, d = map(int, iso.split("-"))
    dow = pd.Timestamp(iso).dayofweek  # Mon=0
    return f"{TH_DAYS[(dow + 1) % 7]} {d} {TH_MONTHS[m - 1]}"


def style_css():
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Anuphan:wght@300;400;500;600;700&family=Newsreader:opsz,wght@6..72,400;6..72,500&family=Trirong:wght@400;500&family=JetBrains+Mono:wght@400;500&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Anuphan', 'Inter', sans-serif;
        }}
        [data-testid="stAppViewContainer"] {{
            background: {P['bg']};
            color: {P['ink']};
        }}
        [data-testid="stSidebar"] {{
            background: {P['panel']};
            border-right: 1px solid {P['line']};
        }}
        [data-testid="stHeader"] {{ background: transparent; }}
        #MainMenu, footer {{ visibility: hidden; }}
        .block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1320px; }}

        h1, h2, h3 {{
            font-family: 'Newsreader', 'Trirong', serif !important;
            font-weight: 500 !important;
            letter-spacing: -0.01em;
            color: {P['ink']};
        }}
        h1 {{ font-size: clamp(30px, 3.4vw, 46px) !important; line-height: 1.12 !important; }}
        h2 {{ font-size: 22px !important; }}
        p, li, span, label {{ color: {P['muted']}; }}

        [data-testid="stMetric"] {{
            background: {P['panel']};
            border: 1px solid {P['line']};
            border-radius: 8px;
            padding: 14px 16px;
        }}
        [data-testid="stMetricLabel"] p {{ color: {P['faint']} !important; font-size: 12px; }}
        [data-testid="stMetricValue"] {{
            font-family: 'JetBrains Mono', monospace;
            font-variant-numeric: tabular-nums;
            color: {P['ink']} !important;
            font-size: 26px !important;
        }}
        [data-testid="stMetricDelta"] {{ display: none; }}

        div[data-testid="stVerticalBlockBorderWrapper"] {{
            border-radius: 8px;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"] > div {{
            border-color: {P['line']} !important;
        }}

        .bkk-ticker {{
            display: flex; flex-wrap: wrap; gap: 4px 22px;
            border-top: 1px solid {P['line']};
            border-bottom: 1px solid {P['line']};
            padding: 7px 0; margin-bottom: 20px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 11px; letter-spacing: 0.04em;
            color: {P['faint']};
        }}
        .bkk-note {{
            font-size: 11.5px; color: {P['faint']};
            border-top: 1px solid {P['line']};
            padding-top: 10px; margin-top: 8px;
        }}
        .bkk-section {{
            font-family: 'Newsreader', 'Trirong', serif;
            font-size: 20px; color: {P['ink']};
            border-bottom: 1px solid {P['line']};
            padding-bottom: 8px; margin: 6px 0 14px 0;
        }}
        .stSelectbox label p, .stTextInput label p {{ color: {P['faint']} !important; font-size: 12px; }}
        [data-testid="stDataFrame"] {{ border: 1px solid {P['line']}; border-radius: 8px; }}
        a {{ color: {P['accent']} !important; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


style_css()


def section(title: str):
    st.markdown(f'<div class="bkk-section">{title}</div>', unsafe_allow_html=True)


def ticker():
    t = DASH["totals"]
    coverage = fmt(t["coverageOk"] / t["coverageRows"] * 100, 1)
    st.markdown(
        f"""
        <div class="bkk-ticker">
          <span>25–31 ส.ค. 2026 · 06:00–21:00</span>
          <span>{t['cameras']} กล้อง</span>
          <span>{t['counted']:,} ภาพ</span>
          <span>ความครอบคลุม {coverage}%</span>
          <span style="margin-left:auto">E3-Embed/bkk-cctv-dsde</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------
# Charts
# --------------------------------------------------------------------------

def finalize(chart, height=None):
    c = chart.properties(height=height) if height else chart
    return (
        c
        .configure_view(strokeOpacity=0)
        .configure_axis(
            gridColor=P["line"],
            gridDash=[2, 4],
            domainColor=P["line"],
            tickColor=P["line"],
            labelColor=P["faint"],
            titleColor=P["faint"],
            labelFont="JetBrains Mono",
            titleFont="Anuphan",
            labelFontSize=11,
            titleFontSize=11,
        )
        .configure_legend(
            labelColor=P["muted"],
            titleColor=P["faint"],
            labelFont="Anuphan",
            titleFont="Anuphan",
            labelFontSize=11,
            titleFontSize=11,
            orient="top",
            direction="horizontal",
        )
    )


def heatmap_chart():
    days = [th_date(d["date"]) for d in DASH["daily"]]
    rows = []
    for day_idx, hour, value in DASH["heatmap"]:
        if value is None:
            continue
        rows.append({"วัน": days[day_idx], "ชั่วโมง": hour, "ค่า": value})
    df = pd.DataFrame(rows)
    rect = (
        alt.Chart(df)
        .mark_rect(cornerRadius=1)
        .encode(
            x=alt.X(
                "ชั่วโมง:O",
                axis=alt.Axis(values=[6, 9, 12, 15, 18], title=None, labelAngle=0, labelOverlap=False),
            ),
            y=alt.Y(
                "วัน:N",
                sort=days,
                axis=alt.Axis(title=None, labelOverlap=False, labelAngle=0),
            ),
            color=alt.Color(
                "ค่า:Q",
                scale=alt.Scale(range=["#0B1220", P["accent"]]),
                legend=alt.Legend(title="คัน/ภาพ", gradientLength=90),
            ),
            tooltip=["วัน", "ชั่วโมง", alt.Tooltip("ค่า:Q", format=".2f")],
        )
        .properties(height=260)
    )
    return finalize(rect, 260)


def hourly_chart():
    df = pd.DataFrame([h for h in DASH["hourly"] if h["hour"] <= 20])
    peak = df.loc[df["vehicles"].idxmax()]
    area = (
        alt.Chart(df)
        .mark_area(
            line={"color": P["accent"], "strokeWidth": 2},
            color=alt.Gradient(
                gradient="linear",
                stops=[
                    alt.GradientStop(color=P["accent"], offset=0),
                    alt.GradientStop(color="transparent", offset=1),
                ],
                x1=1, x2=1, y1=1, y2=0,
            ),
            opacity=0.22,
        )
        .encode(
            x=alt.X("hour:O", axis=alt.Axis(values=[6, 9, 12, 15, 18, 20], title=None, labelAngle=0, labelOverlap=False)),
            y=alt.Y("vehicles:Q", axis=alt.Axis(title="คัน/ภาพ")),
            tooltip=[
                alt.Tooltip("hour:O", title="ชั่วโมง"),
                alt.Tooltip("vehicles:Q", title="คัน/ภาพ", format=".2f"),
            ],
        )
    )
    peak_df = pd.DataFrame([{**peak, "label": f"{int(peak['hour']):02d}:00 · {peak['vehicles']:.1f}"}])
    dot = (
        alt.Chart(peak_df)
        .mark_point(size=60, color=P["accent"], filled=True)
        .encode(x="hour:O", y="vehicles:Q")
    )
    label = (
        alt.Chart(peak_df)
        .mark_text(dy=-12, color=P["ink"], font="JetBrains Mono", fontSize=11)
        .encode(x="hour:O", y="vehicles:Q", text="label:N")
    )
    return finalize(area + dot + label, 280)


def mix_chart():
    df = pd.DataFrame(DASH["vehicleMix"])
    names = {"car": "รถยนต์", "motorcycle": "จักรยานยนต์", "bus": "รถบัส", "truck": "รถบรรทุก"}
    colors = {"car": P["accent"], "motorcycle": P["steel1"], "bus": P["steel2"], "truck": P["steel3"]}
    df["ประเภท"] = df["key"].map(names)
    chart = (
        alt.Chart(df)
        .mark_bar(size=26, cornerRadius=3)
        .encode(
            x=alt.X("share:Q", stack="normalize", axis=None),
            color=alt.Color(
                "ประเภท:N",
                scale=alt.Scale(domain=list(names.values()), range=list(colors.values())),
                legend=alt.Legend(title=None),
            ),
            tooltip=["ประเภท", alt.Tooltip("share:Q", format=".1f"), alt.Tooltip("value:Q", format=".2f")],
        )
        .properties(height=80)
    )
    return finalize(chart, 90)


def daily_chart():
    df = pd.DataFrame(DASH["daily"])
    df["วัน"] = [th_date(d) for d in df["date"]]
    df["ประเภทวัน"] = [
        "สุดสัปดาห์" if pd.Timestamp(d).dayofweek >= 5 else "วันธรรมดา" for d in df["date"]
    ]
    top = df["vehicles"].max()
    df["สี"] = [
        P["accent"] if v == top else (P["weekend"] if w == "สุดสัปดาห์" else P["steel2"])
        for v, w in zip(df["vehicles"], df["ประเภทวัน"])
    ]
    bars = (
        alt.Chart(df)
        .mark_bar(size=30, cornerRadius=2)
        .encode(
            x=alt.X("วัน:N", sort=df["วัน"].tolist(), axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("vehicles:Q", axis=alt.Axis(title="คัน/ภาพ")),
            color=alt.Color("สี:N", scale=None, legend=None),
            tooltip=["วัน", alt.Tooltip("vehicles:Q", format=".2f")],
        )
    )
    labels = bars.mark_text(dy=-8, color=P["muted"], font="JetBrains Mono", fontSize=11).encode(
        text=alt.Text("vehicles:Q", format=".1f")
    )
    return finalize(bars + labels, 220)


def top_table():
    cams = [c for c in DASH["cameras"] if c.get("meanVehicles") is not None]
    cams = sorted(cams, key=lambda c: -c["meanVehicles"])[:5]
    df = pd.DataFrame(
        [
            {
                "อันดับ": i + 1,
                "กล้อง": c["nameTh"],
                "รหัส": f"#{c['id']}",
                "กลุ่ม": CLUSTER_LABEL.get(c.get("cluster"), "–"),
                "คัน/ภาพ": c["meanVehicles"],
            }
            for i, c in enumerate(cams)
        ]
    )
    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
        column_config={
            "อันดับ": st.column_config.NumberColumn(width=60),
            "กล้อง": st.column_config.TextColumn(width="large"),
            "รหัส": st.column_config.TextColumn(width=70),
            "กลุ่ม": st.column_config.TextColumn(width=110),
            "คัน/ภาพ": st.column_config.NumberColumn(format="%.1f", width=90),
        },
    )


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

def page_overview():
    ticker()
    st.title("BKK CCTV")
    st.caption(
        "Traffic observatory · 99 กล้อง · 60,204 เฟรม · 25–31 ส.ค. 2026 เวลา 06:00–21:00 น. · "
        "ทุกเฟรมถูกนับรถด้วยโมเดล YOLO26s ที่ปรับจูนแล้ว"
    )

    t = DASH["totals"]
    full = [h for h in DASH["hourly"] if h["hour"] <= 20 and h["vehicles"] is not None]
    weighted = sum(h["vehicles"] * h["cameraHours"] for h in full) / sum(h["cameraHours"] for h in full)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("กล้องที่มีข้อมูล", f"{t['cameras']}")
    c2.metric("ภาพที่นับได้", f"{t['counted']:,}")
    c3.metric("ชั่วโมงกล้อง", f"{t['cameraHours']:,}", help="นับ 1 ชั่วโมงของกล้อง 1 ตัว เป็น 1 หน่วย")
    c4.metric("รถเฉลี่ยต่อภาพ", f"{weighted:.1f}")

    section("ความหนาแน่นรายวัน–ชั่วโมง")
    st.altair_chart(heatmap_chart(), width="stretch")
    st.caption("แต่ละช่อง = 1 ชั่วโมงของวันนั้น · สีเข้มขึ้น = กล้องเห็นรถเฉลี่ยมากขึ้น · ไม่นับ 21:00 เพราะมีภาพเดียว")

    left, right = st.columns([2, 1])
    with left:
        section("จังหวะการจราจรในหนึ่งวัน")
        st.altair_chart(hourly_chart(), width="stretch")
        st.caption(
            f"เส้นคือจำนวนรถเฉลี่ยต่อภาพในแต่ละชั่วโมง · สูงสุด {t['peakHour']['hour']:02d}:00 "
            f"({t['peakHour']['vehicles']:.1f} คัน/ภาพ) ช่วงเย็นเลิกงาน · "
            f"ต่ำสุด {t['quietHour']['hour']:02d}:00 ({t['quietHour']['vehicles']:.1f})"
        )
    with right:
        section("ส่วนผสมของรถ")
        st.altair_chart(mix_chart(), width="stretch")
        for row in DASH["vehicleMix"]:
            names = {"car": "รถยนต์", "motorcycle": "จักรยานยนต์", "bus": "รถบัส", "truck": "รถบรรทุก"}
            st.markdown(
                f"<div style='display:flex;justify-content:space-between;font-size:12px;"
                f"padding:3px 0;border-bottom:1px solid {P['line']}'>"
                f"<span>{names[row['key']]}</span>"
                f"<span style='font-family:JetBrains Mono;color:{P['ink']}'>{row['value']:.2f} · {row['share']:.1f}%</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        st.caption("รถยนต์ครองสัดส่วนมากที่สุด · ที่เหลือคือรถบัสและรถบรรทุกที่พบไม่มาก")

    left, right = st.columns([5, 7])
    with left:
        section("ภาพรวมรายวัน")
        st.altair_chart(daily_chart(), width="stretch")
        wd = [d["vehicles"] for d in DASH["daily"] if pd.Timestamp(d["date"]).dayofweek < 5]
        we = [d["vehicles"] for d in DASH["daily"] if pd.Timestamp(d["date"]).dayofweek >= 5]
        a, b = st.columns(2)
        a.metric("เฉลี่ยวันธรรมดา", f"{sum(wd) / len(wd):.1f} คัน/ภาพ")
        b.metric("เฉลี่ยสุดสัปดาห์", f"{sum(we) / len(we):.1f} คัน/ภาพ")
        st.caption("แท่งสูง = วันนั้นเห็นรถเฉลี่ยมาก · เสาร์–อาทิตย์เบากว่าวันธรรมดาชัด")
    with right:
        section("กล้องที่เห็นรถมากที่สุด")
        st.caption("5 อันดับกล้องที่เห็นรถเฉลี่ยต่อภาพสูงสุด · ดูรายละเอียดได้ที่หน้า รายละเอียดกล้อง")
        top_table()

    st.markdown(
        f"<div class='bkk-note'>ข้อมูลครอบคลุม {t['coverageOk'] / t['coverageRows'] * 100:.1f}% "
        f"({t['coverageOk']:,} ชั่วโมง–กล้อง) · ผลนับจากโมเดล YOLO26s</div>",
        unsafe_allow_html=True,
    )


def page_map():
    ticker()
    st.title("แผนที่ 99 กล้อง")
    st.caption("เลือกกลุ่มรูปแบบหรือค้นหาชื่อจุด แล้วดูรายละเอียดของแต่ละกล้อง")

    cams = DASH["cameras"]
    f1, f2 = st.columns([3, 2])
    with f1:
        cluster = st.segmented_control(
            "กลุ่มรูปแบบ",
            options=[0, 1, 2, 3],
            format_func=lambda v: "ทั้งหมด · 99" if v == 0 else f"{CLUSTER_LABEL[v]} · {CLUSTER_BY_ID[v]['count']}",
            default=0,
            label_visibility="collapsed",
        )
    with f2:
        query = st.text_input("ค้นหา", placeholder="ค้นหาชื่อกล้องหรือรหัส", label_visibility="collapsed")

    st.caption(
        "กลุ่มจากรูปทรงการจราจรรายชั่วโมง (เทียบกับค่าฐานของแต่ละกล้อง) · "
        "พีคเช้า = ขึ้นสูงช่วงเช้า · เย็นชัด = พีคเย็นสูงชัด · เย็นอ่อน = พีคเย็นต่ำและแบนกว่า"
    )

    q = (query or "").strip().lower()
    visible = [
        c
        for c in cams
        if (not cluster or c.get("cluster") == cluster)
        and (
            not q
            or str(c["id"]) in q
            or q in c["nameTh"].lower()
            or q in (c.get("nameEn") or "").lower()
        )
    ]

    df = pd.DataFrame(
        [
            {
                "id": c["id"],
                "name": c["nameTh"],
                "cluster": c.get("cluster") or 0,
                "value": c.get("meanVehicles") or 0,
                "lat": c["lat"],
                "lon": c["lon"],
                "color": CLUSTER_COLORS.get(c.get("cluster"), P["steel2"]),
            }
            for c in visible
            if c.get("lat") is not None
        ]
    )

    if df.empty:
        st.info("ไม่พบกล้องที่ตรงกับตัวกรอง")
        return

    def hex_rgb(h):
        h = h.lstrip("#")
        return [int(h[i : i + 2], 16) for i in (0, 2, 4)]

    df["rgb"] = df["color"].map(hex_rgb)
    df["radius"] = 60 + (df["value"] / max(df["value"].max(), 1)) * 260

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position="[lon, lat]",
        get_fill_color="rgb",
        get_radius="radius",
        pickable=True,
        opacity=0.35,
    )
    deck = pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(latitude=13.745, longitude=100.525, zoom=11.4, pitch=0),
        map_style=P["map"],
        map_provider="carto",
        tooltip={"html": "<b>{name}</b><br/>#{id} · {value} คัน/ภาพ", "style": {"fontSize": "12px"}},
    )
    st.pydeck_chart(deck, width="stretch")

    legend = " · ".join(
        f"<span style='color:{CLUSTER_COLORS[c['id']]}'>●</span> {c['labelTh']}" for c in DASH["clusters"]
    )
    st.markdown(
        f"<div style='font-size:11px;color:{P['faint']}'>ขนาดวงกลม = รถเฉลี่ยต่อภาพ · {legend} · แผนที่ CARTO</div>",
        unsafe_allow_html=True,
    )
    st.caption("วงกลมใหญ่ = กล้องเห็นรถมาก · สีบอกกลุ่มรูปแบบรายวัน · กดปุ่มกลุ่มด้านบนเพื่อกรอง")

    section(f"รายชื่อกล้อง ({len(visible)})")
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "กล้อง": c["nameTh"],
                    "รหัส": f"#{c['id']}",
                    "กลุ่ม": CLUSTER_LABEL.get(c.get("cluster"), "–"),
                    "คัน/ภาพ": c.get("meanVehicles"),
                    "ทิศทาง": c.get("directionEn") or "–",
                    "ลิงก์": f"/camera?camera={c['id']}",
                }
                for c in sorted(visible, key=lambda x: -(x.get("meanVehicles") or 0))
            ]
        ),
        hide_index=True,
        width="stretch",
        height=320,
        column_config={
            "คัน/ภาพ": st.column_config.NumberColumn(format="%.1f"),
            "ลิงก์": st.column_config.LinkColumn("เปิด", display_text="เปิด"),
        },
    )


def page_compare():
    ticker()
    st.title("เทียบสองกล้อง")
    st.caption("เลือกคู่กล้องเพื่อเทียบจังหวะรายชั่วโมง ค่าเฉลี่ย และชั่วโมงพีค")

    cams = sorted(DASH["cameras"], key=lambda c: -(c.get("meanVehicles") or 0))
    labels = {c["id"]: f"{c['nameTh']} · #{c['id']}" for c in cams}

    c1, c2 = st.columns(2)
    a_id = c1.selectbox("กล้อง A", options=list(labels), format_func=lambda i: labels[i], index=0)
    b_id = c2.selectbox(
        "กล้อง B",
        options=list(labels),
        format_func=lambda i: labels[i],
        index=1 if len(labels) > 1 else 0,
    )

    def series(cid):
        rows = HOURS["hoursByCamera"].get(str(cid), [])
        out = {}
        for r in rows:
            day, hour, vehicles = r[0], r[1], r[6]
            if hour > 20 or vehicles is None:
                continue
            out.setdefault(hour, []).append(vehicles)
        return {h: sum(v) / len(v) for h, v in sorted(out.items())}

    sa, sb = series(a_id), series(b_id)
    hours = sorted(set(sa) | set(sb))
    df = pd.DataFrame(
        [{"ชั่วโมง": h, "A": sa.get(h), "B": sb.get(h)} for h in hours]
    ).melt("ชั่วโมง", var_name="กล้อง", value_name="ค่า")

    section("จำนวนรถต่อภาพรายชั่วโมง")
    line = (
        alt.Chart(df)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("ชั่วโมง:O", axis=alt.Axis(values=[6, 9, 12, 15, 18, 20], title=None, labelAngle=0, labelOverlap=False)),
            y=alt.Y("ค่า:Q", axis=alt.Axis(title="คัน/ภาพ")),
            color=alt.Color(
                "กล้อง:N",
                scale=alt.Scale(domain=["A", "B"], range=[P["accent"], P["steel1"]]),
                legend=alt.Legend(title=None),
            ),
            tooltip=["ชั่วโมง", "กล้อง", alt.Tooltip("ค่า:Q", format=".2f")],
        )
        .properties(height=300)
    )
    st.altair_chart(finalize(line, 300), width="stretch")
    st.caption(
        "เส้น A กับ B คือจำนวนรถเฉลี่ยต่อภาพของสองกล้องในแต่ละชั่วโมง · "
        "เส้นที่สูงกว่าคือช่วงนั้นเห็นรถมากกว่า"
    )

    section("สรุปรายกล้อง")
    m1, m2 = st.columns(2)
    for col, cid, tag, color in ((m1, a_id, "A", P["accent"]), (m2, b_id, "B", P["steel1"])):
        cam = CAM_BY_ID[cid]
        with col:
            st.markdown(
                f"<div style='font-size:12px;color:{P['faint']}'><span style='color:{color}'>●</span> "
                f"กล้อง {tag} · #{cid}</div>"
                f"<div style='font-size:14px;color:{P['ink']};margin-bottom:8px'>{cam['nameTh']}</div>",
                unsafe_allow_html=True,
            )
            x1, x2, x3 = st.columns(3)
            x1.metric("เฉลี่ย", f"{cam['meanVehicles']:.1f}")
            peak = max(series(cid).items(), key=lambda kv: kv[1]) if series(cid) else (0, 0)
            x2.metric("พีค", f"{peak[0]:02d}:00")
            x3.metric("ภาพที่ใช้นับได้", f"{cam['usablePct']:.1f}%")
            st.caption(f"ค่าพีค {peak[1]:.1f} คัน/ภาพ · {cam['counted']:,} ภาพที่นับได้")


def page_insights():
    ticker()
    st.title("สี่ข้อค้นพบจากข้อมูลหนึ่งสัปดาห์")
    st.caption(
        "อ่านจาก 60,047 ภาพที่ผ่านการตรวจคุณภาพ ครอบคลุม 99 กล้อง และ 10,100 จาก 11,200 ชั่วโมง–กล้อง "
        "เกณฑ์ขั้นต่ำคือ 3 ภาพที่นับได้ต่อชั่วโมง"
    )

    # 01 Tidal
    section("01 · ทิศทางสลับตามเวลา")
    pair = st.selectbox(
        "เลือกคู่กล้อง",
        options=range(len(DASH["tidalPairs"])),
        format_func=lambda i: f"{DASH['tidalPairs'][i]['site']} · p={DASH['tidalPairs'][i]['p']}",
    )
    tp = DASH["tidalPairs"][pair]
    prof = pd.DataFrame(tp["profiles"])
    df = prof.melt(
        id_vars=["hour"], value_vars=["meanA", "meanB"], var_name="ทิศ", value_name="ค่า"
    )
    df["ทิศ"] = df["ทิศ"].map({"meanA": "A", "meanB": "B"})
    line = (
        alt.Chart(df)
        .mark_line(strokeWidth=2)
        .encode(
            x=alt.X("hour:O", axis=alt.Axis(values=[6, 9, 12, 15, 18, 20], title=None, labelAngle=0, labelOverlap=False)),
            y=alt.Y("ค่า:Q", axis=alt.Axis(title="คัน/ภาพ")),
            color=alt.Color(
                "ทิศ:N",
                scale=alt.Scale(domain=["A", "B"], range=[P["accent"], P["steel2"]]),
                legend=alt.Legend(title=None),
            ),
            tooltip=["hour", "ทิศ", alt.Tooltip("ค่า:Q", format=".2f")],
        )
        .properties(height=260)
    )
    st.altair_chart(finalize(line, 260), width="stretch")
    st.caption(
        f"กล้อง A #{tp['a']} · กล้อง B #{tp['b']} · ระยะแกว่ง {tp['swing']} · p={tp['p']} — "
        "อ่านง่าย ๆ: ช่วงเช้ารถไปทาง B มากกว่า พอช่วงเย็นกลับกัน"
    )

    # 02 Rain
    section("02 · ฝนกับจำนวนรถ ค่ากลางเกือบเป็นศูนย์")
    rain = pd.DataFrame(DASH["rain"]["rows"]).copy()
    rain = rain.reindex(rain["effect"].abs().sort_values(ascending=False).index).head(10)
    rain["ป้าย"] = rain["id"].map(lambda i: f"#{i}")
    rain = rain.sort_values("effect")
    chart = (
        alt.Chart(rain)
        .mark_bar(size=13, cornerRadius=1)
        .encode(
            y=alt.Y("ป้าย:N", sort="x", axis=alt.Axis(title=None, labelOverlap=False)),
            x=alt.X(
                "effect:Q",
                axis=alt.Axis(title="ผลต่างฝน − แห้ง (คัน/ภาพ)"),
            ),
            color=alt.condition(
                alt.datum.significant,
                alt.value(P["accent"]),
                alt.value(P["steel2"]),
            ),
            tooltip=[
                "name",
                alt.Tooltip("effect:Q", format=".2f"),
                alt.Tooltip("pFam:Q", format=".3f"),
            ],
        )
        .properties(height=330)
    )
    st.altair_chart(finalize(chart, 330), width="stretch")
    sig_row = next((r for r in DASH["rain"]["rows"] if r["significant"]), None)
    st.caption(
        "อ่านง่าย ๆ: แท่งไปทางซ้าย = ฝนทำให้รถน้อยลง · แท่งสีฟ้า = จุดที่ผ่านการทดสอบทางสถิติ\n"
        f"ค่ากลางทั้งชุด {DASH['rain']['median']:.2f} · "
        + (
            f"ผ่านเกณฑ์แบบคิดรวมทุกกล้อง: #{sig_row['id']} {sig_row['name']} "
            f"({sig_row['effect']:+.2f}, p={sig_row['pFam']})"
            if sig_row
            else "ไม่มีจุดที่ผ่านเกณฑ์"
        )
    )

    # 03 Lag
    section("03 · เวลาหน่วงบนรัชดาฯ")
    lag = pd.DataFrame(DASH["lag"])
    lag["คู่"] = lag.apply(lambda r: f"#{r['upstream']} → #{r['downstream']}", axis=1)
    bars = (
        alt.Chart(lag)
        .mark_bar(size=14, color=P["accent"])
        .encode(
            y=alt.Y("คู่:N", sort="-x", axis=alt.Axis(title=None)),
            x=alt.X(
                "r:Q",
                scale=alt.Scale(domain=[0, 0.4]),
                axis=alt.Axis(title="สหสัมพันธ์สูงสุด (r)", values=[0, 0.1, 0.2, 0.3, 0.4], format=".1f"),
            ),
            tooltip=["คู่", "lag", alt.Tooltip("r:Q", format=".3f")],
        )
        .properties(height=220)
    )
    labels = bars.mark_text(align="left", dx=4, color=P["muted"], font="JetBrains Mono", fontSize=10).encode(
        text=alt.Text("r:Q", format=".2f")
    )
    st.altair_chart(finalize(bars + labels, 220), width="stretch")
    top = DASH["lag"][0]
    st.caption(
        "อ่านง่าย ๆ: แท่งยาว = สองจุดสัมพันธ์กันแรง · "
        f"สูงสุด r={top['r']:.3f} ที่เวลาหน่วง {top['lag']} นาที (#{top['upstream']} → #{top['downstream']}) — "
        "ทั้ง 5 คู่พีคที่ 0 หรือติดลบ จึงยังไม่เห็นรถไหลจากต้นทางไปปลายทางชัด"
    )

    # 04 Clusters
    section("04 · รูปแบบรายวันแบ่งได้สามกลุ่ม")
    cols = st.columns(3)
    for col, c in zip(cols, DASH["clusters"]):
        df = pd.DataFrame(c["profile"])
        peak = df.loc[df["value"].idxmax()]
        line = (
            alt.Chart(df)
            .mark_line(strokeWidth=2, color=CLUSTER_COLORS[c["id"]])
            .encode(
                x=alt.X(
                    "hour:O",
                    axis=alt.Axis(values=[6, 9, 12, 15, 18], title=None, labelAngle=0, labelOverlap=False),
                ),
                y=alt.Y("value:Q", axis=alt.Axis(title=None)),
                tooltip=[
                    alt.Tooltip("hour:O", title="ชั่วโมง"),
                    alt.Tooltip("value:Q", title="เท่าของค่าเฉลี่ย", format=".2f"),
                ],
            )
        )
        rule = alt.Chart(pd.DataFrame({"y": [1]})).mark_rule(color=P["faint"], strokeDash=[3, 3]).encode(y="y:Q")
        peak_df = pd.DataFrame([{**peak, "label": f"{int(peak['hour']):02d}:00"}])
        dot = (
            alt.Chart(peak_df)
            .mark_point(size=50, color=CLUSTER_COLORS[c["id"]], filled=True)
            .encode(x="hour:O", y="value:Q")
        )
        label = (
            alt.Chart(peak_df)
            .mark_text(dy=-10, color=P["muted"], font="JetBrains Mono", fontSize=10)
            .encode(x="hour:O", y="value:Q", text="label:N")
        )
        with col:
            st.altair_chart(finalize(line + rule + dot + label, 170), width="stretch")
            st.caption(
                f"**{c['labelTh']}** · {c['count']} กล้อง · เฉลี่ย {c['meanVehicles']:.1f} คัน/ภาพ"
            )
    st.caption(
        "อ่านง่าย ๆ: แต่ละเส้นคือรูปร่างการจราจรรายวันของหนึ่งกลุ่ม · ค่ามากกว่า 1 = ช่วงนั้นเห็นรถ"
        "มากกว่าค่าเฉลี่ยของกล้องตัวเอง · สามกลุ่มต่างกันที่ความชันของพีคเย็น"
    )


def page_camera():
    ticker()
    st.title("รายละเอียดรายกล้อง")
    cams = sorted(DASH["cameras"], key=lambda c: c["nameTh"])
    ids = [c["id"] for c in cams]
    q = st.query_params.get("camera")
    default = int(q) if q and q.isdigit() and int(q) in CAM_BY_ID else ids[0]
    cid = st.selectbox(
        "เลือกกล้อง",
        options=ids,
        index=ids.index(default),
        format_func=lambda i: f"{CAM_BY_ID[i]['nameTh']} · #{i}",
    )
    cam = CAM_BY_ID[cid]
    cluster = CLUSTER_LABEL.get(cam.get("cluster"), "–")

    st.caption(f"#{cam['id']} · {cluster} · {cam.get('directionEn') or '–'} · {cam.get('lanes') or '–'} เลน")

    m1, m2, m3 = st.columns(3)
    m1.metric("เฉลี่ย", f"{cam['meanVehicles']:.1f} คัน/ภาพ")
    m2.metric("ภาพที่นับได้", f"{cam['counted']:,}")
    m3.metric("ภาพที่ใช้นับได้", f"{cam['usablePct']:.1f}%")

    rows = HOURS["hoursByCamera"].get(str(cid), [])
    df = pd.DataFrame(rows, columns=["day", "hour", "car", "moto", "bus", "truck", "vehicles", "counted", "images"])
    df = df[df["hour"] <= 20].dropna(subset=["vehicles"])
    df["วัน"] = df["day"].map(lambda d: th_date(HOURS["dates"][d]))

    left, right = st.columns([2, 1])
    with left:
        section("หนึ่งสัปดาห์ของกล้องนี้")
        days = [th_date(d) for d in HOURS["dates"]]
        df["วัน"] = df["day"].map(lambda d: days[d])
        cells = (
            alt.Chart(df)
            .mark_rect(cornerRadius=1)
            .encode(
                x=alt.X(
                    "hour:O",
                    axis=alt.Axis(values=[6, 9, 12, 15, 18], title=None, labelAngle=0, labelOverlap=False),
                ),
                y=alt.Y(
                    "วัน:N",
                    sort=days,
                    axis=alt.Axis(title=None, labelOverlap=False, labelAngle=0),
                ),
                color=alt.Color(
                    "vehicles:Q",
                    scale=alt.Scale(range=["#0B1220", P["accent"]]),
                    legend=alt.Legend(title="คัน/ภาพ", gradientLength=90),
                ),
                tooltip=["วัน", "hour", alt.Tooltip("vehicles:Q", format=".2f")],
            )
            .properties(height=260)
        )
        st.altair_chart(finalize(cells, 260), width="stretch")
        st.caption("แต่ละแถว = หนึ่งวัน · สีเข้มขึ้น = ชั่วโมงนั้นเห็นรถเฉลี่ยมากขึ้น")
    with right:
        section("รูปแบบรายชั่วโมง")
        hourly = df.groupby("hour", as_index=False)["vehicles"].mean()
        area = (
            alt.Chart(hourly)
            .mark_area(opacity=0.25, color=P["accent"], line={"color": P["accent"]})
            .encode(
                x=alt.X("hour:O", axis=alt.Axis(values=[6, 9, 12, 15, 18, 20], title=None, labelAngle=0, labelOverlap=False)),
                y=alt.Y("vehicles:Q", axis=alt.Axis(title="คัน/ภาพ")),
            )
            .properties(height=260)
        )
        st.altair_chart(finalize(area, 260), width="stretch")
        st.caption("เฉลี่ยทุกวันของกล้องนี้ — ชั่วโมงไหนสูงคือช่วงที่รถมาก")

    left, right = st.columns(2)
    with left:
        section("ฝนกับจำนวนรถ")
        if cam.get("rainEffect") is None:
            st.caption("ไม่มีข้อมูลฝนพอเทียบ")
        else:
            a, b = st.columns(2)
            a.metric("ผลต่าง", f"{cam['rainEffect']:+.1f} คัน/ภาพ", f"{cam['rainPct']:+.1f}%")
            b.metric("ผ่านเกณฑ์หรือไม่", "ผ่าน" if cam.get("rainSignificant") else "ไม่ผ่าน")
            st.caption(
                f"วันฝน {cam['rainWet']:.2f} · วันไม่มีฝน {cam['rainDry']:.2f} คัน/ภาพ · "
                "ค่าบวก = วันฝนเห็นรถมากกว่าวันไม่มีฝน"
            )
    with right:
        section("สภาพแวดล้อมรอบกล้อง (300 ม.)")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric("สถานีรถไฟ", cam.get("rail") or 0)
        p2.metric("ป้ายรถเมล์", cam.get("busStops") or 0)
        p3.metric("โรงเรียน", cam.get("schools") or 0)
        p4.metric("โรงพยาบาล", cam.get("hospitals") or 0)
        st.caption("นับสถานที่สำคัญภายในรัศมี 300 เมตรรอบกล้อง")


def page_about():
    ticker()
    st.title("ที่มาข้อมูล")
    st.caption(
        "แดชบอร์ดนี้สร้างจากตารางข้อมูล gold และผลวิเคราะห์ในคลังโค้ด E3-Embed/bkk-cctv-dsde "
        "โดยไม่แก้ไขข้อมูลต้นทาง"
    )

    section("จากกล้องถึงแดชบอร์ด")
    s1, s2, s3 = st.columns(3)
    s1.markdown("**01 · ภาพดิบ**\n\n61,319 ภาพ จาก 100 กล้อง")
    s2.markdown("**02 · ประมวลผล**\n\nYOLO26s fine-tuned · ROI ต่อกล้อง")
    s3.markdown("**03 · ตาราง gold**\n\nimages · camera_hour · cameras")

    section("ตัวเลขสำคัญ")
    n1, n2, n3, n4 = st.columns(4)
    n1.metric("ภาพทั้งหมด", "61,319")
    n2.metric("ภาพที่นับได้", "60,204")
    n3.metric("คิวตรวจทานโดยมนุษย์", "41,797")
    n4.metric("ค่าคลาดเคลื่อนเฉลี่ย", "2.51", "คัน/ภาพ")

    section("ข้อมูล · วิธีประมวลผล · ข้อจำกัด")
    d1, d2, d3 = st.columns(3)
    d1.markdown(
        "**ข้อมูล**\n\n60,704 เฟรมจากกล้องวงจรปิด กทม. 99 จุด วันที่ 25–31 ส.ค. 2026 "
        "เวลา 06:00–21:00 น. ผลนับจากโมเดล YOLO26s ที่ปรับจูนบน GPU ที่ระดับความมั่นใจ 0.25 "
        "สำหรับจักรยานยนต์ และ 0.10 สำหรับรถยนต์ รถบัส รถบรรทุก"
    )
    d2.markdown(
        "**การประมวลผล**\n\nนับกรอบที่จุดกึ่งกลางขอบล่างอยู่ในหรือบนขอบพื้นที่นับของแต่ละกล้อง "
        "ภาพที่พื้นที่นับไม่ตรงหรือภาพเสียถูกกันออก กล้อง 1815 ไม่มีผลนับ"
    )
    d3.markdown(
        "**ข้อจำกัด**\n\nภาพนิ่งไม่ใช่ปริมาณรถที่ไหลผ่านต่อชั่วโมง ผลนับยังเป็นค่าคำนวณของโมเดล "
        "(ค่าคลาดเคลื่อนเฉลี่ย 2.51 คัน/ภาพ, ความเอนเอียง −1.69) และข้อมูลครอบคลุมเพียงหนึ่งสัปดาห์"
    )

    section("เอกสารต้นทาง")
    repo = "https://github.com/E3-Embed/bkk-cctv-dsde"
    for label, path in [
        ("สัญญาข้อมูลและกฎการควบคุมคุณภาพ", "docs/data_engineering.md"),
        ("Computer vision pipeline", "docs/computer_vision.md"),
        ("ข้อค้นพบและข้อจำกัด", "reports/traffic_insights.md"),
        ("โน้ตบุ๊กวิเคราะห์การจราจร", "notebooks/traffic_data_science.ipynb"),
        ("ข้อมูลภายนอกและเวลา", "docs/external_data.md"),
    ]:
        st.markdown(f"- [{label}]({repo}/blob/main/{path})")

    st.caption("สร้างด้วย Streamlit · ข้อมูลเวลาไทย (ICT)")


# --------------------------------------------------------------------------
# Sidebar + navigation
# --------------------------------------------------------------------------

with st.sidebar:
    st.markdown(
        "<div style='font-family:Newsreader,Trirong,serif;font-size:17px;font-weight:500;"
        "color:inherit;line-height:1.2'>BKK CCTV</div>"
        "<div style='font-size:11px;opacity:.6;margin-bottom:14px'>Traffic observatory</div>",
        unsafe_allow_html=True,
    )
    st.markdown(
        f"<div style='font-size:11px;color:{P['faint']};margin:2px 0 14px'>99 กล้อง · 60,204 ภาพ · 25–31 ส.ค. 2026</div>",
        unsafe_allow_html=True,
    )

pages = [
    st.Page(page_overview, title="ภาพรวม", icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(page_map, title="แผนที่กล้อง", icon=":material/map:", url_path="map"),
    st.Page(page_compare, title="เทียบกล้อง", icon=":material/compare_arrows:", url_path="compare"),
    st.Page(page_insights, title="ข้อค้นพบ", icon=":material/insights:", url_path="insights"),
    st.Page(page_camera, title="รายละเอียดกล้อง", icon=":material/videocam:", url_path="camera"),
    st.Page(page_about, title="ที่มาข้อมูล", icon=":material/info:", url_path="about"),
]

with st.sidebar:
    st.markdown(
        f"<div style='border-top:1px solid {P['line']};margin:4px 0 8px'></div>",
        unsafe_allow_html=True,
    )
    for page in pages:
        st.page_link(page, label=page.title, icon=page.icon)

st.navigation(pages, position="hidden").run()
