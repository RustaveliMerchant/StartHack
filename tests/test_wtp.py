from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from cst.controls import apply_variables, load_variables
from cst.cst_data import CSTData, CSTDataMissing, Vehicle, load_cst_data
from cst.demand import Shipment
from cst.drivers import DRIVER_PARAMS
from cst.params import build_params, defaults, wtp_assumption_params
from cst.static_params import split_params
from cst.wtp import WTP_GROUP, aggregate, build_matrix, sensitivity


@pytest.fixture(scope="module")
def cst_data():
    try:
        return load_cst_data()
    except CSTDataMissing:
        pytest.skip("CST-Datenpaket nicht vorhanden")


@pytest.fixture
def benchmark():
    return CSTData("synthetic", vehicles={"van_electric": Vehicle("Van", 1, 0, 40)},
                   surcharge_by_0800=60, surcharge_by_1000=45, surcharge_by_1200=25,
                   surcharge_window_2h=20, offhours_surcharge=0.25, rent={"inner_city": (100, 300)})


@pytest.fixture
def settings():
    params = wtp_assumption_params()
    p = defaults({param.key: param for param in params})
    return dict(p, eup_grocer=1.0, eup_restaurant=0.4, operating_days=250)


@pytest.fixture
def shipments():
    return [
        Shipment("g", "Laden", 47.38, 8.52, "grocer", "A", 4, 400, "early"),
        Shipment("r", "Restaurant", 47.38, 8.52, "restaurant", "A", 2, 200, "morning"),
        Shipment("r", "Restaurant", 47.38, 8.52, "restaurant", "B", 2, 200, "morning"),
    ]


def test_workbook_anchors_and_evidence_per_cell(cst_data, settings, shipments):
    cells = build_matrix(cst_data, settings, shipments)
    assert len(cells) == 16
    assert {(c.segment.key, c.feature.key) for c in cells} == {
        (segment, feature) for segment in ("grocer", "restaurant", "A", "B")
        for feature in ("window", "emission_free", "early", "no_storage")
    }
    mean_lot = {"grocer": 4, "restaurant": 2, "A": 3, "B": 2}
    for cell in cells:
        per_send = mean_lot[cell.segment.key]
        if cell.feature.key == "window":
            expected = cst_data.surcharge_window_2h / per_send
            assert cell.evidence == "abgeleitet"
        elif cell.feature.key == "early":
            expected = min(cst_data.surcharge_by_0800,
                           cst_data.offhours_surcharge * cst_data.vehicles["van_electric"].fix_chf_h / 4) / per_send
            assert cell.evidence == "abgeleitet"
        elif cell.feature.key == "no_storage":
            low, high = cst_data.rent["inner_city"]
            expected = (low + high) / 500
            assert cell.evidence == "abgeleitet"
        else:
            expected = 0
            assert cell.reference is None
            assert cell.evidence == "Annahme"
        assert cell.chf_eup == pytest.approx(expected / 4)


def test_hand_calculation_prices_and_warehouse_upper_bound(benchmark, settings, shipments):
    p = dict(settings, wtp_A_window_price=100, wtp_A_early_price=100, wtp_A_no_storage_price=100)
    cells = {c.feature.key: c for c in build_matrix(benchmark, p, shipments) if c.segment.key == "A"}
    # A has 6 EUP across 2 sends. The assumed night portion is 15 min at a surcharge of 10 CHF/h.
    assert cells["window"].chf_eup == pytest.approx(20 / 3)
    assert cells["early"].chf_eup == pytest.approx(2.5 / 3)
    assert cells["no_storage"].chf_eup == pytest.approx(0.8)  # 200 CHF per year over 250 days


def _price_only_settings(settings):
    p = {key: 0 if key.endswith("_price") else value for key, value in settings.items()}
    return dict(p, wtp_A_emission_free_price=8, wtp_A_emission_free_acceptance=50,
                wtp_B_emission_free_price=12, wtp_B_emission_free_acceptance=25)


def test_weighted_revenue_equals_hand_calculation(benchmark, settings, shipments):
    cells = build_matrix(benchmark, _price_only_settings(settings), shipments)
    result = aggregate(cells, 10.5)
    # A ships 6/8 EUP, B ships 2/8. Contributions: 8 × .5 × .75 + 12 × .25 × .25 = 3.75.
    assert result.revenue_chf_eup == pytest.approx(3.75)
    assert result.x_max_with_revenue == pytest.approx(14.25)
    assert aggregate(cells, 0).x_max_with_revenue == pytest.approx(3.75)
    assert aggregate(cells, None).x_max_with_revenue is None


def test_recipient_benefit_never_enters_revenue(benchmark, settings, shipments):
    p = dict(_price_only_settings(settings), wtp_grocer_emission_free_price=20,
             wtp_grocer_emission_free_acceptance=100, wtp_restaurant_emission_free_price=30,
             wtp_restaurant_emission_free_acceptance=40)
    result = aggregate(build_matrix(benchmark, p, shipments), 10.5)
    # Both recipient segments receive half the EUP, including both parts of the shared restaurant order.
    assert result.benefit_chf_eup == pytest.approx(16)
    assert result.revenue_chf_eup == pytest.approx(3.75)
    assert result.x_max_with_revenue == pytest.approx(14.25)


def test_empty_demand_has_zero_weight(benchmark, settings):
    cells = build_matrix(benchmark, settings, [])
    assert len(cells) == 16
    assert all(c.volume_share == 0 for c in cells)
    assert aggregate(cells, None).revenue_chf_eup == 0
    assert aggregate(cells, None).benefit_chf_eup == 0


def test_sensitivity_varies_payer_prices_and_acceptance(benchmark, settings, shipments):
    p = dict(_price_only_settings(settings), wtp_A_emission_free_price=0, wtp_B_emission_free_price=0)
    rows = {r.label: r for r in sensitivity(build_matrix(benchmark, p, shipments))}
    price = rows["Emissionsfreie Lieferung · Aufpreis"]
    assert (price.low_delta, price.high_delta) == pytest.approx((0, 0.4375))
    rows = {r.label: r for r in sensitivity(build_matrix(benchmark, _price_only_settings(settings), shipments))}
    acceptance = rows["Emissionsfreie Lieferung · Akzeptanz"]
    assert (acceptance.low_delta, acceptance.high_delta) == pytest.approx((-0.9, 0.9))


def test_assumption_defaults_fit_controls():
    presets, _ = load_variables()
    params = wtp_assumption_params()
    assert all(prm.source == "Annahme" for prm in params)
    assert {prm.key for prm in params} <= presets.keys()
    for prm in params:
        assert prm.min <= presets[prm.key] == prm.default <= prm.max


def test_raw_anchors_are_fixed_and_not_in_config(cst_data):
    presets, _ = load_variables()
    static, adjustable = split_params(build_params(cst_data) | DRIVER_PARAMS)
    anchors = [prm for prm in static.values() if prm.group == WTP_GROUP]
    assert len(anchors) == 6
    assert all(prm.source == "CST" and prm.min <= prm.default <= prm.max for prm in anchors)
    assert all(prm.key not in presets for prm in anchors)
    apply_variables(adjustable, presets)


def test_app_updates_wtp_in_all_tabs_without_changing_original_x_max(cst_data):
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
    assert not app.exception
    assert len(app.tabs) == 12  # + Zusatzerträge, Backtest Verkehr (v1.5), Grossverteiler (v1.6)
    tab = next(tab for tab in app.tabs if tab.label == "💰 Zahlungsbereitschaft")
    assert len(tab.get("plotly_chart")) == 2
    assert len(tab.dataframe[0].value) == 16

    def metric(label):
        return next(item.value for item in app.metric if item.label == label)

    original_x = metric("🎯 Max. zulässiger Hauptlauf X")
    original_total = metric("Margin inkl. Mehrerlös")
    original_benefit = metric("Empfänger-Nutzen CHF/EUP")
    original_revenue = float(metric("Mehrerlös CHF/EUP"))
    app.slider(key="p_wtp_A_window_acceptance").set_value(0)
    app.slider(key="p_wtp_B_window_acceptance").set_value(0)
    app.run()
    assert not app.exception
    assert float(metric("Mehrerlös CHF/EUP")) < original_revenue
    assert metric("Margin inkl. Mehrerlös") != original_total
    assert metric("🎯 Max. zulässiger Hauptlauf X") == original_x
    assert metric("Empfänger-Nutzen CHF/EUP") == original_benefit

    app.toggle(key="expert_mode").set_value(True).run()
    app.select_slider(key="p_early_end").set_value(6.0)
    app.select_slider(key="p_ops_start").set_value(6.25)
    app.run()
    assert not app.exception
    assert metric("Margin inkl. Mehrerlös") == "nicht lieferfähig"
