"""Read the CST data pack (Excel) at runtime.

The CST data may not be published or committed (case handbook, section 8), so this
module never embeds CST numbers. It reads them from the local workbook:

* the path in the environment variable ``CST_DATA_FILE``, or
* ``data/cst_data_en.xlsx`` / ``data/cst_data_de.xlsx`` in the repository root, or
* the original file name ``CST_Case_Pitch_START_Hack_2026_*.pdf`` in the repository root
  (the case files ship with swapped extensions: that ".pdf" is really the .xlsx).

DE and EN workbooks share the same cell layout; cells are addressed by sheet index.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import openpyxl

REPO_ROOT = Path(__file__).resolve().parent.parent

_CANDIDATES = [
    "data/cst_data_en.xlsx",
    "data/cst_data_de.xlsx",
    "CST_Case_Pitch_START_Hack_2026_EN (1).pdf",
    "CST_Case_Pitch_START_Hack_2026_DE (1).pdf",
    "CST_Case_Pitch_START_Hack_2026_EN.pdf",
    "CST_Case_Pitch_START_Hack_2026_DE.pdf",
]


class CSTDataMissing(FileNotFoundError):
    """Raised when no CST workbook can be found."""


@dataclass(frozen=True)
class Vehicle:
    name: str
    payload_t: float
    var_chf_km: float
    fix_chf_h: float


@dataclass
class CSTData:
    """All CST source values used by the model (CHF, excl. VAT)."""

    source_file: str
    vehicles: dict[str, Vehicle] = field(default_factory=dict)
    congestion_surcharge: float = 0.0
    fuel_surcharge: float = 0.0
    surcharge_by_0800: float = 0.0
    surcharge_by_1000: float = 0.0
    surcharge_by_1200: float = 0.0
    surcharge_window_2h: float = 0.0
    offhours_surcharge: float = 0.0
    chilled_vehicle_surcharge: float = 0.0
    pallet_exchange_share: float = 0.0   # share of freight, 1_Road_Baseline B26
    rent: dict[str, tuple[float, float]] = field(default_factory=dict)
    ref_hub_city_invest: float = 0.0
    ref_hub_city_gfa: float = 0.0
    ref_hub_land_invest: float = 0.0
    ref_hub_land_gfa: float = 0.0
    ref_useful_life: float = 0.0
    ref_interest: float = 0.0
    handling_cost_items: dict[str, tuple[float, float, str]] = field(default_factory=dict)
    handling_market_per_move: float = 0.0
    container_eup: float = 0.0
    cycle_time_s: float = 0.0
    capacity_per_dir_h: float = 0.0
    capacity_system_day: float = 0.0
    rc_per_container: float = 0.0
    speed_m_s: float = 0.0
    ref_distance_km: float = 0.0
    wage_year: float = 0.0
    social_rate: float = 0.0
    paid_hours_year: float = 0.0
    market_staff_rate: float = 0.0
    ef_van_diesel: float = 0.0
    ef_truck_light_diesel: float = 0.0
    ef_truck_7t5_diesel: float = 0.0
    ef_electricity_kwh: float = 0.0

    # ----- derived values (formulas of the workbook) -----
    @property
    def staff_cost_h(self) -> float:
        return self.wage_year * (1 + self.social_rate) / self.paid_hours_year

    def handling_full_cost(self, bound: str = "low", excl_rent: bool = True) -> float:
        idx = 0 if bound == "low" else 1
        total = sum(v[idx] for k, v in self.handling_cost_items.items()
                    if not (excl_rent and k == "rent"))
        return total

    @property
    def annuity_factor(self) -> float:
        i, n = self.ref_interest, self.ref_useful_life
        return i / (1 - (1 + i) ** (-n))

    @property
    def capital_cost_city_m2(self) -> float:
        return self.ref_hub_city_invest / self.ref_hub_city_gfa * self.annuity_factor

    @property
    def capital_cost_land_m2(self) -> float:
        return self.ref_hub_land_invest / self.ref_hub_land_gfa * self.annuity_factor

    @property
    def funicular_speed_kmh(self) -> float:
        return self.speed_m_s * 3.6


def find_data_file() -> Path:
    env = os.environ.get("CST_DATA_FILE")
    if env:
        p = Path(env).expanduser()
        if p.exists():
            return p
        raise CSTDataMissing(f"CST_DATA_FILE points to a missing file: {p}")
    for rel in _CANDIDATES:
        p = REPO_ROOT / rel
        if p.exists():
            return p
    raise CSTDataMissing(
        "CST-Datenpaket nicht gefunden. Lege die Excel-Datei als data/cst_data_en.xlsx ab "
        "oder setze CST_DATA_FILE=/pfad/zur/datei.xlsx"
    )


def _open_workbook(path: Path):
    if path.suffix.lower() == ".xlsx":
        return openpyxl.load_workbook(path, data_only=False)
    # swapped extension: copy to a temp .xlsx so openpyxl accepts it
    tmpdir = tempfile.mkdtemp(prefix="cstdata_")
    tmp = Path(tmpdir) / "cst_data.xlsx"
    shutil.copyfile(path, tmp)
    return openpyxl.load_workbook(tmp, data_only=False)


def _num(ws, cell: str) -> float:
    v = ws[cell].value
    if not isinstance(v, (int, float)):
        raise ValueError(f"{ws.title}!{cell}: Zahl erwartet, gefunden {v!r}")
    return float(v)


_VEHICLE_KEYS = ["van_diesel", "van_electric", "truck18_diesel", "truck18_electric",
                 "semi40_diesel", "semi40_electric"]
_HANDLING_KEYS = ["personnel", "equipment", "energy", "consumables", "rent", "it",
                  "administration", "insurance", "disruption"]


def load_cst_data(path: str | Path | None = None) -> CSTData:
    path = Path(path) if path else find_data_file()
    wb = _open_workbook(path)
    ws = wb.worksheets
    s_road, s_veh, s_hub, s_hand, s_sys, s_staff = ws[1], ws[2], ws[3], ws[4], ws[5], ws[8]

    d = CSTData(source_file=str(path))
    for i, key in enumerate(_VEHICLE_KEYS):
        r = 5 + i
        d.vehicles[key] = Vehicle(
            name=str(s_veh.cell(r, 1).value),
            payload_t=_num(s_veh, f"B{r}"),
            var_chf_km=_num(s_veh, f"G{r}"),
            fix_chf_h=_num(s_veh, f"H{r}"),
        )
    d.congestion_surcharge = _num(s_road, "B14")
    d.fuel_surcharge = _num(s_road, "B15")
    d.surcharge_by_0800 = _num(s_road, "B19")
    d.surcharge_by_1000 = _num(s_road, "B20")
    d.surcharge_by_1200 = _num(s_road, "B21")
    d.surcharge_window_2h = _num(s_road, "B23")
    d.offhours_surcharge = _num(s_road, "B28")
    d.chilled_vehicle_surcharge = _num(s_road, "B29")
    d.pallet_exchange_share = _num(s_road, "B26")

    d.rent = {
        "periphery": (_num(s_hub, "B5"), _num(s_hub, "C5")),
        "city_edge": (_num(s_hub, "B6"), _num(s_hub, "C6")),
        "inner_city": (_num(s_hub, "B7"), _num(s_hub, "C7")),
        "cold": (_num(s_hub, "B8"), _num(s_hub, "B8")),
    }
    d.ref_hub_land_invest = _num(s_hub, "B23")
    d.ref_hub_city_invest = _num(s_hub, "C23")
    d.ref_hub_land_gfa = _num(s_hub, "B24")
    d.ref_hub_city_gfa = _num(s_hub, "C24")
    d.ref_useful_life = _num(s_hub, "B30")
    d.ref_interest = _num(s_hub, "B31")

    for i, key in enumerate(_HANDLING_KEYS):
        r = 6 + i
        d.handling_cost_items[key] = (_num(s_hand, f"B{r}"), _num(s_hand, f"C{r}"),
                                      str(s_hand.cell(r, 4).value))
    d.handling_market_per_move = _num(s_hand, "B24")

    d.container_eup = _num(s_sys, "B5")
    d.cycle_time_s = _num(s_sys, "B6")
    d.capacity_per_dir_h = _num(s_sys, "B7")
    d.capacity_system_day = _num(s_sys, "B8")
    d.rc_per_container = _num(s_sys, "B9")
    d.speed_m_s = _num(s_sys, "B13")
    d.ref_distance_km = _num(s_sys, "B16")

    d.wage_year = _num(s_staff, "B6")
    d.social_rate = _num(s_staff, "B7")
    d.paid_hours_year = _num(s_staff, "B8")
    d.market_staff_rate = _num(s_staff, "B10")
    d.ef_van_diesel = _num(s_staff, "B15")
    d.ef_truck_light_diesel = _num(s_staff, "B16")
    d.ef_truck_7t5_diesel = _num(s_staff, "B16")
    d.ef_electricity_kwh = _num(s_staff, "B17")
    return d
