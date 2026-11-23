"""OpenStreetMap (Overpass API): what is around each camera.

One Overpass request downloads, for the bounding box of all cameras (+ margin):
* main roads (motorway .. tertiary and their links) with full geometry
* amenities, shops, bus stops and rail stations (as points)

Distances are then computed locally, so per camera we get
* the road(s) within ROAD_RADIUS_M of the camera: class, name, lanes, oneway, maxspeed
* counts within POI_RADIUS_M: amenities, shops, bus stops, schools, hospitals
* rail stations (BTS / MRT / ARL / SRT) within POI_RADIUS_M, nearest name and distance

(One query per camera would need 100 requests; Overpass gives ~2 slots with a cooldown,
so that takes 30+ minutes. One area query takes about a minute.)
"""

from __future__ import annotations

import math

import pandas as pd

from .cameras import haversine_m
from .http import CachedClient

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
ROAD_RADIUS_M = 60
POI_RADIUS_M = 300
MARGIN_DEG = 0.005  # ~550 m, more than POI_RADIUS_M

ROAD_CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary"]
ROAD_RANK = {c: i for i, c in enumerate(ROAD_CLASSES)}  # lower = bigger road


def _road_rank(tags: dict) -> int:
    """Bigger road first; a ramp (`*_link`) loses to the main road of the same class."""
    hw = tags["highway"]
    return ROAD_RANK[hw.replace("_link", "")] * 2 + hw.endswith("_link")
EDU = {"school", "college", "university", "kindergarten"}


def bbox(cameras: pd.DataFrame) -> tuple[float, float, float, float]:
    return (round(float(cameras["lat"].min()) - MARGIN_DEG, 4),
            round(float(cameras["lon"].min()) - MARGIN_DEG, 4),
            round(float(cameras["lat"].max()) + MARGIN_DEG, 4),
            round(float(cameras["lon"].max()) + MARGIN_DEG, 4))


def query(box: tuple[float, float, float, float]) -> str:
    s, w, n, e = box
    roads = "^(" + "|".join(ROAD_CLASSES) + ")(_link)?$"
    return f"""[out:json][timeout:180][bbox:{s},{w},{n},{e}];
way[highway~"{roads}"];
out tags geom;
(
  nwr[amenity];
  nwr[shop];
  node[highway=bus_stop];
  nwr[railway=station];
);
out tags center;"""


# --- geometry -----------------------------------------------------------------------

def _xy(lat: float, lon: float, lat0: float) -> tuple[float, float]:
    """Local equirectangular metres (fine at < 1 km)."""
    k = math.pi / 180 * 6_371_000.0
    return lon * k * math.cos(math.radians(lat0)), lat * k


def point_to_polyline_m(lat: float, lon: float, geom: list[dict]) -> float:
    px, py = _xy(lat, lon, lat)
    best = float("inf")
    pts = [_xy(g["lat"], g["lon"], lat) for g in geom]
    if len(pts) == 1:
        return math.hypot(pts[0][0] - px, pts[0][1] - py)
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        dx, dy = bx - ax, by - ay
        L = dx * dx + dy * dy
        t = 0.0 if L == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L))
        best = min(best, math.hypot(ax + t * dx - px, ay + t * dy - py))
    return best


def _int(v) -> int | None:
    try:
        return int(str(v).split(";")[0].split()[0])
    except (TypeError, ValueError, IndexError):
        return None


def _point(el: dict) -> tuple[float, float] | None:
    if "lat" in el:
        return el["lat"], el["lon"]
    c = el.get("center")
    return (c["lat"], c["lon"]) if c else None


# --- summary ------------------------------------------------------------------------

def split_elements(answer: dict) -> tuple[list[dict], list[dict]]:
    roads, pois = [], []
    for el in answer.get("elements", []):
        tags = el.get("tags", {})
        if el.get("type") == "way" and "geometry" in el and "highway" in tags \
                and tags["highway"].replace("_link", "") in ROAD_RANK:
            roads.append(el)
        else:
            p = _point(el)
            if p:
                pois.append({"lat": p[0], "lon": p[1], "tags": tags})
    return roads, pois


def summarise(cam_lat: float, cam_lon: float, roads: list[dict], pois: list[dict]) -> dict:
    near_roads = []
    for r in roads:
        g = r["geometry"]
        # cheap reject before the exact distance
        if min(abs(p["lat"] - cam_lat) for p in g) > 0.01 or \
           min(abs(p["lon"] - cam_lon) for p in g) > 0.01:
            continue
        if point_to_polyline_m(cam_lat, cam_lon, g) <= ROAD_RADIUS_M:
            near_roads.append(r["tags"])

    out: dict = {}
    if near_roads:
        main = sorted(near_roads, key=_road_rank)[0]
        names = {t.get("name") for t in near_roads if t.get("name")}
        out.update({
            "road_name": main.get("name", ""),
            "road_name_en": main.get("name:en", ""),
            "road_class": main["highway"],
            "road_lanes": _int(main.get("lanes")),
            "road_oneway": main.get("oneway", "") in ("yes", "1", "true"),
            "road_maxspeed": _int(main.get("maxspeed")),
            "road_is_bridge": main.get("bridge", "") not in ("", "no"),
            "n_named_roads_60m": len(names),
            # >= 2 differently named main roads within 60 m: a junction, or a flyover /
            # frontage road next to the camera — either way the scene mixes two flows
            "is_intersection": len(names) >= 2,
        })
    else:
        out.update({"road_name": "", "road_name_en": "", "road_class": "", "road_lanes": None,
                    "road_oneway": None, "road_maxspeed": None, "road_is_bridge": None,
                    "n_named_roads_60m": 0, "is_intersection": False})

    counts = {"amenity": 0, "shop": 0, "bus_stop": 0, "school": 0, "hospital": 0}
    stations = []
    for p in pois:
        if abs(p["lat"] - cam_lat) > 0.004 or abs(p["lon"] - cam_lon) > 0.004:
            continue
        d = haversine_m(cam_lat, cam_lon, p["lat"], p["lon"])
        if d > POI_RADIUS_M:
            continue
        t = p["tags"]
        if "amenity" in t:
            counts["amenity"] += 1
            counts["school"] += t["amenity"] in EDU
            counts["hospital"] += t["amenity"] == "hospital"
        if "shop" in t:
            counts["shop"] += 1
        if t.get("highway") == "bus_stop":
            counts["bus_stop"] += 1
        if t.get("railway") == "station":
            stations.append((d, t.get("name:en") or t.get("name") or ""))

    out.update({f"n_{k}_{POI_RADIUS_M}m": v for k, v in counts.items()})
    stations.sort()
    out[f"n_rail_station_{POI_RADIUS_M}m"] = len({s[1] for s in stations})
    out["nearest_station"] = stations[0][1] if stations else ""
    out["nearest_station_m"] = round(stations[0][0]) if stations else None
    return out


def fetch(client: CachedClient, cameras: pd.DataFrame) -> pd.DataFrame:
    answer = client.get_json("overpass", OVERPASS_URL, body=query(bbox(cameras)))
    roads, pois = split_elements(answer)
    if not roads:
        raise RuntimeError("Overpass returned no roads — query failed or bbox is wrong")
    rows = [{"camera_id": int(c.camera_id), **summarise(c.lat, c.lon, roads, pois)}
            for c in cameras.itertuples()]
    df = pd.DataFrame(rows)
    for col in ("road_lanes", "road_maxspeed", "nearest_station_m"):
        df[col] = df[col].astype("Int64")
    return df
