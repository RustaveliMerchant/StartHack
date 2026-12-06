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


# Status tiles for slots without a time comparison (one colour per case).
_STATUS_COLORS = {
    "Nur CST lieferfähig": "#4f9d69",
    "Nur Strasse lieferfähig": "#d9a441",
    "Beide nicht lieferfähig": "#5b616b",
}


def _heatmap(runs, kh_ready_h=None):
    days = sorted({run.day for run in runs})
    hours = [f"{h:02d}" for h in HOURS]
    y = [_label(day) for day in days]
    by_slot = {(r.day, r.ready_h): r for r in runs}
    slots = [[by_slot.get((day, h)) for h in HOURS] for day in days]
    saved = [[r.saved_min if r else None for r in row] for row in slots]
    span = max((abs(v) for row in saved for v in row if v is not None), default=1.0) or 1.0

    fig = go.Figure()
    for status, color in _STATUS_COLORS.items():
        z = [[1 if r and r.saved_min is None and _feasibility(r) == status else None for r in row]
             for row in slots]
        if not any(v for row in z for v in row):
            continue
        fig.add_heatmap(x=hours, y=y, z=z, colorscale=[[0, color], [1, color]], showscale=False,
                        xgap=2, ygap=2, hoverongaps=False, name=status,
                        hovertemplate=f"%{{y}} · %{{x}}:00<br>{status}<extra></extra>")
        fig.add_scatter(x=[None], y=[None], mode="markers", name=status, showlegend=True,
                        marker={"symbol": "square", "size": 12, "color": color})
    fig.add_heatmap(
        x=hours, y=y, z=saved, zmin=-span, zmax=span, colorscale="RdBu", xgap=2, ygap=2,
        hoverongaps=False, name="Zeitersparnis", texttemplate="%{z:+.0f}", textfont={"size": 11},
        colorbar={"title": {"text": "CST schneller<br>(min)", "side": "top"}, "thickness": 12,
                  "len": 0.9},
        hovertemplate="%{y} · %{x}:00<br>CST %{z:+.1f} min schneller als Strasse<extra></extra>",
    )
    if kh_ready_h is not None:
        fig.add_vline(x=kh_ready_h - HOURS[0], line={"dash": "dot", "width": 2, "color": "#e6e6e6"},
                      annotation={"text": f"Normalbetrieb {int(kh_ready_h):02d}:{round(kh_ready_h % 1 * 60):02d}",
                                  "font": {"size": 11}}, annotation_position="top right")
    fig.update_layout(
        height=340, margin={"l": 10, "t": 40, "r": 10, "b": 10},
        legend={"orientation": "h", "y": 1.12, "x": 0, "font": {"size": 12}},
        xaxis={"title": "Ware bereit am Konsolidierungshub (Uhr)", "type": "category",
               "categoryorder": "array", "categoryarray": hours, "showgrid": False},
        yaxis={"autorange": "reversed", "showgrid": False},
        plot_bgcolor="rgba(0,0,0,0)",
    )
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
    st.plotly_chart(_heatmap(runs, p.get("kh_ready_h")), width="stretch")
    st.caption("Zahl im Feld = Minuten, die CST schneller liefert (blau) bzw. langsamer (rot). "
               "Grün, gelb und grau: nur eine bzw. keine Kette schafft alle Lieferfenster, "
               "meist weil das Frühfenster verpasst wird.")
    if summary.comparable:
        time_column, cost_column = st.columns(2)
        time_column.plotly_chart(_histogram([r.saved_min for r in runs if r.saved_min is not None],
                                           "Zeitersparnis CST (min)"), width="stretch")
        cost_column.plotly_chart(_histogram([r.x_max for r in runs if r.x_max is not None],
                                           "Margin (CHF/EUP)"), width="stretch")
        p10, p50, p90 = summary.x_max_p10_p50_p90
        cost_column.caption(f"Margin P10 / Median / P90 · {p10:.2f} / {p50:.2f} / {p90:.2f} CHF/EUP")

    with st.expander("Ergebnisse je Stunde"):
        rows = [{
            "Datum": r.day.strftime("%d.%m.%Y"), "KH bereit": f"{r.ready_h:02d}:00",
            "Lieferfähigkeit": _feasibility(r), "Strasse h": r.road_time_h, "CST h": r.cst_time_h,
            "Strasse CHF/EUP": r.road_chf_per_eup, "CST CHF/EUP": r.cst_chf_per_eup,
            "Margin CHF/EUP": r.x_max,
        } for r in runs]
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, width="stretch")
