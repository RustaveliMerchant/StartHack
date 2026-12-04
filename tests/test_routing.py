"""CVRPTW tests with synthetic loads and rates, independent of the CST workbook."""

import math

import pytest

from cst.demand import Shipment
from cst.geo import EARTH_R_KM
from cst.model import Location, VehicleSpec, vehicle_spec, window_bounds
from cst.routing import calibrate_k, shipment_groups, solve_hub_routes, solve_vrptw, vehicles_needed


DEPOT = (47.38, 8.52)
VAN = VehicleSpec("van", 0.6, 48, 2, 250, False, False, 20)
BIKE = VehicleSpec("cargo_bike", 0.1, 24, 0.5, 80, False, False, 12)


@pytest.fixture
def settings():
    return {
        "city_detour": 1.3, "stop_time_min": 2, "unload_min_per_t": 4,
        "ops_start": 5, "early_end": 7, "morning_end": 10, "day_end": 16,
        "night_ban_end": 5, "max_shift_h": 8, "offhours": 0,
    }


def stop(name, lon, *, eup=0.4, kg=60, window="morning", shipper="A"):
    return Shipment(name, name, DEPOT[0], lon, "grocer", shipper, eup, kg, window)


def solve(stops, settings, fleet=VAN, **kwargs):
    return solve_vrptw(DEPOT, stops, fleet, settings, depot_detour=settings["city_detour"],
                       depot_speed=None, earliest_dep=settings["ops_start"], load_h=0.25,
                       time_limit_s=0.3, **kwargs)


def test_capacity_dimensions_and_split_delivery(settings):
    stops = [
        stop("volume", 8.521, eup=2.6, kg=160),
        stop("payload", 8.522, eup=0.4, kg=310),
    ]
    result = solve(stops, settings)
    assert result.status == "ok"
    assert not result.unserved
    assert len(result.stops) == 4
    assert sorted(k for tour in result.routes for k in tour.stops) == list(range(4))
    assert sum(tour.eup for tour in result.routes) == pytest.approx(3)
    assert sum(tour.kg for tour in result.routes) == pytest.approx(470)
    assert all(tour.eup <= 2 and tour.kg <= 250 for tour in result.routes)


def test_arrivals_and_unreachable_windows(settings):
    p = settings | {"ops_start": 8, "max_shift_h": 2}
    stops = [
        stop("inverted", 8.521, window="early"),
        stop("nearby", 8.522, window="morning"),
        stop("too far", 10.52, window="morning"),
    ]
    result = solve(stops, p)
    assert result.status == "teilweise bedient"
    assert result.solver_status
    assert result.unserved == [0, 2]
    route, = result.routes
    assert route.stops == [1]
    arrival, = route.arrivals_h
    lo, hi = window_bounds("morning", p)
    assert lo <= arrival <= hi
    assert 8 <= route.start_h < arrival < route.end_h
    assert route.hours <= 2


def test_reports_empty_and_fully_unserved_runs(settings):
    empty = solve([], settings)
    assert empty.status == "leer"
    assert not empty.routes and not empty.unserved
    result = solve([stop("too far", 10.52, window="early")], settings)
    assert result.status == "keine Stopps bedient"
    assert result.unserved == [0]
    assert not result.routes


def test_mixed_fleet_uses_vehicle_capacities_and_costs(settings):
    stops = [
        stop("van only", 8.523, eup=2, kg=200),
        stop("bike eligible", 8.521),
    ]
    result = solve(stops, settings, (BIKE, VAN))
    assert not result.unserved
    routes = {route.vehicle: route for route in result.routes}
    assert routes[VAN.key].stops == [0]
    assert routes[BIKE.key].stops == [1]
    for v in (BIKE, VAN):
        route = routes[v.key]
        assert route.eup <= v.cap_eup
        assert route.kg <= v.cap_kg
        assert route.cost == pytest.approx(route.km * v.var + route.hours * v.fix)
    # Even sequential tours cannot share a physical vehicle across types.
    routes[VAN.key].start_h = routes[BIKE.key].end_h
    assert vehicles_needed(result.routes) == 2


def test_calibration_recovers_local_distance_without_depot_legs(settings):
    # Five equidistant customers on the equator. The shortest local path has
    # four 0.3 km edges, so k = 1.2 / sqrt(5 * 0.5) for one window and group.
    degree_step = math.degrees(0.3 / EARTH_R_KM)
    shipments = [Shipment(str(i), str(i), 0, (i + 1) * degree_step, "grocer", "A", 0.2, 10, "morning")
                 for i in range(5)]
    dh = Location("Depot", 0, 0)
    p = settings | {
        "bundling": True, "lm_vehicle": "cargo_bike", "load_time_lm": 0.25,
        "cargo_bike_var": 0.1, "cargo_bike_fix": 40, "cap_eup_bike": 1,
        "cap_kg_bike": 100, "v_bike": 12,
    }
    results = solve_hub_routes(p, dh, shipment_groups(shipments, bundled=True),
                               (vehicle_spec("cargo_bike", p),), 0.3)
    fit = calibrate_k(p, shipments, results, area_km2=0.5)
    assert fit == pytest.approx(1.2 / math.sqrt(5 * 0.5))
    assert 0.4 <= fit <= 1.5


def test_calibration_uses_same_stops_and_windows_as_analytical_groups(settings):
    stops = [
        stop("co-delivery", 8.521, window="early"),
        stop("co-delivery", 8.521, window="early", shipper="B"),
        stop("other", 8.526),
    ]
    depot = Location("Depot", *DEPOT)
    groups = shipment_groups(stops, bundled=True)
    rr = solve(groups["gebündelt"], settings)
    assert not rr.unserved and rr.local_km > 0
    p = settings | {"bundling": True}
    fit = calibrate_k(p, stops, {"gebündelt": rr}, area_km2=1)
    assert fit == pytest.approx(rr.local_km / (2 * settings["city_detour"]))
    rr.unserved = [1]
    assert calibrate_k(p, stops, {"gebündelt": rr}, area_km2=1) is None
