"""config/variables.json and the quick sidebar controls."""

import json

import pytest

from cst.controls import (QUICK_PARAM_KEYS, VARIABLES_FILE, VariablesError, apply_variables, dump_variables,
                          load_variables)
from cst.params import GROUPS, Param


def registry():
    return {
        "eup_grocer": Param("eup_grocer", "x", "Szenario & Nachfrage", 1.0, "EUP", 0.1, 4.0, 0.1),
        "bundling": Param("bundling", "x", "Szenario & Nachfrage", True, kind="toggle"),
        "lm_vehicle": Param("lm_vehicle", "x", "Letzte Meile", "van_electric", kind="select",
                            options={"van_electric": "E", "cargo_bike": "B"}),
        "ring_min": Param("ring_min", "x", "Hauptlauf (Funicular)", 45, "km", 30, 60, 1),
        "ring_max": Param("ring_max", "x", "Hauptlauf (Funicular)", 55, "km", 40, 80, 1),
    }


def test_json_values_become_defaults():
    out = apply_variables(registry(), {"eup_grocer": 2.0, "bundling": False, "lm_vehicle": "cargo_bike"})
    assert (out["eup_grocer"].default, out["bundling"].default, out["lm_vehicle"].default) == (2.0, False, "cargo_bike")
    assert out["ring_min"].default == 45


@pytest.mark.parametrize("values", [
    {"eup_grocer": 9.0},                 # outside slider range
    {"bundling": "ja"},                  # toggle needs a bool
    {"lm_vehicle": "zeppelin"},          # not an option
    {"wage_year": 70000},                # CST workbook value / unknown key
    {"ring_min": 60, "ring_max": 50},    # inverted ring
])
def test_invalid_values_are_rejected(values):
    with pytest.raises(VariablesError):
        apply_variables(registry(), values)


def test_roundtrip(tmp_path):
    reg = registry()
    path = tmp_path / "v.json"
    path.write_text(dump_variables(reg, GROUPS, {"ch": "haerkingen", "dh": "auto", "main_haul": 0.0}))
    values, selection = load_variables(path)
    assert apply_variables(reg, values) == reg
    assert selection["ch"] == "haerkingen"


def test_shipped_file_is_valid_and_has_no_cst_values():
    from cst.cst_data import CSTDataMissing, load_cst_data
    from cst.drivers import DRIVER_PARAMS
    from cst.params import build_params
    from cst.static_params import STATIC_KEYS, split_params

    values, _ = load_variables()
    assert not values.keys() & STATIC_KEYS
    assert {"eup_grocer", "eup_restaurant", "bundling", "ops_start", "ring_min", "ring_max", "lm_vehicle",
            "stop_time_min", "handling_min_per_eup", "wtp_A_window_price", "wtp_B_window_price",
            "wtp_A_window_acceptance", "wtp_B_window_acceptance"} == QUICK_PARAM_KEYS
    json.loads(VARIABLES_FILE.read_text(encoding="utf-8"))
    try:
        cst = load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")
    _, adjustable = split_params(build_params(cst) | DRIVER_PARAMS)
    assert values.keys() == adjustable.keys()
    apply_variables(adjustable, values)
