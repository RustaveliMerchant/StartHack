"""Capacity- and time-constrained vehicle routing for one depot."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .cooling import Cooling
from .demand import Shipment, merge_by_customer
from .geo import kreis4_area_km2
from .model import Location, VehicleSpec, offhours_share, window_bounds
from .roadnet import road_matrix

if TYPE_CHECKING:
    from .transfers import Transfer


# Settings read by solve_vrptw, apart from its explicit keyword arguments.
SOLVER_PARAMS = (
    "city_detour", "stop_time_min", "unload_min_per_t", "early_start", "early_end",
    "morning_end", "day_end", "night_ban_end", "max_shift_h", "offhours",
)
# Read only for depot legs on the road (when depot_speed is given).
ROAD_SOLVER_PARAMS = ("congestion_factor",)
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
    matrix_source: str = ""
    transfer_stops: dict[str, tuple[int, int]] = field(default_factory=dict)
    incompatible_transfer_windows: set[str] = field(default_factory=set)

    @property
    def tours(self) -> int:
        return len(self.routes)

    @property
    def unserved_transfers(self) -> set[str]:
        missing = set(self.unserved)
        return {key for key, (pickup, delivery) in self.transfer_stops.items()
                if pickup in missing or delivery in missing}


def split_stops(stops: list[Shipment], veh: VehicleSpec | tuple[VehicleSpec, ...],
                cooling: Cooling = Cooling()) -> list[Shipment]:
    """Split only loads that cannot fit any one available vehicle."""
    fleet = (veh,) if isinstance(veh, VehicleSpec) else veh
    out = []
    for stop in stops:
        load_ratio = min(cooling.load_ratio(stop.eup, stop.kg, stop.chilled_eup, stop.chilled_kg,
                                            v.cap_eup, v.cap_kg) for v in fleet)
        parts = max(1, math.ceil(load_ratio - 1e-9))
        if parts == 1:
            out.append(stop)
        else:
            out.extend(
                replace(stop, eup=stop.eup / parts, kg=stop.kg / parts,
                        chilled_eup=stop.chilled_eup / parts, chilled_kg=stop.chilled_kg / parts)
                for _ in range(parts)
            )
    return out


def _solver_status(code: int) -> str:
    status_enum = getattr(routing_enums_pb2, "RoutingSearchStatus", None)
    if status_enum is not None:
        return status_enum.Value.Name(code)
    # OR-Tools 9.10 exposes the same statuses on RoutingModel.
    return next((name for name, value in vars(pywrapcp.RoutingModel).items()
                 if name.startswith("ROUTING_") and value == code), str(code))


def _add_load_dimension(routing, mgr, name, amounts, capacities, n_deliveries, has_transfers):
    if not has_transfers:
        callback = routing.RegisterUnaryTransitVector(amounts)
        routing.AddDimensionWithVehicleCapacity(callback, 0, capacities, True, name)
        return

    # Track actual onboard freight: outbound orders unload, transfer pickups add
    # freight, and transfer deliveries unload. Each truck starts with just its
    # assigned outbound orders, as determined by the second dimension.
    outbound = amounts[:n_deliveries + 1] + [0] * (len(amounts) - n_deliveries - 1)
    outbound_cb = routing.RegisterUnaryTransitVector(outbound)
    routing.AddDimensionWithVehicleCapacity(outbound_cb, 0, capacities, True, name + "Outbound")
    signed = [-amount for amount in outbound[:n_deliveries + 1]]
    for pickup, delivery in zip(amounts[n_deliveries + 1::2], amounts[n_deliveries + 2::2]):
        signed.extend((pickup, -delivery))
    load_cb = routing.RegisterUnaryTransitVector(signed)
    routing.AddDimensionWithVehicleCapacity(load_cb, 0, capacities, False, name)
    load = routing.GetDimensionOrDie(name)
    loaded_at_depot = routing.GetDimensionOrDie(name + "Outbound")
    for slot in range(mgr.GetNumberOfVehicles()):
        routing.solver().Add(load.CumulVar(routing.Start(slot)) == loaded_at_depot.CumulVar(routing.End(slot)))


def solve_vrptw(depot: tuple[float, float], stops: list[Shipment],
                veh: VehicleSpec | tuple[VehicleSpec, ...], p: dict,
                *, depot_detour: float, depot_speed: float | None, earliest_dep: float, load_h: float,
                time_limit_s: float = 8, max_tours: int | None = None,
                transfers: tuple[Transfer, ...] = (), cooling: Cooling = Cooling(),
                solution_limit: int | None = None) -> RoutingResult:
    """Plan tours with hard service-start windows and type-specific times and costs.

    Each solver vehicle represents one possible tour. Cargo bikes and legs
    with missing OSRM travel times use the configured vehicle speed.
    """
    res = RoutingResult(status="leer")
    if not stops and not transfers:
        return res

    fleet = (veh,) if isinstance(veh, VehicleSpec) else veh
    stops = cooling.prepare(stops)
    stops = split_stops(stops, fleet, cooling) if fleet else list(stops)
    chilled_only = [False] * len(fleet)
    if cooling.mode == "separate":
        chilled_only += [True] * len(fleet)
        fleet = fleet + fleet
    n_deliveries = len(stops)
    depot_returns = []
    for transfer in transfers:
        pickup = len(stops)
        res.transfer_stops[transfer.key] = (pickup, pickup + 1)
        stops.extend((transfer.pickup, transfer.delivery))
        if transfer.returns_to_depot:
            depot_returns.append(pickup + 2)  # routing node index, including the depot
    res.stops = stops
    n = len(stops)
    res.unserved = list(range(n))
    if not fleet:
        res.status = "keine Fahrzeuge"
        return res
    if max_tours == 0:
        res.status = "keine Touren verfügbar"
        return res

    depot_nodes = [0, *depot_returns]
    service = np.array([0] + [
        math.ceil((stop.eup * p["handling_min_per_eup"] if node in depot_returns
                   else p["stop_time_min"] + stop.kg / 1000 * p["unload_min_per_t"]) * 60 - 1e-9)
        for node, stop in enumerate(stops, 1)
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

    temperature_loads = []
    if cooling.mode in ("separate", "chamber"):
        fractions = [cooling.fractions(cold) for cold in chilled_only]
        for kind, idx, scale, unit in (("ColdEUP", 0, EUP_SCALE, "eup"),
                                       ("DryEUP", 1, EUP_SCALE, "eup"),
                                       ("ColdKG", 0, KG_SCALE, "kg"),
                                       ("DryKG", 1, KG_SCALE, "kg")):
            cold = [getattr(stop, f"chilled_{unit}") for stop in stops]
            loads = cold if idx == 0 else [getattr(s, unit) - c for s, c in zip(stops, cold)]
            amounts = [0] + [math.ceil(max(0, load) * scale - 1e-9) for load in loads]
            capacities = [math.floor(getattr(v, f"cap_{unit}") * f[idx] * scale + 1e-9)
                          for v, f in zip(fleet, fractions)]
            temperature_loads.append((kind, amounts, capacities))

    # One tour per eligible load is enough even if no two stops can share a tour.
    order_nodes = [*range(1, n_deliveries + 1), *range(n_deliveries + 1, n + 1, 2)]
    slot_types = []
    for t, (eup_cap, kg_cap) in enumerate(zip(eup_caps, kg_caps)):
        if departures[t] <= DAY_SECONDS:
            eligible = sum(
                eup_dem[node] <= eup_cap and kg_dem[node] <= kg_cap
                and all(load[node] <= caps[t] for _, load, caps in temperature_loads)
                for node in order_nodes
            )
            slots = eligible if max_tours is None else min(eligible, max_tours)
            slot_types.extend([t] * slots)
    if not slot_types:
        res.status = "keine Abfahrt möglich"
        return res

    points = [depot if node in depot_returns else (stop.lat, stop.lon)
              for node, stop in enumerate(stops, 1)]
    km, road_seconds = road_matrix(depot, points, depot_detour, p["city_detour"])
    # Return stops use the same depot detour fallback as the depot itself.
    km[depot_returns, :] = km[0, :]
    km[:, depot_returns] = km[:, [0]]
    measured = np.isfinite(road_seconds)
    if measured.all():
        res.matrix_source = "OSRM"
    elif measured[km > 0].any():
        res.matrix_source = "OSRM + Näherung"
    else:
        res.matrix_source = "Näherung"
    if depot_speed is not None:
        congestion = p.get("congestion_factor", 1.0)
        road_seconds[depot_nodes, :] *= congestion
        city_nodes = [node for node in range(1, n + 1) if node not in depot_returns]
        road_seconds[np.ix_(city_nodes, depot_nodes)] *= congestion

    mgr = pywrapcp.RoutingIndexManager(n + 1, len(slot_types), 0)
    routing = pywrapcp.RoutingModel(mgr)
    if max_tours is not None:
        routing.SetMaximumNumberOfActiveVehicles(max_tours)

    # Micro-CHF keeps integer cost coefficients precise for short arcs.
    time_callbacks, cost_callbacks, hourly_cost = [], [], []
    for v in fleet:
        speed = depot_speed if depot_speed is not None else v.v_city
        seconds = km * SECONDS_PER_HOUR / v.v_city
        if v.key != "cargo_bike":
            seconds[depot_nodes, :] = km[depot_nodes, :] * SECONDS_PER_HOUR / speed
            seconds[:, depot_nodes] = km[:, depot_nodes] * SECONDS_PER_HOUR / speed
            seconds = np.where(measured, road_seconds, seconds)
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
        tour_surcharge = round(cooling.tour_cost(chilled_only[t]) * 1_000_000)
        routing.SetFixedCostOfVehicle(load_seconds * hourly_cost[t] + tour_surcharge, slot)
        tdim.SetSpanCostCoefficientForVehicle(hourly_cost[t], slot)
        start = tdim.CumulVar(routing.Start(slot))
        end = tdim.CumulVar(routing.End(slot))
        start.SetMin(departures[t])
        routing.solver().Add(end - start <= shift_seconds)
        routing.AddVariableMaximizedByFinalizer(start)
        routing.AddVariableMinimizedByFinalizer(end)

    _add_load_dimension(routing, mgr, "EUP", eup_dem, [eup_caps[t] for t in slot_types],
                        n_deliveries, bool(transfers))
    _add_load_dimension(routing, mgr, "KG", kg_dem, [kg_caps[t] for t in slot_types],
                        n_deliveries, bool(transfers))

    for name, amounts, capacities in temperature_loads:
        _add_load_dimension(routing, mgr, name, amounts, [capacities[t] for t in slot_types],
                            n_deliveries, bool(transfers))

    # Dropping one stop costs more than any complete plan within the horizon.
    max_arc_cost = max(v.var for v in fleet) * float(km.max())
    max_time_cost = 24 * max(v.fix for v in fleet) + max(map(cooling.tour_cost, chilled_only))
    drop_penalty = math.ceil(n * (2 * max_arc_cost + max_time_cost) * 1_000_000) + 1
    dropoff_nodes = {delivery + 1 for _, delivery in res.transfer_stops.values()}
    windows = []
    for node, stop in enumerate(stops, start=1):
        a, b = window_bounds(stop.window, p)
        lo = max(0, math.ceil(a * SECONDS_PER_HOUR - 1e-9))
        hi = min(DAY_SECONDS, math.floor(b * SECONDS_PER_HOUR + 1e-9))
        windows.append((lo, hi))
        index = mgr.NodeToIndex(node)
        routing.AddDisjunction([index], 0 if node in dropoff_nodes else drop_penalty)
        if lo > hi:
            routing.ActiveVar(index).SetValue(0)
        else:
            tdim.CumulVar(index).SetRange(lo, hi)

    if transfers:
        solver = routing.solver()
        routing.AddConstantDimension(1, n + 1, True, "VisitOrder")
        order = routing.GetDimensionOrDie("VisitOrder")
        depot_dropoffs = [mgr.NodeToIndex(node) for node in depot_returns]
        end_indices = [routing.End(slot) for slot in range(len(slot_types))]
        for index in depot_dropoffs:
            # A return can be followed by other unloads at the depot or the end
            # of the tour. Include its own index for an unserved order.
            routing.NextVar(index).SetValues(depot_dropoffs + end_indices)
        for key, (pickup, delivery) in res.transfer_stops.items():
            a, b = mgr.NodeToIndex(pickup + 1), mgr.NodeToIndex(delivery + 1)
            routing.AddPickupAndDelivery(a, b)
            solver.Add(routing.VehicleVar(a) == routing.VehicleVar(b))
            solver.Add(order.CumulVar(a) + routing.ActiveVar(a) <= order.CumulVar(b))
            pickup_lo, pickup_hi = windows[pickup]
            delivery_lo, delivery_hi = windows[delivery]
            # The pickup must finish before the delivery can start, even at zero travel time.
            if (pickup_lo > pickup_hi or delivery_lo > delivery_hi
                    or pickup_lo + service[pickup + 1] > delivery_hi):
                res.incompatible_transfer_windows.add(key)
                routing.ActiveVar(a).SetValue(0)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(max(1, round(time_limit_s * 1000)))
    if solution_limit:  # reproducible: stop after a fixed number of solutions (time limit only as a safety net)
        params.solution_limit = solution_limit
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
        arcs = [(a + 1, b + 1) for a, b in zip(seq, seq[1:])]
        inner_km = sum(float(km[a, b]) for a, b in arcs)
        local_km = sum(float(km[a, b]) for a, b in arcs if a not in depot_nodes and b not in depot_nodes)
        tour_km = float(km[0, seq[0] + 1] + km[seq[-1] + 1, 0]) + inner_km
        outbound = [stops[k] for k in seq if k < n_deliveries]
        cooling_cost = cooling.tour_cost(chilled_only[t]) + sum(
            cooling.packaging_cost(stops[k]) for k in seq if k + 1 not in dropoff_nodes
        )
        res.routes.append(Route(
            seq, tour_km, hours, start_h, end_h, sum(s.eup for s in outbound),
            sum(s.kg for s in outbound), tour_km * v.var + hours * hours_rate + cooling_cost, v.key, arrivals,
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
                     fleet: tuple[VehicleSpec, ...], time_limit_s: float, *,
                     earliest_load_h: float | None = None, solve=solve_vrptw,
                     transfers: list[Transfer] | tuple[Transfer, ...] = (),
                     solution_limit: int | None = None,
                     ) -> dict[str, RoutingResult]:
    if earliest_load_h is None:
        earliest_load_h = p["ops_start"]
    results = {}
    for label, stops in groups.items():
        orders = tuple(t for t in transfers if p["bundling"] or t.pickup.shipper == label)
        kwargs = {"transfers": orders} if orders else {}
        if solution_limit:
            kwargs["solution_limit"] = solution_limit
        results[label] = solve((dh.lat, dh.lon), stops, fleet, p, depot_detour=p["city_detour"], depot_speed=None,
                               earliest_dep=earliest_load_h, load_h=p["load_time_lm"], time_limit_s=time_limit_s,
                               **kwargs)
    return results


def calibrate_k(p: dict, ships: list[Shipment], results: dict[str, RoutingResult], *,
                area_km2: float | None = None) -> float | None:
    """Fit the analytical k to total customer-to-customer km of complete hub tours.

    The analytical model applies sqrt(n*A) once per window in each dispatch
    group. Count the same stops, before any splits needed for vehicle capacity.
    The results must cover the hub dispatch groups of the supplied shipments.
    """
    groups = shipment_groups(ships, bundled=p["bundling"])
    if not groups:
        return None
    if results.keys() != groups.keys() or any(not r.routes or r.unserved or r.transfer_stops for r in results.values()):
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
