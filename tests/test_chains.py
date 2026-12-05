"""The road chain is today's delivery: CST design values must not move it, and vice versa."""

import pytest

from cst.chains import ROAD_ALIASES, CouplingError, hub_view, road_view
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.params import CST_CHAIN, CST_KEYS, ROAD_CHAIN, ROAD_KEYS, build_params, defaults

try:
    CST = load_cst_data()
except CSTDataMissing:
    pytest.skip("CST-Datenpaket nicht vorhanden", allow_module_level=True)

from cst.location import CONSOLIDATION_HUBS, DH_CANDIDATES
from cst.model import evaluate

P = build_params(CST)
CH = CONSOLIDATION_HUBS["haerkingen"]
DH = DH_CANDIDATES["k4_gueterbahnhof"]
CST_GROUPS = {"Hauptlauf (Funicular)", "Distributionshub & Umschlag", "Letzte Meile"}
SHARED_IN_CST_GROUPS = {"unload_min_per_t", "max_shift_h", "legal_breaks"}  # customer unloading, law


def test_chain_tags_follow_the_sidebar_groups():
    assert CST_KEYS <= P.keys() and ROAD_KEYS <= P.keys()
    assert not CST_KEYS & ROAD_KEYS
    for key, prm in P.items():
        if prm.group == "Strasse (direkter LKW)" and key != "fuel_correction":  # rule 6: one cost basis
            assert prm.chain == ROAD_CHAIN, key
        if prm.group in CST_GROUPS and key not in SHARED_IN_CST_GROUPS:
            assert prm.chain == CST_CHAIN, key
    assert set(ROAD_ALIASES.values()) <= ROAD_KEYS
    assert set(ROAD_ALIASES) <= CST_KEYS


def test_views_hide_the_other_chain():
    p = defaults(P)
    road, hub = road_view(p), hub_view(p)
    with pytest.raises(CouplingError):
        road["kh_ready_h"]
    with pytest.raises(CouplingError):
        road.get("handling_level")
    with pytest.raises(CouplingError):
        hub["road_departure_h"]
    assert road["stop_time_min"] == p["road_stop_time_min"]
    assert hub["stop_time_min"] == p["stop_time_min"]
    assert road["early_start"] == hub["early_start"] == p["early_start"]


def _other_value(prm):
    if prm.kind == "toggle":
        return not prm.default
    if prm.kind == "select":
        return next(v for v in prm.options if v != prm.default)
    if prm.kind == "multiselect":
        return list(prm.options)[:1]
    return prm.max if prm.default != prm.max else prm.min


def test_defaults_give_the_same_comparison_as_before():
    r = evaluate(defaults(P), CST, CH, DH)
    early, = (b for b in r.road.blocks if b.window == "early")
    assert early.t_dep == pytest.approx(5.0)


@pytest.mark.parametrize("key", sorted(CST_KEYS))
def test_cst_values_do_not_move_the_road(key):
    p = defaults(P)
    base = evaluate(p, CST, CH, DH).road
    q = dict(p, **{key: _other_value(P[key])})
    if key == "ring_min":
        q["ring_max"] = max(q["ring_max"], q["ring_min"])
    road = evaluate(q, CST, CH, DH).road
    assert road.per_eup == pytest.approx(base.per_eup)
    assert road.feasible == base.feasible
    assert road.lead_time_h == pytest.approx(base.lead_time_h)
    assert road.co2_kg_day == pytest.approx(base.co2_kg_day)


@pytest.mark.parametrize("key", sorted(ROAD_KEYS))
def test_road_values_do_not_move_the_hub(key):
    p = defaults(P)
    base = evaluate(p, CST, CH, DH).hub
    hub = evaluate(dict(p, **{key: _other_value(P[key])}), CST, CH, DH).hub
    assert hub.per_eup == pytest.approx(base.per_eup)
    assert hub.feasible == base.feasible
