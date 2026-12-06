"""Premium revenue and recipient benefit hypotheses for the Kreis 4 scenario."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal

from .cst_data import CSTData
from .demand import Shipment

Evidence = Literal["abgeleitet", "Annahme"]
WTP_GROUP = "Zahlungsbereitschaft"


@dataclass(frozen=True)
class Segment:
    key: str
    label: str
    pays: bool
    fallback_eup_key: str

    @property
    def role(self) -> str:
        return "zahlt" if self.pays else "profitiert"


SEGMENTS = (
    Segment("grocer", "Kleine Lebensmittelhändler", False, "eup_grocer"),
    Segment("restaurant", "Restaurants", False, "eup_restaurant"),
    Segment("A", "Versender A (Lebensmittel-Grosshandel)", True, "eup_grocer"),
    Segment("B", "Versender B (Gastronomiebedarf)", True, "eup_restaurant"),
)


@dataclass(frozen=True)
class Feature:
    key: str
    label: str
    heatmap_label: str
    anchored: bool = True

    @property
    def price_unit(self) -> str:
        return "%" if self.anchored else "CHF/EUP"

    @property
    def price_max(self) -> float:
        return 100.0 if self.anchored else 30.0

    def price_key(self, segment: Segment) -> str:
        return f"wtp_{segment.key}_{self.key}_price"

    def acceptance_key(self, segment: Segment) -> str:
        return f"wtp_{segment.key}_{self.key}_acceptance"


FEATURES = (
    Feature("window", "Enge Zeitfenster", "Enge<br>Zeitfenster"),
    Feature("emission_free", "Emissionsfreie Lieferung", "Emissionsfreie<br>Lieferung", anchored=False),
    Feature("early", "Nacht-/Frühlieferung (vor 07:00)", "Nacht-/Frühlieferung<br>(vor 07:00)"),
    Feature("no_storage", "Verzicht auf Lager in der Stadt", "Verzicht auf Lager<br>in der Stadt"),
)


@dataclass(frozen=True)
class Reference:
    chf_eup: float
    formula: str
    source: str


@dataclass(frozen=True)
class Cell:
    segment: Segment
    feature: Feature
    price_input: float
    acceptance_pct: float
    volume_share: float
    reference: Reference | None

    @property
    def evidence(self) -> Evidence:
        return "abgeleitet" if self.reference is not None else "Annahme"

    def price_for_input(self, value: float) -> float:
        return value if self.reference is None else self.reference.chf_eup * value / 100

    @property
    def chf_eup(self) -> float:
        return self.price_for_input(self.price_input)

    @property
    def weighted_chf_eup(self) -> float:
        return self.chf_eup * self.acceptance_pct / 100 * self.volume_share

    @property
    def source(self) -> str:
        if self.reference is None:
            return "Kein Preisanker im CST-Datenpaket. Wert bis zur Befragung als Annahme."
        return self.reference.source

    @property
    def formula(self) -> str:
        if self.reference is None:
            return "Direkte Eingabe in CHF/EUP."
        return f"{self.reference.formula} × {self.price_input:g} % Referenzanteil"


def _references(cst: CSTData, p: dict, mean_eup: float, shipment_count: int) -> dict[str, Reference]:
    size_label = "Ø EUP/Sendung" if shipment_count else "Szenario-EUP/Sendung (kein Segmentvolumen)"
    hour_rate = cst.vehicles["van_electric"].fix_chf_h
    early_hours = p["wtp_early_hours"]
    offhours_chf = cst.offhours_surcharge * hour_rate * early_hours
    rent_low, rent_high = cst.rent["inner_city"]
    area = p["wtp_avoided_area"]
    operating_days = p["operating_days"]
    return {
        "window": Reference(
            cst.surcharge_window_2h / mean_eup,
            f"({cst.surcharge_window_2h:g} CHF/Sendung ÷ {mean_eup:.3f} {size_label})",
            "CST-Daten, Blatt 1 B23 (Swiss Post Cargo, 2-Stunden-Fenster). "
            f"Vergleich B20/B21: bis 10:00 {cst.surcharge_by_1000:g} CHF/Sendung, "
            f"bis 12:00 {cst.surcharge_by_1200:g} CHF/Sendung.",
        ),
        "early": Reference(
            min(cst.surcharge_by_0800, offhours_chf) / mean_eup,
            f"(min({cst.surcharge_by_0800:g} CHF/Sendung, {cst.offhours_surcharge:.1%} × "
            f"{hour_rate:g} CHF/h × {early_hours:g} h/Sendung) ÷ {mean_eup:.3f} {size_label})",
            "CST-Daten, Blatt 1 B19/B28 (Swiss Post Cargo bis 08:00 und Citytrans Off-Hours) "
            "sowie Blatt 2 H6 (E-Lieferwagen inkl. Fahrer). Stunden pro Sendung angenommen.",
        ),
        "no_storage": Reference(
            (rent_low + rent_high) / 2 * area / operating_days,
            f"(Mittelwert {rent_low:g}–{rent_high:g} CHF/m²/Jahr × {area:g} m² je EUP Tagesdurchsatz "
            f"÷ {operating_days:g} Betriebstage/Jahr)",
            "CST-Daten, Blatt 3 B7:C7 (Innenstadtmiete). Eingesparte Fläche angenommen. "
            "Kostenseitige Obergrenze des Aufpreises im Szenario.",
        ),
    }


def build_matrix(cst: CSTData, p: dict, shipments: Iterable[Shipment]) -> list[Cell]:
    """Use unbundled model shipments to weight the paying and benefiting views."""
    volumes = dict.fromkeys((segment.key for segment in SEGMENTS), 0.0)
    counts = dict.fromkeys(volumes, 0)
    total_eup = 0.0
    for shipment in shipments:
        total_eup += shipment.eup
        for key in (shipment.segment, shipment.shipper):
            volumes[key] += shipment.eup
            counts[key] += 1

    cells = []
    for segment in SEGMENTS:
        volume = volumes[segment.key]
        count = counts[segment.key]
        mean_eup = volume / count if volume else p[segment.fallback_eup_key]
        references = _references(cst, p, mean_eup, count)
        share = volume / total_eup if total_eup else 0.0
        for feature in FEATURES:
            cells.append(Cell(segment, feature, p[feature.price_key(segment)], p[feature.acceptance_key(segment)],
                              share, references.get(feature.key)))
    return cells


@dataclass(frozen=True)
class WTPResult:
    revenue_chf_eup: float
    benefit_chf_eup: float
    x_max_with_revenue: float | None

    def x_max_with_extras(self, extras_chf_eup: float) -> float | None:
        """Margin incl. WTP revenue and additional revenue (cst/revenue.py), each counted once."""
        return None if self.x_max_with_revenue is None else self.x_max_with_revenue + extras_chf_eup


def aggregate(cells: Iterable[Cell], x_max: float | None) -> WTPResult:
    revenue = benefit = 0.0
    for cell in cells:
        if cell.segment.pays:
            revenue += cell.weighted_chf_eup
        else:
            benefit += cell.weighted_chf_eup
    return WTPResult(revenue, benefit, None if x_max is None else x_max + revenue)


@dataclass(frozen=True)
class Sensitivity:
    label: str
    low_delta: float
    high_delta: float


def sensitivity(cells: Iterable[Cell]) -> list[Sensitivity]:
    """Vary both payers together, one feature and one input at a time."""
    payers = [cell for cell in cells if cell.segment.pays]
    rows = []
    for feature in FEATURES:
        price_low = price_high = acceptance_low = acceptance_high = 0.0
        for cell in payers:
            if cell.feature != feature:
                continue
            price_step = 0.2 * cell.price_input or (5.0 if feature.anchored else 1.0)
            low_price = cell.price_for_input(max(0.0, cell.price_input - price_step))
            high_price = cell.price_for_input(min(feature.price_max, cell.price_input + price_step))
            weight = cell.acceptance_pct / 100 * cell.volume_share
            price_low += (low_price - cell.chf_eup) * weight
            price_high += (high_price - cell.chf_eup) * weight
            acceptance_low -= min(cell.acceptance_pct, 10.0) / 100 * cell.chf_eup * cell.volume_share
            acceptance_high += min(100 - cell.acceptance_pct, 10.0) / 100 * cell.chf_eup * cell.volume_share
        rows.append(Sensitivity(f"{feature.label} · Aufpreis", price_low, price_high))
        rows.append(Sensitivity(f"{feature.label} · Akzeptanz", acceptance_low, acceptance_high))
    return sorted(rows, key=lambda row: row.high_delta - row.low_delta, reverse=True)
