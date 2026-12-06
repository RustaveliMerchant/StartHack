"""Compare the direct road baseline with the hub chain at two main-haul prices."""

from dataclasses import dataclass, replace

import plotly.graph_objects as go
import streamlit as st

from .drivers import DriverResult, drivers_needed
from .model import ChainResult, ScenarioResult


@dataclass(frozen=True)
class Costs:
    per_eup: float
    day: float
    year: float


@dataclass(frozen=True)
class ChainMetrics:
    costs: Costs
    staff: DriverResult
    co2_kg_day: float
    lead_time_h: float | None
    feasible: bool


@dataclass(frozen=True)
class Difference:
    costs: Costs
    percent: float | None  # relative CHF/EUP difference against the road baseline


@dataclass(frozen=True)
class Comparison:
    road: ChainMetrics
    hub: ChainMetrics
    hub_with_haul: ChainMetrics
    delta: Difference | None
    delta_with_haul: Difference | None
    main_haul_chf_eup: float
    x_max: float | None


def compare(R: ScenarioResult, p: dict, main_haul_chf_eup: float = 0.0) -> Comparison:
    def metrics(chain: ChainResult) -> ChainMetrics:
        costs = Costs(chain.per_eup, chain.cost_day, chain.cost_day * p["operating_days"])
        return ChainMetrics(costs, drivers_needed(chain, p), chain.co2_kg_day, chain.lead_time_h, chain.feasible)

    road, hub = metrics(R.road), metrics(R.hub)
    day = hub.costs.day + main_haul_chf_eup * R.hub.eup_day
    with_haul = replace(hub, costs=Costs(day / R.hub.eup_day if R.hub.eup_day else 0.0,
                                        day, day * p["operating_days"]))

    def difference(costs: Costs) -> Difference | None:
        if not (road.feasible and hub.feasible):
            return None
        delta = Costs(costs.per_eup - road.costs.per_eup, costs.day - road.costs.day,
                      costs.year - road.costs.year)
        percent = 100 * delta.per_eup / road.costs.per_eup if road.costs.per_eup else None
        return Difference(delta, percent)

    return Comparison(road, hub, with_haul, difference(hub.costs), difference(with_haul.costs),
                      main_haul_chf_eup, R.x_max)


def render_comparison_banner(cmp: Comparison) -> None:
    def cost_label(chain: ChainMetrics) -> str:
        return f"{chain.costs.per_eup:.2f}" if chain.feasible else "nicht lieferfähig"

    with st.container(border=True):
        st.markdown("**Herkömmlich (LKW direkt ab Konsolidierungshub) vs. CST-Hub-Kette**")
        road, hub, priced, threshold = st.columns(4)
        road.metric("LKW direkt · CHF/EUP", cost_label(cmp.road))
        for col, label, chain, diff in (
            (hub, "Hub ohne Hauptlauf", cmp.hub, cmp.delta),
            (priced, "Hub mit Hauptlauf", cmp.hub_with_haul, cmp.delta_with_haul),
        ):
            if diff is None:
                col.metric(f"{label} · CHF/EUP", cost_label(chain))
                continue
            delta = diff.costs.per_eup
            verdict = "günstiger" if delta < 0 else "teurer" if delta > 0 else "gleich teuer"
            pct = f"{diff.percent:+.1f} %" if diff.percent is not None else "ohne %-Basis"
            col.metric(f"{label} · CHF/EUP", f"{chain.costs.per_eup:.2f}",
                       f"{delta:+.2f} ({pct}) · {verdict}", delta_color="inverse" if delta else "off")
        threshold.metric("Break-even Margin · CHF/EUP", f"{cmp.x_max:.2f}" if cmp.x_max is not None else "–")

        def row(chain: ChainMetrics, diff: Difference | None = None) -> dict:
            costs = chain.costs
            return {
                "CHF/Tag": f"{costs.day:,.2f}", "CHF/Jahr": f"{costs.year:,.0f}",
                "Δ CHF/Tag": f"{diff.costs.day:+,.2f}" if diff else "–",
                "Δ CHF/Jahr": f"{diff.costs.year:+,.0f}" if diff else "–",
                "Fahrer": chain.staff.drivers, "Fahrzeuge": chain.staff.vehicles,
                "Fahrerlohn inkl. Beiträge (CHF/Jahr)": f"{chain.staff.cost_year:,.0f}",
                "CO₂e (kg/Tag)": f"{chain.co2_kg_day:.2f}",
                "Durchlaufzeit (h)": f"{chain.lead_time_h:.2f}" if chain.lead_time_h is not None else "–",
            }

        labels = ["LKW direkt", "Hub ohne Hauptlauf", f"Hub mit Hauptlauf ({cmp.main_haul_chf_eup:.2f} CHF/EUP)"]
        rows = [row(cmp.road), row(cmp.hub, cmp.delta), row(cmp.hub_with_haul, cmp.delta_with_haul)]
        chains = [cmp.road, cmp.hub, cmp.hub_with_haul]
        st.table([{"Transport": label, **(values if chain.feasible else dict.fromkeys(values, "–"))}
                  for label, chain, values in zip(labels, chains, rows)])
        st.caption("Differenzen gegenüber LKW direkt. Fahrerlohn separat zur Personalplanung. "
                   "Analytische Fahrzeugzahl geschätzt aus dem stärksten Lieferzeitfenster.")
        with st.expander("Kosten je EUP im Diagramm"):
            costs = [chain.costs.per_eup if chain.feasible else None for chain in chains]
            fig = go.Figure(go.Bar(x=costs, y=labels, orientation="h"))
            fig.update_layout(height=210, xaxis_title="CHF/EUP", margin=dict(t=5, b=25))
            st.plotly_chart(fig, width="stretch")
