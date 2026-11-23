"""Traffy Fondue (ระบบรับเรื่องร้องเรียนของ กทม.) — เรื่องที่ประชาชนแจ้งใกล้กล้อง.

API สาธารณะ: https://publicapi.traffy.in.th/share/teamchadchart/search
- ``timestamp`` เป็นเวลา UTC, ``coords`` = [lon, lat]
- ``type`` / ``problem_type_abdul`` ช่วงนี้ว่างทั้งหมด จึงจัดหมวดเองจากคำใน ``description``
"""

from __future__ import annotations

import re
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .cameras import haversine_m
from .http import CachedClient, build_url

SEARCH_URL = "https://publicapi.traffy.in.th/share/teamchadchart/search"
PAGE = 1000
RADIUS_M = 500
TZ = "Asia/Bangkok"

# ลำดับสำคัญ: เรื่องหนึ่งได้หมวดแรกที่ตรง
CATEGORIES: list[tuple[str, str]] = [
    ("flood", r"น้ำท่วม|น้ำขัง|ท่วมขัง|ท่อระบาย|ท่อตัน|รอระบาย"),
    ("traffic", r"จราจร|รถติด|ติดขัด|สัญญาณไฟ|ไฟจราจร|ไฟแดง|ฝ่าไฟ|ย้อนศร|จอดรถ|จอดขวาง|จอดซ้อน"),
    ("road", r"ถนน.{0,20}(หลุม|บ่อ|ชำรุด|ทรุด|แตก|พัง)|หลุมบ่อ|ผิวจราจร|ฝาท่อ|ยางมะตอย"),
    ("sidewalk", r"ทางเท้า|ฟุตบาท|ทางเดิน|กีดขวาง|หาบเร่|แผงลอย|วินมอเตอร์ไซ|ทางม้าลาย|สะพานลอย"),
    ("light", r"ไฟดับ|ไฟคับ|ไฟถนน|โคมไฟ|ไฟส่องสว่าง|เสาไฟ|ไฟทาง|ถนนมืด"),
]
CATEGORY_NAMES = [c for c, _ in CATEGORIES] + ["other"]


def categorize(text: str | None) -> str:
    t = text or ""
    for name, pattern in CATEGORIES:
        if re.search(pattern, t):
            return name
    return "other"


def page_url(start: date, end: date, offset: int) -> str:
    # API กรองตามวันแบบ UTC -> ขอเผื่อหน้า 1 วัน แล้วค่อยตัดตามเวลาไทย
    return build_url(SEARCH_URL, {"limit": PAGE, "offset": offset,
                                  "start": (start - timedelta(days=1)).isoformat(),
                                  "end": end.isoformat()})


def fetch_raw(client: CachedClient, start: date, end: date) -> list[dict]:
    rows: list[dict] = []
    offset = 0
    while True:
        resp = client.get_json("traffy", page_url(start, end, offset))
        results = resp.get("results") or []
        rows.extend(results)
        # ไฟล์ดิบใน repo เก็บเฉพาะเรื่องใกล้กล้อง (subset) ไว้หน้าเดียว
        if resp.get("subset") or len(results) < PAGE:
            break
        offset += PAGE
    return rows


def to_frame(raw: list[dict], start: date, end: date) -> pd.DataFrame:
    df = pd.DataFrame(raw)
    if df.empty:
        return pd.DataFrame(columns=["ticket_id", "reported_at", "lat", "lon",
                                     "category", "state", "description"])
    df = df.drop_duplicates("ticket_id")
    ts = pd.to_datetime(df["timestamp"], utc=True, format="mixed")
    df["reported_at"] = ts.dt.tz_convert(TZ).dt.tz_localize(None)
    df["lon"] = df["coords"].str[0].astype(float)
    df["lat"] = df["coords"].str[1].astype(float)
    df["category"] = df["description"].map(categorize)
    lo = pd.Timestamp(start)
    hi = pd.Timestamp(end) + pd.Timedelta(days=1)
    df = df[(df["reported_at"] >= lo) & (df["reported_at"] < hi)]
    cols = ["ticket_id", "reported_at", "lat", "lon", "category", "state", "description"]
    return df[cols].sort_values("reported_at").reset_index(drop=True)


def attach_nearest_camera(reports: pd.DataFrame, cams: pd.DataFrame) -> pd.DataFrame:
    """ระยะถึงกล้องที่ใกล้ที่สุด; ตัดเรื่องที่ไกลเกิน RADIUS_M ทิ้ง."""
    if reports.empty:
        return reports.assign(camera_id=pd.Series(dtype=int), distance_m=pd.Series(dtype=float))
    d = np.array([[haversine_m(r.lat, r.lon, c.lat, c.lon) for c in cams.itertuples()]
                  for r in reports.itertuples()])
    idx = d.argmin(axis=1)
    out = reports.copy()
    out["camera_id"] = cams["camera_id"].to_numpy()[idx]
    out["distance_m"] = d.min(axis=1).round(1)
    return out[out["distance_m"] <= RADIUS_M].reset_index(drop=True)


def camera_pairs(reports: pd.DataFrame, cams: pd.DataFrame) -> pd.DataFrame:
    """ทุกคู่ (เรื่อง, กล้อง) ที่อยู่ห่างกันไม่เกิน RADIUS_M — เรื่องหนึ่งนับให้หลายกล้องได้."""
    rows = []
    for r in reports.itertuples():
        for c in cams.itertuples():
            if haversine_m(r.lat, r.lon, c.lat, c.lon) <= RADIUS_M:
                rows.append((c.camera_id, r.reported_at.floor("h"), r.category))
    return pd.DataFrame(rows, columns=["camera_id", "time", "category"])


def hourly_counts(pairs: pd.DataFrame, camera_hours: pd.DataFrame, window_h: int = 3) -> pd.DataFrame:
    """จำนวนเรื่องในรัศมี 500 ม. ช่วง ``window_h`` ชั่วโมงล่าสุด (รวมชั่วโมงปัจจุบัน)."""
    base = camera_hours[["camera_id", "time"]].drop_duplicates()
    wide = (pairs.assign(n=1)
                 .pivot_table(index=["camera_id", "time"], columns="category", values="n",
                              aggfunc="sum", fill_value=0)
                 .reindex(columns=CATEGORY_NAMES, fill_value=0))
    wide["all"] = wide.sum(axis=1)
    wide = wide.reset_index()
    # เติมทุกชั่วโมงให้ครบก่อน rolling (รวมกลางคืนที่ไม่มีภาพ)
    full = pd.MultiIndex.from_product(
        [base["camera_id"].unique(),
         pd.date_range(base["time"].min() - pd.Timedelta(hours=window_h), base["time"].max(), freq="h")],
        names=["camera_id", "time"]).to_frame(index=False)
    full = full.merge(wide, on=["camera_id", "time"], how="left").fillna(0)
    keep = ["all", "traffic", "flood", "road"]
    full = full.sort_values(["camera_id", "time"])
    rolled = (full.groupby("camera_id")[keep]
                  .transform(lambda s: s.rolling(window_h, min_periods=1).sum())
                  .astype(int))
    rolled.columns = [f"traffy_{c}_500m_{window_h}h" for c in keep]
    out = pd.concat([full[["camera_id", "time"]], rolled], axis=1)
    return base.merge(out, on=["camera_id", "time"], how="left")


def camera_week_counts(pairs: pd.DataFrame, cams: pd.DataFrame) -> pd.DataFrame:
    """จำนวนเรื่องทั้งสัปดาห์รายกล้อง (บอก "ปัญหาประจำจุด")."""
    g = (pairs.assign(n=1)
              .pivot_table(index="camera_id", columns="category", values="n",
                           aggfunc="sum", fill_value=0)
              .reindex(columns=CATEGORY_NAMES, fill_value=0))
    g["all"] = g.sum(axis=1)
    g = g[["all", "traffic", "flood", "road", "sidewalk"]]
    g.columns = [f"traffy_week_{c}_500m" for c in g.columns]
    out = cams[["camera_id"]].merge(g.reset_index(), on="camera_id", how="left")
    return out.fillna(0).astype({c: int for c in g.columns})


def fetch(client: CachedClient, cams: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    reports = to_frame(fetch_raw(client, start, end), start, end)
    return attach_nearest_camera(reports, cams)
