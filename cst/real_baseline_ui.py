"""Streamlit tab: CST chain vs. direct delivery from today's wholesaler depots."""

from __future__ import annotations

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from .cst_data import CSTData
from .geo import kreis4_boundary
from .model import ScenarioResult
from .real_baseline import DEFAULT_DEPOTS, DEPOTS, real_baseline, shipper_label


def _chf(x: float | None, d: int = 2) -> str:
    return "–" if x is None else f"{x:,.{d}f}".replace(",", "'")


def render_real_baseline_tab(R: ScenarioResult, p: dict, cst: CSTData) -> None:
    st.subheader("Vergleich mit realistischen Lieferwegen von heute")
    st.caption(
        "Handbuch-Regel 3 lässt beide Ketten am Konsolidierungshub starten. Heute beliefern die Grosshändler "
        "Kreis 4 aber aus eigenen Verteilzentren nahe Zürich. Hier fährt der direkte LKW deshalb ab diesen Depots. "
        "Die CST-Kette bleibt unverändert (Konsolidierungshub → Funicular → Distributionshub → letzte Meile). "
        "Test-Ansicht, nicht jury-vergleichbar mit anderen Teams.")

    shippers = sorted({s.shipper for s in R.ships})
    cols = st.columns(len(shippers) + 1)
    chosen = {}
    for col, shipper in zip(cols, shippers):
        chosen[shipper] = col.selectbox(
            f"Heutiges Depot – {shipper_label(shipper)}", list(DEPOTS),
            index=list(DEPOTS).index(DEFAULT_DEPOTS[shipper]), key=f"real_depot_{shipper}",
            format_func=lambda k: DEPOTS[k].loc.name)
    with_vorlauf = cols[-1].toggle(
        "Vorlauf Depot → KH einrechnen", value=False, key="real_vorlauf",
        help="Damit die Ware in die CST-Kette kommt, muss sie erst vom heutigen Depot zum Konsolidierungshub. "
             "Geteilter LKW (Strassenfahrzeug, Kapazität × Auslastung), Hin- und Rückfahrt, ohne Zeitfenster. "
             "Aus = Ware liegt schon am KH (z. B. Lieferanten liefern direkt dorthin).")

    with st.spinner("Strassendistanzen ab den Depots laden …"):
        B = real_baseline(R, p, cst, chosen)
    x_real = B.x_max_real_vorlauf if with_vorlauf else B.x_max_real
    days = p["operating_days"]
    eup = B.hub.eup_day

    # ---------------------------------------------------------------- headline
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Strasse ab KH (Regel 3)", f"CHF {_chf(B.road_kh.per_eup)}/EUP")
    k2.metric("Strasse ab heutigen Depots", f"CHF {_chf(B.road_real.per_eup)}/EUP",
              delta=f"{B.road_real.per_eup - B.road_kh.per_eup:+.2f} vs. ab KH", delta_color="inverse")
    k3.metric("CST-Kette ohne Hauptlauf" + (" + Vorlauf" if with_vorlauf else ""),
              f"CHF {_chf(B.hub.per_eup + (B.vorlauf_chf_eup if with_vorlauf else 0))}/EUP")
    k4.metric("🎯 X max realistisch", f"CHF {_chf(x_real)}/EUP",
              delta=None if x_real is None or B.x_max_kh is None else f"{x_real - B.x_max_kh:+.2f} vs. Regel 3",
              delta_color="normal")
    if x_real is not None:
        if x_real > 0:
            st.success(f"Auch gegen die heutigen Lieferwege bleibt die CST-Kette konkurrenzfähig, solange der "
                       f"Hauptlauf höchstens **CHF {_chf(x_real)} pro Palette** kostet "
                       f"(statt CHF {_chf(B.x_max_kh)} nach Regel 3).")
        else:
            st.error(f"Gegen die heutigen Lieferwege verliert die CST-Kette schon ohne Hauptlauf: "
                     f"**CHF {_chf(-x_real)} pro Palette** teurer. Kein Spielraum für den Funicular.")

    # ---------------------------------------------------------------- absolute numbers
    st.markdown("#### Absolute Zahlen")
    rows = []
    variants = [("Strasse ab KH (Regel 3)", B.road_kh, 0.0), ("Strasse ab heutigen Depots", B.road_real, 0.0),
                ("CST-Kette ohne Hauptlauf", B.hub, 0.0)]
    if with_vorlauf:
        variants.append(("CST-Kette + Vorlauf (ohne Hauptlauf)", B.hub, B.vorlauf_chf_eup))
    for label, chain, extra in variants:
        per = chain.per_eup + extra
        rows.append({
            "Kette": label, "CHF/EUP": round(per, 2), "CHF/Tag": round(per * chain.eup_day),
            "CHF/Jahr": round(per * chain.eup_day * days), "EUP/Tag": round(chain.eup_day, 1),
            "Touren/Tag": chain.city_tours_day, "Fz-km im Quartier/Tag": round(chain.city_vehicle_km_day, 1),
            "CO₂e kg/Tag": round(chain.co2_kg_day, 1),
            "Ø Durchlaufzeit h": None if chain.lead_time_h is None else round(chain.lead_time_h, 2)})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    xrows = [{"Vergleich": "X max nach Regel 3 (Strasse ab KH)", "CHF/EUP": B.x_max_kh},
             {"Vergleich": "X max realistisch (Strasse ab Depots)", "CHF/EUP": B.x_max_real},
             {"Vergleich": "X max realistisch inkl. Vorlauf Depot → KH", "CHF/EUP": B.x_max_real_vorlauf}]
    for r in xrows:
        v = r["CHF/EUP"]
        r["CHF/Jahr (× EUP × Tage)"] = None if v is None else round(v * eup * days)
        r["Differenz zu Regel 3"] = None if v is None or B.x_max_kh is None else round(v - B.x_max_kh, 2)
        r["CHF/EUP"] = None if v is None else round(v, 2)
    st.dataframe(pd.DataFrame(xrows), hide_index=True, width="stretch")

    fig = go.Figure()
    names = [r["Kette"] for r in rows]
    fig.add_bar(x=names, y=[r["CHF/EUP"] for r in rows], marker_color=["#a24f06", "#c55a11", "#166d85", "#5b9bd5"][:len(rows)],
                text=[f"{r['CHF/EUP']:.2f}" for r in rows], textposition="outside")
    fig.update_layout(height=330, yaxis_title="CHF pro EUP", margin=dict(t=10), showlegend=False)
    st.plotly_chart(fig, width="stretch")

    # ---------------------------------------------------------------- per shipper
    st.markdown("#### Pro Versender")
    srows = []
    for leg in B.legs:
        c = leg.chain
        srows.append({
            "Versender": shipper_label(leg.shipper), "Heutiges Depot": leg.depot.loc.name,
            "Firma": leg.depot.company, "Strassen-km Depot ↔ Kreis 4 (Ø)": round(c.extra.get("d_km", 0), 1),
            "Touren/Tag": c.city_tours_day, "EUP/Tag": round(c.eup_day, 1),
            "CHF/EUP ab Depot": round(c.per_eup, 2),
            "Vorlauf km Depot → KH": round(leg.vorlauf_km, 1), "Vorlauf CHF/EUP": round(leg.vorlauf_chf_eup, 2)})
    st.dataframe(pd.DataFrame(srows), hide_index=True, width="stretch")
    for n in B.road_real.notes:
        st.info(n)

    with st.expander("Touren je Zeitfenster ab den heutigen Depots"):
        st.dataframe(pd.DataFrame([{
            "Gruppe": b.label, "Fenster": b.window, "Stopps": b.n_stops, "EUP": round(b.eup, 1), "Touren": b.tours,
            "wegen Kapazität": b.m_cap, "wegen Zeitfenster": b.m_win, "verrechnete Anfahrten": round(b.line_tours_charged, 2),
            "Abfahrt": f"{int(b.t_dep):02d}:{int(round(b.t_dep % 1 * 60)) % 60:02d}",
            "Ankunft": f"{int(b.t_arr):02d}:{int(round(b.t_arr % 1 * 60)) % 60:02d}",
            "Kosten CHF": round(b.cost)} for b in B.road_real.blocks]), hide_index=True, width="stretch")
        st.caption("Gleiche Formeln wie die Strasse ab KH (Daganzo, Nachtfahrverbot, anteilige Anfahrt), nur mit der "
                   "Strassendistanz ab dem Depot. Kürzere Anfahrt → der LKW ist früher im Gebiet → weniger Touren "
                   "wegen Zeitfenster.")

    # ---------------------------------------------------------------- map
    m = folium.Map(location=[47.42, 8.55], zoom_start=10, tiles="OpenStreetMap")
    for ring in kreis4_boundary():
        folium.Polygon(ring, color="#444", weight=2, fill=True, fill_opacity=0.1, tooltip="Kreis 4").add_to(m)
    k4 = (47.377, 8.525)
    folium.Marker([R.ch.lat, R.ch.lon], tooltip=f"Konsolidierungshub: {R.ch.name}",
                  icon=folium.Icon(color="darkred", icon="industry", prefix="fa")).add_to(m)
    folium.PolyLine([[R.ch.lat, R.ch.lon], k4], color="#a24f06", weight=2, dash_array="8",
                    tooltip="Regel 3: LKW ab Konsolidierungshub").add_to(m)
    folium.PolyLine([[R.ch.lat, R.ch.lon], [R.dh.lat, R.dh.lon]], color="#7030a0", weight=3,
                    tooltip="CST: Funicular zum Distributionshub").add_to(m)
    for leg in B.legs:
        d = leg.depot.loc
        folium.Marker([d.lat, d.lon], tooltip=f"{d.name}<br>{leg.depot.serves}",
                      icon=folium.Icon(color="orange", icon="truck", prefix="fa")).add_to(m)
        folium.PolyLine([[d.lat, d.lon], k4], color="#c55a11", weight=3,
                        tooltip=f"Heute: {shipper_label(leg.shipper)} ab {d.name}").add_to(m)
        if with_vorlauf:
            folium.PolyLine([[d.lat, d.lon], [R.ch.lat, R.ch.lon]], color="#5b9bd5", weight=2, dash_array="4",
                            tooltip=f"Vorlauf {d.name} → KH").add_to(m)
    st_folium(m, height=460, use_container_width=True, returned_objects=[], key="real_baseline_map")
    st.caption("Orange = heutige Lieferwege · braun gestrichelt = Regel-3-Baseline ab KH · lila = Funicular · "
               "blau gestrichelt = Vorlauf. Linien schematisch (Luftlinie), gerechnet wird mit OSRM-Strassen-km.")

    with st.expander("Quellen und Annahmen der Depots"):
        for d in DEPOTS.values():
            st.markdown(f"- **{d.loc.name}** – {d.company}; beliefert: {d.serves}. {d.source}")
        st.markdown("- Zuordnung: Lebensmittel-Grosshändler (A, Quartierläden) = Volg Konsumwaren, "
                    "Gastro-Grosshändler (B, Restaurants) = Transgourmet. Beide wählbar.\n"
                    "- Fahrzeug, Kapazität, Auslastung und Sätze wie in der Sidebar (Strasse).\n"
                    "- Koordinaten: OpenStreetMap Nominatim. Strassen-km: OSRM.")
