from datetime import date

import pytest

from cst.backtest import BacktestRun, HourlyTraffic, bpr_factor, run_backtest, summarize, traffic_factors
from cst.chains import road_view
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import Shipment, build_shipments
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import evaluate, tour_block, vehicle_spec
from cst.params import build_params, defaults
from cst.roadnet import road_network


MONDAY = date(2026, 11, 30)
SATURDAY = date(2026, 12, 5)


def synthetic_week(motorway=0, citywide=0, district4=None):
    data = {"motorway": [motorway] * 24, "citywide": [citywide] * 24,
            "districts": {"4": [district4] * 24}}
    return {"days": {day.isoformat(): data for day in (MONDAY, SATURDAY)}}


@pytest.fixture
def scenario():
    try:
        cst = load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")
    p = defaults(build_params(cst))
    return p, cst, CONSOLIDATION_HUBS["haerkingen"], DH_CANDIDATES["k4_gueterbahnhof"]


def test_bpr_and_axis_factors():
    assert bpr_factor(0, 900) == 1
    assert bpr_factor(900, 900) == pytest.approx(1.15)
    assert bpr_factor(450, 900) == pytest.approx(1 + 0.15 / 16)
    with pytest.raises(ValueError):
        bpr_factor(800, 0)
    with pytest.raises(ValueError):
        bpr_factor(-1, 900)

    week = synthetic_week(motorway=4000, citywide=450, district4=900)
    factors = traffic_factors(week, [4, 5])[MONDAY]
    assert factors["motorway"] == pytest.approx([1.15] * 24)
    assert factors["city"] == pytest.approx([bpr_factor(675, 900)] * 24)
    assert traffic_factors(week, [5], motorway=False)[MONDAY]["motorway"] == [1] * 24
    assert traffic_factors(week, [5])[MONDAY]["city"] == pytest.approx([bpr_factor(450, 900)] * 24)


def test_integrates_across_hour_and_date_boundaries():
    traffic = HourlyTraffic(MONDAY, {
        MONDAY: {"motorway": [1] * 6 + [2] * 18},
        date(2026, 12, 1): {"motorway": [1] * 24},
    })
    assert traffic.travel("motorway", 5.75, 0.5) == pytest.approx(0.75)
    assert traffic.travel("motorway", 6.5, -0.5) == pytest.approx(-0.75)
    assert traffic.travel("motorway", 23.5, 0.5) == pytest.approx(0.75)


def test_city_traffic_reads_the_arrival_hour(scenario):
    p, *_ = scenario
    p = road_view(p)
    veh = vehicle_spec("van_diesel", p)
    stop = Shipment("1", "x", 47.38, 8.52, "grocer", "A", 1.0, 300.0, "early")
    reference = tour_block("t", "early", [stop], veh, 45, 60, 5.5, 0.5, p, 2.9)
    profile = HourlyTraffic(MONDAY, {MONDAY: {
        "motorway": [1] * 24,
        "city": [1] * 6 + [2] * 18,
    }})
    delayed = tour_block("t", "early", [stop], veh, 45, 60, 5.5, 0.5, p, 2.9,
                         traffic=profile, approach_axis="motorway")
    assert delayed.t_arr == pytest.approx(reference.t_arr)
    assert delayed.avg_in_area_h > reference.avg_in_area_h
    assert delayed.cost > reference.cost


def test_no_traffic_reproduces_baseline_at_same_clock(scenario):
    p, cst, ch, dh = scenario
    ready = 2
    params = dict(p, kh_ready_h=ready, congestion_factor=1,
                  road_departure_h=ready + p["road_dep_wait"] + p["load_time_road"])
    ships = build_shipments(p)
    baseline = evaluate(params, cst, ch, dh, ships, fetch_roads=False)
    runs = run_backtest(synthetic_week(), p, cst, ch, dh, ships, hours=(ready,))
    assert len(runs) == 1
    run = runs[0]
    assert run.day == MONDAY
    assert run.road_feasible == baseline.road.feasible
    assert run.cst_feasible == baseline.hub.feasible
    assert run.road_chf_per_eup == pytest.approx(baseline.road.per_eup)
    assert run.cst_chf_per_eup == pytest.approx(baseline.hub.per_eup)
    assert run.x_max == pytest.approx(baseline.x_max)
    assert run.road_time_h == pytest.approx(baseline.road.lead_time_h)
    assert run.cst_time_h == pytest.approx(baseline.hub.lead_time_h)
    late = run_backtest(synthetic_week(), p, cst, ch, dh, ships, hours=(23,), window="early")[0]
    assert not late.road_feasible and not late.cst_feasible
    assert late.x_max is None and late.saved_chf_per_eup is None and late.saved_min is None


def test_backtest_keeps_transfer_routing_offline(scenario, monkeypatch):
    p, cst, ch, dh = scenario
    p = dict(p, transfer_share=100)
    ships = build_shipments(p)[:4]
    network = road_network()
    table = network.table

    def offline_table(*args, fetch=True, **kwargs):
        assert fetch is False
        return table(*args, fetch=False, **kwargs)

    monkeypatch.setattr(network, "table", offline_table)
    assert run_backtest(synthetic_week(), p, cst, ch, dh, ships, hours=(2,))


def test_summary_uses_comparable_cases_and_price_includes_main_haul():
    runs = [
        BacktestRun(MONDAY, 2, True, True, 2, 1, 80, 60, 30),
        BacktestRun(MONDAY, 3, True, True, 1, 1.5, 60, 65, 5),
        BacktestRun(MONDAY, 4, True, True, 1, 1, 70, 70, 10),
        BacktestRun(MONDAY, 5, True, False, 2, None, 60, None, None),
        BacktestRun(MONDAY, 6, False, True, None, 1, None, 70, None),
    ]
    summary = summarize(runs)
    assert summary.total == 5
    assert summary.comparable == 3
    assert summary.road_only == summary.cst_only == 1
    assert summary.faster_pct == summary.cheaper_pct == pytest.approx(100 / 3)
    assert summary.mean_saved_min == pytest.approx(10)
    assert summary.mean_saved_chf_per_eup == pytest.approx(5)
    assert summary.p90_saved_min == pytest.approx(48)
    assert summary.x_max_p10_p50_p90 == pytest.approx([6, 10, 26])
    assert summarize(runs[-2:]).faster_pct is None
