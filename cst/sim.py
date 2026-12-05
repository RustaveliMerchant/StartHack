"""One-day discrete-event model of the CST distribution hub and its last mile."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import simpy

from .cst_data import CSTData
from .model import ScenarioResult, window_bounds
from .params import defaults, simulation_params

SIM_SEED = 2026
DAY_MIN = 24 * 60
_TOL = 1e-8


@dataclass(frozen=True)
class MinuteSample:
    minute: int
    hub_eup: float
    ready_eup: float
    staff_util: float
    dock_util: float
    fleet_util: float


@dataclass(frozen=True)
class DayMetrics:
    demand_eup: float
    arrived_eup: float
    delivered_eup: float
    hub_eup: float
    on_road_eup: float
    containers: int
    arrived_containers: int
    avg_unload_wait_min: float | None
    avg_dock_wait_min: float | None
    avg_dispatch_time_min: float | None
    delayed_tours: int
    not_started_tours: int
    planned_tours: int
    on_time_stops: int
    completed_stops: int
    planned_stops: int

    @property
    def upstream_eup(self) -> float:
        return max(0.0, self.demand_eup - self.arrived_eup)

    @property
    def remaining_eup(self) -> float:
        return self.hub_eup + self.on_road_eup

    @property
    def on_time_share(self) -> float | None:
        return self.on_time_stops / self.planned_stops if self.planned_stops else None


@dataclass(frozen=True)
class SimulationResult:
    metrics: DayMetrics
    samples: tuple[MinuteSample, ...]
    available_staff: int
    minimum_staff: int | None
    staffing_limit: int
    fleet_size: int
    outage_delays_intake: bool


@dataclass(frozen=True)
class _Tour:
    block: int
    planned: float
    window_start: float
    window_end: float
    drive: float
    stops: tuple[float, ...]  # offsets from departure to estimated delivery completion
    loads: tuple[float, ...]  # inbound CST containers in EUP equivalents
    eup: float


@dataclass
class _TourState:
    ready: simpy.Event
    containers_left: int
    arrival_eup_minutes: float = 0.0
    departed: float | None = None
    completed: int = 0
    on_time: int = 0


@dataclass(frozen=True)
class _Plan:
    tours: tuple[_Tour, ...]
    fleet: tuple[int, ...]  # vehicles allocated to each analytical block
    containers: tuple[tuple[float, int, float], ...]  # arrival minute, tour index, EUP
    intake_start: float
    unload_min: float
    load_min: float
    docks: int
    outage_delays_intake: bool


def _container_loads(quantity: float, capacity: float) -> tuple[float, ...]:
    full = math.floor(quantity / capacity)
    tail = quantity - full * capacity
    return (capacity,) * full + ((tail,) if tail > _TOL else ())


def _build_plan(p: dict, cst: CSTData, result: ScenarioResult) -> _Plan:
    if min(cst.cycle_time_s, cst.container_eup, cst.rc_per_container) <= 0:
        raise ValueError("CST-Takt und Behälterkapazitäten müssen positiv sein.")

    scenario = p["sim_scenario"]
    factor = 1 + p["sim_peak_pct"] / 100 if scenario == "peak" else 1
    cycle = cst.cycle_time_s / 60
    load_min = p["load_time_lm"] * 60
    rng = random.Random(SIM_SEED)
    tours, fleet = [], []
    for block in result.hub.blocks:
        if not block.tours or block.eup <= 0:
            continue
        start, end = (t * 60 for t in window_bounds(block.window, p))
        n_tours = math.ceil(block.tours * factor - _TOL)
        n_stops = max(n_tours, math.ceil(block.n_stops * factor - _TOL))
        tour_eup = block.eup * factor / n_tours
        cycle_min = block.hours / block.tours * 60
        drive = max(0.0, cycle_min - load_min)
        access = (block.t_arr - block.t_dep) * 60
        area = max(0.0, drive - 2 * access)
        roll_eup = sum(s.eup for s in result.ships if s.segment == "restaurant"
                       and s.window == block.window
                       and (p["bundling"] or block.label == f"Versender {s.shipper}"))
        roll_share = min(1.0, roll_eup / block.eup)
        eup_per_roll = cst.container_eup / cst.rc_per_container
        pallets = _container_loads(tour_eup * (1 - roll_share), cst.container_eup)
        rolls = _container_loads(tour_eup * roll_share / eup_per_roll, cst.rc_per_container)
        loads = pallets + tuple(quantity * eup_per_roll for quantity in rolls)
        for i in range(n_tours):
            stops = n_stops // n_tours + (i < n_stops % n_tours)
            offsets = tuple(access + area * (j + rng.random()) / stops for j in range(stops))
            planned = block.t_dep * 60 + (i // block.vehicles) * cycle_min
            tours.append(_Tour(len(fleet), planned, start, end, drive, offsets, loads, tour_eup))
        fleet.append(block.vehicles)

    tours.sort(key=lambda t: (t.planned, t.window_end))
    planned_intake_end = p["ops_start"] * 60
    first_arrival = result.hub.extra.get("t_funicular_arr", 0.0) * 60
    intake_start = min(DAY_MIN, max(0.0, first_arrival, planned_intake_end - p["sim_intake_min"]))
    intake_end = max(intake_start, planned_intake_end)
    n_loads = sum(len(t.loads) for t in tours)
    spacing = (intake_end - intake_start) / max(1, n_loads)
    outage_start = p["sim_outage_start_h"] * 60
    outage_end = outage_start + p["sim_outage_min"] if scenario == "funicular_outage" else outage_start
    containers = []
    outage_hit = False
    previous = intake_start - cycle
    for tour_id, tour in enumerate(tours):
        for eup in tour.loads:
            arrival = max(previous + cycle, intake_start + len(containers) * spacing)
            if outage_start <= arrival < outage_end:
                arrival = outage_end
                outage_hit = True
            containers.append((arrival, tour_id, eup))
            previous = arrival

    return _Plan(tuple(tours), tuple(fleet), tuple(containers), intake_start,
                 p["unload_min"] + p["handling_min_per_eup"], load_min, p["sim_docks"], outage_hit)


def _run(plan: _Plan, staff_count: int, *, record_samples: bool = False) -> tuple[DayMetrics, tuple[MinuteSample, ...]]:
    env = simpy.Environment()
    staff = simpy.PriorityResource(env, capacity=max(1, staff_count))
    docks = simpy.Resource(env, capacity=plan.docks)
    fleet = [simpy.Resource(env, capacity=count) for count in plan.fleet]
    states = [_TourState(env.event(), len(t.loads)) for t in plan.tours]
    for state in states:
        if not state.containers_left:
            state.ready.succeed()

    samples = []
    unload_waits, dock_waits = [], []
    arrived_eup = ready_eup = departed_eup = 0.0
    arrived_containers = 0

    def handle(tour_id: int, eup: float):
        nonlocal ready_eup
        tour, state = plan.tours[tour_id], states[tour_id]
        queued = env.now
        with staff.request(priority=(tour.window_end, 1)) as request:
            yield request
            unload_waits.append((env.now - queued, eup))
            yield env.timeout(eup * plan.unload_min)
        ready_eup += eup
        state.containers_left -= 1
        if not state.containers_left:
            state.ready.succeed()

    def intake():
        nonlocal arrived_eup, arrived_containers
        for arrival, tour_id, eup in plan.containers:
            if arrival >= DAY_MIN:
                break
            yield env.timeout(max(0.0, arrival - env.now))
            arrived_eup += eup
            arrived_containers += 1
            states[tour_id].arrival_eup_minutes += eup * env.now
            if staff_count:
                env.process(handle(tour_id, eup))

    def dispatch(tour: _Tour, state: _TourState):
        nonlocal ready_eup, departed_eup
        yield env.timeout(max(0.0, tour.planned - plan.load_min))
        yield state.ready
        if not staff_count:
            return
        with fleet[tour.block].request() as vehicle:
            yield vehicle
            queued = env.now
            with docks.request() as dock:
                yield dock
                dock_waits.append(env.now - queued)
                with staff.request(priority=(tour.window_end, 0)) as worker:
                    yield worker
                    yield env.timeout(plan.load_min)
                yield env.timeout(max(0.0, tour.planned - env.now))
            state.departed = env.now
            ready_eup -= tour.eup
            departed_eup += tour.eup
            for offset in tour.stops:
                yield env.timeout(max(0.0, state.departed + offset - env.now))
                state.completed += 1
                if tour.window_start - _TOL <= env.now <= tour.window_end + _TOL:
                    state.on_time += 1
            yield env.timeout(max(0.0, state.departed + tour.drive - env.now))

    def sample(minute: int):
        samples.append(MinuteSample(minute, max(0.0, arrived_eup - departed_eup),
                                    max(0.0, ready_eup), staff.count / max(1, staff_count),
                                    docks.count / plan.docks,
                                    sum(pool.count for pool in fleet) / max(1, sum(plan.fleet))))

    def monitor():
        for minute in range(math.floor(plan.intake_start), DAY_MIN):
            # Events at exact minute boundaries settle before taking the sample.
            yield env.timeout(minute + _TOL - env.now)
            sample(minute)

    env.process(intake())
    for tour, state in zip(plan.tours, states):
        env.process(dispatch(tour, state))
    if record_samples:
        env.process(monitor())
    env.run(until=DAY_MIN)
    if record_samples:
        sample(DAY_MIN)

    delivered = math.fsum(t.eup * s.completed / len(t.stops) for t, s in zip(plan.tours, states))
    dispatch_time = math.fsum(t.eup * s.departed - s.arrival_eup_minutes
                             for t, s in zip(plan.tours, states) if s.departed is not None)
    waited_eup = math.fsum(eup for _, eup in unload_waits)
    metrics = DayMetrics(
        demand_eup=math.fsum(t.eup for t in plan.tours), arrived_eup=arrived_eup, delivered_eup=delivered,
        hub_eup=max(0.0, arrived_eup - departed_eup), on_road_eup=max(0.0, departed_eup - delivered),
        containers=len(plan.containers), arrived_containers=arrived_containers,
        avg_unload_wait_min=math.fsum(wait * eup for wait, eup in unload_waits) / waited_eup if waited_eup else None,
        avg_dock_wait_min=math.fsum(dock_waits) / len(dock_waits) if dock_waits else None,
        avg_dispatch_time_min=dispatch_time / departed_eup if departed_eup else None,
        delayed_tours=sum(s.departed is not None and s.departed > t.planned + _TOL for t, s in zip(plan.tours, states)),
        not_started_tours=sum(s.departed is None for s in states), planned_tours=len(plan.tours),
        on_time_stops=sum(s.on_time for s in states), completed_stops=sum(s.completed for s in states),
        planned_stops=sum(len(t.stops) for t in plan.tours),
    )
    return metrics, tuple(samples)


def simulate_day(p: dict, cst: CSTData, result: ScenarioResult) -> SimulationResult:
    """Simulate a day and find the smallest planned crew that meets the service target."""
    params = simulation_params()
    settings = defaults(params) | p
    plan = _build_plan(settings, cst, result)
    planned_staff = settings["sim_staff"]
    absent = settings["sim_absent_staff"] if settings["sim_scenario"] == "staff_outage" else 0
    available = max(0, planned_staff - absent)
    metrics, samples = _run(plan, available, record_samples=True)
    limit = int(params["sim_staff"].max)
    target = settings["sim_target_pct"] / 100
    minimum = None
    if metrics.planned_stops:
        for crew in range(absent + 1, limit + 1):
            trial = metrics if crew == planned_staff else _run(plan, crew - absent)[0]
            if trial.on_time_share >= target:
                minimum = crew
                break
    return SimulationResult(metrics, samples, available, minimum, limit, sum(plan.fleet),
                            plan.outage_delays_intake)
