"""Small geo helpers (no heavy GIS dependencies)."""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
EARTH_R_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R_KM * math.asin(math.sqrt(a))


@lru_cache(maxsize=1)
def kreis4_boundary() -> list[list[tuple[float, float]]]:
    """Outer rings of the Kreis 4 boundary as lists of (lat, lon)."""
    data = json.loads((ASSETS / "osm_kreis4_boundary.json").read_text())
    rel = data["elements"][0]
    ways = [[(pt["lat"], pt["lon"]) for pt in m["geometry"]]
            for m in rel["members"] if m["type"] == "way" and m.get("role", "outer") in ("outer", "")]
    return _stitch(ways)


def _stitch(ways: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """Join way segments into closed rings."""
    ways = [w[:] for w in ways if len(w) > 1]
    rings = []
    while ways:
        ring = ways.pop(0)
        changed = True
        while changed and ring[0] != ring[-1]:
            changed = False
            for i, w in enumerate(ways):
                if w[0] == ring[-1]:
                    ring += w[1:]
                elif w[-1] == ring[-1]:
                    ring += list(reversed(w))[1:]
                elif w[-1] == ring[0]:
                    ring = w[:-1] + ring
                elif w[0] == ring[0]:
                    ring = list(reversed(w))[:-1] + ring
                else:
                    continue
                ways.pop(i)
                changed = True
                break
        rings.append(ring)
    return rings


def point_in_polygon(lat: float, lon: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(ring)
    for i in range(n):
        y1, x1 = ring[i]
        y2, x2 = ring[(i + 1) % n]
        if (y1 > lat) != (y2 > lat):
            x_cross = x1 + (lat - y1) * (x2 - x1) / (y2 - y1)
            if lon < x_cross:
                inside = not inside
    return inside


def in_kreis4(lat: float, lon: float) -> bool:
    return any(point_in_polygon(lat, lon, r) for r in kreis4_boundary())


def ring_area_km2(ring: list[tuple[float, float]]) -> float:
    lat0 = sum(p[0] for p in ring) / len(ring)
    kx = 111.320 * math.cos(math.radians(lat0))
    ky = 110.574
    pts = [(lon * kx, lat * ky) for lat, lon in ring]
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def kreis4_area_km2() -> float:
    return sum(ring_area_km2(r) for r in kreis4_boundary())


ZURICH_DISTRICTS = tuple(range(1, 13))
DEFAULT_DISTRICTS = (4,)


@lru_cache(maxsize=1)
def _zurich_boundaries() -> dict:
    return json.loads((ASSETS / "zurich_districts.json").read_text())


def district_boundary(district: int) -> list:
    if district == 4:
        return kreis4_boundary()
    return _zurich_boundaries()[str(district)]


@lru_cache(maxsize=64)
def delivery_area_km2(districts: tuple[int, ...] = DEFAULT_DISTRICTS) -> float:
    area = 0.0
    for district in districts:
        if district == 4:
            area += kreis4_area_km2()
        else:
            outer, *holes = district_boundary(district)
            area += ring_area_km2(outer) - sum(ring_area_km2(hole) for hole in holes)
    return area


def centroid(points: list[tuple[float, float]]) -> tuple[float, float]:
    if not points:
        raise ValueError("no points")
    return (sum(p[0] for p in points) / len(points), sum(p[1] for p in points) / len(points))
