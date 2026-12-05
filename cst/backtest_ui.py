"""Streamlit view for the offline traffic backtest."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .backtest import HOURS, load_traffic_week, run_backtest, summarize
from .demand import WINDOWS, WINDOW_LABELS
from .geo import DEFAULT_DISTRICTS

WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
WINDOW_OPTIONS = {None: "Alle Lieferfenster", **WINDOW_LABELS}
_cached_backtest = st.cache_data(show_spinner=False, max_entries=12, ttl=300)(run_backtest)


def _metric(value, unit, decimals=1):
    return "—" if value is None else f"{value:.{decimals}f}{unit}"


def _label(day):
    return f"{WEEKDAYS[day.weekday()]} {day:%d.%m.}"


def _feasibility(run):
    if run.road_feasible and run.cst_feasible:
        return "Beide lieferfähig"
    if run.cst_feasible:
        return "Nur CST lieferfähig"
    if run.road_feasible:
        return "Nur Strasse lieferfähig"
    return "Beide nicht lieferfähig"


def _heatmap(runs):
    days = sorted({run.day for run in runs})
    hours = [f"{h:02d}:00" for h in HOURS]
    by_slot = {(r.day, r.ready_h): r for r in runs}
    missing = [r for r in runs if r.saved_min is None]
    values = [[by_slot[day, h].saved_min for h in HOURS] for day in days]
    fig = go.Figure(go.Heatmap(
        x=hours, y=[_label(day) for day in days], z=values, zmid=0, colorscale="RdBu",
        colorbar={"title": "Min."}, hoverongaps=False,
        hovertemplate="%{y} · %{x}<br>Zeitersparnis CST %{z:+.1f} min<extra></extra>",
    ))
    if missing:
        fig.add_scatter(x=[hours[r.ready_h] for r in missing], y=[_label(r.day) for r in missing],
                        text=[_feasibility(r) for r in missing], mode="markers",
                        marker={"symbol": "x", "color": "#7f8792", "size": 8},
                        hovertemplate="%{y} · %{x}<br>%{text}<extra></extra>", showlegend=False)
    fig.update_layout(height=315, margin={"l": 10, "t": 15, "r": 10, "b": 10},
                      xaxis_title="Ware bereit am KH (Ortszeit)", xaxis={"categoryorder": "array",
                      "categoryarray": hours}, yaxis={"autorange": "reversed"})
    return fig


def _histogram(values, x_label):
    fig = go.Figure(go.Histogram(x=values, marker_color="#347dac", nbinsx=20))
    fig.update_layout(height=240, margin={"l": 10, "t": 10, "r": 10, "b": 10},
                      xaxis_title=x_label, yaxis_title="Fälle", bargap=0.1)
    return fig


def render_backtest_tab(p, cst, ch, dh, ships, main_haul_chf):
    try:
        week = load_traffic_week()
    except (OSError, ValueError):
        st.warning("Der Verkehrssnapshot fehlt oder konnte nicht gelesen werden.")
        return

    source = week["source"]
    first = pd.Timestamp(week["start_date"]).strftime("%d.%m.%Y")
    last = pd.Timestamp(week["end_date"]).strftime("%d.%m.%Y")
    st.caption(f"**{first}–{last}** · Stundenwerte ({week['timezone']}) · "
               f"[{source['name']}]({source['url']}) · [{source['license']}]({source['license_url']})")
    st.caption(f"Autobahn-Zulauf geschätzt aus {week['motorway_proxy']}. "
               "Für den Abschnitt Härkingen–Limmattal liegen im Snapshot keine eigenen Messwerte vor.")
    districts = p.get("delivery_districts", DEFAULT_DISTRICTS)
    fallback = [str(d) for d in districts if any(
        any(v is None for v in sample["districts"].get(str(d), [None]))
        for day, sample in week["days"].items() if pd.Timestamp(day).weekday() < 5
    )]
    if fallback:
        st.caption("Stadtweiter Ersatz bei Messlücken in Kreis " + ", ".join(fallback) + ".")
    window = st.selectbox("Lieferfenster im Backtest", (None, *WINDOWS), format_func=WINDOW_OPTIONS.get)
    st.caption(f"Mo–Fr mit stündlicher gemeinsamer Bereitstellung am KH. "
               f"CST-Kosten inklusive {main_haul_chf:.2f} CHF/EUP Hauptlauf gemäss Regler.")
    runs = _cached_backtest(week, p, cst, ch, dh, ships, window=window, main_haul_chf=main_haul_chf)
    if not runs:
        st.info("Für dieses Lieferfenster sind keine Sendungen ausgewählt.")
        return

    summary = summarize(runs)
    speed, price, mean_time, p90_time = st.columns(4)
    speed.metric("CST schneller", _metric(summary.faster_pct, " %"))
    price.metric("CST günstiger", _metric(summary.cheaper_pct, " %"))
    mean_time.metric("Ø Zeitersparnis CST", _metric(summary.mean_saved_min, " min"))
    p90_time.metric("P90 Zeitersparnis CST", _metric(summary.p90_saved_min, " min"))
    neither = summary.total - summary.comparable - summary.cst_only - summary.road_only
    st.caption(f"{summary.comparable} von {summary.total} Fällen mit zwei lieferfähigen Ketten "
               f"als Basis der Kennzahlen · nur CST {summary.cst_only} · nur Strasse {summary.road_only} "
               f"· keine {neither} · Ø Kostenvorteil CST {_metric(summary.mean_saved_chf_per_eup, ' CHF/EUP', 2)}")
    st.plotly_chart(_heatmap(runs), width="stretch")
    st.caption("Positive Werte zeigen einen Zeitvorteil für CST. × markiert Fälle ohne Zeitvergleich.")
    if summary.comparable:
        time_column, cost_column = st.columns(2)
        time_column.plotly_chart(_histogram([r.saved_min for r in runs if r.saved_min is not None],
                                           "Zeitersparnis CST (min)"), width="stretch")
        cost_column.plotly_chart(_histogram([r.x_max for r in runs if r.x_max is not None],
                                           "X max (CHF/EUP)"), width="stretch")
        p10, p50, p90 = summary.x_max_p10_p50_p90
        cost_column.caption(f"X max P10 / Median / P90 · {p10:.2f} / {p50:.2f} / {p90:.2f} CHF/EUP")

    with st.expander("Ergebnisse je Stunde"):
        rows = [{
            "Datum": r.day.strftime("%d.%m.%Y"), "KH bereit": f"{r.ready_h:02d}:00",
            "Lieferfähigkeit": _feasibility(r), "Strasse h": r.road_time_h, "CST h": r.cst_time_h,
            "Strasse CHF/EUP": r.road_chf_per_eup, "CST CHF/EUP": r.cst_chf_per_eup,
            "X max CHF/EUP": r.x_max,
        } for r in runs]
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, width="stretch")
