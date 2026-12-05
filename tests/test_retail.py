import pytest

from cst.cst_data import CSTDataMissing, load_cst_data
from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.params import build_params, defaults
from cst.retail import (FORMATS, RETAIL_DEFAULTS, best_per_count, classify, load_stores, plan_hubs,
                        retail_shipments, store_demand, total_eup, window_split)


@pytest.fixture
def scenario():
    try:
        cst = load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")
    return defaults(build_params(cst)), cst, CONSOLIDATION_HUBS["haerkingen"]


@pytest.mark.parametrize("tags,expected", [
    ({"shop": "supermarket", "brand": "Coop"}, ("Coop", "supermarket")),
    ({"shop": "convenience", "brand": "Coop Pronto"}, ("Coop", "convenience")),
    ({"shop": "department_store", "name": "Coop City"}, ("Coop", "department")),
    ({"shop": "supermarket", "name": "Denner"}, ("Denner", "small_supermarket")),
    ({"shop": "supermarket", "brand": "ALDI Suisse"}, ("Aldi", "discounter")),
    ({"shop": "convenience", "name": "Migrolino"}, ("Migros", "convenience")),
    ({"shop": "convenience", "name": "Avia Shop"}, None),
    ({"shop": "convenience", "name": "Chäs-Egge"}, None),
])
def test_classify(tags, expected):
    assert classify(tags) == expected


def test_stores_cover_city():
    stores = load_stores()
    assert len(stores) > 150
    assert {s.district for s in stores} == set(range(1, 13))
    assert all(s.format in FORMATS for s in stores)
    assert len({s.osm_id for s in stores}) == len(stores)


def test_demand_formula_and_allocation():
    r = dict(RETAIL_DEFAULTS)
    expected = (r["population"] * (1 + r["present_extra"] / 100) * r["kg_person_day"] * r["chain_share"] / 100
                / r["kg_per_eup"] * 7 / r["delivery_days"])
    assert total_eup(r) == pytest.approx(expected)
    demand = store_demand(load_stores(), r)
    assert sum(demand.values()) == pytest.approx(expected)
    # doubling the market share doubles every store's volume
    double = store_demand(load_stores(), dict(r, chain_share=2 * r["chain_share"]))
    assert all(double[k] == pytest.approx(2 * v) for k, v in demand.items())


def test_shipments_keep_volume_and_split():
    r = dict(RETAIL_DEFAULTS)
    stores = load_stores()
    demand = store_demand(stores, r)
    ships = retail_shipments(stores, demand, r, chilled_share=40)
    assert sum(s.eup for s in ships) == pytest.approx(sum(demand.values()))
    assert sum(window_split(r).values()) == pytest.approx(1)
    assert all(s.chilled_eup == pytest.approx(0.4 * s.eup) for s in ships)
    assert {s.shipper for s in ships} == {"C"}


def test_plan_hubs(scenario):
    p, cst, ch = scenario
    cands = {k: DH_CANDIDATES[k] for k in ("k4_gueterbahnhof", "k9_altstetten", "flughafen")}
    plans = plan_hubs(p, cst, ch, cands, dict(RETAIL_DEFAULTS), max_hubs=2)
    assert len(plans) == 3 + 3
    best = plans[0]
    assert best.feasible and best.x_max is not None
    assert best.x_max == pytest.approx(best.road_per_eup - best.hub_per_eup)
    for plan in plans:
        assert sum(h.eup for h in plan.hubs) == pytest.approx(plan.eup)
        assert sum(len(h.stores) for h in plan.hubs) == len(load_stores())
    assert set(best_per_count(plans)) == {1, 2}


def test_area_limit_and_fixed_cost(scenario):
    p, cst, ch = scenario
    cands = {k: DH_CANDIDATES[k] for k in ("k4_gueterbahnhof", "k9_altstetten")}
    free = plan_hubs(p, cst, ch, cands, dict(RETAIL_DEFAULTS, hub_fixed_chf_day=0), max_hubs=2)
    paid = plan_hubs(p, cst, ch, cands, dict(RETAIL_DEFAULTS, hub_fixed_chf_day=1000), max_hubs=2)
    two = lambda plans: next(pl for pl in plans if len(pl.keys) == 2)
    assert two(paid).hub_cost_day == pytest.approx(two(free).hub_cost_day + 1000)
    tight = plan_hubs(p, cst, ch, cands, dict(RETAIL_DEFAULTS, max_area_m2=100), max_hubs=2)
    assert not any(pl.feasible for pl in tight)
