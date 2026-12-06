"""Additional revenue streams of the distribution hub (case handbook, section 3).

Four streams, each as an open formula in CHF/day and CHF/EUP of the hub chain:

* Retouren: return goods taken back on the delivery stop.
* Leergut- und Ladungsträgermanagement: pallet exchange and handling of empty carriers.
* Vermietung von Hubflächen: area the hub cost already pays for but never needs at once.
* Dienstleistungen für Gemeinden: flat fee and deliveries to municipal sites.

Every stream is a net contribution: revenue minus the extra cost it causes that is not
already part of the hub chain. Each input carries an evidence level as in ``cst.wtp``.
CST values are read from ``CSTData`` at runtime, never written into this module.

The streams are separate services from the willingness-to-pay matrix (time windows,
emission-free and early delivery, no city storage), so ``x_max_with_extras`` adds each
only once: Margin + WTP revenue + additional revenue.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .cst_data import CSTData
from .model import ScenarioResult, handling_rate

Evidence = Literal["CST-Daten", "abgeleitet", "Annahme"]


@dataclass(frozen=True)
class Value:
    label: str
    value: float
    unit: str
    evidence: Evidence
    source: str


@dataclass
class Stream:
    key: str
    label: str
    formula: str
    revenue_chf_day: float
    cost_chf_day: float
    evidence: Evidence  # evidence of the price anchor; quantities are always assumptions
    inputs: list[Value] = field(default_factory=list)
    note: str = ""

    @property
    def net_chf_day(self) -> float:
        return self.revenue_chf_day - self.cost_chf_day


@dataclass(frozen=True)
class RevenueResult:
    streams: list[Stream]
    eup_day: float

    @property
    def net_chf_day(self) -> float:
        return sum(s.net_chf_day for s in self.streams)

    @property
    def net_chf_eup(self) -> float:
        return self.net_chf_day / self.eup_day if self.eup_day else 0.0

    def chf_eup(self, stream: Stream) -> float:
        return stream.net_chf_day / self.eup_day if self.eup_day else 0.0


def x_max_with_extras(x_max: float | None, wtp_revenue_chf_eup: float, extras_chf_eup: float) -> float | None:
    """Margin incl. WTP revenue and additional revenue; undefined if a chain cannot deliver."""
    return None if x_max is None else x_max + wtp_revenue_chf_eup + extras_chf_eup


# --------------------------------------------------------------------------- quantities
def return_quantity(p: dict, scenario: ScenarioResult) -> tuple[float, bool]:
    """(return EUP per day, already costed in the hub chain).

    Returns planned by the goods transfer (``cst.transfers``) are already priced in the
    hub chain. Without them the volume follows the return assumptions.
    """
    planned = sum(t.pickup.eup for t in scenario.transfers if t.returns_to_depot)
    if planned:
        return planned, True
    recipients = len({s.customer for s in scenario.ships})
    return recipients * p["rev_return_share"] / 100 * p["rev_return_eup"], False


def peak_vehicles(scenario: ScenarioResult, load_h: float) -> int:
    """Largest number of hub vehicles at the hub or on tour at the same time."""
    events = []
    for b in scenario.hub.blocks:
        if b.feasible and b.vehicles:
            events += [(b.t_dep - load_h, b.vehicles), (b.t_end, -b.vehicles)]
    peak = current = 0
    for _, delta in sorted(events, key=lambda e: (e[0], e[1])):  # leaving before arriving at equal times
        current += delta
        peak = max(peak, current)
    return peak


# --------------------------------------------------------------------------- streams
def _returns(p: dict, cst: CSTData, s: ScenarioResult, rate: float) -> Stream:
    qty, costed = return_quantity(p, s)
    road = s.road.per_eup
    price = p["rev_return_price_pct"] / 100 * road
    revenue = qty * price
    if costed:
        cost = 0.0
        cost_text = "Kosten bereits in der Hub-Kette (Warenweitergabe)"
    else:
        moves = 2  # vehicle -> hub, hub -> CST container
        van_fix = p[f"{p['lm_vehicle']}_fix"] if p["lm_vehicle"] != "cargo_bike" else p["cargo_bike_fix"]
        cost = qty * moves * rate + qty / max(p["rev_return_eup"], 1e-9) * p["rev_return_stop_min"] / 60 * van_fix
        cost_text = (f"− Menge × ({moves} Umschläge × {rate:.2f} CHF/EUP eigener Umschlagsatz) − Retouren × "
                     f"{p['rev_return_stop_min']:g} min × {van_fix:g} CHF/h")
    qty_source = ("Warenweitergabe: Rückläufe an den Hub" if costed
                  else f"Empfänger × {p['rev_return_share']:g} % × {p['rev_return_eup']:g} EUP")
    return Stream(
        "returns", "Retouren",
        f"{qty:.2f} EUP/Tag ({qty_source}) × {p['rev_return_price_pct']:g} % × {road:.2f} CHF/EUP Strasse {cost_text}",
        revenue, cost, "abgeleitet",
        [Value("Retourmenge", qty, "EUP/Tag", "abgeleitet" if costed else "Annahme", qty_source),
         Value("Referenz: Strassenkosten", road, "CHF/EUP", "abgeleitet",
               "Modell: Strassenkette (heutige Rückführung per LKW)"),
         Value("Preisanteil", p["rev_return_price_pct"], "%", "Annahme", "Regler Zusatzerträge"),
         Value("Eigener Umschlagsatz", rate, "CHF/EUP", "abgeleitet", "CST-Daten Blatt 4 (Vollkosten-Spanne)")],
        note="Rücktransport im Funicular nutzt freie Kapazität in Gegenrichtung und ist nicht bepreist.",
    )


def _empties(p: dict, cst: CSTData, s: ScenarioResult, rate: float, return_eup: float) -> Stream:
    delivered = s.hub.eup_day
    # Carriers that go back loaded with returns are not empties: count them only once.
    carriers = max(0.0, delivered * p["rev_empties_share"] / 100 - return_eup)
    freight = s.road.per_eup
    exchange = cst.pallet_exchange_share * freight
    moves = p["rev_empties_moves"]
    market = cst.handling_market_per_move
    revenue = carriers * (exchange + moves * market)
    cost = carriers * moves * rate
    return Stream(
        "empties", "Leergut- und Ladungsträgermanagement",
        f"{carriers:.2f} EUP-Äquivalente/Tag × ({cst.pallet_exchange_share:.0%} × {freight:.2f} CHF/EUP Fracht "
        f"+ {moves:g} × {market:g} CHF Marktpreis) − {moves:g} × {rate:.2f} CHF eigener Umschlagsatz",
        revenue, cost, "abgeleitet",
        [Value("Ladungsträger", carriers, "EUP-Äquiv./Tag", "Annahme",
               f"Hub-Menge × {p['rev_empties_share']:g} % − Retourmenge (keine Doppelzählung)"),
         Value("Palettentausch", cst.pallet_exchange_share * 100, "% der Fracht", "CST-Daten", "Blatt 1 B26"),
         Value("Fracht je EUP (Strassenkosten)", freight, "CHF/EUP", "abgeleitet", "Modell: Strassenkette"),
         Value("Palettenbewegung (Marktpreis)", market, "CHF/EUP", "CST-Daten", "Blatt 4 B24"),
         Value("Umschläge je Ladungsträger", moves, "Bewegungen", "Annahme", "Regler Zusatzerträge"),
         Value("Eigener Umschlagsatz", rate, "CHF/EUP", "abgeleitet", "CST-Daten Blatt 4 (Vollkosten-Spanne)")],
        note=f"Rollcontainer zählen als EUP-Äquivalent ({cst.rc_per_container / cst.container_eup:g} "
             "Rollcontainer = 1 EUP, Blatt 5). Pfand ist durchlaufender Posten und kein Ertrag.",
    )


def _area(p: dict, s: ScenarioResult) -> Stream:
    extra = s.hub.extra
    area = extra.get("area_m2", 0.0)
    m2_cost = extra.get("m2_cost", 0.0)
    vehicles_counted = extra.get("drivers", 0)
    peak = peak_vehicles(s, p["load_time_lm"])
    free = max(0.0, (vehicles_counted - peak) * p["fleet_m2"])
    occupancy = p["rev_area_occupancy"] / 100
    revenue = free * m2_cost * occupancy / p["operating_days"]
    return Stream(
        "area", "Vermietung von Hubflächen",
        f"({vehicles_counted} gezählte − {peak} gleichzeitige Fahrzeuge) × {p['fleet_m2']:g} m² = {free:.0f} m² "
        f"× {m2_cost:.0f} CHF/m²/Jahr × {occupancy:.0%} ÷ {p['operating_days']:g} Tage",
        revenue, 0.0, "abgeleitet",
        [Value("Angemietete Fläche (Flächenmodell)", area, "m²", "abgeleitet", "Modell: Hubfläche"),
         Value("Freie Fläche", free, "m²", "abgeleitet",
               "Das Flächenmodell zählt Fahrzeugplätze je Zeitfenster; gleichzeitig nötig sind weniger"),
         Value("Mietpreis", m2_cost, "CHF/m²/Jahr", "CST-Daten", "Blatt 3 (Miete der Lage bzw. Neubau)"),
         Value("Vermietungsgrad", p["rev_area_occupancy"], "%", "Annahme", "Regler Zusatzerträge")],
        note="Die Fläche ist in den Hubkosten schon bezahlt: Es fallen keine Zusatzkosten an.",
    )


def _municipal(p: dict) -> Stream:
    flat_day = p["rev_municipal_flat"] / p["operating_days"]
    deliveries = p["rev_municipal_eup"] * p["rev_municipal_margin"]
    return Stream(
        "municipal", "Dienstleistungen für Gemeinden",
        f"{p['rev_municipal_flat']:g} CHF/Jahr ÷ {p['operating_days']:g} Tage + {p['rev_municipal_eup']:g} EUP/Tag "
        f"× {p['rev_municipal_margin']:g} CHF/EUP Deckungsbeitrag",
        flat_day + deliveries, 0.0, "Annahme",
        [Value("Pauschale", p["rev_municipal_flat"], "CHF/Jahr", "Annahme", "Regler Zusatzerträge"),
         Value("Städtische Einrichtungen", p["rev_municipal_eup"], "EUP/Tag", "Annahme", "Regler Zusatzerträge"),
         Value("Deckungsbeitrag", p["rev_municipal_margin"], "CHF/EUP", "Annahme", "Regler Zusatzerträge")],
        note="Ohne Angebot einer Gemeinde startet der Wert bei 0.",
    )


def build_revenue(p: dict, cst: CSTData, scenario: ScenarioResult) -> RevenueResult:
    rate = handling_rate(p, cst)
    returns = _returns(p, cst, scenario, rate)
    return_eup, _ = return_quantity(p, scenario)
    streams = [returns, _empties(p, cst, scenario, rate, return_eup), _area(p, scenario), _municipal(p)]
    return RevenueResult(streams, scenario.hub.eup_day)


# --------------------------------------------------------------------------- sensitivity
SENSITIVITY_KEYS = (
    "rev_return_share", "rev_return_eup", "rev_return_price_pct", "rev_return_stop_min",
    "rev_empties_share", "rev_empties_moves", "rev_area_occupancy",
    "rev_municipal_flat", "rev_municipal_eup", "rev_municipal_margin",
)


@dataclass(frozen=True)
class Sensitivity:
    key: str
    low_delta: float
    high_delta: float


def sensitivity(p: dict, cst: CSTData, scenario: ScenarioResult, params: dict) -> list[Sensitivity]:
    """±20 % of each assumption (one step up from 0), clipped to the slider range."""
    base = build_revenue(p, cst, scenario).net_chf_eup
    rows = []
    for key in SENSITIVITY_KEYS:
        prm = params[key]
        value = p[key]
        step = abs(value) * 0.2 or prm.step
        deltas = []
        for sign in (-1, 1):
            q = dict(p, **{key: min(prm.max, max(prm.min, value + sign * step))})
            deltas.append(build_revenue(q, cst, scenario).net_chf_eup - base)
        rows.append(Sensitivity(key, *deltas))
    return sorted(rows, key=lambda r: abs(r.high_delta - r.low_delta), reverse=True)
