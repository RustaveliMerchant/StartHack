import pytest

from cst.baseline import Costs, compare
from cst.model import ChainResult, Location, ScenarioResult, TourBlock


def scenario(road_day, hub_day, eup=10):
    location = Location("Depot", 47, 8)
    block = TourBlock("A", "day", 2, eup, 100, tours=2, vehicles=1)
    road = ChainResult("Strasse", eup, [block], {"Fahrt": road_day}, co2_kg_day=12, lead_time_h=4)
    hub = ChainResult("Hub", eup, items={"Fahrt": hub_day}, co2_kg_day=3, lead_time_h=2)
    return ScenarioResult(road, hub, location, location, [])


P = {"operating_days": 250, "wage_year": 60000, "social_rate": 20}


@pytest.mark.parametrize("price, delta, pct", [(0, -2, -20), (2, 0, 0), (3, 1, 10)])
def test_cost_difference_against_road(price, delta, pct):
    cmp = compare(scenario(100, 80), P, price)
    assert cmp.road.costs == Costs(10, 100, 25000)
    assert cmp.hub.costs == Costs(8, 80, 20000)
    assert cmp.delta.costs == Costs(-2, -20, -5000)
    assert cmp.delta.percent == -20
    assert cmp.x_max == 2
    assert cmp.delta_with_haul.costs == Costs(delta, 10 * delta, 2500 * delta)
    assert cmp.delta_with_haul.percent == pytest.approx(pct)
    assert (cmp.road.staff.drivers, cmp.hub.staff.drivers) == (1, 0)
    assert cmp.road.staff.cost_year == 72000
    assert (cmp.road.co2_kg_day, cmp.hub_with_haul.co2_kg_day) == (12, 3)
    assert (cmp.road.lead_time_h, cmp.hub_with_haul.lead_time_h) == (4, 2)


def test_zero_volume_and_zero_baseline():
    cmp = compare(scenario(0, 0, eup=0), P, 7)
    assert cmp.delta_with_haul.costs == Costs(0, 0, 0)
    assert cmp.delta_with_haul.percent is None
    assert cmp.delta.percent is None


def test_negative_break_even_with_default_price():
    cmp = compare(scenario(80, 100), P)
    assert cmp.x_max == -2
    assert cmp.hub_with_haul == cmp.hub
    assert cmp.delta.percent == 25


def test_infeasible_chain_has_no_cost_comparison():
    result = scenario(100, 80)
    result.road.feasible = False
    result.road.lead_time_h = None

    cmp = compare(result, P, 2)

    assert not cmp.road.feasible
    assert cmp.hub.feasible
    assert cmp.road.lead_time_h is None
    assert cmp.x_max is cmp.delta is cmp.delta_with_haul is None
