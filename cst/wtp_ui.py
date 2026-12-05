"""Streamlit presentation of the willingness-to-pay scenario."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .cst_data import CSTData
from .demand import Shipment
from .wtp import FEATURES, SEGMENTS, Cell, aggregate, build_matrix, sensitivity

EVIDENCE_BADGES = {"CST-Daten": "◆ CST-Daten", "abgeleitet": "◈ abgeleitet",
                   "Annahme": "○ Annahme", "Interview offen": "◇ Interview offen"}
INTERVIEW_CONTEXT = {
    "grocer": "Beziehe den Gegenwert auf den Wareneingang vor der Ladenöffnung und den Platz im Laden.",
    "restaurant": "Beziehe den Gegenwert auf Küchenvorbereitung, Personal und Platz im Betrieb.",
    "A": "Beziehe den Aufpreis auf deine Lebensmitteltransporte und die Zusagen an kleine Läden.",
    "B": "Beziehe den Aufpreis auf deine Lieferungen an Restaurants und deren Warenannahme.",
}
PAYER_QUESTIONS = (
    "Bei welchem Aufpreis pro EUP wäre das Angebot so günstig, dass du an der Leistung zweifeln würdest?",
    "Bei welchem Aufpreis wäre die Leistung für dich günstig?",
    "Bei welchem Aufpreis wäre sie teuer, aber noch buchbar?",
    "Ab welchem Aufpreis würdest du sie ablehnen?",
)
RECIPIENT_QUESTIONS = (
    "Welcher Betrag je EUP wäre so niedrig, dass er die Entlastung im Betrieb kaum abbildet?",
    "Welchen Betrag je EUP würdest du als realistischen Gegenwert der Entlastung einschätzen?",
    "Welcher hohe Gegenwert wäre bei häufigen Lieferungen noch plausibel?",
    "Ab welchem Betrag wäre der geschätzte Gegenwert zu hoch?",
)


def _heatmap(cells: list[Cell]) -> go.Figure:
    by_segment = [[cell for cell in cells if cell.segment == segment] for segment in SEGMENTS]
    fig = go.Figure(go.Heatmap(
        x=[feature.heatmap_label for feature in FEATURES],
        y=[f"{segment.label.replace(' (', '<br>(')}<br>{segment.role}" for segment in SEGMENTS],
        z=[[cell.chf_eup for cell in row] for row in by_segment],
        text=[[f"<b>{cell.chf_eup:.2f}</b><br>{EVIDENCE_BADGES[cell.evidence]}" for cell in row]
              for row in by_segment],
        customdata=[[cell.acceptance_pct for cell in row] for row in by_segment],
        texttemplate="%{text}", textfont={"color": "#142b47"},
        hovertemplate="%{z:.2f} CHF/EUP<br>Akzeptanzannahme %{customdata:g} %<extra></extra>",
        zmin=0, colorscale=[[0, "#f2f6fb"], [1, "#82add4"]], colorbar_title="CHF/EUP",
        xgap=2, ygap=2,
    ))
    fig.update_layout(height=355, margin=dict(t=10, b=55), yaxis_autorange="reversed")
    return fig


def _details(cells: list[Cell]) -> pd.DataFrame:
    return pd.DataFrame([
        {
            "Segment": cell.segment.label,
            "Rolle": cell.segment.role,
            "Leistung": cell.feature.label,
            "Wert CHF/EUP": cell.chf_eup,
            "Akzeptanz % (Annahme)": cell.acceptance_pct,
            "Volumenanteil %": 100 * cell.volume_share,
            "Evidenz": cell.evidence,
            "Gewichteter Erlös CHF/EUP": cell.weighted_chf_eup if cell.segment.pays else None,
            "Gewichteter Nutzen CHF/EUP": cell.weighted_chf_eup if not cell.segment.pays else None,
            "Formel": cell.formula,
            "Quelle": cell.source,
        }
        for cell in cells
    ])


def _sensitivity_chart(cells: list[Cell]) -> go.Figure:
    rows = sensitivity(cells)
    fig = go.Figure()
    for label, delta, color in (("Tiefer", [r.low_delta for r in rows], "#bd681f"),
                                ("Höher", [r.high_delta for r in rows], "#287a80")):
        fig.add_bar(y=[row.label for row in rows], x=delta, orientation="h", name=label, marker_color=color,
                    hovertemplate="%{x:+.2f} CHF/EUP<extra></extra>")
    fig.add_vline(x=0, line_dash="dot")
    fig.update_layout(barmode="overlay", height=395, yaxis_autorange="reversed",
                      xaxis_title="Änderung des Mehrerlöses (CHF/EUP)",
                      legend=dict(orientation="h"), margin=dict(t=10))
    return fig


def render_wtp_tab(p: dict, cst: CSTData, shipments: list[Shipment], x_max: float | None) -> None:
    cells = build_matrix(cst, p, shipments)
    result = aggregate(cells, x_max)
    revenue, threshold, benefit = st.columns(3)
    revenue.metric("Mehrerlös CHF/EUP", f"{result.revenue_chf_eup:.2f}",
                   help="Gewichtete Aufpreise beider Versender über das gesamte Sendungsvolumen.")
    threshold.metric("X max inkl. Mehrerlös",
                     "nicht lieferfähig" if result.x_max_with_revenue is None
                     else f"CHF {result.x_max_with_revenue:.2f}/EUP")
    benefit.metric("Empfänger-Nutzen CHF/EUP", f"{result.benefit_chf_eup:.2f}",
                   help="Hypothetischer monetärer Gegenwert für die Empfänger.")
    st.caption("Mehrerlös und Empfänger-Nutzen sind Hypothesen. Preis- und Akzeptanzannahmen für Zeitfenster "
               "sind direkt in der Sidebar änderbar. Weitere Regler stehen unter «Alle Annahmen».")
    st.plotly_chart(_heatmap(cells), width="stretch")
    st.caption("Aufpreis der Versender bzw. Gegenwert für Empfänger in CHF/EUP. Die Evidenz betrifft die "
               "Preisreferenz. Alle Akzeptanzanteile sind Annahmen.")

    details = _details(cells)
    with st.expander("Formeln und Quellen je Zelle", expanded=True):
        st.latex(r"\text{Gewichteter Beitrag} = \text{CHF/EUP} \times \text{Akzeptanzanteil}"
                 r" \times \text{Volumenanteil des Segments}")
        st.caption("X max inkl. Mehrerlös = X max + Summe der Versenderbeiträge. "
                   "Die Empfängerbeiträge bilden den separaten Nutzen-KPI.")
        numeric_columns = details.select_dtypes(include="number").columns
        st.dataframe(details, hide_index=True, width="stretch",
                     column_config={key: st.column_config.NumberColumn(format="%.2f") for key in numeric_columns})
        st.download_button("Matrix als CSV herunterladen", details.to_csv(index=False).encode("utf-8-sig"),
                           file_name="cst-zahlungsbereitschaft.csv", mime="text/csv")

    st.subheader("Sensitivität des Mehrerlöses")
    st.caption("Pro Zeile ändern sich bei beiden Versendern entweder der Aufpreis (±20 %) oder die Akzeptanz "
               "(±10 Prozentpunkte). Bei einem Aufpreis von null testet der obere Fall 5 Prozentpunkte "
               "der Referenz bzw. 1 CHF/EUP. Alle Änderungen bleiben innerhalb der Reglergrenzen.")
    st.plotly_chart(_sensitivity_chart(cells), width="stretch")

    st.subheader("Validierung")
    st.caption("Wiederhole die vier Fragen für jedes relevante Merkmal. Lege Service, Sendungsgrösse und "
               "heutige Alternative vorab fest. Halte den Anteil der EUP mit konkreter Zusage fest.")
    for segment in SEGMENTS:
        with st.expander(f"{segment.label} · {segment.role}"):
            st.write(INTERVIEW_CONTEXT[segment.key])
            questions = PAYER_QUESTIONS if segment.pays else RECIPIENT_QUESTIONS
            st.markdown("\n".join(f"{i}. {question}" for i, question in enumerate(questions, start=1)))
