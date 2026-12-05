"""Streamlit tab: Grossverteiler (Coop, Migros, Aldi …) über Distributionshubs beliefern."""

from __future__ import annotations

import math

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from .cst_data import CSTData
from .demand import build_shipments
from .geo import ZURICH_DISTRICTS, district_boundary, haversine_km
from .location import DH_CANDIDATES
from .model import Location
from .retail import (FORMATS, RETAIL_INPUTS, best_per_count, load_stores, plan_hubs, store_demand,
                     total_eup, window_split)

HUB_COLORS = ("#1f6fb2", "#d1495b", "#2e8b57", "#8e5bd0", "#e08a1e")
_cached_plans = st.cache_data(show_spinner=False, max_entries=8, ttl=600)(plan_hubs)


def _inputs() -> dict:
    values = {}
    with st.expander("Annahmen Nachfrage und Hub-Planung", expanded=False):
        cols = st.columns(3)
        for i, item in enumerate(RETAIL_INPUTS):
            is_int = float(item.step).is_integer() and float(item.value).is_integer()
            cast = int if is_int else float
            values[item.key] = cols[i % 3].number_input(
                f"{item.label} ({item.unit})", min_value=cast(item.lo), max_value=cast(item.hi),
                value=cast(item.value), step=cast(item.step), key=f"retail_{item.key}",
                help=f"{item.evidence}: {item.source}")
    return values


def _rings(district: int) -> list:
    b = district_boundary(district)
    return b if isinstance(b[0][0], (list, tuple)) else [b]


def _map(plan, demand) -> folium.Map:
    m = folium.Map(location=[47.38, 8.53], zoom_start=12, tiles="CartoDB positron")
    for d in ZURICH_DISTRICTS:
        for ring in _rings(d):
            folium.Polygon(ring, color="#777", weight=1, fill=False, tooltip=f"Kreis {d}").add_to(m)
    for i, hub in enumerate(plan.hubs):
        color = HUB_COLORS[i % len(HUB_COLORS)]
        for s in hub.stores:
            e = demand[s.osm_id]
            folium.CircleMarker(
                (s.lat, s.lon), radius=2 + 1.6 * math.sqrt(e), color=color, weight=1, fill=True,
                fill_opacity=0.6, tooltip=f"{s.name} ({s.chain}, {FORMATS[s.format][0]}) · {e:.1f} EUP/Tag",
            ).add_to(m)
            folium.PolyLine([(hub.loc.lat, hub.loc.lon), (s.lat, s.lon)], color=color, weight=0.6,
                            opacity=0.35).add_to(m)
        folium.Marker((hub.loc.lat, hub.loc.lon), tooltip=f"{hub.loc.name}: {hub.eup:,.0f} EUP/Tag",
                      icon=folium.Icon(color="black", icon="home")).add_to(m)
    return m


def render_retail_tab(p: dict, cst: CSTData, ch: Location) -> None:
    st.markdown("**Neue Kundengruppe: Filialen der Grossverteiler** (Coop, Migros, Denner, Aldi, Lidl, Spar, "
                "avec, Manor, Globus) in allen 12 Stadtkreisen. Wie viele Paletten brauchen sie pro Tag, "
                "und über welche Distributionshubs werden sie am günstigsten beliefert?")
    r = _inputs()
    c1, c2 = st.columns(2)
    max_hubs = c1.slider("Max. Anzahl Distributionshubs", 1, 4, 3, key="retail_max_hubs")
    ring_only = c2.checkbox(f"Nur Standorte im Ring {p['ring_min']:.0f}–{p['ring_max']:.0f} km um den KH",
                            value=bool(p["enforce_ring"]), key="retail_ring")
    candidates = {k: v for k, v in DH_CANDIDATES.items()
                  if not ring_only or p["ring_min"] <= haversine_km(ch.lat, ch.lon, v.lat, v.lon) <= p["ring_max"]}
    if not candidates:
        st.warning("Kein Distributionshub-Kandidat im Ring.")
        return

    stores = load_stores()
    small_eup_day = sum(s.eup for s in build_shipments(dict(p, delivery_districts=ZURICH_DISTRICTS)))
    demand = store_demand(stores, r)
    E = total_eup(r)
    with st.spinner("Prüfe alle Hub-Kombinationen …"):
        plans = _cached_plans(p, cst, ch, candidates, r, max_hubs=max_hubs)
    best = next((pl for pl in plans if pl.feasible), None)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filialen", f"{len(stores)}")
    m2.metric("Bedarf Grossverteiler", f"{E:,.0f} EUP/Tag".replace(",", "'"),
              help="Pro Liefertag. Formel und Quellen unten.")
    m3.metric("Verhältnis zu Kleinkunden (ganz Zürich)", f"× {E / small_eup_day:.1f}" if small_eup_day else "—",
              help=f"Kleine Händler und Restaurants in allen 12 Kreisen: {small_eup_day:,.0f} EUP/Tag.")
    m4.metric("X max Grossverteiler", "nicht lieferfähig" if not best or best.x_max is None
              else f"CHF {best.x_max:.2f}/EUP",
              help="Strassenkosten minus Hub-Kosten je EUP der besten Hub-Kombination.")

    st.caption(f"Bedarf = {r['population']:,.0f} Einwohner × (1 + {r['present_extra']:.0f} % Ortsanwesende) × "
               f"{r['kg_person_day']:.1f} kg/Tag × {r['chain_share']:.0f} % Marktanteil ÷ {r['kg_per_eup']:.0f} kg/EUP "
               f"× 7 ÷ {r['delivery_days']:.0f} Liefertage = **{E:,.0f} EUP pro Liefertag**. "
               "Verteilt auf die Filialen nach Format (Standard-Supermarkt = 1).".replace(",", "'"))

    if best is None:
        st.error("Keine Hub-Kombination ist lieferfähig.")
        for note in plans[0].notes[:6]:
            st.info(note)
        return

    names = " + ".join(h.loc.name for h in best.hubs)
    st.success(f"**Beste Lösung: {len(best.hubs)} Hub{'s' if len(best.hubs) > 1 else ''}** – {names}. "
               f"Hub-Kette {best.hub_per_eup:.2f} CHF/EUP gegenüber {best.road_per_eup:.2f} CHF/EUP direkt "
               f"per LKW ab {ch.name.split(' (')[0]}.")

    left, right = st.columns([3, 2])
    with left:
        st_folium(_map(best, demand), height=520, width=None, returned_objects=[], key="retail_map")
        st.caption("Kreisgrösse ∝ Paletten pro Tag. Farbe = zugeordneter Hub (nächster Hub der Kombination). "
                   "Filialen: © OpenStreetMap contributors (ODbL).")
    with right:
        st.markdown("**Bester Plan je Anzahl Hubs**")
        per_count = best_per_count(plans)
        fig = go.Figure()
        xs = [f"{n} Hub{'s' if n > 1 else ''}" for n in per_count]
        fig.add_bar(x=xs, y=[pl.hub_per_eup for pl in per_count.values()], name="Hub-Kette",
                    marker_color=["#1f6fb2" if pl.feasible else "#9aa3ad" for pl in per_count.values()],
                    text=[f"{pl.hub_per_eup:.2f}" for pl in per_count.values()], textposition="outside")
        fig.add_scatter(x=xs, y=[best.road_per_eup] * len(xs), mode="lines", name="Direkter LKW",
                        line={"color": "#d1495b", "dash": "dash"})
        fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10}, yaxis_title="CHF/EUP",
                          legend={"orientation": "h", "y": -0.2})
        st.plotly_chart(fig, width="stretch")
        st.dataframe(pd.DataFrame([{
            "Hubs": n, "Standorte": " + ".join(h.loc.name.split(" – ")[-1] for h in pl.hubs),
            "Hub CHF/EUP": round(pl.hub_per_eup, 2),
            "X max CHF/EUP": None if pl.x_max is None else round(pl.x_max, 2),
            "lieferfähig": "ja" if pl.feasible else "nein",
        } for n, pl in per_count.items()]), hide_index=True, width="stretch")

    st.markdown("**Hubs der besten Lösung**")
    st.dataframe(pd.DataFrame([{
        "Standort": h.loc.name, "Filialen": len(h.stores), "EUP/Tag": round(h.eup),
        "Fläche m²": round(h.chain.extra.get("area_m2", 0)), "E-LKW": h.chain.extra.get("drivers", 0),
        "Touren/Tag": h.chain.city_tours_day, "Gebiet km²": round(h.area_km2, 1),
        "Kosten CHF/EUP": round(h.chain.per_eup, 2),
    } for h in best.hubs]), hide_index=True, width="stretch")
    if best.fixed_chf_day:
        st.caption(f"Dazu Fixkosten weiterer Standorte: {best.fixed_chf_day:,.0f} CHF/Tag.".replace(",", "'"))

    hub_co2 = sum(h.chain.co2_kg_day for h in best.hubs)
    hub_km = sum(h.chain.city_vehicle_km_day for h in best.hubs)
    hub_tours = sum(h.chain.city_tours_day for h in best.hubs)
    st.markdown("**Vergleich mit heutiger Belieferung per LKW**")
    st.dataframe(pd.DataFrame([
        {"Kette": "Direkter LKW ab KH", "CHF/EUP": round(best.road_per_eup, 2),
         "CHF/Tag": round(best.road.cost_day), "CO₂ kg/Tag": round(best.road.co2_kg_day),
         "Fahrzeug-km Stadt/Tag": round(best.road.city_vehicle_km_day), "Touren/Tag": best.road.city_tours_day},
        {"Kette": "CST + Hub (ohne Hauptlauf)", "CHF/EUP": round(best.hub_per_eup, 2),
         "CHF/Tag": round(best.hub_cost_day), "CO₂ kg/Tag": round(hub_co2),
         "Fahrzeug-km Stadt/Tag": round(hub_km), "Touren/Tag": hub_tours},
    ]), hide_index=True, width="stretch")
    if best.x_max is not None:
        st.caption(f"Budget für den CST-Hauptlauf: {best.x_max:.2f} CHF/EUP × {best.eup:,.0f} EUP = "
                   f"**{best.x_max * best.eup:,.0f} CHF pro Liefertag**.".replace(",", "'"))

    by_chain = {}
    for s in stores:
        row = by_chain.setdefault((s.chain, FORMATS[s.format][0]), [0, 0.0])
        row[0] += 1
        row[1] += demand[s.osm_id]
    with st.expander("Filialen und Paletten nach Kette und Format"):
        st.dataframe(pd.DataFrame([{"Kette": c, "Format": f, "Filialen": n, "EUP/Tag": round(e, 1),
                                    "Ø EUP je Filiale": round(e / n, 1)}
                                   for (c, f), (n, e) in sorted(by_chain.items(), key=lambda kv: -kv[1][1])]),
                     hide_index=True, width="stretch")
        split = window_split(r)
        st.caption("Lieferfenster: " + ", ".join(f"{w} {v:.0%}" for w, v in split.items()) +
                   ". Formatgewichte: " + ", ".join(f"{lbl} {w:g}" for lbl, w in FORMATS.values()) + ".")
    with st.expander("Annahmen und Quellen"):
        st.dataframe(pd.DataFrame([{"Grösse": i.label, "Wert": r[i.key], "Einheit": i.unit,
                                    "Herkunft": i.evidence, "Quelle / Begründung": i.source}
                                   for i in RETAIL_INPUTS]), hide_index=True, width="stretch")
        st.caption("Kosten aus dem Modell der Hauptseite (CST-Daten): E-LKW 18 t auf der letzten Meile, "
                   "Umschlag, Hubfläche und Lieferfenster wie dort. Strassenbaseline: LKW gemäss Regler "
                   "«Fahrzeug Strasse» ab Konsolidierungshub. Distanzen ohne Abruf: Luftlinie × Umwegfaktor. "
                   "Grenzen: Die Grossverteiler fahren heute oft mit 40-t-Sattelzügen (33 EUP); die "
                   "Strassenkosten sind damit eher zu hoch, X max eher zu hoch angesetzt. Kosten und "
                   "Kapazität des Funiculars sind nicht enthalten.")
