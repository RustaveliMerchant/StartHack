"""Driver requirements for a representative operating day."""

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from math import ceil
from typing import Literal

from .model import ChainResult
from .params import Param
from .routing import RoutingResult, vehicles_needed


DRIVER_PARAMS: dict[str, Param] = {
    prm.key: prm for prm in (
        Param("driver_tour_limit", "Höchstzahl Fahrten je Fahrer", "Personal", 500,
              "Touren", 1, 5000, 1, note="Gilt für die gewählte Bezugsperiode."),
        Param("driver_limit_period", "Bezugsperiode des Fahrtenlimits", "Personal", "year",
              kind="select", options={"year": "pro Jahr", "day": "pro Tag"}),
    )
}


@dataclass(frozen=True)
class DriverResult:
    tours_year: int
    drivers: int
    binding: Literal["Fahrtenlimit", "Gleichzeitigkeit"]
    cost_year: float
    vehicles: int


def _staffing(tours_day: int, vehicles: int, p: dict) -> DriverResult:
    tours_year = tours_day * p["operating_days"]
    limit = p.get("driver_tour_limit", DRIVER_PARAMS["driver_tour_limit"].default)
    period = p.get("driver_limit_period", DRIVER_PARAMS["driver_limit_period"].default)
    if limit <= 0 or period not in {"day", "year"}:
        raise ValueError("Das Fahrtenlimit muss positiv sein und pro Tag oder Jahr gelten.")
    by_limit = ceil((tours_day if period == "day" else tours_year) / limit)
    drivers = max(by_limit, vehicles)
    # On a tie, report the fleet requirement (including the empty fleet).
    binding = "Fahrtenlimit" if by_limit > vehicles else "Gleichzeitigkeit"
    cost_year = drivers * p["wage_year"] * (1 + p["social_rate"] / 100)
    return DriverResult(tours_year, drivers, binding, cost_year, vehicles)


def drivers_needed(chain: ChainResult, p: dict) -> DriverResult:
    """Approximate simultaneous demand by the busiest delivery window."""
    fleet = Counter()
    for block in chain.blocks:
        fleet[block.window] += block.vehicles
    return _staffing(sum(b.tours for b in chain.blocks), max(fleet.values(), default=0), p)


def drivers_from_routes(results: Mapping[str, RoutingResult], p: dict) -> DriverResult:
    """Count planned tours, respecting the routing tab's separate dispatch fleets."""
    tours = sum(result.tours for result in results.values())
    vehicles = sum(vehicles_needed(result.routes) for result in results.values())
    return _staffing(tours, vehicles, p)
