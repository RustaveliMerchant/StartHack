"""Vehicle routing with time windows and capacities (Google OR-Tools).

CVRPTW per depot:
* two capacity dimensions: EUP (×100 as integers) and kg
* hard time windows from the customer's window class
* service time = fixed stop time + unloading per tonne
* heavy vehicles (> 3.5 t) cannot leave before the end of the night driving ban
* each OR-Tools vehicle is one tour (a real vehicle may drive several tours in sequence)
* objective = variable CHF/km + fixed CHF/h (incl. driver), i.e. the CST cost rates
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from .demand import Shipment
from .geo import haversine_km
from .model import VehicleSpec, offhours_share, window_bounds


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


@dataclass
class RoutingResult:
    routes: list[Route] = field(default_factory=list)
    unserved: list[int] = field(default_factory=list)
    status: str = ""
    km: float = 0.0
    hours: float = 0.0
    cost: float = 0.0
    local_km: float = 0.0
    stops: list = field(default_factory=list)   # stop list the route indices refer to

    @property
    def tours(self) -> int:
        return len(self.routes)


def split_stops(stops: list[Shipment], veh: VehicleSpec) -> list[Shipment]:
    """Split deliveries larger than one vehicle load into several loads (split delivery)."""
    out: list[Shipment] = []
    for s in stops:
        parts = max(1, math.ceil(max(s.eup / veh.cap_eup, s.kg / veh.cap_kg) - 1e-9))
        for _ in range(parts):
            out.append(Shipment(s.customer, s.name, s.lat, s.lon, s.segment, s.shipper,
                                s.eup / parts, s.kg / parts, s.window))
    return out


def solve_vrptw(depot: tuple[float, float], stops: list[Shipment], veh: VehicleSpec, p: dict,
                *, depot_detour: float, depot_speed: float, earliest_dep: float, load_h: float,
                time_limit_s: int = 8, max_tours: int | None = None) -> RoutingResult:
    stops = split_stops(stops, veh)
    n = len(stops)
    res = RoutingResult()
    res.stops = stops
    if n == 0:
        res.status = "leer"
        return res
    pts = [depot] + [(s.lat, s.lon) for s in stops]
    N = n + 1
    # distances (m) and travel times (min)
    dist = [[0] * N for _ in range(N)]
    tmin = [[0] * N for _ in range(N)]
    for i in range(N):
        for j in range(N):
            if i == j:
                continue
            km_air = haversine_km(*pts[i], *pts[j])
            if i == 0 or j == 0:
                km = km_air * depot_detour
                minutes = km / depot_speed * 60
            else:
                km = km_air * p["city_detour"]
                minutes = km / veh.v_city * 60
            dist[i][j] = int(round(km * 1000))
            tmin[i][j] = int(math.ceil(minutes))
    service = [0] + [int(round(p["stop_time_min"] + s.kg / 1000 * p["unload_min_per_t"])) for s in stops]

    total_eup = sum(s.eup for s in stops)
    total_kg = sum(s.kg for s in stops)
    est = max(total_eup / veh.cap_eup, total_kg / veh.cap_kg)
    num_veh = max_tours or int(min(n, max(4, math.ceil(est) * 2 + 6)))

    mgr = pywrapcp.RoutingIndexManager(N, num_veh, 0)
    routing = pywrapcp.RoutingModel(mgr)

    var_cent_per_m = veh.var * 100 / 1000          # centi-CHF per metre
    fix_cent_per_min = veh.fix * 100 / 60          # centi-CHF per minute

    def arc_cost(fi, ti):
        i, j = mgr.IndexToNode(fi), mgr.IndexToNode(ti)
        return int(dist[i][j] * var_cent_per_m)

    cost_cb = routing.RegisterTransitCallback(arc_cost)
    routing.SetArcCostEvaluatorOfAllVehicles(cost_cb)
    routing.SetFixedCostOfAllVehicles(int(load_h * 60 * fix_cent_per_min))

    def time_cb(fi, ti):
        i, j = mgr.IndexToNode(fi), mgr.IndexToNode(ti)
        return tmin[i][j] + service[i]

    t_cb = routing.RegisterTransitCallback(time_cb)
    horizon = 24 * 60
    routing.AddDimension(t_cb, 600, horizon, False, "Time")
    tdim = routing.GetDimensionOrDie("Time")
    # vehicle time (driving + service + waiting) is paid at the fixed hourly rate
    tdim.SetSpanCostCoefficientForAllVehicles(int(round(fix_cent_per_min)))

    eup_dem = [0] + [int(round(s.eup * 100)) for s in stops]
    kg_dem = [0] + [int(round(s.kg)) for s in stops]
    e_cb = routing.RegisterUnaryTransitCallback(lambda fi: eup_dem[mgr.IndexToNode(fi)])
    k_cb = routing.RegisterUnaryTransitCallback(lambda fi: kg_dem[mgr.IndexToNode(fi)])
    routing.AddDimensionWithVehicleCapacity(e_cb, 0, [int(veh.cap_eup * 100)] * num_veh, True, "EUP")
    routing.AddDimensionWithVehicleCapacity(k_cb, 0, [int(veh.cap_kg)] * num_veh, True, "KG")

    for idx, s in enumerate(stops, start=1):
        a, b = window_bounds(s.window, p)
        ri = mgr.NodeToIndex(idx)
        tdim.CumulVar(ri).SetRange(int(a * 60), int(b * 60))
        routing.AddDisjunction([ri], 10_000_000)  # allow dropping (reported) instead of infeasible
    start_min = int((earliest_dep + load_h) * 60)
    shift_max = int(p["max_shift_h"] * 60)
    for v in range(num_veh):
        tdim.CumulVar(routing.Start(v)).SetRange(start_min, horizon)
        tdim.CumulVar(routing.End(v)).SetRange(start_min, horizon)
        routing.solver().Add(tdim.CumulVar(routing.End(v)) - tdim.CumulVar(routing.Start(v)) <= shift_max)
        routing.AddVariableMaximizedByFinalizer(tdim.CumulVar(routing.Start(v)))
        routing.AddVariableMinimizedByFinalizer(tdim.CumulVar(routing.End(v)))

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.seconds = int(time_limit_s)
    sol = routing.SolveWithParameters(params)
    if sol is None:
        res.status = "keine Lösung"
        return res
    res.status = "ok"

    served = set()
    off = p["offhours"] / 100
    for v in range(num_veh):
        idx = routing.Start(v)
        seq, km = [], 0.0
        while not routing.IsEnd(idx):
            nxt = sol.Value(routing.NextVar(idx))
            i, j = mgr.IndexToNode(idx), mgr.IndexToNode(nxt)
            km += dist[i][j] / 1000
            if j != 0:
                seq.append(j - 1)
            idx = nxt
        if not seq:
            continue
        served.update(seq)
        t_start = sol.Value(tdim.CumulVar(routing.Start(v))) / 60 - load_h
        t_end = sol.Value(tdim.CumulVar(routing.End(v))) / 60
        hours = t_end - t_start
        share = offhours_share(t_start, t_end, p)
        cost = km * veh.var + hours * veh.fix * (1 + off * share)
        eup = sum(stops[k].eup for k in seq)
        kg = sum(stops[k].kg for k in seq)
        local = sum(dist[a + 1][b + 1] for a, b in zip(seq, seq[1:])) / 1000
        res.local_km += local
        res.routes.append(Route(seq, km, hours, t_start, t_end, eup, kg, cost))
    res.unserved = [k for k in range(n) if k not in served]
    res.km = sum(r.km for r in res.routes)
    res.hours = sum(r.hours for r in res.routes)
    res.cost = sum(r.cost for r in res.routes)
    return res


def vehicles_needed(routes: list[Route]) -> int:
    """Greedy chaining of tours into vehicles (a vehicle can drive several tours)."""
    ends: list[float] = []
    for r in sorted(routes, key=lambda r: r.start_h):
        for i, e in enumerate(ends):
            if e <= r.start_h:
                ends[i] = r.end_h
                break
        else:
            ends.append(r.end_h)
    return len(ends)
