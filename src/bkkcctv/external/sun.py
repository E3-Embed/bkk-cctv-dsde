"""Sunrise-Sunset API: daylight phase for each hour.

Sun times across the 100 cameras differ by well under a minute (the cameras span
~25 km east-west), so one point (the camera centroid) per day is enough.
Used to label images as day / twilight / night — night images are where vehicle
detection struggles, so the DS part needs this flag.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from .http import CachedClient, build_url

SUN_URL = "https://api.sunrise-sunset.org/json"
TZ = "Asia/Bangkok"
FIELDS = ["sunrise", "sunset", "civil_twilight_begin", "civil_twilight_end"]


def days(start: date, end: date) -> list[date]:
    return [start + timedelta(d) for d in range((end - start).days + 1)]


def request_url(lat: float, lon: float, day: date) -> str:
    return build_url(SUN_URL, {"lat": f"{lat:.5f}", "lng": f"{lon:.5f}",
                               "date": day.isoformat(), "formatted": 0, "tzid": TZ})


def fetch(client: CachedClient, cameras: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    lat, lon = float(cameras["lat"].mean()), float(cameras["lon"].mean())
    rows = []
    for d in days(start, end):
        data = client.get_json("sunrise_sunset", request_url(lat, lon, d))
        if data.get("status") != "OK":
            raise RuntimeError(f"sunrise-sunset {d}: {data.get('status')}")
        res = data["results"]
        row = {"date": pd.Timestamp(d)}
        for k in FIELDS:  # "2026-08-25T06:06:01+07:00" -> naive local time
            row[k] = pd.Timestamp(res[k]).tz_localize(None)
        rows.append(row)
    return pd.DataFrame(rows)


def light_phase(times: pd.Series, sun: pd.DataFrame) -> pd.Series:
    """day / twilight / night for each local timestamp (uses the hour's midpoint)."""
    t = pd.to_datetime(times)
    mid = t + pd.Timedelta(minutes=30)
    s = sun.set_index("date")
    d = mid.dt.normalize()
    sr, ss = d.map(s["sunrise"]), d.map(s["sunset"])
    tb, te = d.map(s["civil_twilight_begin"]), d.map(s["civil_twilight_end"])
    phase = pd.Series("night", index=t.index)
    phase[(mid >= tb) & (mid < te)] = "twilight"
    phase[(mid >= sr) & (mid < ss)] = "day"
    phase[sr.isna()] = pd.NA
    return phase
