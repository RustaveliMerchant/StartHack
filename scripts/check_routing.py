"""Check the analytical tour model against OR-Tools tours (both chains, same customers and settings).

Per scope: calibrated k for the CST tours, and both chains priced with OR-Tools tours instead of the
analytical formula (hub overhead and handling from the analytical model, as in the app's tours tab).

    PYTHONPATH=. python scripts/check_routing.py
"""
from __future__ import annotations

from cst.chains import road_view
from cst.geo import delivery_area_km2
from cst.model import vehicle_spec
from cst.routing import calibrate_k, shipment_groups, solve_hub_routes, solve_vrptw
from pitch.analysis import ZURICH_DISTRICTS, best_dh, run, scale_params, setup

SOLUTION_LIMIT = 200
SCOPES = {"Kreis 4": (4,), "Kreis 7": (7,), "Ganz Zürich": ZURICH_DISTRICTS}


def routed_cost(results, analytic, p, cst) -> float:
    """Same rule as routed_chain_cost in app.py: tours at their own rates plus the analytical hub overhead."""
    cost = sum(v for k, v in analytic.items.items()
               if k.startswith(("DH:", "KH:", "Off-Hours-Zuschlag ")) or k == "Hubfläche")
    for rr in results.values():
        for route in rr.routes:
            veh = vehicle_spec(route.vehicle, p)
            surcharge = 0.0
            if p["cost_basis"] == "market" and veh.key != "cargo_bike":
                surcharge += cst.congestion_surcharge
            if veh.diesel and (p["cost_basis"] == "market" or p["fuel_correction"]):
                surcharge += cst.fuel_surcharge
            cost += route.cost * (1 + surcharge)
    return cost


def main() -> None:
    s = setup()
    for name, districts in SCOPES.items():
        p = scale_params(s, districts)
        dh = best_dh(s, p)
        r = run(s, p, dh)
        hub = solve_hub_routes(p, dh, shipment_groups(r.ships, bundled=p["bundling"]),
                               (vehicle_spec(p["lm_vehicle"], p),), 300, earliest_load_h=r.hub.extra["earliest_load_h"],
                               transfers=r.transfers, solution_limit=SOLUTION_LIMIT)
        rp = road_view(p)
        road = {k: solve_vrptw((s.ch.lat, s.ch.lon), st, (vehicle_spec(p["road_vehicle"], rp),), rp,
                               depot_detour=p["road_detour"], depot_speed=p["v_motorway"] / p["congestion_factor"],
                               earliest_dep=r.road.extra["earliest_load_h"], load_h=p["load_time_road"],
                               time_limit_s=300, solution_limit=SOLUTION_LIMIT)
                for k, st in shipment_groups(r.ships, bundled=False).items()}
        unserved = sum(len(x.unserved) for x in [*hub.values(), *road.values()])
        k = calibrate_k(p, r.ships, hub, area_km2=delivery_area_km2(districts))
        h = routed_cost(hub, r.hub, p, s.cst) / r.hub.eup_day
        rd = routed_cost(road, r.road, p, s.cst) / r.road.eup_day
        print(f"{name:12} k {p['k_tsp']} -> fit {k if k is None else round(k, 3)} | unserved {unserved}")
        print(f"{'':12} tours  CST {r.hub.city_tours_day} -> {sum(x.tours for x in hub.values())}"
              f" | LKW {r.road.city_tours_day} -> {sum(x.tours for x in road.values())}")
        print(f"{'':12} CHF/EUP CST {r.hub.per_eup:.2f} -> {h:.2f} | LKW {r.road.per_eup:.2f} -> {rd:.2f}"
              f" | Margin {r.x_max:.2f} -> {rd - h:.2f}")


if __name__ == "__main__":
    main()
