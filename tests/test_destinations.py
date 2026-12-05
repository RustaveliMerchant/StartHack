"""Destination selection: filtering, click mapping and routing of the selection only."""

import pytest

from cst.demand import Shipment
from cst.destinations import filter_shipments, nearest_customer, route_rows, solve_selected, toggle
from cst.model import Location, VehicleSpec

DEPOT = Location("Hub", 47.38, 8.52)
VAN = VehicleSpec("van_electric", 0.6, 48, 2, 250, False, False, 20)


@pytest.fixture
def p():
    return {
        "city_detour": 1.3, "stop_time_min": 2, "unload_min_per_t": 4,
        "ops_start": 5, "early_start": 5, "early_end": 7, "morning_end": 10, "day_end": 16,
        "night_ban_end": 5, "max_shift_h": 8, "offhours": 0, "load_time_lm": 0.25, "bundling": True,
    }


def ship(cid, k, shipper="A", window="morning"):
    return Shipment(cid, f"Kunde {cid}", 47.375 + 0.001 * k, 8.515 + 0.002 * k, "grocer", shipper, 0.4, 60, window)


@pytest.fixture
def ships():
    out = [ship(f"node/{k}", k) for k in range(10)]
    out.append(ship("node/3", 3, shipper="B"))  # same customer, second shipper
    return out


def test_filter_none_or_empty_keeps_all(ships):
    assert filter_shipments(ships, None) == ships
    assert filter_shipments(ships, set()) == ships


def test_filter_keeps_all_shipments_of_selected_customers(ships):
    out = filter_shipments(ships, {"node/3", "node/7", "missing"})
    assert {s.customer for s in out} == {"node/3", "node/7"}
    assert len(out) == 3


def test_nearest_customer_and_toggle(ships):
    s = ships[4]
    assert nearest_customer(ships, s.lat + 0.0001, s.lon) == "node/4"
    assert nearest_customer(ships, 47.0, 8.0) is None
    assert toggle({"a"}, "b") == {"a", "b"}
    assert toggle({"a", "b"}, "a") == {"b"}


@pytest.mark.parametrize("bundling", [True, False])
def test_solve_selected_serves_exactly_the_selection(ships, p, bundling):
    p["bundling"] = bundling
    selected = {"node/1", "node/3", "node/5", "node/8"}
    results = solve_selected(p, DEPOT, filter_shipments(ships, selected), (VAN,), time_limit_s=0.6)
    served = {rr.stops[k].customer for rr in results.values() for r in rr.routes for k in r.stops}
    assert served == selected
    assert all(not rr.unserved for rr in results.values())
    rows = route_rows(results)
    assert len(rows) == sum(rr.tours for rr in results.values())
    assert [r["Tour"] for r in rows] == list(range(1, len(rows) + 1))


def test_solve_selected_empty(p):
    assert solve_selected(p, DEPOT, [], VAN, time_limit_s=0.5) == {}
