"""Demand and comparable results for the bundling sensitivity analysis."""

from dataclasses import replace
from typing import Iterator

from .demand import Shipment, build_shipments, merge_by_customer
from .model import ScenarioResult, evaluate

COOLING_LABELS = {
    "separate": "Getrennte Kühl- und Trockentouren",
    "chamber": "Mehrkammerfahrzeug",
    "boxes": "Isolierboxen / Kühlrollcontainer",
}


def shipper_stages(p: dict, count: int, added_share: float = 100) -> Iterator[list[Shipment]]:
    """One seed cohort and identical address profiles for additional shippers."""
    seed = merge_by_customer(build_shipments(p))
    ships = [replace(s, shipper="A") for s in seed]
    yield ships
    for index in range(2, count + 1):
        share = added_share / 100
        added = [replace(s, shipper=f"V{index}", eup=s.eup * share, kg=s.kg * share) for s in seed]
        ships = ships + added
        yield ships


def result_row(result: ScenarioResult) -> dict:
    return {
        "EUP/Tag": result.hub.eup_day,
        "Strasse CHF/EUP": result.road.per_eup if result.road.feasible else None,
        "Hub CHF/EUP": result.hub.per_eup if result.hub.feasible else None,
        "Margin": result.x_max,
        "Stopps Strasse": sum(b.n_stops for b in result.road.blocks),
        "Stopps Hub": sum(b.n_stops for b in result.hub.blocks),
        "Touren Strasse": result.road.city_tours_day if result.road.feasible else None,
        "Touren Hub": result.hub.city_tours_day if result.hub.feasible else None,
    }


def compare_stages(p, cst, ch, dh, count, added_share):
    return [evaluate(p, cst, ch, dh, ships) for ships in shipper_stages(p, count, added_share)]
