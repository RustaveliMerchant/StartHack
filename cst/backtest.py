"""Replay the analytical chains with hourly traffic counts, without Streamlit."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from statistics import mean, median
from typing import Iterable

import numpy as np

from .cst_data import CSTData
from .demand import Shipment
from .geo import ASSETS, DEFAULT_DISTRICTS
from .model import Location, evaluate

BPR_ALPHA = 0.15
BPR_BETA = 4
CITY_CAPACITY_VPH = 900
MOTORWAY_CAPACITY_VPH = 4000
HOURS = tuple(range(24))


def bpr_factor(volume: float, capacity: float) -> float:
    """BPR travel-time multiplier for a directional count and capacity in vehicles/hour."""
    if not math.isfinite(volume) or volume < 0 or not math.isfinite(capacity) or capacity <= 0:
        raise ValueError("BPR requires finite nonnegative volume and positive capacity")
    return 1 + BPR_ALPHA * (volume / capacity) ** BPR_BETA


def load_traffic_week(path: Path | None = None) -> dict:
    if path is None:
        paths = sorted(ASSETS.glob("traffic_week_????-??-??.json"))
        if not paths:
            raise FileNotFoundError("Kein Verkehrssnapshot verfügbar.")
        path = paths[-1]
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class HourlyTraffic:
    """Factors on the civil clock relative to the scenario day."""

    day: date
    factors: dict[date, dict[str, list[float]]]

    def factor(self, axis: str, hour: float) -> float:
        offset, slot = divmod(math.floor(hour), 24)
        day_factors = self.factors.get(self.day + timedelta(days=offset))
        return day_factors[axis][slot] if day_factors else 1.0

    def travel(self, axis: str, hour: float, free_flow_h: float) -> float:
        """Elapsed travel, integrating across hour boundaries forwards or backwards."""
        direction = 1 if free_flow_h >= 0 else -1
        remaining = abs(free_flow_h)
        clock = hour
        while remaining > 1e-10:
            slot = math.floor(clock) if direction == 1 else math.ceil(clock) - 1
            boundary = slot + 1 if direction == 1 else slot
            factor = self.factor(axis, slot)
            available = abs(boundary - clock) / factor
            if remaining <= available:
                clock += direction * remaining * factor
                break
            remaining -= available
            clock = float(boundary)
        return clock - hour


def traffic_factors(week: dict, districts: Iterable[int], *, motorway: bool = True) -> dict:
    """Use the per-hour median of district profiles with equal weight per district."""
    district_keys = tuple(dict.fromkeys(str(district) for district in districts))
    factors = {}
    for day, volumes in week["days"].items():
        citywide = volumes["citywide"]
        series = [volumes["districts"].get(key, citywide) for key in district_keys]
        factors[date.fromisoformat(day)] = {
            "city": [
                bpr_factor(median(citywide[h] if profile[h] is None else profile[h]
                                  for profile in series) if series else citywide[h], CITY_CAPACITY_VPH)
                for h in HOURS
            ],
            "motorway": [
                bpr_factor(volumes["motorway"][h], MOTORWAY_CAPACITY_VPH) if motorway else 1.0
                for h in HOURS
            ],
        }
    return factors


@dataclass(frozen=True)
class BacktestRun:
    day: date
    ready_h: int
    road_feasible: bool
    cst_feasible: bool
    road_time_h: float | None
    cst_time_h: float | None
    road_chf_per_eup: float | None
    cst_chf_per_eup: float | None
    x_max: float | None

    @property
    def saved_min(self) -> float | None:
        if self.road_time_h is None or self.cst_time_h is None:
            return None
        return (self.road_time_h - self.cst_time_h) * 60

    @property
    def saved_chf_per_eup(self) -> float | None:
        if self.road_chf_per_eup is None or self.cst_chf_per_eup is None:
            return None
        return self.road_chf_per_eup - self.cst_chf_per_eup


def run_backtest(week: dict, p: dict, cst: CSTData, ch: Location, dh: Location,
                 ships: list[Shipment], *, hours: Iterable[int] = HOURS, window: str | None = None,
                 main_haul_chf: float = 0.0, motorway: bool = True) -> list[BacktestRun]:
    """Replay the same demand and settings with shared KH readiness for each scenario."""
    if window is not None:
        ships = [s for s in ships if s.window == window]
    if not ships:
        return []
    hours = tuple(hours)
    factors = traffic_factors(week, p.get("delivery_districts", DEFAULT_DISTRICTS), motorway=motorway)
    runs = []
    for day in sorted(factors):
        if day.weekday() >= 5:
            continue
        traffic = HourlyTraffic(day, factors)
        for ready in hours:
            scenario = dict(p, kh_ready_h=ready, congestion_factor=1.0,
                            road_departure_h=ready + p["road_dep_wait"] + p["load_time_road"])
            result = evaluate(scenario, cst, ch, dh, ships, traffic=traffic, fetch_roads=False)
            road, hub = result.road, result.hub
            runs.append(BacktestRun(
                day, ready, road.feasible, hub.feasible, road.lead_time_h, hub.lead_time_h,
                road.per_eup if road.feasible else None,
                hub.per_eup + main_haul_chf if hub.feasible else None, result.x_max,
            ))
    return runs


@dataclass(frozen=True)
class BacktestSummary:
    total: int
    comparable: int
    road_only: int
    cst_only: int
    faster_pct: float | None
    cheaper_pct: float | None
    mean_saved_min: float | None
    p90_saved_min: float | None
    mean_saved_chf_per_eup: float | None
    x_max_p10_p50_p90: tuple[float, ...]


def summarize(runs: list[BacktestRun]) -> BacktestSummary:
    times = [r.saved_min for r in runs if r.saved_min is not None]
    savings = [r.saved_chf_per_eup for r in runs if r.saved_chf_per_eup is not None]
    x_values = [r.x_max for r in runs if r.x_max is not None]
    return BacktestSummary(
        total=len(runs),
        comparable=len(x_values),
        road_only=sum(r.road_feasible and not r.cst_feasible for r in runs),
        cst_only=sum(r.cst_feasible and not r.road_feasible for r in runs),
        faster_pct=100 * sum(t > 1e-8 for t in times) / len(times) if times else None,
        cheaper_pct=100 * sum(s > 1e-8 for s in savings) / len(savings) if savings else None,
        mean_saved_min=mean(times) if times else None,
        p90_saved_min=float(np.percentile(times, 90)) if times else None,
        mean_saved_chf_per_eup=mean(savings) if savings else None,
        x_max_p10_p50_p90=tuple(np.percentile(x_values, [10, 50, 90])) if x_values else (),
    )
