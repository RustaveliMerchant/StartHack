"""Streamlit presentation of the additional revenue streams."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .cst_data import CSTData
from .demand import Shipment
from .model import ScenarioResult
from .params import Param
from .revenue import build_revenue, sensitivity
from .wtp import aggregate, build_matrix

EVIDENCE_BADGES = {"CST-Daten": "◆ CST-Daten", "abgeleitet": "◈ abgeleitet", "Annahme": "○ Annahme"}


def _waterfall(x_max: float, wtp: float, extras: float) -> go.Figure:
    fig = go.Figure(go.Waterfall(
        x=["Margin", "+ Zahlungsbereitschaft", "+ Zusatzerträge", "Margin inkl. Mehrerlös und Zusatzerträgen"],
        y=[x_max, wtp, extras, 0], measure=["absolute", "relative", "relative", "total"],
        text=[f"{v:.2f}" for v in (x_max, wtp, extras, x_max + wtp + extras)], textposition="outside",
        connector={"line": {"color": "#999"}},
        increasing={"marker": {"color": "#287a80"}}, decreasing={"marker": {"color": "#bd681f"}},
        totals={"marker": {"color": "#1f4e79"}},
    ))
    fig.update_layout(height=360, yaxis_title="CHF/EUP", margin=dict(t=20), showlegend=False)
    return fig


def render_revenue_tab(p: dict, cst: CSTData, scenario: ScenarioResult, shipments: list[Shipment],
                       params: dict[str, Param]) -> None:
    x_max = scenario.x_max
    result = build_revenue(p, cst, scenario)
    wtp = aggregate(build_matrix(cst, p, shipments), x_max)
    total = wtp.x_max_with_extras(result.net_chf_eup)

    c1, c2, c3 = st.columns(3)
    c1.metric("Zusatzerträge netto", f"CHF {result.net_chf_eup:.2f}/EUP",
              help=f"{result.net_chf_day:,.0f} CHF/Tag über {result.eup_day:.1f} EUP/Tag der Hub-Kette.")
    c2.metric("Mehrerlös Zahlungsbereitschaft", f"CHF {wtp.revenue_chf_eup:.2f}/EUP",
              help="Mehrerlös der Versender aus dem Tab Zahlungsbereitschaft.")
    c3.metric("Margin inkl. Mehrerlös und Zusatzerträgen", "nicht lieferfähig" if total is None
              else f"CHF {total:.2f}/EUP")
    st.caption("Netto = Ertrag minus Zusatzkosten, die nicht schon in der Hub-Kette stecken. Jede Quelle zählt "
               "einmal: Die Zusatzerträge sind andere Leistungen als die Aufpreise der Zahlungsbereitschaft. "
               "Mengen und Anteile sind Annahmen (Regler unter «⚙️ Alle Annahmen» → Zusatzerträge).")

    table = pd.DataFrame([{
        "Quelle": s.label,
        "Formel": s.formula,
        "Ertrag CHF/Tag": s.revenue_chf_day,
        "Zusatzkosten CHF/Tag": s.cost_chf_day,
        "Netto CHF/Tag": s.net_chf_day,
        "Netto CHF/EUP": result.chf_eup(s),
        "Evidenz Preisanker": EVIDENCE_BADGES[s.evidence],
        "Hinweis": s.note,
    } for s in result.streams])
    money = {c: st.column_config.NumberColumn(format="%.2f") for c in table.select_dtypes("number").columns}
    st.dataframe(table, hide_index=True, width="stretch", column_config=money)

    if total is None:
        st.info("Mindestens eine Kette ist nicht lieferfähig: Margin und die erweiterten Werte sind nicht definiert.")
    else:
        st.subheader("Von Margin zu Margin inkl. Mehrerlös und Zusatzerträgen")
        st.plotly_chart(_waterfall(x_max, wtp.revenue_chf_eup, result.net_chf_eup), width="stretch")

    with st.expander("Eingangswerte und Evidenz", expanded=False):
        inputs = pd.DataFrame([{
            "Quelle": s.label, "Wert": v.label, "Zahl": v.value, "Einheit": v.unit,
            "Evidenz": EVIDENCE_BADGES[v.evidence], "Herkunft": v.source,
        } for s in result.streams for v in s.inputs])
        st.dataframe(inputs, hide_index=True, width="stretch",
                     column_config={"Zahl": st.column_config.NumberColumn(format="%.2f")})

    st.subheader("Sensitivität der Annahmen")
    rows = sensitivity(p, cst, scenario, params)
    fig = go.Figure()
    labels = [params[r.key].label for r in rows]
    for name, values, color in (("Tiefer", [r.low_delta for r in rows], "#bd681f"),
                                ("Höher", [r.high_delta for r in rows], "#287a80")):
        fig.add_bar(y=labels, x=values, orientation="h", name=name, marker_color=color,
                    hovertemplate="%{x:+.2f} CHF/EUP<extra></extra>")
    fig.add_vline(x=0, line_dash="dot")
    fig.update_layout(barmode="overlay", height=60 + 32 * len(rows), yaxis_autorange="reversed",
                      xaxis_title="Änderung der Zusatzerträge (CHF/EUP)", legend=dict(orientation="h"),
                      margin=dict(t=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Je Annahme ±20 % (bei 0 ein Reglerschritt nach oben), innerhalb der Reglergrenzen.")
