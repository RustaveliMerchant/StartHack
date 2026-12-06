"""All pitch numbers, computed from the model (no hand-typed results).

Run ``python -m pitch.build_pitch`` to refresh charts, dashboard and the numbers file.
CST values are read at runtime through CSTData; this module only stores model results.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from cst.cst_data import CSTData, load_cst_data
from cst.drivers import DRIVER_PARAMS
from cst.geo import ZURICH_DISTRICTS, delivery_area_km2
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES, best_candidate, evaluate_candidates
from cst.model import ScenarioResult, evaluate
from cst.params import build_params, defaults
from cst.revenue import build_revenue
from cst.wtp import aggregate, build_matrix

CH_KEY = "haerkingen"
SCALES = {"Kreis 7": (7,), "Ganz Zürich": ZURICH_DISTRICTS}


@dataclass
class Setup:
    cst: CSTData
    params: dict
    base: dict
    ch: object = field(default=None)


def setup() -> Setup:
    cst = load_cst_data()
    params = build_params(cst) | DRIVER_PARAMS
    from cst.controls import apply_variables, load_variables  # presets of the app
    from cst.static_params import split_params, static_values

    static, adjustable = split_params(params)
    presets, _ = load_variables()
    adjustable = apply_variables(adjustable, presets)
    params = params | adjustable
    base = defaults(params) | static_values(static, cst)
    return Setup(cst, params, base, CONSOLIDATION_HUBS[CH_KEY])


def best_dh(s: Setup, p: dict):
    cands = evaluate_candidates(p, s.cst, s.ch)
    best = best_candidate(cands, enforce_ring=p["enforce_ring"])
    return DH_CANDIDATES[(best or cands[0]).key]


def run(s: Setup, p: dict, dh=None) -> ScenarioResult:
    return evaluate(p, s.cst, s.ch, dh or best_dh(s, p))


def scale_params(s: Setup, districts: tuple[int, ...]) -> dict:
    return dict(s.base, delivery_districts=tuple(districts))


# --------------------------------------------------------------------------- KPIs
def kpis(s: Setup, p: dict, r: ScenarioResult) -> dict:
    wtp = aggregate(build_matrix(s.cst, p, r.ships), r.x_max)
    extras = build_revenue(p, s.cst, r)
    heavy_road = sum(b.tours for b in r.road.blocks if "Lieferwagen" not in b.label)
    return {
        "dh": r.dh.name,
        "area_km2": delivery_area_km2(p.get("delivery_districts", (4,))),
        "customers": len({x.customer for x in r.ships}),
        "eup_day": r.hub.eup_day,
        "road": r.road.per_eup, "hub": r.hub.per_eup, "x_max": r.x_max,
        "road_day": r.road.cost_day, "hub_day": r.hub.cost_day,
        "wtp": wtp.revenue_chf_eup, "extras": extras.net_chf_eup,
        "x_total": wtp.x_max_with_extras(extras.net_chf_eup),
        "hub_tours": r.hub.city_tours_day, "road_tours": r.road.city_tours_day,
        "heavy_road_tours": heavy_road,
        "hub_km": r.hub.city_vehicle_km_day, "road_km": r.road.city_vehicle_km_day,
        "hub_co2": r.hub.co2_kg_day, "road_co2": r.road.co2_kg_day,
        "hub_lead": r.hub.lead_time_h, "road_lead": r.road.lead_time_h,
        "hub_vehicles": r.hub.extra.get("drivers"), "stops": r.hub.extra.get("stops"),
        "funicular_share": r.hub.extra.get("funicular_load_share"),
        "road_items": r.road.items_per_eup(), "hub_items": r.hub.items_per_eup(),
        "x_per_year": None if r.x_max is None else r.x_max * r.hub.eup_day * p["operating_days"],
    }


# --------------------------------------------------------------------------- impact of variables
# (key, label, kind): numeric keys get ±20 %, the rest are scenario switches below.
ELASTIC = [
    ("eup_restaurant", "Paletten je Restaurant"),
    ("eup_grocer", "Paletten je Laden"),
    ("share_restaurants", "Teilnahme Restaurants"),
    ("share_grocers", "Teilnahme Läden"),
    ("overlap", "Doppelkunden (beide Grosshändler)"),
    ("road_fill", "Auslastung LKW (geteilte Anfahrt)"),
    ("v_motorway", "Tempo LKW Autobahn"),
    ("road_detour", "Umwegfaktor Strasse"),
    ("congestion_factor", "Stau Zufahrt"),
    ("road_stop_time_min", "Stoppzeit LKW"),
    ("stop_time_min", "Stoppzeit letzte Meile"),
    ("road_v_city", "Stadttempo LKW"),
    ("v_city", "Stadttempo letzte Meile"),
    ("cap_eup_van", "Kapazität E-Lieferwagen"),
    ("handling_level", "Umschlagkosten (Spanne)"),
    ("rent_level", "Hubmiete (Spanne)"),
    ("m2_per_eup", "Fläche je Palette"),
    ("wage_year", "Lohn Hubpersonal"),
    ("dwell_h", "Pufferzeit im Hub"),
    ("load_time_lm", "Beladen am Hub"),
]

SWITCHES = [
    ("Bündelung aus", {"bundling": False}),
    ("Keine Doppelkunden (Überlappung 0 %)", {"overlap": 0}),
    ("LKW fährt nur für das Gebiet (keine geteilte Anfahrt)", {"road_shared": False}),
    ("Marktpreise statt Vollkosten", {"cost_basis": "market"}),
    ("E-LKW 18 t statt E-Lieferwagen", {"lm_vehicle": "truck18_electric"}),
    ("E-Cargo-Bike statt E-Lieferwagen", {"lm_vehicle": "cargo_bike"}),
    ("Diesel-Lieferwagen statt E-Lieferwagen", {"lm_vehicle": "van_diesel"}),
    ("3. Umschlag am Hub", {"handling_steps": 3}),
    ("Neubau statt Miete", {"build_instead_of_rent": True}),
    ("Gesetzliche Pausen aus", {"legal_breaks": False}),
    ("Strasse bündelt ebenfalls (Kooperation der Grosshändler)", {"road_pooling": True}),
    ("Alle Empfänger akzeptieren ein gemeinsames Fenster", {"harmonized_share": 100}),
]


def elasticities(s: Setup, p: dict, dh, delta: float = 0.2) -> list[dict]:
    base = run(s, p, dh).x_max
    rows = []
    for key, label in ELASTIC:
        prm = s.params[key]
        out = {}
        for sign in (-1, 1):
            v = p[key] * (1 + sign * delta)
            v = min(prm.max, max(prm.min, v))
            if key == "congestion_factor":
                v = max(1.0, v)
            out[sign] = run(s, dict(p, **{key: v}), dh).x_max
        rows.append({"key": key, "label": label, "low": out[-1], "high": out[1], "base": base})
    return rows


def switches(s: Setup, p: dict, dh) -> list[dict]:
    base = run(s, p, dh).x_max
    return [{"label": label, "x": run(s, dict(p, **change), dh).x_max, "base": base}
            for label, change in SWITCHES]


# --------------------------------------------------------------------------- policy levers
POLICY = [
    ("Lieferfenster Innenstadt bis 06:30 (früher Schluss)", {"early_end": 6.5},
     "Stadt verlangt Anlieferung vor dem Morgenverkehr"),
    ("Zufahrtsverbot > 3,5 t im Quartier (LKW muss Lieferwagen nehmen)", {"road_vehicle": "van_diesel"},
     "Verkehrsberuhigte Quartiere, Begegnungszonen"),
    ("Mehr Stau auf der Zufahrt (+30 %)", {"congestion_factor": 1.3},
     "Kapazitätsabbau / Temporeduktion auf Hauptachsen"),
    ("Mobility Pricing / höhere LSVA: Diesel-LKW +20 % je km", {"__truck_km": 1.2},
     "Fahrleistungsabhängige Abgabe für schwere Diesel-LKW"),
    ("Reservierte Ladezonen für E-Lieferwagen (Stopp −3 min)", {"__lm_stop": -3},
     "Stadt reserviert Ladezonen für emissionsfreie Fahrzeuge"),
    ("Parkplatzsuche LKW (+3 min je Stopp)", {"__road_stop": 3},
     "Abbau von Parkplätzen und Ladezonen für schwere Fahrzeuge"),
    ("Stadt stellt Hubfläche günstig bereit (Miete am unteren Rand)", {"rent_level": 0},
     "Areal der Stadt oder der SBB, z. B. ehemaliger Güterbahnhof"),
    ("Frühfenster ab 04:00 für leise E-Fahrzeuge", {"early_start": 4.0},
     "Nachtzustellung für emissionsfreie Fahrzeuge erlauben"),
    ("Risiko: Nachtfahrverbot gelockert, LKW fährt ab 04:00", {"night_ban_end": 4.0, "road_departure_h": 4.0},
     "Lockerung für schwere LKW senkt den CST-Vorteil"),
]

# Cumulative package of levers a city can pull (applied in this order).
PACKAGE = [
    ("Ladezonen für E-Lieferwagen", {"__lm_stop": -3}),
    ("+ Mobility Pricing Diesel-LKW", {"__truck_km": 1.2}),
    ("+ weniger Parkraum für LKW", {"__road_stop": 3}),
    ("+ Lieferfenster bis 06:30", {"early_end": 6.5}),
]


def package(s: Setup, p: dict, dh) -> list[dict]:
    rows = [{"label": "Heute (Startwerte)", "x": run(s, p, dh).x_max}]
    q = dict(p)
    for label, change in PACKAGE:
        q = apply_policy(q, change)
        rows.append({"label": label, "x": run(s, q, dh).x_max})
    return rows


def shipper_curve(s: Setup, p: dict, dh, count: int = 6) -> list[dict]:
    """More shippers on the same addresses (cst/bundling.py): road separate vs. road pooled."""
    from cst.bundling import shipper_stages

    rows = []
    for n, ships in enumerate(shipper_stages(p, count), start=1):
        sep = evaluate(dict(p, road_pooling=False), s.cst, s.ch, dh, ships)
        pooled = evaluate(dict(p, road_pooling=True), s.cst, s.ch, dh, ships)
        rows.append({"n": n, "eup_day": sep.hub.eup_day, "x_separate": sep.x_max, "x_pooled": pooled.x_max,
                     "hub": sep.hub.per_eup, "road_separate": sep.road.per_eup, "road_pooled": pooled.road.per_eup})
    return rows


def apply_policy(p: dict, change: dict) -> dict:
    q = dict(p)
    for key, value in change.items():
        if key == "__truck_km":
            q["truck18_diesel_var"] = p["truck18_diesel_var"] * value
        elif key == "__lm_stop":
            q["stop_time_min"] = p["stop_time_min"] + value
        elif key == "__road_stop":
            q["road_stop_time_min"] = p["road_stop_time_min"] + value
        else:
            q[key] = value
    return q


def policy(s: Setup, p: dict, dh) -> list[dict]:
    base = run(s, p, dh).x_max
    rows = []
    for label, change, why in POLICY:
        r = run(s, apply_policy(p, change), dh)
        rows.append({"label": label, "why": why, "x": r.x_max, "base": base,
                     "road": r.road.per_eup, "hub": r.hub.per_eup})
    return rows


# --------------------------------------------------------------------------- scale
def per_district(s: Setup) -> list[dict]:
    rows = []
    for d in ZURICH_DISTRICTS:
        p = scale_params(s, (d,))
        dh = best_dh(s, p)
        r = run(s, p, dh)
        rows.append({"district": d, **{k: v for k, v in kpis(s, p, r).items()
                                       if not k.endswith("_items")}})
    return rows


def volume_curve(s: Setup, districts, shares=(10, 20, 30, 45, 60, 80, 100)) -> list[dict]:
    """Margin as the participation of restaurants and shops grows (same area)."""
    p0 = scale_params(s, districts)
    dh = best_dh(s, p0)
    rows = []
    for share in shares:
        p = dict(p0, share_restaurants=share, share_grocers=share)
        r = run(s, p, dh)
        rows.append({"share": share, "eup_day": r.hub.eup_day, "x_max": r.x_max,
                     "road": r.road.per_eup, "hub": r.hub.per_eup})
    return rows




# --------------------------------------------------------------------------- Grossverteiler
AREA_LIMITS = (0, 6000, 4000)


def retail(s: Setup) -> dict:
    """New customer group: big-chain stores in all 12 Kreise (cst/retail.py)."""
    from cst.geo import haversine_km
    from cst.retail import RETAIL_DEFAULTS, best_per_count, load_stores, plan_hubs, store_demand, total_eup

    p = scale_params(s, ZURICH_DISTRICTS)
    cands = {k: v for k, v in DH_CANDIDATES.items()
             if not p["enforce_ring"] or p["ring_min"] <= haversine_km(s.ch.lat, s.ch.lon, v.lat, v.lon) <= p["ring_max"]}
    stores = load_stores()
    r = dict(RETAIL_DEFAULTS)
    demand = store_demand(stores, r)
    chains: dict[str, dict] = {}
    for st in stores:
        c = chains.setdefault(st.chain, {"stores": 0, "eup": 0.0})
        c["stores"] += 1
        c["eup"] += demand[st.osm_id]
    limits = []
    best_plan = None
    for limit in AREA_LIMITS:
        plans = plan_hubs(p, s.cst, s.ch, cands, dict(r, max_area_m2=limit), max_hubs=4)
        best = next((pl for pl in plans if pl.feasible), None)
        if limit == 0:
            best_plan = best
            per_count = {n: {"hubs": [h.loc.name for h in pl.hubs], "hub": pl.hub_per_eup, "x_max": pl.x_max,
                             "feasible": pl.feasible} for n, pl in best_per_count(plans).items()}
        limits.append({"limit": limit, "hubs": [h.loc.name for h in best.hubs] if best else [],
                       "hub": best.hub_per_eup if best else None, "x_max": best.x_max if best else None,
                       "areas": [h.chain.extra.get("area_m2", 0) for h in best.hubs] if best else [],
                       "eups": [h.eup for h in best.hubs] if best else []})
    b = best_plan
    return {
        "stores": len(stores), "eup_day": total_eup(r), "inputs": r, "chains": chains,
        "road": b.road_per_eup, "hub": b.hub_per_eup, "x_max": b.x_max,
        "budget_day": b.x_max * b.eup, "budget_year": b.x_max * b.eup * p["operating_days"],
        "road_co2": b.road.co2_kg_day, "hub_co2": sum(h.chain.co2_kg_day for h in b.hubs),
        "road_tours": b.road.city_tours_day, "hub_tours": sum(h.chain.city_tours_day for h in b.hubs),
        "area_m2": [h.chain.extra.get("area_m2", 0) for h in b.hubs], "vehicles": [h.chain.extra.get("drivers", 0) for h in b.hubs],
        "per_count": per_count, "limits": limits,
        "points": [(st.lon, st.lat, demand[st.osm_id], h.loc.name) for h in b.hubs for st in h.stores],
        "hub_points": [(h.loc.lon, h.loc.lat, h.loc.name, h.eup) for h in b.hubs],
    }


# --------------------------------------------------------------------------- start time
START_TIMES = tuple(3.0 + 0.25 * i for i in range(17))  # 03:00 … 07:00


def start_curve(s: Setup, p: dict, dh, key: str = "ops_start", times=START_TIMES) -> list[dict]:
    """Cost of both chains and Margin as the loading start at the distribution hub moves later."""
    rows = []
    for t in times:
        r = run(s, dict(p, **{key: t}), dh)
        ok = r.x_max is not None
        rows.append({"t": t, "x_max": r.x_max, "road": r.road.per_eup, "hub": r.hub.per_eup if ok else None,
                     "feasible": ok, "hub_vehicles": r.hub.extra.get("drivers") if ok else None})
    return rows


# --------------------------------------------------------------------------- income sources
def income(s: Setup, p: dict, r: ScenarioResult) -> dict:
    """What pays for CST, per EUP: today's road price splits into chain cost and edge, plus services and extras."""
    from collections import defaultdict

    cells = build_matrix(s.cst, p, r.ships)
    services: dict[str, float] = defaultdict(float)
    for c in cells:
        if c.segment.pays:
            services[c.feature.label] += c.weighted_chf_eup
    wtp = aggregate(cells, r.x_max)
    rev = build_revenue(p, s.cst, r)
    return {
        "chain": r.hub.per_eup, "edge": r.x_max, "road": r.road.per_eup,
        "services": dict(services), "extras": {st.label: rev.chf_eup(st) for st in rev.streams},
        "benefit": wtp.benefit_chf_eup, "eup_day": r.hub.eup_day, "days": p["operating_days"],
    }


# --------------------------------------------------------------------------- volume vs. total
def volume_totals(s: Setup, districts, shares=(10, 20, 30, 45, 60, 80, 100)) -> list[dict]:
    """Per-EUP margin falls with participation, the yearly total still grows."""
    p0 = scale_params(s, districts)
    dh = best_dh(s, p0)
    rows = []
    for share in shares:
        p = dict(p0, share_restaurants=share, share_grocers=share)
        k = kpis(s, p, run(s, p, dh))
        days = p["operating_days"]
        rows.append({"share": share, "eup_day": k["eup_day"], "x_max": k["x_max"], "x_total": k["x_total"],
                     "road": k["road"], "hub": k["hub"],
                     "revenue_year": k["road"] * k["eup_day"] * days,
                     "budget_year": k["x_max"] * k["eup_day"] * days,
                     "budget_total_year": k["x_total"] * k["eup_day"] * days})
    return rows


# --------------------------------------------------------------------------- CST variables: cost curves
SWEEPS = {
    "stop_time_min": tuple(range(1, 61)),                              # min per stop
    "load_time_lm": tuple(round(m / 60, 4) for m in range(0, 121, 5)),  # h per tour (axis in min)
    "__eup_factor": (0.25, 0.3, 0.4, 0.5, 0.6, 0.75, 0.9, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 3.5, 4.0, 5.0, 6.0,
                     8.0, 10.0, 14.0, 20.0),                           # × today's pallets per customer
}


def variable_sweep(s: Setup, p: dict, dh, key: str) -> list[dict]:
    """CST chain and road cost per EUP over a wide range of one CST variable."""
    rows = []
    for v in SWEEPS[key]:
        if key == "__eup_factor":
            q = dict(p, eup_grocer=p["eup_grocer"] * v, eup_restaurant=p["eup_restaurant"] * v)
        else:
            q = dict(p, **{key: v})
        r = run(s, q, dh)
        customers = len({x.customer for x in r.ships}) or 1
        x = {"stop_time_min": v, "load_time_lm": v * 60}.get(key, r.hub.eup_day / customers)
        ok = r.x_max is not None
        rows.append({"v": v, "x": x, "hub": r.hub.per_eup if ok else None, "road": r.road.per_eup, "feasible": ok})
    return rows
