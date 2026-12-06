"""Additional revenue streams: hand calculations, single counting, undefined Margin."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from cst.cst_data import CSTDataMissing, load_cst_data

try:
    CST = load_cst_data()
except CSTDataMissing:  # CST data is local-only; CI without it skips these tests
    pytest.skip("CST-Datenpaket nicht vorhanden", allow_module_level=True)

from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import evaluate, handling_rate
from cst.params import REVENUE_GROUP, build_params, defaults
from cst.revenue import (build_revenue, peak_vehicles, return_quantity, sensitivity,
                         x_max_with_extras)
from cst.wtp import aggregate, build_matrix

P = build_params(CST)
CH = CONSOLIDATION_HUBS["haerkingen"]
DH = DH_CANDIDATES["k4_gueterbahnhof"]


def base():
    return defaults(P)


@pytest.fixture(scope="module")
def scenario():
    return evaluate(base(), CST, CH, DH)


def streams(p, s):
    result = build_revenue(p, CST, s)
    return result, {stream.key: stream for stream in result.streams}


def test_defaults_inside_param_bounds():
    rev = {k: prm for k, prm in P.items() if prm.group == REVENUE_GROUP}
    assert len(rev) >= 10
    for key, prm in rev.items():
        assert prm.min <= prm.default <= prm.max, key
        if prm.source != "CST":
            assert prm.source == "Annahme", key


def test_returns_hand_calculation(scenario):
    p = base()
    _, s = streams(p, scenario)
    recipients = len({x.customer for x in scenario.ships})
    qty = recipients * p["rev_return_share"] / 100 * p["rev_return_eup"]
    rate = handling_rate(p, CST)
    price = p["rev_return_price_pct"] / 100 * scenario.road.per_eup
    returns = qty / p["rev_return_eup"]
    cost = qty * 2 * rate + returns * p["rev_return_stop_min"] / 60 * p["van_electric_fix"]
    assert s["returns"].revenue_chf_day == pytest.approx(qty * price)
    assert s["returns"].cost_chf_day == pytest.approx(cost)


def test_returns_from_goods_transfer_are_not_charged_twice():
    p = dict(base(), transfer_share=50, transfer_forward_share=0)
    sc = evaluate(p, CST, CH, DH)
    qty, costed = return_quantity(p, sc)
    assert costed
    assert qty == pytest.approx(sum(t.pickup.eup for t in sc.transfers if t.returns_to_depot))
    _, s = streams(p, sc)
    assert s["returns"].cost_chf_day == 0  # cost already sits in the hub chain


def test_empties_hand_calculation_and_no_double_count_with_returns(scenario):
    p = base()
    _, s = streams(p, scenario)
    return_eup, _ = return_quantity(p, scenario)
    carriers = scenario.hub.eup_day * p["rev_empties_share"] / 100 - return_eup
    rate = handling_rate(p, CST)
    revenue = carriers * (CST.pallet_exchange_share * scenario.road.per_eup
                          + p["rev_empties_moves"] * CST.handling_market_per_move)
    assert s["empties"].revenue_chf_day == pytest.approx(revenue)
    assert s["empties"].cost_chf_day == pytest.approx(carriers * p["rev_empties_moves"] * rate)
    # More returns leave fewer empty carriers.
    _, more = streams(dict(p, rev_return_share=50), scenario)
    assert more["empties"].revenue_chf_day < s["empties"].revenue_chf_day


def test_area_hand_calculation(scenario):
    p = base()
    _, s = streams(p, scenario)
    peak = peak_vehicles(scenario, p["load_time_lm"])
    assert 0 < peak <= scenario.hub.extra["drivers"]
    free = (scenario.hub.extra["drivers"] - peak) * p["fleet_m2"]
    expected = free * scenario.hub.extra["m2_cost"] * p["rev_area_occupancy"] / 100 / p["operating_days"]
    assert s["area"].revenue_chf_day == pytest.approx(expected)
    assert s["area"].cost_chf_day == 0


def test_peak_vehicles_counts_overlap_only():
    blocks = [SimpleNamespace(feasible=True, vehicles=3, t_dep=5.25, t_end=7.0),
              SimpleNamespace(feasible=True, vehicles=2, t_dep=6.75, t_end=9.0),
              SimpleNamespace(feasible=True, vehicles=4, t_dep=10.25, t_end=12.0)]
    sc = SimpleNamespace(hub=SimpleNamespace(blocks=blocks))
    assert peak_vehicles(sc, 0.25) == 5  # 06:30–07:00: first and second block


def test_municipal_hand_calculation(scenario):
    p = dict(base(), rev_municipal_flat=26000, rev_municipal_eup=2, rev_municipal_margin=10)
    _, s = streams(p, scenario)
    assert s["municipal"].revenue_chf_day == pytest.approx(26000 / p["operating_days"] + 20)
    _, zero = streams(base(), scenario)
    assert zero["municipal"].net_chf_day == 0


def test_totals_count_each_source_once(scenario):
    p = base()
    result = build_revenue(p, CST, scenario)
    assert result.net_chf_day == pytest.approx(sum(s.revenue_chf_day - s.cost_chf_day for s in result.streams))
    assert result.net_chf_eup == pytest.approx(result.net_chf_day / scenario.hub.eup_day)
    wtp = aggregate(build_matrix(CST, p, scenario.ships), scenario.x_max)
    total = wtp.x_max_with_extras(result.net_chf_eup)
    assert total == pytest.approx(scenario.x_max + wtp.revenue_chf_eup + result.net_chf_eup)
    assert total == pytest.approx(x_max_with_extras(scenario.x_max, wtp.revenue_chf_eup, result.net_chf_eup))
    # WTP inputs do not change the additional revenue, and vice versa.
    q = dict(p, **{k: 0 for k in p if k.startswith("wtp_") and k.endswith("_acceptance")})
    assert build_revenue(q, CST, scenario).net_chf_eup == pytest.approx(result.net_chf_eup)
    q = dict(p, rev_return_share=0, rev_empties_share=0, rev_area_occupancy=0)
    assert aggregate(build_matrix(CST, q, scenario.ships), scenario.x_max).revenue_chf_eup == pytest.approx(
        wtp.revenue_chf_eup)
    # Margin itself stays the cost difference.
    assert scenario.x_max == pytest.approx(scenario.road.per_eup - scenario.hub.per_eup)


def test_undefined_x_max_stays_undefined(scenario):
    assert x_max_with_extras(None, 5.0, 3.0) is None
    blocked = replace(scenario, road=replace(scenario.road, feasible=False))
    assert blocked.x_max is None
    wtp = aggregate(build_matrix(CST, base(), blocked.ships), blocked.x_max)
    assert wtp.x_max_with_extras(build_revenue(base(), CST, blocked).net_chf_eup) is None


def test_sensitivity_covers_assumptions(scenario):
    rows = sensitivity(base(), CST, scenario, P)
    assert {r.key for r in rows} >= {"rev_return_share", "rev_empties_share", "rev_area_occupancy"}
    occupancy = next(r for r in rows if r.key == "rev_area_occupancy")
    assert occupancy.low_delta < 0 < occupancy.high_delta
