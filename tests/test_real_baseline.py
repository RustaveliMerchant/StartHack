"""Realistic road baseline from today's wholesaler depots (offline, bundled OSRM cache)."""

import pytest

from cst.cst_data import CSTDataMissing, load_cst_data

try:
    CST = load_cst_data()
except CSTDataMissing:
    pytest.skip("CST-Datenpaket nicht vorhanden", allow_module_level=True)

from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import evaluate
from cst.params import build_params, defaults
from cst.real_baseline import DEPOTS, real_baseline, road_km, vorlauf_per_eup
from cst.static_params import static_values

P = build_params(CST)
CH = CONSOLIDATION_HUBS["haerkingen"]
DH = DH_CANDIDATES["k4_gueterbahnhof"]


@pytest.fixture(scope="module")
def p():
    q = defaults(P)
    q.update(static_values(P, CST))
    return q


@pytest.fixture(scope="module")
def scenario(p):
    return evaluate(p, CST, CH, DH)


def test_depot_distances_come_from_bundled_road_cache(p):
    for depot in DEPOTS.values():
        assert 20 < road_km(depot.loc, CH, p) < 150


def test_merge_keeps_volume_and_sums_costs(scenario, p):
    B = real_baseline(scenario, p, CST)
    assert B.road_real.eup_day == pytest.approx(scenario.road.eup_day)
    assert B.road_real.cost_day == pytest.approx(sum(leg.chain.cost_day for leg in B.legs))
    assert {leg.shipper for leg in B.legs} == {s.shipper for s in scenario.ships}
    assert B.road_kh is scenario.road and B.hub is scenario.hub


def test_x_max_relations(scenario, p):
    B = real_baseline(scenario, p, CST)
    assert B.x_max_kh == pytest.approx(scenario.x_max)
    assert B.x_max_real == pytest.approx(B.road_real.per_eup - B.hub.per_eup)
    assert B.x_max_real_vorlauf == pytest.approx(B.x_max_real - B.vorlauf_chf_eup)
    assert B.vorlauf_chf_eup > 0


def test_nearby_depots_make_the_road_cheaper(scenario, p):
    winterthur = real_baseline(scenario, p, CST)
    rothenburg = real_baseline(scenario, p, CST, {"A": "pistor_rothenburg", "B": "pistor_rothenburg"})
    assert winterthur.road_real.per_eup < rothenburg.road_real.per_eup
    assert winterthur.road_real.per_eup < scenario.road.per_eup


def test_vorlauf_grows_with_distance(p):
    near_km, near = vorlauf_per_eup(DEPOTS["pistor_rothenburg"].loc, CH, p, CST)
    far_km, far = vorlauf_per_eup(DEPOTS["transgourmet_winterthur"].loc, CH, p, CST)
    assert near_km < far_km and near < far
