"""Capacity- and time-constrained vehicle routing for one depot."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .cst_data import CSTData
from .demand import Shipment, build_shipments, merge_by_customer
from .geo import EARTH_R_KM, kreis4_area_km2
from .model import Location, VehicleSpec, offhours_share, vehicle_spec, window_bounds
from .params import ROUTING_PARAMS, build_params, defaults


# Settings read by solve_vrptw, apart from its explicit keyword arguments.
SOLVER_PARAMS = (
    "city_detour", "stop_time_min", "unload_min_per_t", "ops_start", "early_end",
    "morning_end", "day_end", "night_ban_end", "max_shift_h", "offhours",
)
SECONDS_PER_HOUR = 3600
DAY_SECONDS = 24 * SECONDS_PER_HOUR
EUP_SCALE = 10_000
KG_SCALE = 1_000


@dataclass
class Route:
    stops: list[int]                     # indices into the stop list
    km: float
    hours: float
    start_h: float
    end_h: float
    eup: float
    kg: float
    cost: float
    vehicle: str = ""
    arrivals_h: list[float] = field(default_factory=list)


@dataclass
class RoutingResult:
    routes: list[Route] = field(default_factory=list)
    unserved: list[int] = field(default_factory=list)
    status: str = ""
    km: float = 0.0
    hours: float = 0.0
    cost: float = 0.0
    local_km: float = 0.0
    stops: list[Shipment] = field(default_factory=list)
    solver_status: str = ""

    @property
    def tours(self) -> int:
        return len(self.routes)


def split_stops(stops: list[Shipment], veh: VehicleSpec | tuple[VehicleSpec, ...]) -> list[Shipment]:
    """Split only loads that cannot fit any one available vehicle."""
    fleet = (veh,) if isinstance(veh, VehicleSpec) else veh
    out = []
    for stop in stops:
        load_ratio = min(max(stop.eup / v.cap_eup, stop.kg / v.cap_kg) for v in fleet)
        parts = max(1, math.ceil(load_ratio - 1e-9))
        if parts == 1:
            out.append(stop)
        else:
            out.extend(
                Shipment(stop.customer, stop.name, stop.lat, stop.lon, stop.segment, stop.shipper,
                         stop.eup / parts, stop.kg / parts, stop.window)
                for _ in range(parts)
            )
    return out


def _distance_matrix(depot: tuple[float, float], stops: list[Shipment],
                     depot_detour: float, city_detour: float) -> np.ndarray:
    """Pairwise haversine distances in km, with independent depot and city factors."""
    lat, lon = np.radians([depot] + [(s.lat, s.lon) for s in stops]).T
    d_lat = lat[:, None] - lat
    d_lon = lon[:, None] - lon
    a = np.sin(d_lat / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat) * np.sin(d_lon / 2) ** 2
    km = 2 * EARTH_R_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    km[1:, 1:] *= city_detour
    km[0, :] *= depot_detour
    km[:, 0] *= depot_detour
    return km


def _solver_status(code: int) -> str:
    status_enum = getattr(routing_enums_pb2, "RoutingSearchStatus", None)
    if status_enum is not None:
        return status_enum.Value.Name(code)
    # OR-Tools 9.10 exposes the same statuses on RoutingModel.
    return next((name for name, value in vars(pywrapcp.RoutingModel).items()
                 if name.startswith("ROUTING_") and value == code), str(code))


def solve_vrptw(depot: tuple[float, float], stops: list[Shipment],
                veh: VehicleSpec | tuple[VehicleSpec, ...], p: dict,
                *, depot_detour: float, depot_speed: float | None, earliest_dep: float, load_h: float,
                time_limit_s: float = 8, max_tours: int | None = None) -> RoutingResult:
    """Plan tours with hard service-start windows and type-specific times and costs.

    Each solver vehicle represents one possible tour. With no depot speed
    override, depot legs use the speed of the assigned vehicle type.
    """
    res = RoutingResult(status="leer")
    if not stops:
        return res

    fleet = (veh,) if isinstance(veh, VehicleSpec) else veh
    if not fleet:
        res.stops = list(stops)
        res.unserved = list(range(len(stops)))
        res.status = "keine Fahrzeuge"
        return res

    res.stops = stops = split_stops(stops, fleet)
    n = len(stops)
    res.unserved = list(range(n))
    if max_tours == 0:
        res.status = "keine Touren verfügbar"
        return res

    km = _distance_matrix(depot, stops, depot_detour, p["city_detour"])
    service = np.array([0] + [
        math.ceil((p["stop_time_min"] + stop.kg / 1000 * p["unload_min_per_t"]) * 60 - 1e-9)
        for stop in stops
    ])
    load_seconds = math.ceil(load_h * SECONDS_PER_HOUR - 1e-9)
    shift_seconds = math.floor(p["max_shift_h"] * SECONDS_PER_HOUR) - load_seconds
    departures = [
        math.ceil(max(earliest_dep + load_h, p["night_ban_end"] if v.heavy else 0)
                  * SECONDS_PER_HOUR - 1e-9)
        for v in fleet
    ]
    if shift_seconds < 0 or min(departures) > DAY_SECONDS:
        res.status = "keine Abfahrt möglich"
        return res

    eup_dem = [0] + [math.ceil(s.eup * EUP_SCALE - 1e-9) for s in stops]
    kg_dem = [0] + [math.ceil(s.kg * KG_SCALE - 1e-9) for s in stops]
    eup_caps = [math.floor(v.cap_eup * EUP_SCALE + 1e-9) for v in fleet]
    kg_caps = [math.floor(v.cap_kg * KG_SCALE + 1e-9) for v in fleet]

    # One tour per eligible load is enough even if no two stops can share a tour.
    slot_types = []
    for t, (eup_cap, kg_cap) in enumerate(zip(eup_caps, kg_caps)):
        if departures[t] <= DAY_SECONDS:
            eligible = sum(eup <= eup_cap and kg <= kg_cap for eup, kg in zip(eup_dem[1:], kg_dem[1:]))
            slots = eligible if max_tours is None else min(eligible, max_tours)
            slot_types.extend([t] * slots)
    if not slot_types:
        res.status = "keine Abfahrt möglich"
        return res

    mgr = pywrapcp.RoutingIndexManager(n + 1, len(slot_types), 0)
    routing = pywrapcp.RoutingModel(mgr)
    if max_tours is not None:
        routing.SetMaximumNumberOfActiveVehicles(max_tours)

    # Micro-CHF keeps integer cost coefficients precise for short arcs.
    time_callbacks, cost_callbacks, hourly_cost = [], [], []
    for v in fleet:
        speed = depot_speed if depot_speed is not None else v.v_city
        seconds = km * SECONDS_PER_HOUR / v.v_city
        seconds[0, :] = km[0, :] * SECONDS_PER_HOUR / speed
        seconds[:, 0] = km[:, 0] * SECONDS_PER_HOUR / speed
        transit = np.ceil(seconds - 1e-9).astype(np.int64) + service[:, None]
        time_callbacks.append(routing.RegisterTransitMatrix(transit.tolist()))
        arc_cost = np.rint(km * v.var * 1_000_000).astype(np.int64)
        cost_callbacks.append(routing.RegisterTransitMatrix(arc_cost.tolist()))
        hourly_cost.append(round(v.fix * 1_000_000 / SECONDS_PER_HOUR))

    routing.AddDimensionWithVehicleTransits(
        [time_callbacks[t] for t in slot_types], DAY_SECONDS, DAY_SECONDS, False, "Time",
    )
    tdim = routing.GetDimensionOrDie("Time")
    for slot, t in enumerate(slot_types):
        routing.SetArcCostEvaluatorOfVehicle(cost_callbacks[t], slot)
        routing.SetFixedCostOfVehicle(load_seconds * hourly_cost[t], slot)
        tdim.SetSpanCostCoefficientForVehicle(hourly_cost[t], slot)
        start = tdim.CumulVar(routing.Start(slot))
        end = tdim.CumulVar(routing.End(slot))
        start.SetMin(departures[t])
        routing.solver().Add(end - start <= shift_seconds)
        routing.AddVariableMaximizedByFinalizer(start)
        routing.AddVariableMinimizedByFinalizer(end)

    eup_cb = routing.RegisterUnaryTransitVector(eup_dem)
    kg_cb = routing.RegisterUnaryTransitVector(kg_dem)
    routing.AddDimensionWithVehicleCapacity(eup_cb, 0, [eup_caps[t] for t in slot_types], True, "EUP")
    routing.AddDimensionWithVehicleCapacity(kg_cb, 0, [kg_caps[t] for t in slot_types], True, "KG")

    # Dropping one stop costs more than any complete plan within the horizon.
    max_arc_cost = max(v.var for v in fleet) * float(km.max())
    max_time_cost = 24 * max(v.fix for v in fleet)
    drop_penalty = math.ceil(n * (2 * max_arc_cost + max_time_cost) * 1_000_000) + 1
    for node, stop in enumerate(stops, start=1):
        a, b = window_bounds(stop.window, p)
        lo = max(0, math.ceil(a * SECONDS_PER_HOUR - 1e-9))
        hi = min(DAY_SECONDS, math.floor(b * SECONDS_PER_HOUR + 1e-9))
        index = mgr.NodeToIndex(node)
        routing.AddDisjunction([index], drop_penalty)
        if lo > hi:
            # Empty intersection with the planning day: keep the load in the
            # result for reporting and deactivate the corresponding node.
            routing.ActiveVar(index).SetValue(0)
        else:
            tdim.CumulVar(index).SetRange(lo, hi)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(max(1, round(time_limit_s * 1000)))
    solution = routing.SolveWithParameters(params)
    res.solver_status = _solver_status(routing.status())
    if solution is None:
        res.status = "keine Lösung"
        return res

    served = set()
    for slot, t in enumerate(slot_types):
        index = routing.Start(slot)
        if not routing.IsVehicleUsed(solution, slot):
            continue
        v = fleet[t]
        start_h = (solution.Value(tdim.CumulVar(index)) - load_seconds) / SECONDS_PER_HOUR
        seq, arrivals = [], []
        while not routing.IsEnd(index):
            index = solution.Value(routing.NextVar(index))
            if not routing.IsEnd(index):
                seq.append(mgr.IndexToNode(index) - 1)
                arrivals.append(solution.Value(tdim.CumulVar(index)) / SECONDS_PER_HOUR)
        end_h = solution.Value(tdim.CumulVar(index)) / SECONDS_PER_HOUR
        hours = end_h - start_h
        hours_rate = v.fix * (1 + p["offhours"] / 100 * offhours_share(start_h, end_h, p))
        local_km = sum(float(km[a + 1, b + 1]) for a, b in zip(seq, seq[1:]))
        tour_km = float(km[0, seq[0] + 1] + km[seq[-1] + 1, 0]) + local_km
        res.routes.append(Route(
            seq, tour_km, hours, start_h, end_h, sum(stops[k].eup for k in seq),
            sum(stops[k].kg for k in seq), tour_km * v.var + hours * hours_rate, v.key, arrivals,
        ))
        served.update(seq)
        res.local_km += local_km

    res.unserved = [k for k in range(n) if k not in served]
    res.status = "teilweise bedient" if res.unserved else "ok"
    if not served:
        res.status = "keine Stopps bedient"
    res.km = sum(r.km for r in res.routes)
    res.hours = sum(r.hours for r in res.routes)
    res.cost = sum(r.cost for r in res.routes)
    return res


def shipment_groups(ships: list[Shipment], *, bundled: bool) -> dict[str, list[Shipment]]:
    if bundled:
        return {"gebündelt": merge_by_customer(ships)} if ships else {}
    groups: dict[str, list[Shipment]] = {}
    for ship in ships:
        groups.setdefault(ship.shipper, []).append(ship)
    return dict(sorted(groups.items()))


def solve_hub_routes(p: dict, dh: Location, groups: dict[str, list[Shipment]],
                     fleet: tuple[VehicleSpec, ...], time_limit_s: float, *, solve=solve_vrptw
                     ) -> dict[str, RoutingResult]:
    return {
        label: solve((dh.lat, dh.lon), stops, fleet, p, depot_detour=p["city_detour"], depot_speed=None,
                     earliest_dep=p["ops_start"], load_h=p["load_time_lm"], time_limit_s=time_limit_s)
        for label, stops in groups.items()
    }


def calibrate_k(p: dict, cst: CSTData | None, dh: Location, *, ships: list[Shipment] | None = None,
                results: dict[str, RoutingResult] | None = None, area_km2: float | None = None,
                time_limit_s: float | None = None) -> float | None:
    """Fit the analytical k to total customer-to-customer km of complete hub tours.

    The analytical model applies sqrt(n*A) once per window in each dispatch
    group. Count the same stops, before any splits needed for vehicle capacity.
    Precomputed results must cover the supplied scenario's hub dispatch groups.
    """
    if ships is None or results is None:
        if cst is not None:
            p = defaults(build_params(cst)) | p
    if ships is None:
        ships = build_shipments(p)
    groups = shipment_groups(ships, bundled=p["bundling"])
    if not groups:
        return None
    if results is None:
        limit = time_limit_s if time_limit_s is not None else p.get(
            "routing_time_limit_s", ROUTING_PARAMS["routing_time_limit_s"].default,
        )
        results = solve_hub_routes(p, dh, groups, (vehicle_spec(p["lm_vehicle"], p),), limit / len(groups))
    if results.keys() != groups.keys() or any(not r.routes or r.unserved for r in results.values()):
        return None

    area = kreis4_area_km2() if area_km2 is None else area_km2
    denom = p["city_detour"] * sum(
        math.sqrt(n * area) for group in groups.values() for n in Counter(s.window for s in group).values()
    )
    if denom <= 0 or all(len(route.stops) < 2 for r in results.values() for route in r.routes):
        return None
    return sum(r.local_km for r in results.values()) / denom


def vehicles_needed(routes: list[Route]) -> int:
    """Chain nonoverlapping tours, with a separate pool for each vehicle type."""
    ends_by_type: dict[str, list[float]] = {}
    for route in sorted(routes, key=lambda r: r.start_h):
        ends = ends_by_type.setdefault(route.vehicle, [])
        for i, end in enumerate(ends):
            if end <= route.start_h:
                ends[i] = route.end_h
                break
        else:
            ends.append(route.end_h)
    return sum(len(ends) for ends in ends_by_type.values())
