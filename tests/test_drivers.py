import pytest

from cst.drivers import drivers_from_routes, drivers_needed
from cst.model import ChainResult, TourBlock
from cst.routing import Route, RoutingResult


P = {"operating_days": 251, "wage_year": 60000, "social_rate": 20}


def test_empty():
    analytic = drivers_needed(ChainResult("leer", 0), P)
    assert analytic == drivers_from_routes({}, P)
    assert (analytic.tours_year, analytic.drivers, analytic.cost_year) == (0, 0, 0)


@pytest.mark.parametrize("options, drivers, binding", [
    ({}, 6, "Fahrtenlimit"),  # 10 * 251 / 500, rounded up
    ({"driver_tour_limit": 1}, 2510, "Fahrtenlimit"),
    ({"driver_limit_period": "day", "driver_tour_limit": 1}, 10, "Fahrtenlimit"),
    ({"driver_limit_period": "day", "driver_tour_limit": 4}, 5, "Gleichzeitigkeit"),
])
def test_window_peak_and_limit(options, drivers, binding):
    blocks = [TourBlock("A", "early", 3, 3, 30, tours=4, vehicles=2),
              TourBlock("B", "early", 4, 4, 40, tours=4, vehicles=3),
              TourBlock("A", "day", 2, 2, 20, tours=2, vehicles=1)]
    result = drivers_needed(ChainResult("Strasse", 9, blocks), P | options)
    assert (result.tours_year, result.vehicles) == (2510, 5)
    assert (result.drivers, result.binding) == (drivers, binding)
    assert result.cost_year == pytest.approx(drivers * 72000)


def test_routed_fleet_chains_adjacent_tours_per_dispatch_group():
    def route(start, end):
        return Route([], 1, end - start, start, end, 1, 10, 10, "van")

    groups = {"A": RoutingResult([route(5, 6), route(6, 8), route(7, 8)]),
              "B": RoutingResult([route(5, 7)])}
    staff = drivers_from_routes(groups, P)
    assert (staff.tours_year, staff.vehicles, staff.drivers) == (1004, 3, 3)
    assert staff.binding == "Gleichzeitigkeit"
