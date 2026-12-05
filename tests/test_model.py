import math
from dataclasses import replace

import pytest

from cst.cst_data import CSTDataMissing, load_cst_data

try:
    CST = load_cst_data()
except CSTDataMissing:  # CST data is local-only; CI without it skips these tests
    pytest.skip("CST-Datenpaket nicht vorhanden", allow_module_level=True)

from cst.demand import Shipment, build_shipments, merge_by_customer
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES, best_candidate, evaluate_candidates
from cst.model import breakeven_grid, cst_containers, evaluate, handling_rate, tornado, tour_block, vehicle_spec
from cst.params import build_params, defaults
from cst.routing import solve_vrptw

P = build_params(CST)
CH = CONSOLIDATION_HUBS["haerkingen"]
DH = DH_CANDIDATES["k4_gueterbahnhof"]


def base():
    return defaults(P)


def test_workbook_formulas():
    # Staff cost per hour = wage * (1 + social) / hours   (sheet 8, B9)
    assert CST.staff_cost_h == pytest.approx(CST.wage_year * (1 + CST.social_rate) / CST.paid_hours_year)
    # Annuity factor (sheet 3, B32)
    i, n = CST.ref_interest, CST.ref_useful_life
    assert CST.annuity_factor == pytest.approx(i / (1 - (1 + i) ** -n))
    # Funicular 10 m/s = 36 km/h (sheet 5)
    assert CST.funicular_speed_kmh == pytest.approx(CST.speed_m_s * 3.6)
    # handling full cost excl. rent = sum of items minus rent (sheet 4, B18)
    lo = sum(v[0] for v in CST.handling_cost_items.values()) - CST.handling_cost_items["rent"][0]
    assert CST.handling_full_cost("low") == pytest.approx(lo)


def test_tour_block_hand_calculation():
    p = base()
    p.update(k_tsp=0.75, city_detour=1.0, stop_time_min=10, unload_min_per_t=5, offhours=0,
             ops_start=5.0, early_end=7.0, morning_end=10.0, day_end=16.0, max_shift_h=9)
    veh = vehicle_spec("van_electric", p)
    stops = [Shipment(str(i), "x", 47.38, 8.52, "grocer", "A", 1.0, 300.0, "morning") for i in range(4)]
    A = 1.0
    tb = tour_block("t", "morning", stops, veh, d_km=2.0, v_line=15, earliest_dep=5.0, load_h=0.25,
                    p=p, area_km2=A)
    L = 0.75 * math.sqrt(4 * A)
    S = 4 * 10 / 60 + 1.2 * 5 / 60
    m_cap = math.ceil(max(4 / p["cap_eup_van"], 1200 / veh.cap_kg))
    U = 10.0 - 7.0
    m_win = math.ceil((L / 15 + S) / U)
    m = max(m_cap, m_win)
    assert tb.tours == m
    hours = m * (0.25 + 2 * 2.0 / 15) + L / 15 + S
    km = m * 4.0 + L
    assert tb.hours == pytest.approx(hours)
    assert tb.cost == pytest.approx(km * veh.var + hours * veh.fix)


def test_xmax_identity_and_positive_default():
    r = evaluate(base(), CST, CH, DH)
    assert r.x_max == pytest.approx(r.road.per_eup - r.hub.per_eup)
    assert r.road.eup_day == pytest.approx(r.hub.eup_day)
    assert r.x_max > 0


def test_night_ban_heavy_truck():
    p = base()
    veh = vehicle_spec("truck18_diesel", p)
    stops = [Shipment("1", "x", 47.38, 8.52, "grocer", "A", 1.0, 300.0, "early")]
    tb = tour_block("t", "early", stops, veh, d_km=60, v_line=60, earliest_dep=0.0, load_h=0.5,
                    p=p, area_km2=2.9)
    assert tb.t_dep >= p["night_ban_end"]
    van = vehicle_spec("van_diesel", p)
    tb2 = tour_block("t", "early", stops, van, d_km=60, v_line=60, earliest_dep=0.0, load_h=0.5,
                     p=p, area_km2=2.9)
    assert tb2.t_dep < p["night_ban_end"]


def test_window_has_to_fit_a_whole_stop():
    p = dict(base(), k_tsp=0.75, city_detour=1.0, v_city=15, stop_time_min=10, unload_min_per_t=5)
    veh = vehicle_spec("truck18_diesel", p)
    stops = [Shipment(str(i), "x", 47.38, 8.52, "grocer", "A", 1.0, kg, "early")
             for i, kg in enumerate((300, 600))]

    # Each stop needs 3 min of local travel. The 600 kg stop needs 13 min of service.
    fits = tour_block("t", "early", stops, veh, 0, 60, 7 - 16 / 60, 0.5, p, area_km2=2.0)
    misses = tour_block("t", "early", stops, veh, 0, 60, 7 - 15.5 / 60, 0.5, p, area_km2=2.0)
    assert fits.feasible and fits.tours == 2
    assert not misses.feasible and misses.tours == 0 and misses.cost == 0


def test_audit_stau_and_impossible_window_have_no_price_ceiling():
    p = dict(base(), congestion_factor=1.65)
    r = evaluate(p, CST, CH, DH)
    early, = (b for b in r.road.blocks if b.window == "early")
    assert not early.feasible and early.tours == 0
    assert not r.road.feasible and r.hub.feasible
    assert r.x_max is None
    note, = r.road.notes
    assert "Auch Diesel-Lieferwagen nicht lieferfähig" in note
    assert note.count(early.reason) == 1

    # The van can leave before the night ban ends when today's departure is earlier.
    fallback = evaluate(dict(p, road_departure_h=3.0), CST, CH, DH)
    early, = (b for b in fallback.road.blocks if b.window == "early")
    assert early.feasible and "Lieferwagen" in early.label
    assert early.t_dep < p["night_ban_end"]
    assert fallback.x_max is not None

    impossible = dict(base(), early_end=6, early_start=6.25)
    r = evaluate(impossible, CST, CH, DH)
    assert not r.road.feasible and not r.hub.feasible
    assert r.x_max is None
    assert breakeven_grid(impossible, CST, CH, DH, [0.4], [30]) == [[None]]


def test_road_departure_is_its_own_value_and_wait_only_adds_lead_time():
    p = base()
    assert p["road_departure_h"] == 5.0
    normal = evaluate(p, CST, CH, DH)
    late = evaluate(dict(p, road_departure_h=5.5), CST, CH, DH)
    long_wait = evaluate(dict(p, road_dep_wait=2.5), CST, CH, DH)
    no_load = evaluate(dict(p, load_time_road=0), CST, CH, DH)
    late_cst = evaluate(dict(p, kh_ready_h=3.0), CST, CH, DH)
    assert all(r.road.feasible for r in (normal, late, long_wait, no_load, late_cst))
    for r, departure in ((normal, 5.0), (late, 5.5), (long_wait, 5.0), (no_load, 5.0), (late_cst, 5.0)):
        early, = (b for b in r.road.blocks if b.window == "early")
        assert early.t_dep == pytest.approx(departure)
    assert late.road.per_eup > normal.road.per_eup
    # Waiting and loading happen before today's departure: lead time only.
    assert long_wait.road.per_eup == pytest.approx(normal.road.per_eup)
    assert long_wait.road.lead_time_h == pytest.approx(normal.road.lead_time_h + 0.5)
    assert normal.road.lead_time_parts["load"] == pytest.approx(0.5)
    assert no_load.road.lead_time_parts["load"] == 0
    # CST readiness no longer moves the truck.
    assert late_cst.road.per_eup == pytest.approx(normal.road.per_eup)


def test_hub_departure_follows_arrival_handling_dwell_and_loading():
    p = dict(base(), dwell_h=1.0)
    normal = evaluate(p, CST, CH, DH)
    no_load = evaluate(dict(p, load_time_lm=0), CST, CH, DH)
    # 02:30 readiness plus 1 min at the KH, a half-cycle wait and the main haul.
    t_arr = 2.5 + 1 / 60 + CST.cycle_time_s / 7200 + normal.hub.extra["t_main_h"]
    assert normal.hub.extra["t_funicular_arr"] == pytest.approx(t_arr)
    # Before starting a tour: two minutes of DH handling, an hour of dwell and vehicle loading.
    t_dep = t_arr + 2 / 60 + 1 + 0.25
    early, = (b for b in normal.hub.blocks if b.window == "early")
    early_no_load, = (b for b in no_load.hub.blocks if b.window == "early")
    assert early.t_dep == pytest.approx(t_dep)
    assert early_no_load.t_dep == pytest.approx(t_dep - 0.25)
    for chain in (normal.road, normal.hub):
        mean_delivery = sum(b.eup * (b.t_arr + b.avg_in_area_h + b.avg_round_delay_h)
                            for b in chain.blocks) / chain.eup_day
        assert chain.lead_time_h == pytest.approx(mean_delivery - 2.5)
    delayed = evaluate(dict(p, dwell_h=4), CST, CH, DH)
    assert delayed.road.feasible and not delayed.hub.feasible
    assert delayed.x_max is None


def test_monotonic_effects():
    p = base()
    x0 = evaluate(p, CST, CH, DH).x_max
    assert evaluate(dict(p, handling_level=100), CST, CH, DH).x_max < x0
    assert evaluate(dict(p, congestion_factor=1.15), CST, CH, DH).x_max > x0
    assert evaluate(dict(p, wage_year=p["wage_year"] * 1.3), CST, CH, DH).x_max < x0


def test_handling_rate_bases():
    p = base()
    assert handling_rate(dict(p, cost_basis="market"), CST) == pytest.approx(CST.handling_market_per_move)
    lo = handling_rate(dict(p, handling_level=0), CST)
    hi = handling_rate(dict(p, handling_level=100), CST)
    assert lo == pytest.approx(CST.handling_full_cost("low"))
    assert hi == pytest.approx(CST.handling_full_cost("high"))


def test_two_mandatory_dh_moves_use_independent_units_and_rates():
    cst = replace(CST, container_eup=2)
    p = dict(defaults(build_params(cst)), chilled_share=0, offhours=0, cst_unload_per_container=6)
    normal = evaluate(p, cst, CH, DH)
    legacy = evaluate(dict(p, handling_steps=1), cst, CH, DH)
    expensive_unload = evaluate(dict(p, cst_unload_per_container=8), cst, CH, DH)
    market = evaluate(dict(p, cost_basis="market"), cst, CH, DH)
    unload, outbound = "DH: CST-Behälter entladen", "DH: Kommissionieren und letzte Meile beladen"

    assert P["handling_steps"].min == 2
    assert P["cst_unload_per_container"].source == "Annahme"
    assert legacy.hub.items == normal.hub.items
    # Unloading is charged per physical container (whole pallets, pooled roll containers).
    containers = cst_containers(normal.ships, cst)
    E = normal.hub.eup_day
    assert normal.hub.items[unload] == pytest.approx(containers * 6)
    assert expensive_unload.hub.items[unload] == pytest.approx(containers * 8)
    assert expensive_unload.hub.items[outbound] == normal.hub.items[outbound]
    assert market.hub.items[unload] == pytest.approx(containers * 6)
    assert market.hub.items_per_eup()[outbound] == pytest.approx(cst.handling_market_per_move)
    assert normal.x_max - expensive_unload.x_max == pytest.approx(containers * 2 / E)


def test_tornado_evaluates_lower_congestion_instead_of_reusing_base():
    p = dict(base(), congestion_factor=1.15)
    row, = (r for r in tornado(p, CST, CH, DH, params_meta=P) if r["key"] == "congestion_factor")
    assert row["low"] == pytest.approx(evaluate(base(), CST, CH, DH).x_max)
    assert row["low"] < row["base"]


def test_tornado_includes_kh_readiness_and_road_departure():
    p = base()
    rows = {r["key"]: r for r in tornado(p, CST, CH, DH, params_meta=P)}
    row = rows["kh_ready_h"]
    assert row["low"] == pytest.approx(evaluate(dict(p, kh_ready_h=2.0), CST, CH, DH).x_max)
    assert row["high"] == pytest.approx(evaluate(dict(p, kh_ready_h=3.0), CST, CH, DH).x_max)
    row = rows["road_departure_h"]
    assert row["low"] == pytest.approx(evaluate(dict(p, road_departure_h=4.0), CST, CH, DH).x_max)
    # Heavy trucks cannot leave before the 05:00 night-ban end; at 06:00 the early window is missed.
    assert row["low"] == pytest.approx(row["base"])
    assert row["high"] is None


def test_ring_and_best_candidate():
    p = base()
    res = evaluate_candidates(p, CST, CH)
    best = best_candidate(res, enforce_ring=True)
    assert best is not None and best.in_ring
    assert all(best.hub_per_eup <= r.hub_per_eup for r in res if r.in_ring and r.feasible)


def test_routing_respects_capacity_and_windows():
    p = base()
    veh = vehicle_spec("van_electric", p)
    stops = merge_by_customer(build_shipments(p))
    r = solve_vrptw((DH.lat, DH.lon), stops, veh, p, depot_detour=p["city_detour"], depot_speed=veh.v_city,
                    earliest_dep=p["ops_start"], load_h=p["load_time_lm"], time_limit_s=3)
    assert r.status == "ok"
    assert not r.unserved
    for rt in r.routes:
        assert rt.eup <= veh.cap_eup + 1e-6
        assert rt.kg <= veh.cap_kg + 1e-6
        assert rt.start_h >= p["ops_start"] - 1e-6


@pytest.mark.parametrize(("work", "drive", "heavy", "expected"), [
    (6.0, 4.0, True, 0.0), (6.1, 4.0, True, 0.5), (9.5, 4.0, True, 0.75), (5.0, 4.6, True, 0.75),  # ARV 1 Art. 8
    (5.5, 0, False, 0.0), (5.6, 0, False, 0.25), (7.5, 0, False, 0.5), (9.5, 0, False, 1.0),      # ArG Art. 15
])
def test_legal_break_rules(work, drive, heavy, expected):
    from cst.model import legal_break_h
    assert legal_break_h(work, drive, heavy) == expected


def test_long_truck_tour_gets_a_break_inside_the_window():
    p = base()
    with_breaks = evaluate(p, CST, CH, DH)
    without = evaluate(dict(p, legal_breaks=False), CST, CH, DH)
    assert all(b.break_h == 0 for b in without.road.blocks + without.hub.blocks)
    long_tour = max(with_breaks.road.blocks, key=lambda b: b.shift_work_h)
    assert long_tour.shift_work_h > 6
    assert long_tour.break_h == pytest.approx(0.5)
    assert long_tour.break_in_window_h == pytest.approx(0.5)
    plain = next(b for b in without.road.blocks if b.label == long_tour.label and b.window == long_tour.window)
    assert long_tour.t_end == pytest.approx(plain.t_end + 0.5)
    assert with_breaks.road.per_eup > without.road.per_eup
    # Truck shifts over 6 h (ARV 1) and van shifts over 5.5 h (ArG) always get a break.
    for b in with_breaks.road.blocks:
        assert b.shift_work_h <= 6 + 1e-9 or b.break_h > 0
    for b in with_breaks.hub.blocks:
        assert b.shift_work_h <= 5.5 + 1e-9 or b.break_h > 0


def test_cst_containers_count_whole_pallets_and_pooled_roll_containers():
    from cst.demand import Shipment
    ship = lambda seg, eup: Shipment("x", "x", 47.37, 8.52, seg, "A", eup, eup * 300, "early")
    # 1.0 EUP grocer = 1 container; 0.4 EUP restaurant = 0.8 -> 1 roll container; 2 per container
    ships = [ship("grocer", 1.0), ship("grocer", 1.2), ship("restaurant", 0.4), ship("restaurant", 0.4),
             ship("restaurant", 0.4)]
    assert cst_containers(ships, CST) == 1 + 2 + 2  # 3 pallets + ceil(3 roll containers / 2)
    assert cst_containers([], CST) == 0
