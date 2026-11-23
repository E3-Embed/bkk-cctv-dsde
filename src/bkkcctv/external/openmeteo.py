"""Open-Meteo: hourly weather and air quality at every camera.

* Weather: Historical Forecast API ("best match" model). Over our 100 cameras it resolves to
  about 9 distinct grid cells (~10 km), still finer than the ERA5 archive (~25 km).
* Air quality: CAMS via the Air Quality API (~10 km). This is *modelled* PM2.5, not a
  station reading; good for hour-to-hour trends, not for absolute values at one corner.

One request carries up to ``CHUNK`` coordinates; the API answers with a list in the
same order, so row i of the answer belongs to camera i of the chunk.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

from .http import CachedClient, build_url

WEATHER_URL = "https://historical-forecast-api.open-meteo.com/v1/forecast"
AIR_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
TZ = "Asia/Bangkok"
CHUNK = 50

WEATHER_VARS = ["precipitation", "rain", "temperature_2m", "relative_humidity_2m",
                "apparent_temperature", "dew_point_2m", "cloud_cover", "weather_code",
                "wind_speed_10m"]
AIR_VARS = ["pm2_5", "pm10", "carbon_monoxide", "nitrogen_dioxide", "us_aqi"]

# Model output drizzles a lot: >=0.1 mm marks 43% of hours as rainy in Aug 2026, >=0.5 mm
# marks 19% — closer to what you would call "it is raining". Keep `precipitation` for
# continuous analysis; use the flags for grouping.
RAIN_THRESHOLD_MM = 0.5   # hour counts as rainy from this amount
HEAVY_RAIN_MM = 5.0       # "heavy" hour (TMD uses 10 mm/3h for heavy; 5 mm/h is a common cut)


def _chunks(df: pd.DataFrame, n: int):
    for i in range(0, len(df), n):
        yield df.iloc[i:i + n]


def request_urls(cameras: pd.DataFrame, start: date, end: date, kind: str) -> list[str]:
    base, variables = (WEATHER_URL, WEATHER_VARS) if kind == "weather" else (AIR_URL, AIR_VARS)
    urls = []
    for part in _chunks(cameras, CHUNK):
        params = {
            "latitude": ",".join(f"{x:.5f}" for x in part["lat"]),
            "longitude": ",".join(f"{x:.5f}" for x in part["lon"]),
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "hourly": ",".join(variables),
            "timezone": TZ,
        }
        urls.append(build_url(base, params))
    return urls


def parse_hourly(responses: list, cameras: pd.DataFrame) -> pd.DataFrame:
    """Turn a list of Open-Meteo answers (one per camera, in camera order) into a long table."""
    if len(responses) != len(cameras):
        raise ValueError(f"{len(responses)} answers for {len(cameras)} cameras")
    frames = []
    for (_, cam), resp in zip(cameras.iterrows(), responses):
        hourly = resp["hourly"]
        f = pd.DataFrame(hourly)
        f.insert(0, "camera_id", int(cam["camera_id"]))
        f["grid_lat"] = resp.get("latitude")
        f["grid_lon"] = resp.get("longitude")
        frames.append(f)
    out = pd.concat(frames, ignore_index=True)
    out["time"] = pd.to_datetime(out["time"])  # local Bangkok time, naive
    return out


def fetch(client: CachedClient, cameras: pd.DataFrame, start: date, end: date,
          kind: str) -> pd.DataFrame:
    answers: list = []
    for url, part in zip(request_urls(cameras, start, end, kind), _chunks(cameras, CHUNK)):
        data = client.get_json(f"openmeteo_{kind}", url)
        data = data if isinstance(data, list) else [data]  # single location -> object
        if len(data) != len(part):
            raise ValueError(f"Open-Meteo returned {len(data)} rows for {len(part)} cameras")
        answers.extend(data)
    df = parse_hourly(answers, cameras)
    if kind == "weather":
        df["is_rain"] = df["precipitation"].fillna(0) >= RAIN_THRESHOLD_MM
        df["is_heavy_rain"] = df["precipitation"].fillna(0) >= HEAVY_RAIN_MM
    return df
