"""Unit tests for the external-data component (no network needed)."""

import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bkkcctv.external import openmeteo, osm, sun  # noqa: E402
from bkkcctv.external.cameras import haversine_m, load_cameras  # noqa: E402
from bkkcctv.external.http import CachedClient, build_url, cache_key  # noqa: E402
from bkkcctv.external.pipeline import build_camera_hour  # noqa: E402

CAMS_CSV = """camera_id,location,location_detail,location_en,location_detail_en,latitude,longitude,ip_address,image_count
915,TF-KS-01-วงเวียนใหญ่,วงเวียนใหญ่,connect BMAcctv,connect BMAcctv,13.72639,100.49213,10.0.0.1,613
1103,แยกรัชดา-ราชพฤกษ์,รถมาจากแยกท่าพระ,17/5000 Ratchada-Ratchaphruek Intersection,From Tha Phra,13.71564,100.47907,10.0.0.2,612
"""


@pytest.fixture
def cams(tmp_path):
    p = tmp_path / "cctv_info.csv"
    p.write_text(CAMS_CSV, encoding="utf-8")
    return load_cameras(p)


def test_haversine_known_distance():
    # Victory Monument -> Siam Paragon is ~2.3 km
    d = haversine_m(13.76494, 100.53829, 13.74620, 100.53480)
    assert 2000 < d < 2300
    assert haversine_m(13.7, 100.5, 13.7, 100.5) == 0


def test_load_cameras_cleans_english_names(cams):
    assert list(cams["camera_id"]) == [915, 1103]
    assert cams.loc[0, "name_en"] == ""                       # "connect BMAcctv" -> blank
    assert cams.loc[1, "name_en"] == "Ratchada-Ratchaphruek Intersection"  # "17/5000 " removed
    assert cams.loc[0, "name_th"] == "TF KS 01 วงเวียนใหญ่"


def test_load_cameras_rejects_outside_bangkok(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text(CAMS_CSV.replace("13.72639", "18.79"), encoding="utf-8")
    with pytest.raises(ValueError, match="outside Bangkok"):
        load_cameras(p)


def test_real_camera_file_loads():
    real = ROOT / "data/raw/cctv_info.csv"
    if not real.exists():
        pytest.skip("cctv_info.csv not in data/raw")
    df = load_cameras(real)
    assert len(df) == 100 and df["camera_id"].is_unique


def test_build_url_keeps_commas():
    u = build_url("https://x/y", {"latitude": "1,2", "tz": "Asia/Bangkok"})
    assert u == "https://x/y?latitude=1,2&tz=Asia/Bangkok"
    assert cache_key(u) == cache_key(u) != cache_key(u, "body")


def test_offline_client_never_calls_network(tmp_path):
    c = CachedClient(tmp_path, offline=True)
    with pytest.raises(FileNotFoundError):
        c.get_json("src", "https://example.invalid/never")
    path = c.path_for("src", "https://example.invalid/cached")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"response": {"ok": 1}}))
    assert c.get_json("src", "https://example.invalid/cached") == {"ok": 1}


def test_openmeteo_urls_chunk_and_order(cams):
    urls = openmeteo.request_urls(cams, date(2026, 8, 25), date(2026, 8, 26), "weather")
    assert len(urls) == 1
    assert "latitude=13.72639,13.71564" in urls[0] and "timezone=Asia/Bangkok" in urls[0]


def _om(lat, lon, values):
    times = [f"2026-08-25T{h:02d}:00" for h in range(len(values))]
    return {"latitude": lat, "longitude": lon, "hourly": {"time": times, "precipitation": values}}


def test_openmeteo_parse_assigns_rows_to_cameras(cams):
    df = openmeteo.parse_hourly([_om(13.7, 100.5, [0, 1.2]), _om(13.7, 100.4, [3, 0])], cams)
    assert len(df) == 4
    got = df.set_index(["camera_id", df["time"].dt.hour])["precipitation"]
    assert got[(915, 1)] == 1.2 and got[(1103, 0)] == 3
    with pytest.raises(ValueError):
        openmeteo.parse_hourly([_om(1, 1, [0])], cams)


OVERPASS_ANSWER = {"elements": [
    # Prachathipok Rd passes ~10 m from the camera, Taksin Rd ~40 m, a trunk road far away
    {"type": "way", "id": 1, "tags": {"highway": "secondary", "name": "ถนนสมเด็จพระเจ้าตากสิน",
                                      "lanes": "4"},
     "geometry": [{"lat": 13.72675, "lon": 100.4910}, {"lat": 13.72675, "lon": 100.4930}]},
    {"type": "way", "id": 2, "tags": {"highway": "primary", "name": "ถนนประชาธิปก",
                                      "name:en": "Prajadhipok Road", "lanes": "6", "oneway": "yes"},
     "geometry": [{"lat": 13.7255, "lon": 100.49223}, {"lat": 13.7275, "lon": 100.49223}]},
    {"type": "way", "id": 3, "tags": {"highway": "trunk", "name": "far"},
     "geometry": [{"lat": 13.75, "lon": 100.52}, {"lat": 13.76, "lon": 100.52}]},
    {"type": "way", "id": 4, "tags": {"highway": "residential", "name": "ignored"},
     "geometry": [{"lat": 13.7264, "lon": 100.4921}, {"lat": 13.7265, "lon": 100.4922}]},
    {"type": "node", "id": 10, "lat": 13.7265, "lon": 100.4925, "tags": {"amenity": "school"}},
    {"type": "node", "id": 11, "lat": 13.7262, "lon": 100.4919, "tags": {"amenity": "cafe"}},
    {"type": "way", "id": 12, "center": {"lat": 13.7270, "lon": 100.4930},
     "tags": {"shop": "mall", "amenity": "parking"}},
    {"type": "node", "id": 13, "lat": 13.7266, "lon": 100.4921, "tags": {"highway": "bus_stop"}},
    {"type": "node", "id": 14, "lat": 13.7400, "lon": 100.4921, "tags": {"amenity": "hospital"}},
    {"type": "node", "id": 9, "lat": 13.7259, "lon": 100.4940,
     "tags": {"railway": "station", "name": "วงเวียนใหญ่", "name:en": "Wongwian Yai"}},
]}


def test_point_to_polyline():
    seg = [{"lat": 13.70, "lon": 100.50}, {"lat": 13.71, "lon": 100.50}]
    d = osm.point_to_polyline_m(13.705, 100.5005, seg)       # ~54 m east of the line
    assert 50 < d < 60
    assert osm.point_to_polyline_m(13.69, 100.50, seg) == pytest.approx(1112, rel=0.01)


def test_osm_summary_picks_biggest_near_road_and_counts():
    roads, pois = osm.split_elements(OVERPASS_ANSWER)
    assert len(roads) == 3                                   # residential dropped
    row = osm.summarise(13.72639, 100.49213, roads, pois)
    assert row["road_class"] == "primary" and row["road_lanes"] == 6 and row["road_oneway"]
    assert row["road_name_en"] == "Prajadhipok Road"
    assert row["is_intersection"] and row["n_named_roads_60m"] == 2
    assert row["n_amenity_300m"] == 3 and row["n_school_300m"] == 1
    assert row["n_shop_300m"] == 1 and row["n_bus_stop_300m"] == 1
    assert row["n_hospital_300m"] == 0                       # 1.5 km away
    assert row["nearest_station"] == "Wongwian Yai" and 150 < row["nearest_station_m"] < 250


def test_osm_summary_no_road():
    row = osm.summarise(13.80, 100.60, *osm.split_elements(OVERPASS_ANSWER))
    assert row["road_class"] == "" and row["n_amenity_300m"] == 0 and not row["is_intersection"]


def test_osm_query_bbox():
    cams = pd.DataFrame({"lat": [13.70, 13.80], "lon": [100.40, 100.60]})
    box = osm.bbox(cams)
    assert box == (13.695, 100.395, 13.805, 100.605)
    q = osm.query(box)
    assert "[bbox:13.695,100.395,13.805,100.605]" in q and "out tags geom" in q


SUN = pd.DataFrame([{
    "date": pd.Timestamp("2026-08-25"),
    "sunrise": pd.Timestamp("2026-08-25 06:06"), "sunset": pd.Timestamp("2026-08-25 18:34"),
    "civil_twilight_begin": pd.Timestamp("2026-08-25 05:44"),
    "civil_twilight_end": pd.Timestamp("2026-08-25 18:56"),
}])


def test_light_phase():
    # light_phase looks at the middle of each hour (start + 30 min)
    t = pd.Series(pd.to_datetime(["2026-08-25 02:00", "2026-08-25 05:00", "2026-08-25 05:30",
                                  "2026-08-25 12:00", "2026-08-25 18:00", "2026-08-25 18:20",
                                  "2026-08-26 12:00"]))
    assert list(sun.light_phase(t, SUN).fillna("NA")) == [
        "night", "night", "twilight", "day", "day", "twilight", "NA"]


def test_build_camera_hour_joins_everything(cams):
    hours = pd.date_range("2026-08-25 00:00", periods=4, freq="h")
    w = pd.DataFrame([{"camera_id": c, "time": t, "precipitation": float(i == 1),
                       "grid_lat": 0, "grid_lon": 0} for c in cams.camera_id
                      for i, t in enumerate(hours)])
    w["is_rain"] = w["precipitation"] >= 0.1
    w["is_heavy_rain"] = False
    a = w[["camera_id", "time", "grid_lat", "grid_lon"]].assign(pm2_5=20.0)
    feats = pd.DataFrame({"camera_id": cams.camera_id, "road_class": ["primary", "trunk"]})
    out = build_camera_hour(cams, w, a, SUN, feats)
    assert len(out) == 8 and out[["camera_id", "time"]].duplicated().sum() == 0
    r = out[(out.camera_id == 915)].set_index("hour")
    assert r.loc[2, "precip_prev3h"] == 1.0 and r.loc[0, "precip_prev3h"] != r.loc[0, "precip_prev3h"]
    assert set(out["road_class"]) == {"primary", "trunk"}


def test_main_road_beats_its_own_ramp():
    roads, _ = osm.split_elements({"elements": [
        {"type": "way", "id": 1, "tags": {"highway": "primary_link", "name": "ramp"},
         "geometry": [{"lat": 13.7, "lon": 100.5}, {"lat": 13.7005, "lon": 100.5}]},
        {"type": "way", "id": 2, "tags": {"highway": "primary", "name": "main"},
         "geometry": [{"lat": 13.7, "lon": 100.5001}, {"lat": 13.7005, "lon": 100.5001}]},
    ]})
    assert osm.summarise(13.7002, 100.5, roads, [])["road_name"] == "main"


# --- Traffy Fondue -----------------------------------------------------------

from bkkcctv.external import images, traffy  # noqa: E402


def test_traffy_categorize():
    assert traffy.categorize("น้ำท่วมขังหน้าซอย") == "flood"
    assert traffy.categorize("รถติดมาก สัญญาณไฟค้าง") == "traffic"
    assert traffy.categorize("ถนนเป็นหลุมเป็นบ่อ") == "road"
    assert traffy.categorize("หาบเร่บนทางเท้า") == "sidewalk"
    assert traffy.categorize("ไฟดับทั้งซอย") == "light"
    assert traffy.categorize("แมวจรจัด") == "other"
    assert traffy.categorize(None) == "other"


def test_traffy_to_frame_converts_utc_to_bangkok_and_cuts_window():
    raw = [
        {"ticket_id": "a", "timestamp": "2026-08-24 16:59:00.1+00", "coords": ["100.5", "13.7"],
         "description": "x", "state": "s"},  # 24 Aug 23:59 ไทย -> ตัดทิ้ง
        {"ticket_id": "b", "timestamp": "2026-08-24 17:30:00+00", "coords": ["100.5", "13.7"],
         "description": "รถติด", "state": "s"},  # 25 Aug 00:30 ไทย
        {"ticket_id": "b", "timestamp": "2026-08-24 17:30:00+00", "coords": ["100.5", "13.7"],
         "description": "รถติด", "state": "s"},  # ซ้ำ
    ]
    df = traffy.to_frame(raw, date(2026, 8, 25), date(2026, 8, 31))
    assert list(df["ticket_id"]) == ["b"]
    assert df.loc[0, "reported_at"] == pd.Timestamp("2026-08-25 00:30")
    assert df.loc[0, "lat"] == 13.7 and df.loc[0, "category"] == "traffic"


def test_traffy_hourly_counts_rolls_three_hours(cams):
    t0 = pd.Timestamp("2026-08-25 08:00")
    pairs = pd.DataFrame({"camera_id": [915, 915], "time": [t0, t0 + pd.Timedelta(hours=1)],
                          "category": ["traffic", "flood"]})
    hours = pd.DataFrame({"camera_id": [915] * 5 + [1103],
                          "time": [t0 + pd.Timedelta(hours=h) for h in range(5)] + [t0]})
    out = traffy.hourly_counts(pairs, hours).set_index(["camera_id", "time"])
    assert list(out.loc[915, "traffy_all_500m_3h"]) == [1, 2, 2, 1, 0]
    assert list(out.loc[915, "traffy_flood_500m_3h"]) == [0, 1, 1, 1, 0]
    assert out.loc[(1103, t0), "traffy_all_500m_3h"] == 0


# --- images ------------------------------------------------------------------

def test_image_parse_and_blank_flag():
    rows = images.index_rows([
        ("915/915_TF-KS-01-วงเวียนใหญ่_วงเวียนใหญ่_20260825_061012.jpg", 25000),
        ("915/915_TF-KS-01-วงเวียนใหญ่_วงเวียนใหญ่_20260825_072000.jpg", 1403),
        ("915/.DS_Store", 10),
    ])
    assert len(rows) == 2
    assert rows.loc[0, "captured_at"] == pd.Timestamp("2026-08-25 06:10:12")
    assert list(rows["is_blank"]) == [False, True]


def test_image_link_uses_floored_hour():
    img = images.index_rows([("1103/1103_a_b_20260825_085959.jpg", 30000)])
    ch = pd.DataFrame({"camera_id": [1103, 1103],
                       "time": pd.to_datetime(["2026-08-25 08:00", "2026-08-25 09:00"]),
                       "precipitation": [1.0, 0.0]})
    out = images.link(img, ch)
    assert out.loc[0, "precipitation"] == 1.0
    cov = images.coverage(img)
    assert cov.loc[0, "n_images"] == 1 and cov.loc[0, "n_blank"] == 0
