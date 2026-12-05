"""Realistic road baseline: today's wholesalers deliver Kreis 4 from their own depots.

The case rule 3 starts both chains at the consolidation hub (KH). In reality the two
shippers of the scenario supply Zurich from regional distribution centres near the
city, not from the Gäu. This module recomputes the direct-delivery chain from those
depots and compares it with the unchanged CST hub chain.

Optionally the CST chain pays a pre-carriage (Vorlauf) from each shipper's depot to the
KH, because the goods would first have to get there. The case excludes pre-carriage;
showing it here makes the comparison with real depots fair in both directions.

Depot coordinates: OpenStreetMap Nominatim geocodes of public company addresses.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .cst_data import CSTData
from .demand import SHIPPER_LABELS, Shipment
from .geo import haversine_km, kreis4_area_km2
from .model import ChainResult, Location, ScenarioResult, road_chain, vehicle_spec
from .roadnet import road_network
from .transfers import ROAD_TRANSFER_ITEM


@dataclass(frozen=True)
class Depot:
    key: str
    loc: Location
    company: str
    serves: str
    source: str


DEPOTS: dict[str, Depot] = {d.key: d for d in (
    Depot("volg_winterthur",
          Location("Volg Konsumwaren AG, Winterthur", 47.50168, 8.71792, "depot"),
          "Volg Konsumwaren AG (fenaco)", "Freie Detaillisten («Prima»), Dorfläden",
          "Volg-Medienmitteilung Umsatz 2024/2025: beliefert rund 200 selbstständige Detaillisten. "
          "Koordinate: Sitz Schützenstrasse 15, Winterthur (Verteilzentrum ebenfalls Winterthur, Annahme)."),
    Depot("transgourmet_winterthur",
          Location("Transgourmet Schweiz, Logistik Winterthur-Hegi", 47.50195, 8.77490, "depot"),
          "Transgourmet Schweiz AG (Coop)", "Gastronomie (Marktführer Gastro-Grosshandel)",
          "Stelleninserate Chauffeur/Kommissionierer: Stegackerstrasse 22, 8409 Winterthur."),
    Depot("saviva_regensdorf",
          Location("Saviva (Transgourmet), Regensdorf", 47.44232, 8.46348, "depot"),
          "Saviva AG, seit 2024 Transgourmet", "Gastronomie, Gemeinschaftsgastronomie",
          "Saviva-Präsentation 2019: Zentrale Regensdorf. Koordinate: Industriegebiet Riedthof (Annahme)."),
    Depot("pistor_rothenburg",
          Location("Pistor AG, Rothenburg LU", 47.09416, 8.24014, "depot"),
          "Pistor AG", "Bäckereien, Gastronomie, Spitäler (Nr. 2 Gastro-Grosshandel)",
          "Hasenmoosstrasse 31, 6023 Rothenburg (Hauptsitz und Verteilzentrum)."),
)}

DEFAULT_DEPOTS = {"A": "volg_winterthur", "B": "transgourmet_winterthur"}


@dataclass
class ShipperLeg:
    shipper: str
    depot: Depot
    chain: ChainResult
    vorlauf_km: float = 0.0
    vorlauf_chf_eup: float = 0.0


@dataclass
class RealBaseline:
    road_kh: ChainResult            # rule 3: direct truck from the KH (unchanged model)
    road_real: ChainResult          # direct truck from today's depots
    hub: ChainResult                # CST chain without main haul (unchanged model)
    legs: list[ShipperLeg] = field(default_factory=list)

    @property
    def vorlauf_chf_eup(self) -> float:
        """EUP-weighted pre-carriage depot -> KH, per EUP of the whole scenario."""
        eup = self.hub.eup_day
        return sum(leg.vorlauf_chf_eup * leg.chain.eup_day for leg in self.legs) / eup if eup else 0.0

    @property
    def x_max_kh(self) -> float | None:
        return _x(self.road_kh, self.hub)

    @property
    def x_max_real(self) -> float | None:
        return _x(self.road_real, self.hub)

    @property
    def x_max_real_vorlauf(self) -> float | None:
        x = self.x_max_real
        return None if x is None else x - self.vorlauf_chf_eup


def _x(road: ChainResult, hub: ChainResult) -> float | None:
    if not (road.feasible and hub.feasible):
        return None
    return road.per_eup - hub.per_eup


def road_km(a: Location, b: Location, p: dict) -> float:
    """Road km a -> b from OSRM (cache or live), else air distance × road detour."""
    km, _ = road_network().table([(a.lat, a.lon)], [(b.lat, b.lon)])
    value = float(km[0, 0])
    return value if value == value and value > 0 else haversine_km(a.lat, a.lon, b.lat, b.lon) * p["road_detour"]


def vorlauf_per_eup(depot: Location, ch: Location, p: dict, cst: CSTData) -> tuple[float, float]:
    """Pre-carriage depot -> KH by a shared full truck, CHF per EUP.

    Round trip at motorway speed plus loading and unloading, spread over the
    truck's EUP capacity at the road fill rate. No time-window or night-ban
    constraint: the pre-carriage can run the evening before.
    """
    veh = vehicle_spec(p["road_vehicle"], p)
    d = road_km(depot, ch, p)
    hours = 2 * d / (p["v_motorway"] / p["congestion_factor"]) + 2 * p["load_time_road"]
    trip = 2 * d * veh.var + hours * veh.fix
    if veh.diesel and (p["cost_basis"] == "market" or p["fuel_correction"]):
        trip *= 1 + cst.fuel_surcharge
    if p["cost_basis"] == "market":
        trip *= 1 + cst.congestion_surcharge
    return d, trip / (veh.cap_eup * p["road_fill"] / 100)


def _merge(name: str, legs: list[ShipperLeg]) -> ChainResult:
    out = ChainResult(name, sum(leg.chain.eup_day for leg in legs))
    lead_num, lead_eup = 0.0, 0.0
    for leg in legs:
        c = leg.chain
        for k, v in c.items.items():
            out.items[k] = out.items.get(k, 0.0) + v
        out.blocks += c.blocks
        out.notes += [f"Versender {leg.shipper}: {n}" for n in c.notes]
        out.feasible &= c.feasible
        out.co2_kg_day += c.co2_kg_day
        out.city_vehicle_km_day += c.city_vehicle_km_day
        out.city_tours_day += c.city_tours_day
        if c.lead_time_h is not None:
            lead_num += c.lead_time_h * c.eup_day
            lead_eup += c.eup_day
    out.lead_time_h = lead_num / lead_eup if lead_eup and out.feasible else None
    return out


def real_baseline(R: ScenarioResult, p: dict, cst: CSTData,
                  depots: dict[str, str] | None = None) -> RealBaseline:
    """Direct delivery from today's depots, per shipper, against the scenario's hub chain."""
    depots = {**DEFAULT_DEPOTS, **(depots or {})}
    area = kreis4_area_km2()
    by_shipper: dict[str, list[Shipment]] = {}
    for s in R.ships:
        by_shipper.setdefault(s.shipper, []).append(s)
    legs = []
    for shipper, ships in sorted(by_shipper.items()):
        depot = DEPOTS[depots[shipper]]
        chain = road_chain(ships, depot.loc, p, cst, area)
        km, chf = vorlauf_per_eup(depot.loc, R.ch, p, cst)
        legs.append(ShipperLeg(shipper, depot, chain, km, chf))
    road_real = _merge("Strasse ab heutigen Depots", legs)
    # Goods transfers (v1.2) cost the same courier in both road variants.
    if ROAD_TRANSFER_ITEM in R.road.items:
        road_real.items[ROAD_TRANSFER_ITEM] = R.road.items[ROAD_TRANSFER_ITEM]
    return RealBaseline(R.road, road_real, R.hub, legs)


def shipper_label(shipper: str) -> str:
    return SHIPPER_LABELS.get(shipper, shipper)
