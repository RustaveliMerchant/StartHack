"""Workbook-backed parameters for the sidebar and model inputs."""

from __future__ import annotations

import re
from typing import Any

import openpyxl

from .cst_data import CSTData
from .params import Param


# Sheet indexes follow CSTData. The German workbook uses the same cells.
_CELLS = {
    "operating_days": (1, "A10"),         # 1_Road_Baseline!A10
    "night_ban_end": (1, "A31"),          # 1_Road_Baseline!A31
    "funicular_speed": (5, "B13"),        # 5_System!B13
    "unload_min_per_t": (4, "A30"),       # 4_Handling!A30
    "van_diesel_var": (2, "G5"),         # 2_Vehicle_Costs!G5
    "van_diesel_fix": (2, "H5"),         # 2_Vehicle_Costs!H5
    "van_diesel_payload": (2, "B5"),     # 2_Vehicle_Costs!B5
    "van_electric_var": (2, "G6"),       # 2_Vehicle_Costs!G6
    "van_electric_fix": (2, "H6"),       # 2_Vehicle_Costs!H6
    "van_electric_payload": (2, "B6"),   # 2_Vehicle_Costs!B6
    "truck18_diesel_var": (2, "G7"),     # 2_Vehicle_Costs!G7
    "truck18_diesel_fix": (2, "H7"),     # 2_Vehicle_Costs!H7
    "truck18_diesel_payload": (2, "B7"), # 2_Vehicle_Costs!B7
    "truck18_electric_var": (2, "G8"),   # 2_Vehicle_Costs!G8
    "truck18_electric_fix": (2, "H8"),   # 2_Vehicle_Costs!H8
    "truck18_electric_payload": (2, "B8"),  # 2_Vehicle_Costs!B8
    "wage_year": (8, "B6"),              # 8_Staff_Emissions!B6
    "social_rate": (8, "B7"),            # 8_Staff_Emissions!B7
    "paid_hours": (8, "B8"),             # 8_Staff_Emissions!B8
    "offhours": (1, "B28"),              # 1_Road_Baseline!B28
    "ef_van_diesel": (8, "B15"),         # 8_Staff_Emissions!B15
    "ef_truck18_diesel": (8, "B16"),     # 8_Staff_Emissions!B16 (LKW 3,5–7,5 t, lower bound for 18 t)
    "kwh_per_km_truck18": (1, "A3"),     # 1_Road_Baseline!A3 (field data for 18 t)
    "ef_electricity": (8, "B17"),        # 8_Staff_Emissions!B17
    "wtp_tariff_0800": (1, "B19"),
    "wtp_tariff_1000": (1, "B20"),
    "wtp_tariff_1200": (1, "B21"),
    "wtp_tariff_window": (1, "B23"),
    "wtp_rent_low": (3, "B7"),
    "wtp_rent_high": (3, "C7"),
    "rev_pallet_exchange": (1, "B26"),
    "rev_handling_move": (4, "B24"),
}
STATIC_KEYS: frozenset[str] = frozenset(_CELLS)

_TEXT_PATTERNS = {
    "operating_days": r"(\d+)\s+(?:days|Tage)\s+(?:per year|pro Jahr)",
    "night_ban_end": r"\d{1,2}[:.]\d{2}\s*[–-]\s*(\d{1,2}[:.]\d{2})",
    "unload_min_per_t": r"(\d+(?:[.,]\d+)?)\s+min\.?\s+(?:per|pro)\s+1[,.\s'’]?000\s+kg",
    "kwh_per_km_truck18": r"(?:Field data show about|Praxisdaten zeigen rund)\s+(\d+(?:[.,]\d+)?)",
}
_UNIT_FACTORS = {
    "funicular_speed": 3.6,       # m/s to km/h
    "social_rate": 100,          # fraction to percent
    "offhours": 100,             # fraction to percent
    "kwh_per_km_truck18": 0.01,  # kWh/100 km to kWh/km
    "rev_pallet_exchange": 100,  # fraction to percent
}


def split_params(params: dict[str, Param]) -> tuple[dict[str, Param], dict[str, Param]]:
    """Partition the registry while preserving its order and slider bounds."""
    static = {key: prm for key, prm in params.items() if key in STATIC_KEYS}
    adjustable = {key: prm for key, prm in params.items() if key not in STATIC_KEYS}
    return static, adjustable


def _cell_value(key: str, raw: Any, source: str) -> float:
    if key in _TEXT_PATTERNS and isinstance(raw, str):
        match = re.search(_TEXT_PATTERNS[key], raw, re.IGNORECASE)
        if match:
            number = match[1]
            if key == "night_ban_end":
                hours, minutes = re.split(r"[:.]", number)
                return int(hours) + int(minutes) / 60
            raw = float(number.replace(",", "."))
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{source}: Zahlenwert für {key} erwartet, gefunden {raw!r}")
    return float(raw) * _UNIT_FACTORS.get(key, 1)


def _read_static_params(params: dict[str, Param], cst: CSTData) -> dict[str, tuple[float, str]]:
    static, _ = split_params(params)
    if not static:
        return {}

    # A binary stream also accepts the original workbooks with a .pdf extension.
    with open(cst.source_file, "rb") as file:
        workbook = openpyxl.load_workbook(file, data_only=True)

    sheets = workbook.worksheets
    values = {}
    for key in static:
        sheet_index, cell = _CELLS[key]
        sheet = sheets[sheet_index]
        source = f"{sheet.title}!{cell}"
        values[key] = (_cell_value(key, sheet[cell].value, source), source)
    return values


def static_values(params: dict[str, Param], cst: CSTData) -> dict[str, Any]:
    """Read the fixed values in model units from the loaded CST workbook."""
    return {key: value for key, (value, _) in _read_static_params(params, cst).items()}


def render_static_table(params: dict[str, Param], cst: CSTData) -> None:
    """Render a read-only table in the caller's Streamlit container."""
    import streamlit as st

    st.table([
        {"Bezeichnung": params[key].label, "Wert": value, "Einheit": params[key].unit, "Quelle": source}
        for key, (value, source) in _read_static_params(params, cst).items()
    ])
