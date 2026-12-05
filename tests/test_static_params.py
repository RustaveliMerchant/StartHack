from dataclasses import replace

import openpyxl
import pytest

from cst.cst_data import CSTDataMissing, find_data_file, load_cst_data
from cst.params import build_params
from cst.static_params import STATIC_KEYS, split_params, static_values


@pytest.fixture(scope="module")
def cst_data():
    try:
        return load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")


def test_split_params(cst_data):
    params = build_params(cst_data)
    static, adjustable = split_params(params)

    assert STATIC_KEYS <= params.keys()
    assert static.keys() == STATIC_KEYS
    assert static.keys().isdisjoint(adjustable)
    assert static | adjustable == params
    assert {"road_vehicle", "fuel_correction", "build_instead_of_rent"} <= adjustable.keys()
    for key in ("handling_level", "rent_level"):
        assert adjustable[key].source == "CST-Spanne"
        assert (adjustable[key].min, adjustable[key].max) == (0, 100)


def test_static_values_use_workbook(cst_data):
    params = build_params(cst_data)
    params["wage_year"] = replace(params["wage_year"], default=-1)
    values = static_values(params, cst_data)

    with find_data_file().open("rb") as file:
        workbook = openpyxl.load_workbook(file, data_only=True)
    assert values.keys() == STATIC_KEYS
    assert all(type(value) in (int, float) for value in values.values())
    assert values["wage_year"] == workbook.worksheets[8]["B6"].value


def test_static_values_read_numbers_from_workbook_text(cst_data, tmp_path):
    with find_data_file().open("rb") as file:
        workbook = openpyxl.load_workbook(file)
    workbook.worksheets[1]["A10"] = "Source: 2,000 operating hours and 245 days per year."
    workbook.worksheets[1]["A31"] = "Nachtfahrverbot (22.00–05.30 Uhr)."
    workbook.worksheets[4]["A30"] = "Zeitreferenz: 6,5 Min. pro 1'000 kg."
    workbook.worksheets[1]["A3"] = "Field data show about 125 and 130 kWh/100 km."
    path = tmp_path / "cst_data.xlsx"
    workbook.save(path)

    values = static_values(build_params(cst_data), replace(cst_data, source_file=str(path)))

    assert values["operating_days"] == 245
    assert values["night_ban_end"] == 5.5
    assert values["unload_min_per_t"] == 6.5
    assert values["kwh_per_km_truck18"] == 1.25
