"""Export model results for the Lovable website (results only, no raw CST data sheets).

Scopes: District 4, District 7, all of Zürich. Output: data/web/results.json

    PYTHONPATH=. python scripts/export_web.py
"""
from __future__ import annotations

import json
from pathlib import Path

from cst import __version__
from cst.location import evaluate_candidates
from cst.model import evaluate, fmt_h
from cst.chains import road_view
from cst.demand import SHIPPER_LABELS
from cst.model import vehicle_spec
from cst.roadnet import road_network
from cst.routing import shipment_groups, solve_hub_routes, solve_vrptw
from itertools import product

from cst.geo import district_boundary
from pitch.analysis import PACKAGE, apply_policy
from scripts.check_routing import routed_cost
from pitch.analysis import (ZURICH_DISTRICTS, best_dh, elasticities, kpis, package, per_district, policy, retail, run,
                            scale_params, setup, start_curve, switches, volume_curve)

SCOPES = {"kreis4": ("Kreis 4", (4,)), "kreis7": ("Kreis 7", (7,)), "zuerich": ("Ganz Zürich", ZURICH_DISTRICTS)}


def r2(v):
    return None if v is None else round(float(v), 2)


def blocks(chain):
    return [{"label": b.label, "window": b.window, "vehicles": b.vehicles, "tours": b.tours, "stops": b.n_stops,
             "eup": r2(b.eup), "km": r2(b.km), "start": fmt_h(b.t_dep), "end": fmt_h(b.t_end)} for b in chain.blocks]


def hubs(s, p):
    rows = []
    for c in evaluate_candidates(p, s.cst, s.ch):
        if not c.feasible:
            continue
        r = evaluate(p, s.cst, s.ch, c.loc)
        rows.append({"name": c.loc.name, "inner_city": c.loc.kind == "inner_city", "in_ring": c.in_ring,
                     "lat": c.loc.lat, "lon": c.loc.lon, "cst": r2(r.hub.per_eup), "x_max": r2(r.x_max),
                     "ev_km_day": r2(r.hub.city_vehicle_km_day)})
    return sorted(rows, key=lambda d: d["cst"])


def thin(line, step=4):
    """Keep every step-th point of a road geometry (plus the last) to keep the file small."""
    pts = line[::step] + ([line[-1]] if (len(line) - 1) % step else [])
    return [[round(a, 5), round(b, 5)] for a, b in pts]


SOLUTION_LIMIT = 200  # fixed number of OR-Tools solutions: the same input always gives the same tours


def tours(s, p, r, cst_step: int = 3):
    """Optimised tours (OR-Tools VRPTW, OSRM roads) for both chains: stop order, times, km, road geometry."""
    hub_groups = shipment_groups(r.ships, bundled=p["bundling"])
    road_groups = shipment_groups(r.ships, bundled=False)
    budget = 300.0  # safety net only; SOLUTION_LIMIT ends the search
    hub_res = solve_hub_routes(p, r.dh, hub_groups, (vehicle_spec(p["lm_vehicle"], p),), budget,
                               earliest_load_h=r.hub.extra["earliest_load_h"], transfers=r.transfers,
                               solution_limit=SOLUTION_LIMIT)
    rp = road_view(p)
    road_res = {label: solve_vrptw((s.ch.lat, s.ch.lon), stops, (vehicle_spec(p["road_vehicle"], rp),), rp,
                                   depot_detour=p["road_detour"], depot_speed=p["v_motorway"] / p["congestion_factor"],
                                   earliest_dep=r.road.extra["earliest_load_h"], load_h=p["load_time_road"],
                                   time_limit_s=budget, solution_limit=SOLUTION_LIMIT)
                for label, stops in road_groups.items()}
    net = road_network()
    out = []
    for chain, depot, results in (("cst", r.dh, hub_res), ("road", s.ch, road_res)):
        for label, rr in results.items():
            group = f"Versender {label}" if label in SHIPPER_LABELS else "gebündelt"
            for i, route in enumerate(rr.routes, start=1):
                pts = [(depot.lat, depot.lon)] + [(rr.stops[k].lat, rr.stops[k].lon) for k in route.stops] + [
                    (depot.lat, depot.lon)]
                out.append({
                    "chain": chain, "group": group, "tour": i, "start": fmt_h(route.start_h), "end": fmt_h(route.end_h),
                    "km": r2(route.km), "hours": r2(route.hours), "eup": r2(route.eup),
                    "stops": [{"name": rr.stops[k].name, "lat": round(rr.stops[k].lat, 5),
                               "lon": round(rr.stops[k].lon, 5), "eup": r2(rr.stops[k].eup),
                               "window": rr.stops[k].window,
                               "arrival": fmt_h(route.arrivals_h[j]) if j < len(route.arrivals_h) else None}
                              for j, k in enumerate(route.stops)],
                    "path": [pt for line, _ in net.geometry(pts) for pt in thin(line, cst_step if chain == "cst" else 30)],
                })
    return out


def levers(s, p, dh):
    """Margin for every combination of the city's levers (checkbox builder on the website)."""
    out = []
    for flags in product((False, True), repeat=len(PACKAGE)):
        q = dict(p)
        for on, (_, change) in zip(flags, PACKAGE):
            if on:
                q = apply_policy(q, change)
        r = run(s, q, dh)
        out.append({"on": [i for i, f in enumerate(flags) if f], "x_max": r2(r.x_max), "road": r2(r.road.per_eup),
                    "cst": r2(r.hub.per_eup)})
    return {"labels": [label.lstrip("+ ").strip() for label, _ in PACKAGE], "combos": out}


def routed(s, p, r):
    """Both chains priced with OR-Tools tours (scripts/check_routing.py): the optimised-truck view of Margin."""
    hub = solve_hub_routes(p, r.dh, shipment_groups(r.ships, bundled=p["bundling"]), (vehicle_spec(p["lm_vehicle"], p),),
                           300, earliest_load_h=r.hub.extra["earliest_load_h"], transfers=r.transfers,
                           solution_limit=SOLUTION_LIMIT)
    rp = road_view(p)
    road = {k: solve_vrptw((s.ch.lat, s.ch.lon), st, (vehicle_spec(p["road_vehicle"], rp),), rp,
                           depot_detour=p["road_detour"], depot_speed=p["v_motorway"] / p["congestion_factor"],
                           earliest_dep=r.road.extra["earliest_load_h"], load_h=p["load_time_road"], time_limit_s=300,
                           solution_limit=SOLUTION_LIMIT)
            for k, st in shipment_groups(r.ships, bundled=False).items()}
    h = routed_cost(hub, r.hub, p, s.cst) / r.hub.eup_day
    rd = routed_cost(road, r.road, p, s.cst) / r.road.eup_day
    return {"road": r2(rd), "cst": r2(h), "x_max": r2(rd - h),
            "road_tours": sum(x.tours for x in road.values()), "cst_tours": sum(x.tours for x in hub.values())}


def outline(d: int, keep: int = 120):
    b = district_boundary(d)
    rings = b if isinstance(b[0][0], (list, tuple)) else [b]
    out = []
    for ring in rings:
        step = max(1, len(ring) // keep)
        pts = list(ring[::step]) + [ring[-1]]
        out.append([[round(a, 5), round(c, 5)] for a, c in pts])
    return out


def scope(s, districts):
    p = scale_params(s, districts)
    dh = best_dh(s, p)
    r = run(s, p, dh)
    k = kpis(s, p, r)
    heavy = [b for b in r.road.blocks if "Lieferwagen" not in b.label]
    out = {
        "hub": {"name": dh.name, "lat": dh.lat, "lon": dh.lon},
        "kpi": {key: (r2(v) if isinstance(v, (int, float)) else v) for key, v in k.items()
                if not key.endswith("_items") and key != "dh"},
        "cost_items": {"road": {n: r2(v) for n, v in k["road_items"].items()},
                       "cst": {n: r2(v) for n, v in k["hub_items"].items()}},
        "day": {"road": blocks(r.road), "cst": blocks(r.hub),
                "funicular": {"start": fmt_h(r.hub.extra["t_funicular_dep"]),
                              "end": fmt_h(r.hub.extra["t_funicular_arr"]),
                              "containers": r.hub.extra["containers"], "km": r2(r.hub.extra["L_main_km"])},
                "hub_staff_fte": r2(r.hub.extra["fte"])},
        "benefit": {"heavy_trips": sum(b.tours for b in heavy),
                    "heavy_trips_early": sum(b.tours for b in heavy if b.window == "early"),
                    "heavy_km": r2(sum(b.km for b in heavy)),
                    "area_km_road": r2(sum(b.km_local for b in heavy)),
                    "area_km_cst": r2(sum(b.km_local for b in r.hub.blocks)),
                    "co2_kg_road": r2(r.road.co2_kg_day), "co2_kg_cst": r2(r.hub.co2_kg_day),
                    "operating_days": p["operating_days"]},
        "customers": [] if len(districts) > 1 else [
            {"lat": round(x.lat, 5), "lon": round(x.lon, 5), "segment": x.segment, "eup": r2(x.eup), "window": x.window}
            for x in r.ships],
        "hubs": hubs(s, p),
        "policy": [{k_: (r2(v) if isinstance(v, float) else v) for k_, v in row.items()} for row in policy(s, p, dh)],
        "package": [{"label": row["label"], "x": r2(row["x"])} for row in package(s, p, dh)],
        "switches": [{"label": row["label"], "x": r2(row["x"])} for row in switches(s, p, dh)],
        "elasticities": [{"label": row["label"], "low": r2(row["low"]), "high": r2(row["high"])}
                         for row in elasticities(s, p, dh)],
        "volume": [{k_: r2(v) for k_, v in row.items()} for row in volume_curve(s, districts)],
        "start_time": [{"t": fmt_h(row["t"]), "x_max": r2(row["x_max"])} for row in start_curve(s, p, dh)],
        "depots": {"cst": {"name": dh.name, "lat": dh.lat, "lon": dh.lon},
                   "road": {"name": s.ch.name, "lat": s.ch.lat, "lon": s.ch.lon}},
        "tours": tours(s, p, r, cst_step=10 if len(districts) > 1 else 3),
        "levers": levers(s, p, dh),
        "routed": routed(s, p, r),
    }
    return out


def main() -> Path:
    s = setup()
    data = {"version": __version__, "scopes": {}}
    for key, (label, districts) in SCOPES.items():
        data["scopes"][key] = {"label": label, **scope(s, districts)}
        print(key, data["scopes"][key]["kpi"]["x_max"])
    data["districts"] = [{"district": row["district"], "x_max": r2(row["x_max"]), "eup_day": r2(row["eup_day"]),
                          "road": r2(row["road"]), "cst": r2(row["hub"]), "outline": outline(row["district"])}
                         for row in per_district(s)]
    g = retail(s)
    data["retail"] = {"stores": g["stores"], "eup_day": r2(g["eup_day"]), "road": r2(g["road"]), "cst": r2(g["hub"]),
                      "x_max": r2(g["x_max"]), "budget_day": r2(g["budget_day"]),
                      "co2_kg_road": r2(g["road_co2"]), "co2_kg_cst": r2(g["hub_co2"]),
                      "tours_road": g["road_tours"], "tours_cst": g["hub_tours"],
                      "limits": [{"max_area_m2": row["limit"], "hubs": row["hubs"], "x_max": r2(row["x_max"])}
                                 for row in g["limits"]],
                      "hub_points": [{"lon": lon, "lat": lat, "name": n, "eup": r2(e)} for lon, lat, n, e in g["hub_points"]]}
    out = Path("data/web/results.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    print(out, out.stat().st_size, "bytes")
    return out


if __name__ == "__main__":
    main()
