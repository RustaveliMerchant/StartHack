import math

import pytest

from cst.cst_data import CSTDataMissing, load_cst_data

try:
    CST = load_cst_data()
except CSTDataMissing:  # CST data is local-only; CI without it skips these tests
    pytest.skip("CST-Datenpaket nicht vorhanden", allow_module_level=True)

from cst.demand import Shipment, build_shipments, merge_by_customer
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES, best_candidate, evaluate_candidates
from cst.model import evaluate, handling_rate, tour_block, vehicle_spec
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


def test_monotonic_effects():
    p = base()
    x0 = evaluate(p, CST, CH, DH).x_max
    assert evaluate(dict(p, handling_level=100), CST, CH, DH).x_max < x0
    assert evaluate(dict(p, congestion_factor=1.5), CST, CH, DH).x_max > x0
    assert evaluate(dict(p, wage_year=p["wage_year"] * 1.3), CST, CH, DH).x_max < x0


def test_handling_rate_bases():
    p = base()
    assert handling_rate(dict(p, cost_basis="market"), CST) == pytest.approx(CST.handling_market_per_move)
    lo = handling_rate(dict(p, handling_level=0), CST)
    hi = handling_rate(dict(p, handling_level=100), CST)
    assert lo == pytest.approx(CST.handling_full_cost("low"))
    assert hi == pytest.approx(CST.handling_full_cost("high"))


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
