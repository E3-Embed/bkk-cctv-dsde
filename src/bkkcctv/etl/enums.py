"""ค่าแปลงรหัสจากต้นทางให้เป็นป้ายที่คนอ่านออก (shared code-to-label mappings).

ทุกตารางต้นทางเก็บรหัสเป็นตัวเลข/ข้อความดิบ (WMO weather code, OSM road class) — ที่นี่คือ
ที่เดียวที่กำหนดว่าอะไรหมายถึงอะไร เพื่อให้ DS/BI ใช้ค่าเดียวกัน ไม่ต้องเดาเอง
"""

from __future__ import annotations

import pandas as pd

# ------------------------------------------------------------------------------------------
# WMO 4677 weather codes as returned by Open-Meteo `weather_code`
# The dataset only contains {1, 2, 3, 51, 53, 55, 80, 81, 82, 95, 96}; the rest is here so a
# longer scrape does not silently produce NaN labels.
# ------------------------------------------------------------------------------------------
WEATHER_CODES: dict[int, tuple[str, str]] = {
    0: ("clear_sky", "ฟ้าโปร่ง"),
    1: ("mainly_clear", "โปร่งเป็นส่วนใหญ่"),
    2: ("partly_cloudy", "เมฆบางส่วน"),
    3: ("overcast", "เมฆมาก"),
    45: ("fog", "หมอก"),
    48: ("rime_fog", "หมอกน้ำค้างแข็ง"),
    51: ("light_drizzle", "ฝนละอองเบา"),
    53: ("moderate_drizzle", "ฝนละอองปานกลาง"),
    55: ("dense_drizzle", "ฝนละอองหนา"),
    56: ("light_freezing_drizzle", "ฝนละอองเยือกแข็งเบา"),
    57: ("dense_freezing_drizzle", "ฝนละอองเยือกแข็งหนา"),
    61: ("slight_rain", "ฝนตกเบา"),
    63: ("moderate_rain", "ฝนตกปานกลาง"),
    65: ("heavy_rain", "ฝนตกหนัก"),
    66: ("light_freezing_rain", "ฝนเยือกแข็งเบา"),
    67: ("heavy_freezing_rain", "ฝนเยือกแข็งหนัก"),
    71: ("slight_snowfall", "หิมะตกเบา"),
    73: ("moderate_snowfall", "หิมะตกปานกลาง"),
    75: ("heavy_snowfall", "หิมะตกหนัก"),
    77: ("snow_grains", "เม็ดหิมะ"),
    80: ("slight_rain_showers", "ฝนซู่เบา"),
    81: ("moderate_rain_showers", "ฝนซู่ปานกลาง"),
    82: ("violent_rain_showers", "ฝนซู่หนัก"),
    85: ("slight_snow_showers", "หิมะซู่เบา"),
    86: ("heavy_snow_showers", "หิมะซู่หนัก"),
    95: ("thunderstorm", "พายุฝนฟ้าคะนอง"),
    96: ("thunderstorm_light_hail", "พายุฝนฟ้าคะนอง ลูกเห็บเบา"),
    99: ("thunderstorm_heavy_hail", "พายุฝนฟ้าคะนอง ลูกเห็บหนัก"),
}


def weather_label(code) -> str | None:
    """WMO code -> short English slug (``51`` -> ``"light_drizzle"``)."""
    if pd.isna(code):
        return None
    return WEATHER_CODES.get(int(code), (f"wmo_{int(code)}", f"รหัส {int(code)}"))[0]


def weather_label_th(code) -> str | None:
    """WMO code -> Thai label (``51`` -> ``"ฝนละอองเบา"``)."""
    if pd.isna(code):
        return None
    return WEATHER_CODES.get(int(code), (f"wmo_{int(code)}", f"รหัส {int(code)}"))[1]


# ------------------------------------------------------------------------------------------
# OSM highway=* class. Ordered by capacity: an analysis can treat it as ordinal, and a plot
# sorts north-Indian instead of alphabetically. Classes not in this list (residential,
# service, ...) are appended alphabetically rather than coerced to NaN.
# ------------------------------------------------------------------------------------------
ROAD_CLASS_ORDER = ["motorway", "trunk", "primary", "secondary", "tertiary"]


def ordered_road_class(values: pd.Series) -> pd.Categorical:
    present = [v for v in values.dropna().unique()]
    extra = sorted(str(v) for v in present if v not in ROAD_CLASS_ORDER)
    cats = [c for c in ROAD_CLASS_ORDER if c in present] + extra
    return pd.Categorical(values, categories=cats, ordered=True)


# ------------------------------------------------------------------------------------------
# Light phase from sunrise/sunset (src/bkkcctv/external/sun.py). In this dataset only day and
# night occur (every operating-hour midpoint falls clearly inside one of them), but twilight
# is kept as a category so a wet-season run or a finer time step does not break.
# ------------------------------------------------------------------------------------------
LIGHT_PHASES = ["day", "twilight", "night"]
