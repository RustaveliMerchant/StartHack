"""Streamlit tab for the distribution-hub simulation."""

from __future__ import annotations

from datetime import datetime, timedelta
from statistics import mean

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from .cst_data import CSTData
from .model import ScenarioResult
from .params import Param, simulation_params
from .sim import SIM_SEED, MinuteSample, simulate_day


def _control(param: Param):
    label = f"{param.label} [{param.unit}]" if param.unit else param.label
    help_text = f"{param.source} · {param.note}"
    if param.kind == "select":
        return st.selectbox(label, list(param.options), format_func=param.options.__getitem__,
                            key=param.key, help=help_text)
    return st.slider(label, param.min, param.max, param.default, param.step, key=param.key, help=help_text)


def _timeline(samples: tuple[MinuteSample, ...]) -> go.Figure:
    midnight = datetime(2000, 1, 1)
    times = [midnight + timedelta(minutes=s.minute) for s in samples]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.11,
                        subplot_titles=("Pufferbestand im Hub", "Belegung der Ressourcen"))
    for key, label, color, row, hover in (
        ("hub_eup", "Im Hub gesamt", "#1f4e79", 1, "%{y:.1f} EUP"),
        ("ready_eup", "Davon bereitgestellt", "#418a70", 1, "%{y:.1f} EUP"),
        ("staff_util", "Personal", "#a84f38", 2, "%{y:.0%}"),
        ("dock_util", "Rampen", "#70569e", 2, "%{y:.0%}"),
        ("fleet_util", "Fahrzeuge", "#247990", 2, "%{y:.0%}"),
    ):
        fig.add_scatter(x=times, y=[getattr(s, key) for s in samples], name=label,
                        mode="lines", line=dict(color=color, shape="hv"),
                        hovertemplate=f"{hover}<extra>{label}</extra>", row=row, col=1)
    fig.update_yaxes(title_text="EUP", rangemode="tozero", row=1, col=1)
    fig.update_yaxes(title_text="Belegt", tickformat=".0%", range=[0, 1.05], row=2, col=1)
    fig.update_xaxes(tickformat="%H:%M", hoverformat="%H:%M")
    fig.update_xaxes(title_text="Uhrzeit", row=2, col=1)
    fig.update_layout(height=520, hovermode="x unified", legend=dict(orientation="h", y=-0.16),
                      margin=dict(t=35, b=100))
    return fig


def _minutes(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f} min"


def render_sim_tab(p: dict, cst: CSTData, result: ScenarioResult) -> None:
    st.subheader("Ein Betriebstag vom Hub bis zur Lieferung")
    params = simulation_params()
    scenario = _control(params["sim_scenario"])
    settings = {"sim_scenario": scenario}
    controls = ("sim_intake_min", "sim_staff", "sim_docks", "sim_target_pct")
    for col, key in zip(st.columns(len(controls)), controls):
        with col:
            settings[key] = _control(params[key])
    if scenario == "peak":
        settings["sim_peak_pct"] = _control(params["sim_peak_pct"])
    elif scenario == "funicular_outage":
        left, right = st.columns(2)
        with left:
            settings["sim_outage_start_h"] = _control(params["sim_outage_start_h"])
        with right:
            settings["sim_outage_min"] = _control(params["sim_outage_min"])
    elif scenario == "staff_outage":
        settings["sim_absent_staff"] = _control(params["sim_absent_staff"])

    day = simulate_day(p | settings, cst, result)
    m = day.metrics
    excluded_eup = sum(block.eup for block in result.hub.blocks if not block.feasible)
    if excluded_eup:
        st.warning(f"{excluded_eup:.2f} EUP entfallen im Tagesplan auf analytisch nicht lieferfähige Tourblöcke.")
    if scenario == "funicular_outage" and not day.outage_delays_intake:
        st.info(
            "Das gewählte Ausfallfenster trifft keinen geplanten Behälterzulauf. "
            "Die Anlieferung beginnt frühestens mit der ersten Funicular-Ankunft aus dem Kostenmodell. "
            "Das Ergebnis entspricht dem Normalbetrieb."
        )
    punctuality = "—" if m.on_time_share is None else f"{m.on_time_share:.1%}"
    staff = "—"
    if day.minimum_staff is not None:
        staff = str(day.minimum_staff)
    elif m.planned_stops:
        staff = f"Bis {day.staffing_limit} nicht erreicht"
    a, b, c = st.columns(3)
    a.metric("Lieferungen im Zeitfenster", punctuality, help="Pünktliche Stopps ÷ geplante Stopps")
    b.metric("Verspätet gestartete Touren", f"{m.delayed_tours} / {m.planned_tours}",
             help="Bis Tagesende noch nicht gestartete Touren stehen separat in der Tabelle.")
    c.metric(f"Personal für ≥ {settings['sim_target_pct']} % Pünktlichkeit", staff,
             help="Kleinste geplante Besetzung im gewählten Szenario, inklusive allfälliger Ausfälle.")
    st.plotly_chart(_timeline(day.samples), width="stretch")

    mean_util = {key: mean(getattr(s, key) for s in day.samples[:-1] or day.samples)
                 for key in ("staff_util", "dock_util", "fleet_util")}
    rows = [
        ("Tagesnachfrage", f"{m.demand_eup:.2f} EUP"),
        ("Angekommene CST-Behälter", f"{m.arrived_containers} / {m.containers}"),
        ("Angekommen / geliefert", f"{m.arrived_eup:.2f} / {m.delivered_eup:.2f} EUP"),
        ("Rest um Mitternacht · vor dem Hub / im Hub / unterwegs",
         f"{m.upstream_eup:.2f} / {m.hub_eup:.2f} / {m.on_road_eup:.2f} EUP"),
        ("Max. Bestand im Hub (Minutenwerte)", f"{max(s.hub_eup for s in day.samples):.2f} EUP"),
        ("Ø Wartezeit auf Umschlagpersonal", _minutes(m.avg_unload_wait_min)),
        ("Ø Wartezeit auf Rampe", _minutes(m.avg_dock_wait_min)),
        ("Ø Ankunft im Hub bis Tourstart", _minutes(m.avg_dispatch_time_min)),
        ("Ø Belegung ab Anlieferbeginn · Personal / Rampen / Fahrzeuge",
         " / ".join(f"{util:.1%}" for util in mean_util.values())),
        ("Verfügbares Personal / Fahrzeuge", f"{day.available_staff} / {day.fleet_size}"),
        ("Bis Mitternacht nicht gestartete Touren", str(m.not_started_tours)),
        ("Pünktliche / abgeschlossene / geplante Stopps", f"{m.on_time_stops} / {m.completed_stops} / {m.planned_stops}"),
    ]
    st.dataframe(pd.DataFrame(rows, columns=["Kennzahl", "Wert"]), hide_index=True, width="stretch", height=455)

    with st.expander("Formeln und Annahmen"):
        st.markdown(
            f"**Anlieferung.** Das Datenpaket liefert {cst.cycle_time_s:g} Sekunden Mindestabstand und "
            f"{cst.container_eup:g} EUP oder {cst.rc_per_container:g} Rollcontainer pro Behälter. "
            "Die Packung je Tour und Ladeeinheit erlaubt Teilfüllungen. Bei Überlast oder Ausfall "
            "laufen die aufgeschobenen Behälter im verfügbaren Takt nach.\n\n"
            "**Umschlag.** Dauer pro Behälter = EUP × (`unload_min` + `handling_min_per_eup`). "
            "Eine Tour kann mit vollständiger Ladung und freiem Fahrzeug an die Rampe. "
            "Zum Beladen braucht sie Rampe und Personal für 60 × `load_time_lm` Minuten.\n\n"
            "**Touren.** Planstart = Blockstart + Welle × Blockstunden ÷ Touren. Bei einer Nachfragespitze "
            "steigen EUP, Stopps und Touren proportional. Die Fahrzeuge je Block bleiben gleich. "
            "Die Lieferzeitpunkte liegen nach der Quartieranfahrt in gleich langen Abschnitten der Tour "
            f"(fester Seed {SIM_SEED}).\n\n"
            "**Pünktlichkeit.** Pünktliche Stopps ÷ geplante Stopps. Jede Personalbesetzung bis zur "
            "Reglerobergrenze wird in aufsteigender Reihenfolge mit demselben Tagesplan geprüft, bis das Ziel erreicht ist. "
            "Die Simulation bilanziert Ware und Ressourcen bis Mitternacht."
        )
