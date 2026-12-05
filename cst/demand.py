"""Customers and shipments for the Zurich delivery area.

Customers are real points of interest from OpenStreetMap (© OpenStreetMap contributors,
ODbL), cached in the Kreis 4 and Zurich POI assets:

* small grocers: shop=convenience|greengrocer|butcher|deli|cheese|beverages|bakery|
  supermarket|farm|frozen_food|seafood **without** a big-chain brand
* restaurants: amenity=restaurant

Volumes, windows and participation are labelled assumptions (sliders).
Selection is deterministic (stable hash of the OSM id), so raising a participation share
only *adds* customers and the jury sees stable, reproducible results.

Shippers:
    A = Lebensmittel-Grosshändler  → all grocers + the "overlap" share of restaurants
    B = Gastro-Grosshändler        → all restaurants
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache

from .geo import ASSETS, DEFAULT_DISTRICTS, in_kreis4

BIG_CHAINS = ("coop", "migros", "denner", "lidl", "aldi", "spar", "volg", "avec", "migrolino",
              "k kiosk", "manor", "globus", "jelmoli", "landi", "aperto", "primo")
GROCER_SHOPS = {"convenience", "greengrocer", "butcher", "deli", "cheese", "beverages", "bakery",
                "supermarket", "farm", "frozen_food", "seafood"}

WINDOWS = ("early", "morning", "day")
WINDOW_LABELS = {"early": "Früh", "morning": "Morgen", "day": "Tag"}
SHIPPER_LABELS = {"A": "Lebensmittel-Grosshändler", "B": "Gastro-Grosshändler"}


@dataclass(frozen=True)
class POI:
    osm_id: str
    name: str
    lat: float
    lon: float
    segment: str  # grocer | restaurant
    kind: str


@dataclass(frozen=True)
class Shipment:
    customer: str      # osm_id
    name: str
    lat: float
    lon: float
    segment: str
    shipper: str       # A | B
    eup: float
    kg: float
    window: str        # early | morning | day


def _u(key: str, salt: str) -> float:
    h = hashlib.sha256(f"{salt}:{key}".encode()).hexdigest()
    return int(h[:12], 16) / float(16 ** 12)


def _is_big_chain(tags: dict) -> bool:
    text = " ".join(str(tags.get(k, "")) for k in ("brand", "name", "operator")).lower()
    return any(c in text for c in BIG_CHAINS)


@lru_cache(maxsize=1)
def load_pois() -> tuple[POI, ...]:
    data = json.loads((ASSETS / "osm_kreis4_pois.json").read_text())
    out: dict[str, POI] = {}
    for e in data["elements"]:
        tags = e.get("tags", {})
        lat = e.get("lat", e.get("center", {}).get("lat"))
        lon = e.get("lon", e.get("center", {}).get("lon"))
        if lat is None or lon is None or not in_kreis4(lat, lon):
            continue
        if tags.get("amenity") == "restaurant":
            seg, kind = "restaurant", "restaurant"
        elif tags.get("shop") in GROCER_SHOPS and not _is_big_chain(tags):
            seg, kind = "grocer", tags["shop"]
        else:
            continue
        oid = f"{e['type']}/{e['id']}"
        out[oid] = POI(oid, tags.get("name", f"({kind})"), float(lat), float(lon), seg, kind)
    return tuple(sorted(out.values(), key=lambda p: p.osm_id))


@lru_cache(maxsize=1)
def _zurich_pois() -> dict[str, list]:
    return json.loads((ASSETS / "zurich_pois.json").read_text())


@lru_cache(maxsize=64)
def district_pois(districts: tuple[int, ...]) -> tuple[POI, ...]:
    if districts == DEFAULT_DISTRICTS:
        return load_pois()
    pois = {poi.osm_id: poi for poi in load_pois()} if 4 in districts else {}
    for district in districts:
        if district == 4:
            continue
        for oid, name, lat, lon, kind in _zurich_pois()[str(district)]:
            segment = "restaurant" if kind == "restaurant" else "grocer"
            pois.setdefault(oid, POI(oid, name, lat, lon, segment, kind))
    return tuple(sorted(pois.values(), key=lambda poi: poi.osm_id))


def select_customers(p: dict) -> list[POI]:
    """Participating customers, chosen deterministically by hash rank."""
    chosen = []
    for poi in district_pois(p.get("delivery_districts", DEFAULT_DISTRICTS)):
        share = p["share_grocers"] if poi.segment == "grocer" else p["share_restaurants"]
        if _u(poi.osm_id, "participation") < share / 100.0:
            chosen.append(poi)
    return chosen


def customer_window(poi: POI, p: dict) -> str:
    u = _u(poi.osm_id, "window")
    if poi.segment == "grocer":
        return "early" if u < p["early_share_grocers"] / 100.0 else "morning"
    return "morning" if u < p["morning_share_restaurants"] / 100.0 else "day"


def build_shipments(p: dict) -> list[Shipment]:
    ships: list[Shipment] = []
    for poi in select_customers(p):
        w = customer_window(poi, p)
        if poi.segment == "grocer":
            e = p["eup_grocer"]
            ships.append(Shipment(poi.osm_id, poi.name, poi.lat, poi.lon, "grocer", "A",
                                  e, e * p["kg_per_eup_grocer"], w))
        else:
            e = p["eup_restaurant"]
            kg = p["kg_per_eup_restaurant"]
            if _u(poi.osm_id, "overlap") < p["overlap"] / 100.0:
                # half of the volume (fresh produce) comes from the grocery wholesaler
                ships.append(Shipment(poi.osm_id, poi.name, poi.lat, poi.lon, "restaurant", "A",
                                      e / 2, e / 2 * kg, w))
                ships.append(Shipment(poi.osm_id, poi.name, poi.lat, poi.lon, "restaurant", "B",
                                      e / 2, e / 2 * kg, w))
            else:
                ships.append(Shipment(poi.osm_id, poi.name, poi.lat, poi.lon, "restaurant", "B",
                                      e, e * kg, w))
    return ships


def merge_by_customer(ships: list[Shipment]) -> list[Shipment]:
    """Bundling: one stop per customer address, shippers combined."""
    by: dict[str, Shipment] = {}
    for s in ships:
        if s.customer in by:
            o = by[s.customer]
            by[s.customer] = Shipment(o.customer, o.name, o.lat, o.lon, o.segment, "A+B",
                                      o.eup + s.eup, o.kg + s.kg, o.window)
        else:
            by[s.customer] = s
    return list(by.values())
