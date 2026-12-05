"""Transfers share the delivery fleet and preserve the original outbound load."""

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import Shipment
from cst.model import ChainResult, Location, evaluate
from cst.routing import solve_vrptw
from cst.transfers import HUB_TRANSFER_ITEM, ROAD_TRANSFER_ITEM, Transfer, build_transfers
from tests.test_routing import DEPOT, VAN, settings, stop


def plan(stops, settings, transfers=(), **kwargs):
    p = settings | {"handling_min_per_eup": 3}
    return solve_vrptw(DEPOT, stops, VAN, p, depot_detour=p["city_detour"], depot_speed=None,
                       earliest_dep=p["ops_start"], load_h=0.25, time_limit_s=0.35,
                       transfers=transfers, **kwargs)


def order(name, *, eup=1.5, kg=150, returns=False, pickup="morning", delivery="morning"):
    source = stop(name, 8.521, eup=eup, kg=kg, window=pickup)
    target = stop("DH" if returns else f"Ziel {name}", DEPOT[1] if returns else 8.522,
                  eup=eup, kg=kg, window=delivery)
    return Transfer(source, target, returns, 0.1, 0.4)


def test_pickup_before_delivery_on_same_tour(settings):
    # Keep one vehicle so freight must be unloaded before the pickup.
    transfer = order("A", delivery="day")
    result = plan([stop("outbound", 8.524, eup=2, kg=250)], settings, (transfer,), max_tours=1)
    route, = result.routes
    pickup, delivery = result.transfer_stops[transfer.key]
    assert route.stops == [0, pickup, delivery]
    assert route.eup == 2
    assert route.kg == 250
    assert not result.unserved_transfers
    assert 7 <= route.arrivals_h[1] <= 10 <= route.arrivals_h[2] <= 16


@pytest.mark.parametrize(("eup", "kg"), [(1.2, 60), (0.4, 150)])
def test_transfer_load_never_exceeds_eup_or_kg(settings, eup, kg):
    transfers = (order("A", eup=eup, kg=kg), order("B", eup=eup, kg=kg))
    result = plan([], settings, transfers, max_tours=1)
    route, = result.routes
    assert not result.unserved
    assert not result.unserved_transfers
    load_eup = load_kg = 0.0
    pickups = {pickup for pickup, _ in result.transfer_stops.values()}
    for node in route.stops:
        shipment = result.stops[node]
        sign = 1 if node in pickups else -1
        load_eup += sign * shipment.eup
        load_kg += sign * shipment.kg
        assert 0 <= load_eup <= VAN.cap_eup
        assert 0 <= load_kg <= VAN.cap_kg
    assert load_eup == load_kg == 0


def test_returns_end_at_depot_and_share_a_tour(settings):
    transfers = (order("A", eup=0.5, kg=50, returns=True), order("B", eup=0.5, kg=50, returns=True))
    result = plan([stop("outbound", 8.524)], settings, transfers, max_tours=1)
    route, = result.routes
    assert not result.unserved_transfers
    deliveries = {delivery for _, delivery in result.transfer_stops.values()}
    assert set(route.stops[-2:]) == deliveries
    for node in deliveries:
        assert (result.stops[node].lat, result.stops[node].lon) == DEPOT
    assert route.end_h > route.arrivals_h[-1]


def test_impossible_transfers_are_dropped_as_pairs(settings):
    bad_window = order("A", pickup="day", delivery="early")
    too_heavy = order("B", kg=VAN.cap_kg + 1)
    result = plan([stop("outbound", 8.524)], settings, (bad_window, too_heavy))
    assert result.routes[0].stops == [0]
    assert result.unserved == [1, 2, 3, 4]
    assert result.unserved_transfers == {"A", "B"}
    assert result.incompatible_transfer_windows == {"A"}


def test_app_serves_most_transfers_with_standard_windows():
    try:
        load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")

    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
    assert not app.exception
    app.toggle(key="expert_mode").set_value(True).run()  # transfer settings live in the hidden menu
    app.slider(key="p_transfer_share").set_value(26)
    next(button for button in app.button if button.label == "▶ Touren optimieren").click()
    app.run()
    assert not app.exception
    metric = next(metric for metric in app.metric if metric.label == "Transfers bedient")
    served, total = map(int, metric.value.split(" / "))
    # The transfer scenario samples the current delivery addresses. Shared addresses
    # are eligible once, so a fixed count from the former demand model is stale.
    from cst.demand import build_shipments
    from cst.location import DH_CANDIDATES
    from cst.params import build_params, defaults

    p = defaults(build_params(load_cst_data())) | {"transfer_share": 26}
    assert total == len(build_transfers(build_shipments(p), DH_CANDIDATES["k4_gueterbahnhof"], p))
    assert total > 0
    assert served / total >= 0.8
    status_table = next(frame.value for frame in app.dataframe if "Distanzmatrix" in frame.value.columns)
    assert status_table.loc[status_table["Kette"] == "Hub", "Distanzmatrix"].str.contains("OSRM").any()

    app.selectbox(key="p_transfer_pickup_window").set_value("day")
    app.selectbox(key="p_transfer_delivery_window").set_value("early")
    app.run()
    assert not app.exception
    transfer_table = next(frame.value for frame in app.dataframe if "Transfer" in frame.value.columns)
    assert len(transfer_table) == total
    assert set(transfer_table["Status"]) == {"Nicht bedient (Zeitfenster unvereinbar)"}


def test_zero_transfers_preserve_original_routing(settings):
    shipments = [stop("outbound", 8.524)]
    p = settings | {"handling_min_per_eup": 3}
    original = solve_vrptw(DEPOT, shipments, VAN, p, depot_detour=p["city_detour"], depot_speed=None,
                           earliest_dep=p["ops_start"], load_h=0.25, time_limit_s=0.35)
    assert plan(shipments, settings, ()) == original
    route, = original.routes
    assert route.stops == [0]
    assert route.eup == 0.4
    assert route.kg == 60
    assert build_transfers(shipments, Location("DH", *DEPOT), {"transfer_share": 0}) == []


def test_generation_uses_central_matrix_and_excludes_incompatible_customers(monkeypatch):
    ships = [stop("A", 8.521), stop("B", 8.522), stop("C", 8.523), stop("A", 8.521, shipper="B"),
             replace(stop("D", 8.5211), segment="restaurant")]
    # B is geographically nearer to A, but the directed matrix prefers C.
    matrix = np.array([[0, 1, 2, 3, 1], [1, 0, 4, 2, 1], [2, 1, 0, 3, 1],
                       [3, 2, 3, 0, 1], [1, 1, 1, 1, 0]])
    monkeypatch.setattr("cst.transfers.road_matrix", lambda *args, **kwargs: (matrix, np.zeros_like(matrix)))
    p = {"transfer_share": 100, "transfer_forward_share": 100, "transfer_eup": 0.25,
         "kg_per_eup_grocer": 300, "kg_per_eup_restaurant": 200,
         "transfer_pickup_window": "early", "transfer_delivery_window": "morning", "city_detour": 1.3}
    dh = Location("DH", *DEPOT)
    transfers = build_transfers(ships, dh, p)
    assert transfers == build_transfers(list(reversed(ships)), dh, p)
    assert len(transfers) == 4
    first = transfers[0]
    assert (first.pickup.customer, first.pickup.shipper, first.delivery.customer) == ("A", "A", "C")
    assert (first.pickup.eup, first.pickup.kg, first.direct_km, first.courier_km) == (0.25, 75, 2, 6)
    assert transfers[-1].returns_to_depot
    assert isinstance(transfers[-1].delivery, Shipment)


def test_costs_include_transfer_travel_and_return_handling_without_inflating_eup(monkeypatch, settings):
    p = settings | {
        "transfer_share": 100, "transfer_forward_share": 0, "transfer_eup": 0.5,
        "kg_per_eup_grocer": 300, "transfer_pickup_window": "morning", "transfer_delivery_window": "morning",
        "lm_vehicle": "van_diesel", "cap_eup_van": 2, "van_diesel_var": 0.5, "van_diesel_fix": 40,
        "van_diesel_payload": 0.25, "v_city": 20, "handling_min_per_eup": 4,
        # the courier is a road service with its own values
        "road_cap_eup_van": 2, "road_v_city": 20, "road_stop_time_min": settings["stop_time_min"],
        "cost_basis": "market", "ef_van_diesel": 0.2,
    }
    dh = Location("DH", *DEPOT)
    shipment = stop("A", 8.521)
    cst = SimpleNamespace(handling_market_per_move=6, fuel_surcharge=0.1, congestion_surcharge=0.2)
    monkeypatch.setattr("cst.model.road_chain",
                        lambda *args, **kwargs: ChainResult("Strasse", 2, items={"Basis": 100}))
    monkeypatch.setattr("cst.model.hub_chain",
                        lambda *args, **kwargs: ChainResult("Hub", 2, items={"Basis": 80}))
    base = evaluate(p | {"transfer_share": 0}, cst, dh, dh, [shipment])
    assert base == evaluate({key: value for key, value in p.items() if not key.startswith("transfer_")},
                            cst, dh, dh, [shipment])

    scenario = evaluate(p, cst, dh, dh, [shipment])
    transfer, = scenario.transfers
    costs = scenario.transfer_costs
    service = (2 + 0.15 * 4 + 0.5 * 4) / 60
    assert costs.hub_hours == pytest.approx(transfer.direct_km / 20 + service)
    assert costs.courier_hours == pytest.approx(transfer.courier_km / 20 + service)
    assert costs.hub_handling == 3
    assert scenario.hub.items[HUB_TRANSFER_ITEM] == pytest.approx(
        (transfer.direct_km * 0.5 + costs.hub_hours * 40) * 1.3 + 3
    )
    assert scenario.road.items[ROAD_TRANSFER_ITEM] == pytest.approx(
        (transfer.courier_km * 0.5 + costs.courier_hours * 40) * 1.3 + 3
    )
    assert scenario.hub.eup_day == scenario.road.eup_day == 2
    assert scenario.x_max == pytest.approx(base.x_max + (costs.courier_cost - costs.hub_cost) / 2)
