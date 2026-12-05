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
    }
    return out


def main() -> Path:
    s = setup()
    data = {"version": __version__, "scopes": {}}
    for key, (label, districts) in SCOPES.items():
        data["scopes"][key] = {"label": label, **scope(s, districts)}
        print(key, data["scopes"][key]["kpi"]["x_max"])
    data["districts"] = [{"district": row["district"], "x_max": r2(row["x_max"]), "eup_day": r2(row["eup_day"]),
                          "road": r2(row["road"]), "cst": r2(row["hub"])} for row in per_district(s)]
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
