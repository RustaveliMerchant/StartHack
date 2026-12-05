"""Consolidation hubs (fixed) and distribution-hub candidates (optimised).

Consolidation hubs (CH): planned CST hub perimeters of the first section Gäu – Zürich
(Sachplan Verkehr, Teil unterirdischer Gütertransport; RRB Kanton Solothurn 2024/1033:
hubs Neuendorf, Härkingen, Rickenbach, Niederbipp as "Vororientierung"). Several sit next
to existing logistics centres (e.g. Härkingen, Neuendorf). Coordinates are approximate
centres of the industrial zones – labelled assumption.

Distribution-hub (DH) candidates: commercial/industrial areas around Kreis 4. Coordinates
and location type are our assumption; the location type selects the CST rent range.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from .cst_data import CSTData
from .geo import haversine_km
from .model import Location, evaluate

CONSOLIDATION_HUBS: dict[str, Location] = {
    "haerkingen": Location("Härkingen SO (CST-Hub, Logistikcluster Gäu)", 47.3075, 7.8195,
                           "CST-Hub-Perimeter (Zwischenergebnis); bestehende Paketverteilzentren"),
    "neuendorf": Location("Neuendorf SO (CST-Hub, Verteilzentrum Detailhandel)", 47.3005, 7.7920,
                          "CST-Hub-Perimeter (Zwischenergebnis); bestehendes Verteilzentrum"),
    "rickenbach": Location("Rickenbach SO (CST-Hub)", 47.3420, 7.8530,
                           "CST-Hub-Perimeter (Zwischenergebnis)"),
    "niederbipp": Location("Niederbipp BE (CST-Hub, Vororientierung)", 47.2705, 7.6960,
                           "CST-Hub-Perimeter (Vororientierung, spätere Etappe)"),
}

DH_CANDIDATES: dict[str, Location] = {
    "k4_gueterbahnhof": Location("Kreis 4 – Lagerstrasse / Gleisfeld", 47.3790, 8.5255, "inner_city"),
    "k5_hardbruecke": Location("Kreis 5 – Hardbrücke / Pfingstweid", 47.3870, 8.5170, "inner_city"),
    "k3_binz": Location("Kreis 3 – Binz", 47.3620, 8.5180, "inner_city"),
    "k5_hardturm": Location("Zürich-West – Hardturm", 47.3930, 8.5060, "city_edge"),
    "k9_herdern": Location("Kreis 9 – Herdern", 47.3865, 8.5005, "city_edge"),
    "k9_altstetten": Location("Kreis 9 – Altstetten Vulkanstrasse", 47.3895, 8.4790, "city_edge"),
    "schlieren": Location("Schlieren – Industrie", 47.3985, 8.4460, "city_edge"),
    "urdorf": Location("Urdorf (CST-Korridor)", 47.3850, 8.4250, "city_edge"),
    "spreitenbach": Location("Spreitenbach (CST-Korridor)", 47.4190, 8.3670, "city_edge"),
    "flughafen": Location("Zürich-Flughafen (Endpunkt 1. Teilstrecke)", 47.4500, 8.5620, "city_edge"),
}

KIND_LABELS = {"inner_city": "Innenstadt", "city_edge": "Stadtrand / Agglomeration",
               "periphery": "Peripherie"}


@dataclass
class CandidateResult:
    key: str
    loc: Location
    dist_ch_km: float
    in_ring: bool
    hub_per_eup: float
    x_max: float | None
    lead_time_h: float | None
    feasible: bool


def evaluate_candidates(p: dict, cst: CSTData, ch: Location, ships=None) -> list[CandidateResult]:
    out = []
    for key, dh in DH_CANDIDATES.items():
        dist = haversine_km(ch.lat, ch.lon, dh.lat, dh.lon)
        in_ring = p["ring_min"] <= dist <= p["ring_max"]
        r = evaluate(p, cst, ch, dh, ships)
        out.append(CandidateResult(key, dh, dist, in_ring, r.hub.per_eup, r.x_max,
                                   r.hub.lead_time_h, r.hub.feasible))
    return out


def best_candidate(results: list[CandidateResult], enforce_ring: bool) -> CandidateResult | None:
    pool = [r for r in results if r.feasible and (r.in_ring or not enforce_ring)]
    if not pool:
        return None
    return min(pool, key=lambda r: r.hub_per_eup)

def read_reference_route(data: bytes) -> list[tuple[float, float]]:
    """Read one ordered WGS84 GeoJSON LineString as (latitude, longitude)."""
    try:
        geometry = json.loads(data)
        if geometry["type"] == "FeatureCollection":
            geometry, = geometry["features"]
        if geometry["type"] == "Feature":
            geometry = geometry["geometry"]
        if geometry["type"] != "LineString":
            raise ValueError
        points = []
        for coordinate in geometry["coordinates"]:
            lon, lat, *_ = coordinate
            if type(lat) not in (int, float) or type(lon) not in (int, float):
                raise ValueError
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            points.append((lat, lon))
        if len(set(points)) < 2:
            raise ValueError
    except (ValueError, KeyError, TypeError, RecursionError):
        raise ValueError("Bitte eine GeoJSON-LineString-Route mit mindestens zwei verschiedenen Punkten "
                         "in der Reihenfolge Längengrad, Breitengrad hochladen.") from None
    return points


def route_access_km(hub: Location, route: list[tuple[float, float]], detour: float) -> float:
    """Estimated distance to join the existing route and return to the hub."""
    return detour * sum(haversine_km(hub.lat, hub.lon, *point) for point in (route[0], route[-1]))
