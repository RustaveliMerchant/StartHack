"""Temperature loads shared by the analytical model and the route solver."""

from dataclasses import dataclass, replace
import math

from .demand import Shipment
from .params import COOLING_SETTINGS


@dataclass(frozen=True)
class Cooling:
    mode: str = "legacy"
    chamber_share: float = 0.4
    chamber_cost: float = 0.0
    chilled_tour_cost: float = 0.0
    box_cost: float = 0.0
    box_eup: float = 0.5

    @classmethod
    def from_chain(cls, p: dict, prefix: str) -> "Cooling":
        values = {key: p.get(f"{prefix}_{key}", spec[0])
                  for key, spec in COOLING_SETTINGS.items()}
        values["chamber_share"] /= 100
        return cls(mode=p.get(f"{prefix}_cooling_mode", "legacy"), **values)

    def fractions(self, chilled_only: bool = False) -> tuple[float, float]:
        if self.mode == "chamber":
            return self.chamber_share, 1 - self.chamber_share
        if self.mode == "separate":
            return (1, 0) if chilled_only else (0, 1)
        return 1, 1

    def tour_cost(self, chilled_only: bool = False) -> float:
        if self.mode == "chamber":
            return self.chamber_cost
        return self.chilled_tour_cost if self.mode == "separate" and chilled_only else 0.0

    def packaging_cost(self, stop: Shipment) -> float:
        if self.mode != "boxes":
            return 0.0
        return math.ceil(stop.chilled_eup / self.box_eup - 1e-9) * self.box_cost

    def prepare(self, stops: list[Shipment]) -> list[Shipment]:
        """Split a mixed order into independent dry and refrigerated deliveries."""
        if self.mode != "separate":
            return stops
        result = []
        for s in stops:
            if s.eup > s.chilled_eup:
                result.append(replace(s, eup=s.eup - s.chilled_eup, kg=s.kg - s.chilled_kg,
                                      chilled_eup=0, chilled_kg=0))
            if s.chilled_eup:
                result.append(replace(s, eup=s.chilled_eup, kg=s.chilled_kg))
        return result

    def load_ratio(self, eup: float, kg: float, cold_eup: float, cold_kg: float,
                   cap_eup: float, cap_kg: float, chilled_only: bool = False) -> float:
        ratios = [eup / cap_eup, kg / cap_kg]
        if self.mode == "chamber":
            cold, dry = self.fractions(chilled_only)
            ratios.extend((cold_eup / (cap_eup * cold), cold_kg / (cap_kg * cold),
                           (eup - cold_eup) / (cap_eup * dry),
                           (kg - cold_kg) / (cap_kg * dry)))
        return max(ratios)


def with_chilled_share(ships: list[Shipment], percent: float) -> list[Shipment]:
    fraction = percent / 100
    return [replace(s, chilled_eup=s.eup * fraction, chilled_kg=s.kg * fraction) for s in ships]
