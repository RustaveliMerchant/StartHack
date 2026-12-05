"""Directed road distances, durations and tour geometry from OSRM."""

from __future__ import annotations

import json
import os
import time
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np

from .geo import ASSETS, EARTH_R_KM

DEFAULT_URL = "https://router.project-osrm.org"
PROFILE = "driving"
USER_AGENT = "cst-lastmile-prototype/1.2"
MAX_COORDINATES = 100
DEMO_CACHE = ASSETS / "osrm_demo.json"
LOCAL_CACHE = ASSETS / "osrm_local.json"
ATTRIBUTION = "Routing mit OSRM · Kartendaten © [OpenStreetMap-Mitwirkende](https://www.openstreetmap.org/copyright) (ODbL)"
GEOMETRY_LEGEND = "Durchgezogen · OSRM-Strassennetz   |   Gestrichelt · Näherung (Luftlinie)"
Point = tuple[float, float]  # latitude, longitude


def osrm_url(base_url: str | None = None) -> str:
    return (base_url or os.environ.get("CST_OSRM_URL") or DEFAULT_URL).rstrip("/")


def _key(point: Point) -> str:
    return f"{point[0]:.5f},{point[1]:.5f}"


def _coordinates(keys: list[str]) -> str:
    return ";".join(",".join(reversed(key.split(","))) for key in keys)


def air_distances(origins: list[Point], destinations: list[Point]) -> np.ndarray:
    """Pairwise great-circle distances in km."""
    lat1, lon1 = np.radians(origins).reshape(-1, 2).T
    lat2, lon2 = np.radians(destinations).reshape(-1, 2).T
    dlat = lat2 - lat1[:, None]
    dlon = lon2 - lon1[:, None]
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1[:, None]) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_R_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def _blocks(keys: list[str], size: int):
    for i in range(0, len(keys), size):
        yield keys[i:i + size]


class RoadNetwork:
    def __init__(self, base_url: str | None = None, *, cache_path: Path = LOCAL_CACHE,
                 seed_path: Path | None = DEMO_CACHE, timeout: float = 4):
        self.base_url = osrm_url(base_url)
        self.cache_path = cache_path
        self.timeout = timeout
        self._lock = RLock()
        self._last_request = float("-inf")
        self._retry_after = 0.0
        self._seed = self._read(seed_path)
        self._local = self._read(cache_path)

    def _read(self, path: Path | None) -> dict:
        if path is not None:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if (data.get("base_url") == self.base_url and data.get("profile") == PROFILE
                        and all(isinstance(data.get(key), dict) for key in ("table", "geometry"))):
                    return data
            except (OSError, ValueError, AttributeError):
                pass
        return {"base_url": self.base_url, "profile": PROFILE, "table": {}, "geometry": {}}

    def save(self) -> None:
        """Persist acquired results, leaving the checked-in defaults untouched."""
        with self._lock:
            try:
                with NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.cache_path.parent,
                                        delete=False) as tmp:
                    try:
                        json.dump(self._local, tmp, separators=(",", ":"), allow_nan=False)
                        tmp.write("\n")
                        tmp.close()
                        Path(tmp.name).replace(self.cache_path)
                    finally:
                        Path(tmp.name).unlink(missing_ok=True)
            except OSError:
                # Read-only deployments can still use the shipped and in-memory caches.
                pass

    def _request(self, service: str, keys: list[str], **params) -> dict | None:
        if time.monotonic() < self._retry_after:
            return None
        url = f"{self.base_url}/{service}/v1/{PROFILE}/{_coordinates(keys)}?{urlencode(params)}"
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for _ in range(2):
            if self.base_url == DEFAULT_URL:
                time.sleep(max(0, 1 - (time.monotonic() - self._last_request)))
            self._last_request = time.monotonic()
            try:
                with urlopen(request, timeout=self.timeout) as response:
                    data = json.load(response)
                return data if isinstance(data, dict) and data.get("code") == "Ok" else None
            except HTTPError as exc:
                if exc.code < 500 and exc.code != 429:
                    return None
            except (URLError, OSError, ValueError):
                pass
        self._retry_after = time.monotonic() + 60
        return None

    def _fetch_table(self, origins: list[str], destinations: list[str]) -> bool:
        keys = list(dict.fromkeys(origins + destinations))
        idx = {key: i for i, key in enumerate(keys)}
        data = self._request("table", keys, annotations="distance,duration", generate_hints="false",
                             sources=";".join(str(idx[key]) for key in origins),
                             destinations=";".join(str(idx[key]) for key in destinations))
        if not data:
            return False
        try:
            distances = np.asarray(data["distances"], dtype=float)
            durations = np.asarray(data["durations"], dtype=float)
        except (KeyError, TypeError, ValueError):
            return False
        if distances.shape != (len(origins), len(destinations)) or durations.shape != distances.shape:
            return False
        valid = np.isfinite(distances) & np.isfinite(durations) & (distances >= 0) & (durations >= 0)
        for i, origin in enumerate(origins):
            row = self._local["table"].setdefault(origin, {})
            for j, destination in enumerate(destinations):
                row[destination] = [float(distances[i, j]), float(durations[i, j])] if valid[i, j] else None
        return True

    def table(self, origins: list[Point], destinations: list[Point], *, fetch: bool = True,
              persist: bool = True) -> tuple[np.ndarray, np.ndarray]:
        """Return directed km and seconds, with NaN for unavailable legs."""
        sources = list(map(_key, origins))
        targets = list(map(_key, destinations))
        unique_sources = list(dict.fromkeys(sources))
        unique_targets = list(dict.fromkeys(targets))
        km = np.full((len(sources), len(targets)), np.nan)
        seconds = km.copy()
        with self._lock:
            rows = {key: self._seed["table"].get(key, {}) | self._local["table"].get(key, {})
                    for key in unique_sources}
            updated = False
            square_fits = len(set(unique_sources) | set(unique_targets)) <= MAX_COORDINATES
            size = MAX_COORDINATES if square_fits else MAX_COORDINATES // 2
            if fetch:
                for src in _blocks(unique_sources, size):
                    for dst in _blocks(unique_targets, size):
                        missing_src = [a for a in src if any(a != b and b not in rows[a] for b in dst)]
                        missing_dst = [b for b in dst if any(a != b and b not in rows[a] for a in missing_src)]
                        if missing_dst and self._fetch_table(missing_src, missing_dst):
                            updated = True
                            for a in missing_src:
                                rows[a].update(self._local["table"][a])
                if updated and persist:
                    self.save()
            for i, a in enumerate(sources):
                for j, b in enumerate(targets):
                    leg = (0, 0) if a == b else rows[a].get(b)
                    if leg is not None:
                        km[i, j], seconds[i, j] = leg[0] / 1000, leg[1]
        return km, seconds

    def geometry(self, points: list[Point]) -> list[tuple[list[Point], bool]]:
        """Return contiguous pieces of the tour with their OSRM/approximation flag."""
        keys = list(map(_key, points))
        with self._lock:
            cached = self._seed["geometry"] | self._local["geometry"]
            distinct = [key for i, key in enumerate(keys) if i == 0 or keys[i - 1] != key]
            updated = False
            for start in range(0, len(distinct) - 1, MAX_COORDINATES - 1):
                block = distinct[start:start + MAX_COORDINATES]
                pairs = [f"{a};{b}" for a, b in zip(block, block[1:])]
                if all(pair in cached for pair in pairs):
                    continue
                data = self._request("route", block, geometries="geojson", overview="false", steps="true",
                                     continue_straight="false", generate_hints="false")
                if not data:
                    continue
                try:
                    legs = data["routes"][0]["legs"]
                    shapes = [[(lat, lon) for step in leg["steps"]
                               for lon, lat in step["geometry"]["coordinates"]] for leg in legs]
                except (KeyError, IndexError, TypeError, ValueError):
                    continue
                if len(shapes) == len(pairs) and all(shapes):
                    new = {pair: [point for i, point in enumerate(shape) if i == 0 or point != shape[i - 1]]
                           for pair, shape in zip(pairs, shapes)}
                    self._local["geometry"].update(new)
                    cached.update(new)
                    updated = True
            if updated:
                self.save()

            pieces: list[tuple[list[Point], bool]] = []
            for i, (a, b) in enumerate(zip(keys, keys[1:])):
                if a == b:
                    continue
                shape = cached.get(f"{a};{b}")
                measured = shape is not None
                line = [tuple(point) for point in shape] if measured else points[i:i + 2]
                if pieces and pieces[-1][1] == measured and pieces[-1][0][-1] == line[0]:
                    pieces[-1][0].extend(line[1:])
                else:
                    pieces.append((line, measured))
            return pieces


@lru_cache(maxsize=4)
def _network(base_url: str) -> RoadNetwork:
    return RoadNetwork(base_url)


def road_network(base_url: str | None = None) -> RoadNetwork:
    return _network(osrm_url(base_url))


def road_matrix(depot: Point, stops: list[Point], depot_detour: float, city_detour: float,
                *, network: RoadNetwork | None = None, fetch: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Solver matrix of road km and OSRM seconds where available."""
    points = [depot, *stops]
    net = network or road_network()
    # Keep citywide all-pairs jobs from flooding the public demo server.
    fetch = fetch and (net.base_url != DEFAULT_URL or len(points) <= 250)
    km, seconds = net.table(points, points, fetch=fetch)
    estimated = air_distances(points, points) * city_detour
    air_depot = air_distances([depot], points)[0] * depot_detour
    estimated[0, :] = estimated[:, 0] = air_depot
    return np.where(np.isfinite(km), km, estimated), seconds


def detour_factors(depot: Point, stops: list[Point], *,
                   network: RoadNetwork | None = None, fetch: bool = True) -> tuple[float | None, float | None]:
    """Distance-weighted ratios for city pairs and both directions to the depot."""
    net = network or road_network()
    city_km, _ = net.table(stops, stops, fetch=fetch)
    city_air = air_distances(stops, stops)
    to_km, _ = net.table([depot], stops, fetch=fetch)
    from_km, _ = net.table(stops, [depot], fetch=fetch)
    depot_air = air_distances([depot], stops)[0]

    def ratio(km, air):
        measured = np.isfinite(km) & (air > 0)
        return float(km[measured].sum() / air[measured].sum()) if measured.any() else None

    return ratio(city_km, city_air), ratio(np.concatenate((to_km[0], from_km[:, 0])),
                                         np.tile(depot_air, 2))
