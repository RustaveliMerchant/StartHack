"""Analytical TCO model: direct road vs. CST chain, per Euro-pallet (EUP).

The closed-form cost formulas use cached OSRM distances when available.
See docs/version-1.0.1.md and docs/v1.2-real-roads.md.

Chains (system boundary of the case, rule 3):
    Road  : consolidation hub (CH) --truck--> customers in the selected delivery area
    CST   : CH --funicular (main haul, X CHF/EUP)--> distribution hub (DH)
            --handling--> last mile --> customers

Result: max. allowable main-haul cost  Margin = c_road - c_hub   [CHF/EUP]
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

import numpy as np

from .cst_data import CSTData
from .cooling import Cooling, with_chilled_share
from .demand import WINDOWS, Shipment, build_shipments, harmonize_windows, merge_by_customer
from .geo import DEFAULT_DISTRICTS, centroid, delivery_area_km2, haversine_km
from .chains import hub_view, road_view
from .params import MIN_DH_HANDLING_STEPS, container_unload_components
from .roadnet import air_distances, road_network

if TYPE_CHECKING:
    from .transfers import Transfer, TransferCosts


class TrafficProfile(Protocol):
    def factor(self, axis: str, hour: float) -> float: ...

    def travel(self, axis: str, hour: float, free_flow_h: float) -> float: ...


# --------------------------------------------------------------------------- helpers
@dataclass
class VehicleSpec:
    key: str
    var: float          # CHF/km
    fix: float          # CHF/h (incl. driver)
    cap_eup: float
    cap_kg: float
    heavy: bool         # > 3.5 t -> night driving ban
    diesel: bool
    v_city: float       # km/h


def vehicle_spec(key: str, p: dict) -> VehicleSpec:
    if key == "cargo_bike":
        return VehicleSpec(key, p["cargo_bike_var"], p["cargo_bike_fix"], p["cap_eup_bike"],
                           p["cap_kg_bike"], False, False, p["v_bike"])
    cap_eup = p["cap_eup_van"] if key.startswith("van") else (
        p["road_cap_eup"] if key == "truck18_diesel" else p["cap_eup_truck18"])
    return VehicleSpec(key, p[f"{key}_var"], p[f"{key}_fix"], cap_eup, p[f"{key}_payload"] * 1000,
                       heavy=key.startswith("truck"), diesel=key.endswith("diesel"), v_city=p["v_city"])


def window_bounds(w: str, p: dict) -> tuple[float, float]:
    if w == "early":
        return p["early_start"], p["early_end"]
    if w == "morning":
        return p["early_end"], p["morning_end"]
    return p["morning_end"], p["day_end"]


def overlap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(0.0, min(a1, b1) - max(a0, b0))


def offhours_share(t0: float, t1: float, p: dict) -> float:
    """Share of [t0, t1] before 07:00 or after 22:00 (off-hours, CST/Citytrans)."""
    if t1 <= t0:
        return 0.0
    off = overlap(t0, t1, -24, 7.0) + overlap(t0, t1, 22.0, 48)
    return off / (t1 - t0)


# --------------------------------------------------------------------------- tour block
@dataclass
class TourBlock:
    """Tours of one vehicle type, one depot, one time window (continuum approximation)."""
    label: str
    window: str
    n_stops: int
    eup: float
    kg: float
    tours: int = 0
    vehicles: int = 0
    km: float = 0.0
    hours: float = 0.0
    cost: float = 0.0
    feasible: bool = True
    reason: str = ""
    t_dep: float = 0.0
    t_arr: float = 0.0
    t_end: float = 0.0
    km_line: float = 0.0
    km_local: float = 0.0
    service_h: float = 0.0
    offhours_share: float = 0.0
    m_cap: int = 0
    m_win: int = 0
    avg_in_area_h: float = 0.0
    avg_round_delay_h: float = 0.0
    line_tours_charged: float = 0.0
    break_h: float = 0.0          # legal break per vehicle shift
    break_in_window_h: float = 0.0  # break per tour that falls inside the delivery window
    shift_work_h: float = 0.0     # working time per vehicle shift (without breaks)
    shift_drive_h: float = 0.0    # driving time per vehicle shift
    cooling_cost: float = 0.0


# Legal breaks (Pausen) per shift.
# Trucks > 3.5 t: ARV 1 (SR 822.221) Art. 8: 45 min after 4.5 h driving (Abs. 1); no more than
# 6 h work in a row, 30 min for 6–9 h and 45 min for > 9 h total work (Abs. 3). Art. 5: max. 9 h
# driving per day. Breaks are not working time (Art. 2 Bst. f, Art. 8 Abs. 4).
# Vehicles <= 3.5 t: ArG (SR 822.11) Art. 15: 15 min for > 5.5 h, 30 min for > 7 h, 1 h for > 9 h;
# no part longer than 5.5 h without a break (ArGV 1 Art. 18).
ARV1_SEGMENT_H, ARG_SEGMENT_H = 6.0, 5.5
ARV1_MAX_DRIVE_H = 9.0


def legal_break_h(work_h: float, drive_h: float, heavy: bool) -> float:
    """Minimum break for one shift with this working and driving time."""
    if heavy:
        brk = 0.75 if work_h > 9 else 0.5 if work_h > ARV1_SEGMENT_H else 0.0
        return max(brk, 0.75) if drive_h > 4.5 else brk
    return 1.0 if work_h > 9 else 0.5 if work_h > 7 else 0.25 if work_h > ARG_SEGMENT_H else 0.0


def tour_block(label: str, window: str, stops: list[Shipment], veh: VehicleSpec, d_km: float,
               v_line: float, earliest_dep: float, load_h: float, p: dict, area_km2: float,
               shared_fill: float | None = None, *, cooling: Cooling = Cooling(),
               traffic: TrafficProfile | None = None, approach_axis: str = "city") -> TourBlock:
    """Continuum-approximation tours.

    shared_fill: if set (0..1), the vehicle also serves customers outside the area on the
    same trip; the line-haul (depot <-> area) is then charged only for the share of the
    vehicle this area uses: max(load share at fill rate, time share of the window).
    """
    n = len(stops)
    E = sum(s.eup for s in stops)
    W = sum(s.kg for s in stops)
    tb = TourBlock(label, window, n, E, W)
    if n == 0:
        return tb
    a, b = window_bounds(window, p)
    k = p["k_tsp"]
    v_city = veh.v_city
    # (1) local tour length inside the area (Daganzo): L = k * sqrt(n * A) * city detour
    L_local = k * math.sqrt(n * area_km2) * p["city_detour"]
    # (2) service time: fixed per stop + unloading per tonne
    stop_h = p["stop_time_min"] / 60
    unload_h_per_kg = p["unload_min_per_t"] / 60_000
    S = n * stop_h + W * unload_h_per_kg
    # (3) departure/arrival with night ban for heavy vehicles
    free_flow_h = d_km / v_line
    t_line = free_flow_h
    earliest = max(earliest_dep, p["night_ban_end"]) if veh.heavy else earliest_dep
    if traffic is None:
        t_dep = max(earliest, a - t_line)
    else:
        t_dep = max(earliest, a + traffic.travel(approach_axis, a, -free_flow_h))
        t_line = traffic.travel(approach_axis, t_dep, free_flow_h)
    t_arr = t_dep + t_line
    if traffic is not None:
        t_arr = max(a, t_arr)
        v_city /= traffic.factor("city", t_arr)
    tb.t_dep, tb.t_arr = t_dep, t_arr
    U = b - t_arr  # usable time in the window
    # (4) number of tours: capacity vs. time window
    # Each stop needs its full service time and its share of local driving.
    # The longest service must fit even when every tour has just one stop.
    min_stop_h = L_local / (n * v_city) + stop_h + max(s.kg for s in stops) * unload_h_per_kg
    if U <= 0 or U + 1e-9 < min_stop_h:
        tb.feasible = False
        tb.reason = (f"Ankunft {fmt_h(t_arr)}, Fensterende {fmt_h(b)}. "
                     f"Verfügbar: {max(0, U) * 60:.1f} min, benötigt: {min_stop_h * 60:.1f} min für einen Stopp.")
        return tb
    cold_eup = sum(s.chilled_eup for s in stops)
    cold_kg = sum(s.chilled_kg for s in stops)
    load_ratio = cooling.load_ratio(E, W, cold_eup, cold_kg, veh.cap_eup, veh.cap_kg)
    m_cap = max(1, math.ceil(load_ratio - 1e-9))
    m_win = max(1, math.ceil((L_local / v_city + S) / U - 1e-9))
    m = max(m_cap, m_win)
    breaks = p["legal_breaks"]
    segment_h = ARV1_SEGMENT_H if veh.heavy else ARG_SEGMENT_H
    # (4b) a break falls inside the window when loading, approach and service exceed the
    # longest allowed work segment; it then uses window time and may need more tours.
    b_in = 0.0
    while breaks:
        in_area = (L_local / m) / v_city + S / m
        if load_h + t_line + in_area <= segment_h + 1e-9:
            b_in = 0.0
            break
        b_in = legal_break_h(load_h + 2 * t_line + in_area, 2 * t_line + (L_local / m) / v_city, veh.heavy)
        if U - b_in <= 0:
            tb.feasible = False
            tb.reason = f"Gesetzliche Pause ({b_in * 60:.0f} min) passt nicht ins Zeitfenster."
            return tb
        m_needed = max(1, math.ceil((L_local / v_city + S) / (U - b_in) - 1e-9))
        if m_needed <= m:
            break
        m = m_needed
    m_win = max(m_win, m) if b_in else m_win
    # (5) per tour (working time; breaks come per shift below)
    h_tour = load_h + 2 * t_line + (L_local / m) / v_city + S / m
    drive_tour = 2 * t_line + (L_local / m) / v_city
    km_tour = 2 * d_km + L_local / m
    # line-haul tours charged to this area (shared trucks) vs. all tours (dedicated)
    if shared_fill:
        m_frac_load = load_ratio / shared_fill
        m_frac_time = (L_local / v_city + S) / U
        m_line = min(m, max(m_frac_load, m_frac_time))
    else:
        m_line = m
    # (6) vehicles: sequential tours per vehicle inside [t_dep, b + return]
    usable_span = (b - t_dep) + t_line + load_h

    def shift_break(k: int) -> float:
        if not breaks:
            return 0.0
        return max(legal_break_h(k * h_tour, k * drive_tour, veh.heavy), k * b_in)

    def fits(k: int) -> bool:
        return (k * h_tour + shift_break(k) <= usable_span + 1e-9 and k * h_tour <= p["max_shift_h"] + 1e-9
                and (not veh.heavy or k * drive_tour <= ARV1_MAX_DRIVE_H + 1e-9))

    per_vehicle = 1
    while per_vehicle < m and fits(per_vehicle + 1):
        per_vehicle += 1
    vehicles = max(1, math.ceil(m / per_vehicle))
    # (7) off-hours share over the rounds; the shift break is spread over the rounds
    rounds = math.ceil(m / vehicles)
    brk = shift_break(rounds)
    h_round = h_tour + brk / rounds
    off_h, tot_h, round_delay = 0.0, 0.0, 0.0
    for r in range(rounds):
        tours_in_round = min(vehicles, m - r * vehicles)
        s0 = t_dep - load_h + r * h_round
        off_h += offhours_share(s0, s0 + h_tour, p) * h_tour * tours_in_round
        tot_h += h_tour * tours_in_round
        round_delay += r * h_round * tours_in_round
    off_share = off_h / tot_h if tot_h else 0.0
    # (8) cost
    off = p["offhours"] / 100
    hours = m_line * (load_h + 2 * t_line) + L_local / v_city + S
    km = m_line * 2 * d_km + L_local
    cost = km * veh.var + hours * veh.fix * (1 + off * off_share)
    # Breaks tie up vehicle and driver: charged at the hourly rate, without off-hours premium.
    # A shared truck charges this area only its share (as for the line-haul).
    break_hours = brk * vehicles * (m_line / m)
    hours += break_hours
    cost += break_hours * veh.fix
    tb.cooling_cost = m_line * cooling.tour_cost(cold_eup > 0) + sum(map(cooling.packaging_cost, stops))
    cost += tb.cooling_cost
    tb.tours, tb.vehicles, tb.km, tb.hours, tb.cost = m, vehicles, km, hours, cost
    tb.t_end = t_dep - load_h + rounds * h_round
    tb.break_h, tb.break_in_window_h = brk, b_in
    tb.shift_work_h, tb.shift_drive_h = rounds * h_tour, rounds * drive_tour
    tb.km_line, tb.km_local = 2 * d_km * m_line, L_local
    tb.line_tours_charged = m_line
    tb.service_h, tb.offhours_share = S, off_share
    tb.m_cap, tb.m_win = m_cap, m_win
    tb.avg_in_area_h = ((L_local / m) / v_city + S / m) / 2
    tb.avg_round_delay_h = round_delay / m
    return tb


def fmt_h(h: float) -> str:
    hours, minutes = divmod(round(h * 60) % (24 * 60), 60)
    return f"{hours:02d}:{minutes:02d}"


# --------------------------------------------------------------------------- chains
@dataclass
class ChainResult:
    name: str
    eup_day: float
    blocks: list[TourBlock] = field(default_factory=list)
    items: dict[str, float] = field(default_factory=dict)   # CHF/day per cost item
    feasible: bool = True
    notes: list[str] = field(default_factory=list)
    lead_time_h: float | None = None
    transport_time_h: float = 0.0
    co2_kg_day: float = 0.0
    city_vehicle_km_day: float = 0.0
    city_tours_day: int = 0
    extra: dict = field(default_factory=dict)
    lead_time_parts: dict[str, float] = field(default_factory=dict)

    @property
    def cost_day(self) -> float:
        return sum(self.items.values())

    @property
    def per_eup(self) -> float:
        return self.cost_day / self.eup_day if self.eup_day else 0.0

    def items_per_eup(self) -> dict[str, float]:
        return {k: v / self.eup_day for k, v in self.items.items()} if self.eup_day else {}

    def set_lead_time(self, first_dep_h: float, wait_h: float, load_h: float, main_h: float,
                      handling_h: float = 0.0, local_h: float = 0.0,
                      *, approach_part: str | None = None) -> None:
        """Average elapsed time to delivery, weighted by EUP across blocks."""
        if not self.feasible or not self.eup_day:
            return
        additional_wait = sum(b.eup * (b.t_dep - first_dep_h + b.avg_round_delay_h)
                              for b in self.blocks) / self.eup_day
        in_area = sum(b.eup * b.avg_in_area_h for b in self.blocks) / self.eup_day
        self.lead_time_parts = {
            "wait": wait_h + additional_wait,
            "load": load_h,
            "main": main_h,
            "handling": handling_h,
            "local": local_h + in_area,
        }
        if approach_part is not None:
            approach = sum(b.eup * (b.t_arr - b.t_dep) for b in self.blocks) / self.eup_day
            reference = main_h if approach_part == "main" else local_h
            self.lead_time_parts[approach_part] += approach - reference
            self.transport_time_h += approach - reference
        self.lead_time_h = sum(self.lead_time_parts.values())


@dataclass
class Location:
    name: str
    lat: float
    lon: float
    kind: str = ""        # city_edge | inner_city | periphery (DH) / note for CH


def _group(ships: list[Shipment], key) -> dict:
    out: dict = {}
    for s in ships:
        out.setdefault(key(s), []).append(s)
    return out



def cst_containers(ships: list[Shipment], cst: CSTData) -> int:
    """Physical CST containers for a day's orders.

    Pallet orders are rounded up to whole pallets; ``container_eup`` pallets share a container.
    Restaurant orders travel as roll containers: ``rc_per_container`` of them share one
    container, so each order is rounded up to whole roll containers and pooled across orders.
    """
    if not ships or cst.container_eup <= 0:
        return 0
    rc_per_eup = cst.rc_per_container / cst.container_eup if cst.rc_per_container > 0 else 0.0
    pallets, rolls = 0, 0
    for s in ships:
        if s.segment == "restaurant" and rc_per_eup:
            rolls += math.ceil(s.eup * rc_per_eup - 1e-9)
        else:
            pallets += math.ceil(s.eup - 1e-9)
    containers = math.ceil(pallets / cst.container_eup - 1e-9) if pallets else 0
    return containers + (math.ceil(rolls / cst.rc_per_container - 1e-9) if rolls else 0)


def _vehicle_co2(veh_key: str, km: float, p: dict) -> float:
    if veh_key == "truck18_diesel":
        return km * p["ef_truck18_diesel"]
    if veh_key == "van_diesel":
        return km * p["ef_van_diesel"]
    if veh_key == "van_electric":
        return km * p["kwh_per_km_van"] * p["ef_electricity"]
    if veh_key == "truck18_electric":
        return km * p["kwh_per_km_truck18"] * p["ef_electricity"]
    return 0.0  # cargo bike: negligible in operation



def delivery_groups(ships: list[Shipment], *, pooled: bool, cooling: Cooling):
    """Build analytical groups by provider, delivery window and tour compatibility."""
    stops = merge_by_customer(ships) if pooled else ships
    groups = _group(cooling.prepare(stops), lambda s: (
        "gepoolt" if pooled else s.shipper,
        s.window,
        cooling.mode == "separate" and s.chilled_eup > 0,
    ))
    for (provider, window, chilled), group in sorted(groups.items()):
        label = "gepoolt" if pooled else f"Versender {provider}"
        if cooling.mode == "separate":
            label += " (gekühlt)" if chilled else " (trocken)"
        yield label, window, group if pooled else merge_by_customer(group)


def road_chain(ships: list[Shipment], ch: Location, p: dict, cst: CSTData, area: float, *,
               traffic: TrafficProfile | None = None, fetch_roads: bool = True) -> ChainResult:
    """Today's direct delivery. ``p`` is the road view (see cst.chains.road_view)."""
    veh = vehicle_spec(p["road_vehicle"], p)
    E = sum(s.eup for s in ships)
    res = ChainResult("Strasse (direkter LKW)", E)
    if not ships:
        return res
    depot = [(ch.lat, ch.lon)]
    customers = list(dict.fromkeys((stop.lat, stop.lon) for stop in ships))
    net = road_network()
    outbound, _ = net.table(depot, customers, fetch=fetch_roads)
    inbound, _ = net.table(customers, depot, fetch=fetch_roads)
    air = air_distances(depot, customers)[0] * p["road_detour"]
    legs = np.array([outbound[0], inbound[:, 0]])
    measured = np.isfinite(legs)
    d = float(np.where(measured, legs, air).mean())
    v_line = p["v_motorway"] / p["congestion_factor"]
    # Today's departure is a road value of its own: the truck does not wait for CST readiness.
    # Wait and loading only explain the lead time before that departure.
    wait_h = p["road_dep_wait"]
    load_h = p["load_time_road"]
    first_dep = p["road_departure_h"]
    vehicle_cost = 0.0
    cooling = Cooling.from_chain(p, "road")
    for label, w, group in delivery_groups(ships, pooled=p.get("road_pooling", False), cooling=cooling):
        fill = p["road_fill"] / 100 if p["road_shared"] else None
        tb = tour_block(label, w, group, veh, d, v_line, first_dep,
                        load_h, p, area, shared_fill=fill, cooling=cooling,
                        traffic=traffic, approach_axis="motorway")
        if not tb.feasible and veh.heavy:
            # fallback: the shipper must use diesel vans (<= 3.5 t, no night ban)
            van = vehicle_spec("van_diesel", p)
            tb2 = tour_block(f"{label} (Lieferwagen)", w, group, van, d, v_line, first_dep,
                             load_h, p, area, shared_fill=fill, cooling=cooling,
                             traffic=traffic, approach_axis="motorway")
            if tb2.feasible:
                fallback = "Diesel-Lieferwagen lieferfähig."
            elif tb2.reason == tb.reason:
                fallback = "Auch Diesel-Lieferwagen nicht lieferfähig."
            else:
                fallback = f"Auch Diesel-Lieferwagen nicht lieferfähig: {tb2.reason}"
            res.notes.append(f"{w}, {label}: {tb.reason} {fallback}")
            tb = tb2
            res.co2_kg_day += _vehicle_co2("van_diesel", tb.km, p)
            if not tb.feasible:
                res.feasible = False
        else:
            res.co2_kg_day += _vehicle_co2(veh.key, tb.km, p)
            if not tb.feasible:
                res.feasible = False
                res.notes.append(f"{w}: {tb.reason}")
        res.blocks.append(tb)
        vehicle_cost += tb.cost - tb.cooling_cost
        res.city_vehicle_km_day += tb.km_local
        res.city_tours_day += tb.tours
    diesel = veh.diesel
    res.items["Fahrzeug: Fahrt & Stunden"] = vehicle_cost
    cooling_cost = sum(block.cooling_cost for block in res.blocks)
    if cooling_cost:
        res.items["Kühltransport"] = cooling_cost
    if p["cost_basis"] == "full":
        if p["fuel_correction"] and diesel:
            res.items["Treibstoffkorrektur Diesel"] = vehicle_cost * cst.fuel_surcharge
    else:
        res.items["Stauzuschlag (Marktpreis)"] = vehicle_cost * cst.congestion_surcharge
        if diesel:
            res.items["Treibstoffzuschlag (Marktpreis)"] = vehicle_cost * cst.fuel_surcharge
    res.transport_time_h = d / v_line
    res.set_lead_time(first_dep, wait_h, load_h, res.transport_time_h,
                      approach_part="main" if traffic is not None else None)
    res.extra = {"d_km": d, "v_line": v_line, "earliest_load_h": first_dep - load_h,
                 "road_distance_share": float(measured.mean())}
    return res


def handling_rate(p: dict, cst: CSTData, chilled: bool = False) -> float:
    """CHF per EUP and handling step."""
    if p["cost_basis"] == "market":
        rate = cst.handling_market_per_move
    else:
        lvl = p["handling_level"] / 100
        wage_factor = (p["wage_year"] * (1 + p["social_rate"] / 100) / p["paid_hours"]) / cst.staff_cost_h
        rate = 0.0
        for key, (lo, hi, _g) in cst.handling_cost_items.items():
            if key == "rent":
                continue  # hub space is costed separately (no double counting)
            val = lo + lvl * (hi - lo)
            rate += val * (wage_factor if key == "personnel" else 1.0)
    if chilled:
        rate *= 1 + p["chilled_handling"] / 100
    return rate


def personnel_share(p: dict, cst: CSTData) -> float:
    lo, hi, _ = cst.handling_cost_items["personnel"]
    lvl = p["handling_level"] / 100
    wage_factor = (p["wage_year"] * (1 + p["social_rate"] / 100) / p["paid_hours"]) / cst.staff_cost_h
    return (lo + lvl * (hi - lo)) * wage_factor


def hub_chain(ships: list[Shipment], ch: Location, dh: Location, p: dict, cst: CSTData,
              area: float, *, traffic: TrafficProfile | None = None, fetch_roads: bool = True) -> ChainResult:
    """CST chain without main-haul price. ``p`` is the hub view (see cst.chains.hub_view)."""
    veh = vehicle_spec(p["lm_vehicle"], p)
    if veh.key == "cargo_bike":
        traffic = None
    E = sum(s.eup for s in ships)
    res = ChainResult("CST-Kette (ohne Hauptlauf)", E)
    if not ships:
        return res
    stops = merge_by_customer(ships) if p["bundling"] else ships
    c = centroid([(s.lat, s.lon) for s in stops])
    d = haversine_km(dh.lat, dh.lon, *c) * p["city_detour"]
    v_line = veh.v_city
    road_km, _ = road_network().table([(ch.lat, ch.lon)], [(dh.lat, dh.lon)], fetch=fetch_roads)
    main_measured = np.isfinite(road_km[0, 0])
    L_main = float(road_km[0, 0]) if main_measured else (
        haversine_km(ch.lat, ch.lon, dh.lat, dh.lon) * p["tunnel_factor"]
    )
    t_main = L_main / p["funicular_speed"]
    steps = max(MIN_DH_HANDLING_STEPS, p["handling_steps"])
    move_h = p["unload_min"] / 60
    kh_ready = p["kh_ready_h"]
    funicular_wait = cst.cycle_time_s / (2 * 3600)
    funicular_dep = kh_ready + move_h + funicular_wait
    funicular_arr = funicular_dep + t_main
    dh_handling_h = steps * move_h + p["dwell_h"]
    dh_ready = funicular_arr + dh_handling_h
    load_h = p["load_time_lm"]
    first_load = max(p["ops_start"], dh_ready)
    # ---- last mile
    vehicle_cost = 0.0
    cooling = Cooling.from_chain(p, "cst")
    early_eup = 0.0
    for label, w, group in delivery_groups(ships, pooled=p["bundling"], cooling=cooling):
        tb = tour_block(label, w, group, veh, d, v_line, first_load + load_h, load_h, p, area,
                        cooling=cooling, traffic=traffic)
        if not tb.feasible:
            res.feasible = False
            res.notes.append(f"{w}: {tb.reason}")
        res.blocks.append(tb)
        vehicle_cost += tb.cost - tb.cooling_cost
        res.co2_kg_day += _vehicle_co2(veh.key, tb.km, p)
        res.city_vehicle_km_day += tb.km_local + tb.km_line
        res.city_tours_day += tb.tours
        if w == "early":
            early_eup += tb.eup
    res.items["Letzte Meile: Fahrt & Stunden"] = vehicle_cost
    cooling_cost = sum(block.cooling_cost for block in res.blocks)
    if cooling_cost:
        res.items["Kühltransport"] = cooling_cost
    if p["cost_basis"] == "market" and veh.key != "cargo_bike":
        res.items["Stauzuschlag letzte Meile (Marktpreis)"] = vehicle_cost * cst.congestion_surcharge
    if p["cost_basis"] == "market" and veh.diesel:
        res.items["Treibstoffzuschlag (Marktpreis)"] = vehicle_cost * cst.fuel_surcharge
    elif p["fuel_correction"] and veh.diesel:
        res.items["Treibstoffkorrektur Diesel"] = vehicle_cost * cst.fuel_surcharge
    # ---- handling
    chilled = p["chilled_share"] / 100
    chilled_factor = 1 + chilled * p["chilled_handling"] / 100
    rate_amb = handling_rate(p, cst)
    pallet_moves = steps - 1
    unload_labour, unload_equipment = container_unload_components(cst)
    unload_default = round(unload_labour + unload_equipment, 2)
    unload_rate = p.get("cst_unload_per_container", unload_default)
    containers = cst_containers(ships, cst)
    res.items["DH: CST-Behälter entladen"] = containers * unload_rate * chilled_factor
    res.items["DH: Kommissionieren und letzte Meile beladen"] = E * rate_amb * chilled_factor
    if steps > MIN_DH_HANDLING_STEPS:
        res.items["DH: Weitere Umschläge"] = E * (steps - MIN_DH_HANDLING_STEPS) * rate_amb * chilled_factor
    if p["count_ch_loading"]:
        res.items["KH: CST-Behälter beladen"] = E * rate_amb * chilled_factor
    if p["cost_basis"] == "full":
        # Retain the early-volume proxy for off-hours labour, with the unloading rate's own labour share.
        unload_personnel_per_eup = unload_rate * unload_labour / (unload_labour + unload_equipment) / cst.container_eup
        pallet_personnel = personnel_share(p, cst)
        offhours = p["offhours"] / 100
        res.items["Off-Hours-Zuschlag DH-Personal"] = (
            early_eup * (unload_personnel_per_eup + pallet_moves * pallet_personnel) * offhours)
        if p["count_ch_loading"]:
            res.items["Off-Hours-Zuschlag KH-Personal"] = early_eup * pallet_personnel * offhours
    # ---- hub space
    vehicles = sum(b.vehicles for b in res.blocks)
    area_m2 = E * p["m2_per_eup"] + vehicles * p["fleet_m2"]
    if p["build_instead_of_rent"]:
        m2_cost = cst.capital_cost_city_m2
    else:
        lo, hi = cst.rent.get(dh.kind, cst.rent["city_edge"])
        m2_cost = lo + p["rent_level"] / 100 * (hi - lo)
        if chilled > 0:
            cold_lo = cst.rent["cold"][0]
            m2_cost = (1 - chilled) * m2_cost + chilled * max(cold_lo, m2_cost)
    res.items["Hubfläche"] = area_m2 * m2_cost / p["operating_days"]
    # ---- staffing (operational concept; cost already inside the handling rate)
    staff_h = E * steps * p["handling_min_per_eup"] / 60
    res.extra = {
        "d_km": d, "L_main_km": L_main, "main_road_measured": bool(main_measured),
        "t_main_h": t_main, "area_m2": area_m2, "m2_cost": m2_cost,
        "staff_h": staff_h, "fte": staff_h / 8.0, "drivers": vehicles, "stops": sum(b.n_stops for b in res.blocks),
        "handling_rate_amb": rate_amb, "unload_rate": unload_rate, "steps": steps,
        "earliest_load_h": first_load, "t_funicular_dep": funicular_dep, "t_funicular_arr": funicular_arr,
        "containers": containers,
        "funicular_load_share": containers / (cst.capacity_per_dir_h * 24),
    }
    res.transport_time_h = t_main + d / v_line
    res.set_lead_time(dh_ready + load_h, funicular_wait, move_h + load_h, t_main, dh_handling_h, d / v_line,
                      approach_part="local" if traffic is not None else None)
    return res


# --------------------------------------------------------------------------- scenario
@dataclass
class ScenarioResult:
    road: ChainResult
    hub: ChainResult
    ch: Location
    dh: Location
    ships: list[Shipment]
    transfers: list[Transfer] = field(default_factory=list)
    transfer_costs: TransferCosts | None = None

    @property
    def x_max(self) -> float | None:
        """Max. allowable main-haul cost per EUP for two deliverable chains."""
        if not (self.road.feasible and self.hub.feasible):
            return None
        return self.road.per_eup - self.hub.per_eup


def evaluate(p: dict, cst: CSTData, ch: Location, dh: Location,
             ships: list[Shipment] | None = None, *, traffic: TrafficProfile | None = None,
             fetch_roads: bool = True) -> ScenarioResult:
    if ships is None:
        ships = build_shipments(p)
    # Applies to caller-supplied demand too (app, backtest); with_chilled_share sets, not adds.
    if p.get("road_cooling_mode", "legacy") != "legacy" or p.get("cst_cooling_mode", "legacy") != "legacy":
        ships = with_chilled_share(ships, p["chilled_share"])
    if p.get("harmonized_share", 0):
        ships = harmonize_windows(ships, p["harmonized_share"])
    area = delivery_area_km2(p.get("delivery_districts", DEFAULT_DISTRICTS))
    # Each chain only sees its own and the shared values (cst.chains).
    road = road_chain(ships, ch, road_view(p), cst, area, traffic=traffic, fetch_roads=fetch_roads)
    hub = hub_chain(ships, ch, dh, hub_view(p), cst, area, traffic=traffic, fetch_roads=fetch_roads)
    result = ScenarioResult(road, hub, ch, dh, ships)
    if p.get("transfer_share", 0):
        from .transfers import (COURIER_VEHICLE, HUB_TRANSFER_ITEM, ROAD_TRANSFER_ITEM,
                                build_transfers, estimate_transfer_costs)

        result.transfers = build_transfers(ships, dh, hub_view(p), fetch_roads=fetch_roads)
        if result.transfers:
            costs = result.transfer_costs = estimate_transfer_costs(result.transfers, p, cst)
            hub.items[HUB_TRANSFER_ITEM] = costs.hub_cost
            road.items[ROAD_TRANSFER_ITEM] = costs.courier_cost
            hub.city_vehicle_km_day += costs.hub_km
            road.city_vehicle_km_day += costs.courier_km
            hub.co2_kg_day += _vehicle_co2(p["lm_vehicle"], costs.hub_km, p)
            road.co2_kg_day += _vehicle_co2(COURIER_VEHICLE, costs.courier_km, p)
            road.city_tours_day += len(result.transfers)
    return result


def x_max_for(p: dict, cst: CSTData, ch: Location, dh: Location) -> float | None:
    return evaluate(p, cst, ch, dh).x_max


# --------------------------------------------------------------------------- sensitivity
SENSITIVITY_KEYS = [
    ("eup_restaurant", "Paletten pro Stopp – Restaurant"),
    ("eup_grocer", "Paletten pro Stopp – Händler"),
    ("share_restaurants", "Teilnahme Restaurants (Volumen)"),
    ("wage_year", "Stundenlohn Lager"),
    ("handling_level", "Umschlagkosten (Position in Spanne)"),
    ("v_city", "Geschwindigkeit Stadt – letzte Meile"),
    ("road_v_city", "Geschwindigkeit Stadt – LKW"),
    ("congestion_factor", "Stau-Faktor Zufahrt"),
    ("stop_time_min", "Zeit pro Stopp – letzte Meile"),
    ("road_stop_time_min", "Zeit pro Stopp – LKW"),
    ("cap_eup_van", "Kapazität Lieferwagen"),
    ("rent_level", "Miete"),
    ("road_detour", "Umwegfaktor Strasse"),
    ("v_motorway", "Geschwindigkeit LKW Hauptstrecke"),
    ("kh_ready_h", "Ware bereit am Konsolidierungshub (CST)"),
    ("road_departure_h", "Abfahrt LKW am KH (heute)"),
]


def tornado(p: dict, cst: CSTData, ch: Location, dh: Location, delta: float = 0.2,
            params_meta: dict | None = None) -> list[dict]:
    base = x_max_for(p, cst, ch, dh)
    rows = []
    for key, label in SENSITIVITY_KEYS:
        val = p[key]
        out = {}
        for sign in (-1, 1):
            q = dict(p)
            nv = val * (1 + sign * delta)
            if params_meta and key in params_meta:
                m = params_meta[key]
                if m.min is not None:
                    nv = max(m.min, nv)
                if m.max is not None:
                    nv = min(m.max, nv)
            if key == "congestion_factor":
                nv = max(1.0, nv)
            q[key] = nv
            out[sign] = x_max_for(q, cst, ch, dh)
        low, high = out[-1], out[1]
        span = abs(high - low) if low is not None and high is not None else 0
        rows.append({"param": label, "key": key, "low": low, "high": high, "base": base, "span": span})
    return sorted(rows, key=lambda r: r["span"])


def breakeven_grid(p: dict, cst: CSTData, ch: Location, dh: Location,
                   eup_values: list[float], share_values: list[float]) -> list[list[float | None]]:
    """Margin over (EUP per restaurant stop) x (restaurant participation share)."""
    grid = []
    for share in share_values:
        row = []
        for e in eup_values:
            q = dict(p, eup_restaurant=e, share_restaurants=share)
            row.append(x_max_for(q, cst, ch, dh))
        grid.append(row)
    return grid


__all__ = ["evaluate", "tornado", "breakeven_grid", "Location", "ScenarioResult", "WINDOWS",
           "vehicle_spec", "handling_rate", "fmt_h"]
