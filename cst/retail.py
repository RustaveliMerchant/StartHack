"""Grossverteiler (Coop, Migros, Denner, Aldi, Lidl, Spar …) as a new customer group.

Stores: OpenStreetMap (© OpenStreetMap contributors, ODbL), shop=supermarket|convenience|
department_store of the big chains inside the 12 Kreise of the city of Zurich, cached in
``assets/zurich_retail_stores.json`` (``scripts/fetch_retail_stores.py``).

Daily volume (top-down, all inputs are labelled and adjustable):

    EUP/Liefertag = Einwohner × (1 + Zuschlag Ortsanwesende) × kg pro Kopf und Tag
                    × Marktanteil Grossverteiler ÷ kg pro EUP × 7 ÷ Liefertage pro Woche

The city total is allocated to the stores by a format weight (standard supermarket = 1).
No CST figure is hard-coded here: costs come from the CST-based model (``hub_chain`` and
``road_chain``) with the parameters of the main app.

Hub plan: every combination of up to ``max_hubs`` distribution-hub candidates is tested.
Each store goes to its nearest hub of the combination, each hub is costed with the model's
hub chain (tours, handling, space) and a labelled fixed cost per site; the cheapest
deliverable combination wins.
"""

from __future__ import annotations

import itertools
import json
import math
from dataclasses import dataclass, field
from functools import lru_cache

from .chains import hub_view, road_view
from .cst_data import CSTData
from .demand import Shipment
from .geo import ASSETS, ZURICH_DISTRICTS, delivery_area_km2, haversine_km
from .model import ChainResult, Location, hub_chain, road_chain

ASSET = "zurich_retail_stores.json"

# format key -> (label, weight relative to a standard supermarket)
FORMATS: dict[str, tuple[str, float]] = {
    "department": ("Warenhaus mit Lebensmittelabteilung", 1.5),
    "supermarket": ("Supermarkt", 1.0),
    "discounter": ("Discounter (Aldi, Lidl)", 1.0),
    "small_supermarket": ("Kleiner Supermarkt (Denner, Spar, VOI)", 0.6),
    "convenience": ("Convenience (Pronto, migrolino, Express, avec, to go)", 0.25),
}

# (chain label, pattern in brand/name, format by shop tag); order matters (specific first)
_CHAINS: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("Coop", "coop city", {"department_store": "department", "supermarket": "department"}),
    ("Coop", "coop pronto", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Coop", "coop to go", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Migros", "migrolino", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Migros", "voi", {"supermarket": "small_supermarket", "convenience": "small_supermarket"}),
    ("Migros", "m-express", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Migros", "migros express", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Denner", "denner express", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Denner", "denner", {"supermarket": "small_supermarket", "convenience": "convenience"}),
    ("Spar", "spar express", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Spar", "spar", {"supermarket": "small_supermarket", "convenience": "convenience"}),
    ("Aldi", "aldi", {"supermarket": "discounter"}),
    ("Lidl", "lidl", {"supermarket": "discounter"}),
    ("avec", "avec", {"convenience": "convenience", "supermarket": "convenience"}),
    ("Coop", "coop", {"supermarket": "supermarket", "convenience": "convenience"}),
    ("Migros", "migros", {"supermarket": "supermarket", "convenience": "convenience",
                          "department_store": "department"}),
    ("Manor", "manor", {"department_store": "department", "supermarket": "supermarket"}),
    ("Globus", "globus", {"department_store": "department", "supermarket": "supermarket"}),
    ("Jelmoli", "jelmoli", {"department_store": "department"}),
)


def classify(tags: dict) -> tuple[str, str] | None:
    """(chain, format) for a big-chain store, None for independents and petrol shops."""
    shop = tags.get("shop")
    text = " ".join(str(tags.get(k, "")) for k in ("brand", "name")).lower()
    for chain, pattern, by_shop in _CHAINS:
        if pattern in text and shop in by_shop:
            return chain, by_shop[shop]
    return None


@dataclass(frozen=True)
class Store:
    osm_id: str
    name: str
    chain: str
    format: str
    lat: float
    lon: float
    district: int


@lru_cache(maxsize=1)
def load_stores() -> tuple[Store, ...]:
    rows = json.loads((ASSETS / ASSET).read_text())["stores"]
    return tuple(Store(*row) for row in rows)


# --------------------------------------------------------------------------- inputs
@dataclass(frozen=True)
class RetailInput:
    key: str
    label: str
    value: float
    unit: str
    lo: float
    hi: float
    step: float
    evidence: str  # CST-Daten | öffentliche Daten | abgeleitet | Annahme
    source: str


RETAIL_INPUTS: tuple[RetailInput, ...] = (
    RetailInput("population", "Einwohner Stadt Zürich", 448_664, "Personen", 300_000, 600_000, 1_000,
                "öffentliche Daten", "Statistik Stadt Zürich, Bevölkerung Ende 2024"),
    RetailInput("present_extra", "Zuschlag Ortsanwesende (Pendler, Touristen)", 10, "%", 0, 40, 1,
                "Annahme", "Agristat rechnet den Pro-Kopf-Verbrauch auf die ortsanwesende Bevölkerung"),
    RetailInput("kg_person_day", "Ware über Detailhandel je Person und Tag", 2.0, "kg", 1.0, 4.0, 0.1,
                "abgeleitet", "BFS/Agristat Nahrungsmittelbilanz 2023: rund 900–1000 kg Rohprodukt "
                "inkl. Getränke pro Person und Jahr (≈ 2.6 kg/Tag), davon ca. 75 % zu Hause verzehrt"),
    RetailInput("chain_share", "Marktanteil der Grossverteiler", 85, "%", 50, 100, 1, "Annahme",
                "Coop und Migros zusammen rund 80 % bei Food/Near-Food (Medienberichte), "
                "dazu Aldi, Lidl, Denner, Spar"),
    RetailInput("kg_per_eup", "Gewicht pro EUP (Mischpalette)", 350, "kg", 200, 600, 10, "Annahme",
                "Wie bei den Kleinkunden (Händler)"),
    RetailInput("delivery_days", "Liefertage pro Woche", 6, "Tage", 5, 7, 1, "Annahme",
                "Filialen werden Montag bis Samstag beliefert"),
    RetailInput("early_share", "Anteil Frühfenster (vor Ladenöffnung)", 50, "%", 0, 100, 5, "Annahme",
                "Frische und Kühlware vor Öffnung, Rest im Morgen- und Tagfenster"),
    RetailInput("day_share", "Anteil Tagfenster (Nachschub)", 20, "%", 0, 100, 5, "Annahme",
                "Trockensortiment und Getränke tagsüber"),
    RetailInput("hub_fixed_chf_day", "Fixkosten je zusätzlichem Hub-Standort", 1500, "CHF/Tag", 0, 10_000, 100,
                "Annahme", "Standortleitung, Schichtführung, Sicherheit, IT – unabhängig von der Menge"),
    RetailInput("max_area_m2", "Max. Fläche je Hub-Standort (0 = unbegrenzt)", 0, "m²", 0, 30_000, 500,
                "Annahme", "Verfügbare Gewerbefläche am Standort; grössere Hubs gelten als nicht umsetzbar"),
)
RETAIL_DEFAULTS = {i.key: i.value for i in RETAIL_INPUTS}


def total_eup(r: dict) -> float:
    kg_day = (r["population"] * (1 + r["present_extra"] / 100) * r["kg_person_day"]
              * r["chain_share"] / 100)
    return kg_day / r["kg_per_eup"] * 7 / r["delivery_days"]


def store_demand(stores: tuple[Store, ...], r: dict) -> dict[str, float]:
    weights = {s.osm_id: FORMATS[s.format][1] for s in stores}
    total_w = sum(weights.values())
    if total_w <= 0:
        return {}
    E = total_eup(r)
    return {oid: E * w / total_w for oid, w in weights.items()}


def window_split(r: dict) -> dict[str, float]:
    early = r["early_share"] / 100
    day = min(r["day_share"] / 100, 1 - early)
    return {"early": early, "morning": 1 - early - day, "day": day}


def retail_shipments(stores: tuple[Store, ...], demand: dict[str, float], r: dict,
                     chilled_share: float) -> list[Shipment]:
    """One shipment per store and window (shipper «C» = Grossverteiler)."""
    split = window_split(r)
    chilled = chilled_share / 100
    ships = []
    for s in stores:
        for w, share in split.items():
            eup = demand.get(s.osm_id, 0.0) * share
            if eup <= 1e-9:
                continue
            kg = eup * r["kg_per_eup"]
            ships.append(Shipment(s.osm_id, s.name, s.lat, s.lon, "retailer", "C", eup, kg, w,
                                  eup * chilled, kg * chilled))
    return ships


# --------------------------------------------------------------------------- hub plan
def retail_params(p: dict, r: dict) -> dict:
    """Model parameters for full-pallet store deliveries (E-LKW, whole city)."""
    return dict(p, lm_vehicle="truck18_electric", bundling=True, transfer_share=0,
                harmonized_share=0, kg_per_eup_grocer=r["kg_per_eup"],
                delivery_districts=ZURICH_DISTRICTS)


def _cluster_area(stores: list[Store]) -> float:
    """Area served by a hub: each Kreis contributes the share of its stores in the cluster."""
    per_district: dict[int, int] = {}
    for s in load_stores():
        per_district[s.district] = per_district.get(s.district, 0) + 1
    area = 0.0
    for d in {s.district for s in stores}:
        mine = sum(1 for s in stores if s.district == d)
        area += delivery_area_km2((d,)) * mine / per_district[d]
    return max(area, 0.5)


@dataclass
class HubLoad:
    key: str
    loc: Location
    stores: list[Store]
    eup: float
    area_km2: float
    chain: ChainResult


@dataclass
class HubPlan:
    keys: tuple[str, ...]
    hubs: list[HubLoad]
    eup: float
    fixed_chf_day: float
    road: ChainResult
    feasible: bool
    notes: list[str] = field(default_factory=list)

    @property
    def hub_cost_day(self) -> float:
        return sum(h.chain.cost_day for h in self.hubs) + self.fixed_chf_day

    @property
    def hub_per_eup(self) -> float:
        return self.hub_cost_day / self.eup if self.eup else math.nan

    @property
    def road_per_eup(self) -> float:
        return self.road.per_eup

    @property
    def x_max(self) -> float | None:
        if not (self.feasible and self.road.feasible):
            return None
        return self.road_per_eup - self.hub_per_eup


def _assign(stores: tuple[Store, ...], hubs: dict[str, Location]) -> dict[str, list[Store]]:
    out: dict[str, list[Store]] = {k: [] for k in hubs}
    for s in stores:
        k = min(hubs, key=lambda key: haversine_km(s.lat, s.lon, hubs[key].lat, hubs[key].lon))
        out[k].append(s)
    return out


def plan_hubs(p: dict, cst: CSTData, ch: Location, candidates: dict[str, Location], r: dict,
              *, max_hubs: int = 3, stores: tuple[Store, ...] | None = None) -> list[HubPlan]:
    """All combinations of up to max_hubs candidates, cheapest deliverable first."""
    stores = load_stores() if stores is None else stores
    q = retail_params(p, r)
    demand = store_demand(stores, r)
    ships = retail_shipments(stores, demand, r, q["chilled_share"])
    E = sum(s.eup for s in ships)
    road = road_chain(ships, ch, road_view(q), cst, delivery_area_km2(ZURICH_DISTRICTS), fetch_roads=False)
    hq = hub_view(q)
    cache: dict[tuple[str, frozenset], HubLoad] = {}
    plans = []
    for n in range(1, max_hubs + 1):
        for keys in itertools.combinations(candidates, n):
            groups = _assign(stores, {k: candidates[k] for k in keys})
            hubs, notes, feasible = [], [], True
            for k in keys:
                members = groups[k]
                if not members:
                    feasible = False
                    notes.append(f"{candidates[k].name}: keine Filiale zugeordnet")
                    continue
                ids = frozenset(s.osm_id for s in members)
                load = cache.get((k, ids))
                if load is None:
                    mine = [s for s in ships if s.customer in ids]
                    area = _cluster_area(members)
                    chain = hub_chain(mine, ch, candidates[k], hq, cst, area, fetch_roads=False)
                    load = cache[k, ids] = HubLoad(k, candidates[k], members, sum(s.eup for s in mine),
                                                   area, chain)
                hubs.append(load)
                limit = r.get("max_area_m2", 0)
                if limit and load.chain.extra.get("area_m2", 0) > limit:
                    feasible = False
                    notes.append(f"{candidates[k].name}: {load.chain.extra['area_m2']:,.0f} m² "
                                 f"> {limit:,.0f} m² verfügbare Fläche")
                if not load.chain.feasible:
                    feasible = False
                    notes += [f"{candidates[k].name}: {note}" for note in load.chain.notes]
            fixed = (n - 1) * r["hub_fixed_chf_day"]
            plans.append(HubPlan(keys, hubs, E, fixed, road, feasible, notes))
    plans.sort(key=lambda pl: (not pl.feasible, pl.hub_per_eup))
    return plans


def best_per_count(plans: list[HubPlan]) -> dict[int, HubPlan]:
    best: dict[int, HubPlan] = {}
    for pl in plans:
        n = len(pl.keys)
        if n not in best or (pl.feasible, -pl.hub_per_eup) > (best[n].feasible, -best[n].hub_per_eup):
            best[n] = pl
    return dict(sorted(best.items()))


__all__ = ["FORMATS", "RETAIL_INPUTS", "RETAIL_DEFAULTS", "Store", "HubPlan", "HubLoad", "classify",
           "load_stores", "total_eup", "store_demand", "window_split", "retail_shipments", "retail_params",
           "plan_hubs", "best_per_count"]
