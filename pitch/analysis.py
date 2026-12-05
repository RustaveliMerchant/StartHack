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
SCALES = {"Kreis 4": (4,), "Ganz Zürich": ZURICH_DISTRICTS}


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
    """X max as the participation of restaurants and shops grows (same area)."""
    p0 = scale_params(s, districts)
    dh = best_dh(s, p0)
    rows = []
    for share in shares:
        p = dict(p0, share_restaurants=share, share_grocers=share)
        r = run(s, p, dh)
        rows.append({"share": share, "eup_day": r.hub.eup_day, "x_max": r.x_max,
                     "road": r.road.per_eup, "hub": r.hub.per_eup})
    return rows


