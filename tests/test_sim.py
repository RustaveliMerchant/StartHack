from time import perf_counter

import pytest

from cst.cst_data import CSTData, Vehicle
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import evaluate
from cst.params import build_params, defaults
from cst.sim import simulate_day


@pytest.fixture(scope="module")
def standard_day():
    # Synthetic data pack so CI exercises the simulator without the private CST workbook.
    van = Vehicle("Test-Lieferwagen", 0.9, 0.55, 62)
    truck = Vehicle("Test-LKW", 8, 1.2, 95)
    data = CSTData(
        source_file="synthetic-test",
        vehicles={"van_diesel": van, "van_electric": van, "truck18_diesel": truck, "truck18_electric": truck},
        rent={"inner_city": (100, 150), "city_edge": (80, 110), "cold": (170, 170)},
        handling_cost_items={"personnel": (2, 4, "synthetic-test"), "equipment": (1, 2, "synthetic-test")},
        cycle_time_s=35, container_eup=1.2, rc_per_container=3,
        capacity_per_dir_h=100, speed_m_s=12, wage_year=72_000, paid_hours_year=1_800,
    )
    p = defaults(build_params(data))
    result = evaluate(p, data, CONSOLIDATION_HUBS["haerkingen"], DH_CANDIDATES["k4_gueterbahnhof"])
    return p, data, result


def test_freight_is_delivered_or_reported_as_remaining(standard_day):
    p, data, result = standard_day
    normal = simulate_day(p, data, result).metrics
    assert normal.arrived_eup == pytest.approx(result.hub.eup_day)
    assert normal.delivered_eup == pytest.approx(normal.arrived_eup)

    without_staff = simulate_day(dict(p, sim_scenario="staff_outage", sim_staff=1), data, result).metrics
    assert without_staff.arrived_eup == pytest.approx(normal.arrived_eup)
    assert without_staff.delivered_eup == 0
    assert without_staff.hub_eup == pytest.approx(without_staff.arrived_eup)
    assert without_staff.arrived_eup == pytest.approx(without_staff.delivered_eup + without_staff.remaining_eup)
    assert without_staff.not_started_tours == without_staff.planned_tours


def test_funicular_outage_reduces_punctuality(standard_day):
    p, data, result = standard_day
    normal = simulate_day(p, data, result).metrics
    outage = simulate_day(dict(p, sim_scenario="funicular_outage", sim_outage_start_h=2.0,
                               sim_outage_min=360), data, result).metrics

    assert outage.demand_eup == pytest.approx(normal.demand_eup)
    assert outage.planned_tours == normal.planned_tours
    assert 0 < outage.on_time_share < normal.on_time_share
    assert outage.delayed_tours > normal.delayed_tours


def test_outage_until_midnight_leaves_freight_upstream(standard_day):
    p, data, result = standard_day
    stalled = simulate_day(dict(p, sim_scenario="funicular_outage", sim_outage_start_h=0,
                                sim_outage_min=24 * 60), data, result)
    assert stalled.metrics.upstream_eup == pytest.approx(result.hub.eup_day)
    assert stalled.metrics.arrived_containers == 0
    assert stalled.metrics.remaining_eup == 0
    assert stalled.metrics.on_time_share == 0
    assert stalled.minimum_staff is None


def test_standard_day_is_fast_and_repeatable(standard_day):
    start = perf_counter()
    day = simulate_day(*standard_day)
    assert perf_counter() - start < 2
    assert day == simulate_day(*standard_day)


@pytest.mark.parametrize(("start_h", "minutes", "hits"), [
    (2.0, 360, True),    # still active at the first possible Funicular arrival
    (2.0, 30, False),   # ends before freight can leave the consolidation hub
    (4.5, 60, True),     # inside the intake window
    (0.0, 60, False),   # ends before the first possible Funicular arrival
    (10.0, 240, False),  # midday, after the whole day's volume was delivered by ops_start
])
def test_outage_outside_intake_is_flagged_and_has_no_effect(standard_day, start_h, minutes, hits):
    p, data, result = standard_day
    normal = simulate_day(p, data, result)
    outage = simulate_day(dict(p, sim_scenario="funicular_outage", sim_outage_start_h=start_h,
                               sim_outage_min=minutes), data, result)
    assert outage.outage_delays_intake is hits
    assert not normal.outage_delays_intake
    if not hits:
        assert outage.metrics == normal.metrics
