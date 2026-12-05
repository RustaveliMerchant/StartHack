from collections import Counter
from dataclasses import replace

import pytest

from cst.bundling import compare_stages, shipper_stages
from cst.cooling import Cooling
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import Shipment, build_shipments, harmonize_windows, merge_by_customer
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import VehicleSpec, delivery_groups, evaluate, tour_block
from cst.params import build_params, defaults
from cst.routing import solve_vrptw
from tests.test_routing import DEPOT, settings


@pytest.fixture
def scenario():
    try:
        cst = load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")
    return defaults(build_params(cst)), cst, CONSOLIDATION_HUBS["haerkingen"], DH_CANDIDATES["k4_gueterbahnhof"]


def test_overlap_keeps_each_whole_order_and_each_shipper_stop_count(scenario):
    p, *_ = scenario
    disjoint = build_shipments(p | {"overlap": 0})
    common = build_shipments(p | {"overlap": 100})

    def order_mix(ships):
        return Counter((s.shipper, s.eup, s.kg, s.window) for s in ships)

    assert order_mix(disjoint) == order_mix(common)
    a = {s.customer for s in common if s.shipper == "A"}
    b = {s.customer for s in common if s.shipper == "B"}
    assert len(a & b) == min(len(a), len(b))
    assert len(a) + len(b) == len(common)


def test_pooled_chains_use_same_orders_and_compatible_stops(scenario):
    p, *args = scenario
    q = p | {"road_pooling": True, "bundling": True, "harmonized_share": 100}
    original = build_shipments(q)
    result = evaluate(q, *args, original)
    assert result.ships == harmonize_windows(original, 100)
    for chain in (result.road, result.hub):
        assert chain.eup_day == pytest.approx(sum(s.eup for s in original))
        assert sum(b.kg for b in chain.blocks) == pytest.approx(sum(s.kg for s in original))
        assert sum(b.n_stops for b in chain.blocks) == len({s.customer for s in original})
    unpooled = evaluate(q | {"road_pooling": False}, *args, original)
    assert unpooled.ships == result.ships
    assert unpooled.hub.cost_day == result.hub.cost_day
    assert sum(b.n_stops for b in unpooled.road.blocks) == len(original)


def test_harmonization_merges_only_accepting_addresses():
    early = Shipment("X", "X", *DEPOT, "grocer", "A", 1, 200, "early")
    morning = replace(early, shipper="B", window="morning")
    assert len(merge_by_customer(harmonize_windows([early, morning], 0))) == 2
    merged, = merge_by_customer(harmonize_windows([early, morning], 100))
    assert (merged.eup, merged.kg, merged.window) == (2, 400, "morning")


def test_additive_shipper_stages_and_monotonic_hub_average(scenario):
    p, *args = scenario
    stages = compare_stages(p, *args, 8, 100)
    seed = stages[0].hub.eup_day
    assert [r.hub.eup_day for r in stages] == pytest.approx([n * seed for n in range(1, 9)])
    assert [r.road.eup_day for r in stages] == pytest.approx([r.hub.eup_day for r in stages])
    hub_costs = [r.hub.per_eup for r in stages]
    assert hub_costs == sorted(hub_costs, reverse=True)
    assert all(r.x_max is not None for r in stages)


def test_one_shipper_preserves_legacy_cost(scenario):
    p, *args = scenario
    p = p | {"overlap": 0, "share_restaurants": 0}
    original = evaluate(p, *args)
    seed, = shipper_stages(p, 1)
    assert seed == original.ships
    for pooled in (False, True):
        new, = compare_stages(p | {"road_pooling": pooled}, *args, 1, 100)
        assert [new.road.cost_day, new.hub.cost_day, new.x_max] == pytest.approx(
            [original.road.cost_day, original.hub.cost_day, original.x_max]
        )


@pytest.mark.parametrize(("cooling", "tours", "cost"), (
    (Cooling("separate", chilled_tour_cost=5), 2, 45),
    (Cooling("chamber", chamber_share=0.25, chamber_cost=7), 2, 54),
    (Cooling("boxes", box_cost=3, box_eup=0.5), 1, 32),
))
def test_cooling_options_by_hand(settings, cooling, tours, cost):
    p = settings | {"k_tsp": 0, "legal_breaks": False, "offhours": 0,
                    "stop_time_min": 0, "unload_min_per_t": 0}
    vehicle = VehicleSpec("van_electric", 0, 40, 4, 800, False, False, 20)
    # 3 EUP total, including 1.5 EUP cold. Loading costs CHF 20/tour.
    # Boxes cost 2 * ceil(0.75 / 0.5) * 3 CHF.
    ships = [Shipment(str(i), str(i), *DEPOT, "grocer", "A", 1.5, 250, "morning", 0.75, 125)
             for i in range(2)]
    blocks = [tour_block(label, w, group, vehicle, 0, 20, 7, 0.5, p, 1, cooling=cooling)
              for label, w, group in delivery_groups(ships, pooled=True, cooling=cooling)]
    assert sum(b.tours for b in blocks) == tours
    assert sum(b.cost for b in blocks) / 3 == pytest.approx(cost / 3)

    solved = solve_vrptw(DEPOT, ships, vehicle, p, depot_detour=1, depot_speed=None,
                         earliest_dep=7, load_h=0.5, time_limit_s=0.2, cooling=cooling)
    assert not solved.unserved
    assert len(solved.routes) == tours
    assert solved.cost / 3 == pytest.approx(cost / 3)
    for route in solved.routes:
        cold = sum(solved.stops[i].chilled_eup for i in route.stops)
        cold_kg = sum(solved.stops[i].chilled_kg for i in route.stops)
        if cooling.mode == "separate":
            assert cold == 0 or cold == route.eup
        elif cooling.mode == "chamber":
            assert cold <= 1
            assert route.eup - cold <= 3
            assert cold_kg <= 200
            assert route.kg - cold_kg <= 600


def test_cooling_mode_applies_to_supplied_shipments(scenario):
    # Regression (v1.5.0 integration): the app and the backtest pass their own shipments.
    p, cst, ch, dh = scenario
    q = dict(p, road_cooling_mode="separate", cst_cooling_mode="separate")
    own = evaluate(q, cst, ch, dh)
    supplied = evaluate(q, cst, ch, dh, build_shipments(q))
    assert supplied.hub.per_eup == pytest.approx(own.hub.per_eup)
    assert supplied.road.per_eup == pytest.approx(own.road.per_eup)
