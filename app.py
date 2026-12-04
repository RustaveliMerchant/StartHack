"""CST Last-Mile Prototype – Streamlit app.

Run:  streamlit run app.py
Needs the CST data pack locally (see cst/cst_data.py), never committed.
"""

from __future__ import annotations

import math

import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

from cst import __version__
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import SHIPPER_LABELS, WINDOW_LABELS, build_shipments, merge_by_customer
from cst.geo import kreis4_area_km2, kreis4_boundary
from cst.location import (CONSOLIDATION_HUBS, DH_CANDIDATES, KIND_LABELS, best_candidate,
                          evaluate_candidates)
from cst.model import breakeven_grid, evaluate, fmt_h, tornado, vehicle_spec
from cst.params import GROUPS, build_params
from cst.routing import solve_vrptw, vehicles_needed

st.set_page_config(page_title=f"CST Letzte Meile v{__version__}", layout="wide", page_icon="🚚")


def chf(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "'")


NOT_DELIVERABLE = "nicht lieferfähig"


def price_label(value: float | None) -> str:
    return f"CHF {chf(value)}/EUP" if value is not None else NOT_DELIVERABLE


# --------------------------------------------------------------------------- data
@st.cache_resource
def get_cst():
    return load_cst_data()


try:
    CST = get_cst()
except CSTDataMissing as e:
    st.error(f"**CST-Datenpaket fehlt.** {e}")
    st.stop()

PARAMS = build_params(CST)

# --------------------------------------------------------------------------- sidebar
st.sidebar.title("🚚 CST Letzte Meile")
st.sidebar.caption(f"Prototyp v{__version__} · Kreis 4 Zürich · Lebensmittelhändler + Restaurants")

if st.sidebar.button("↺ Alle Werte zurücksetzen", width="stretch"):
    for k, prm in PARAMS.items():
        st.session_state[f"p_{k}"] = prm.default
    st.rerun()

ch_key = st.sidebar.selectbox("Konsolidierungshub (fix, CST-Sachplan)", list(CONSOLIDATION_HUBS),
                              format_func=lambda k: CONSOLIDATION_HUBS[k].name)
dh_choice = st.sidebar.selectbox("Distributionshub", ["auto"] + list(DH_CANDIDATES),
                                 format_func=lambda k: "🔎 automatisch (optimal im Ring)" if k == "auto"
                                 else DH_CANDIDATES[k].name)

SRC_BADGE = {"CST": "🟦 CST", "CST-Spanne": "🟦 CST-Spanne", "Regel": "⚖️ Regel", "Team": "🟩 Team",
             "Annahme": "🟨 Annahme"}

p: dict = {}
for group in GROUPS:
    with st.sidebar.expander(group, expanded=group in ("Kostenbasis", "Szenario & Nachfrage")):
        for prm in [x for x in PARAMS.values() if x.group == group]:
            key = f"p_{prm.key}"
            if key not in st.session_state:
                st.session_state[key] = prm.default
            help_txt = f"{SRC_BADGE.get(prm.source, prm.source)} · {prm.note}"
            label = f"{prm.label}" + (f" [{prm.unit}]" if prm.unit else "")
            if prm.kind == "toggle":
                p[prm.key] = st.toggle(label, key=key, help=help_txt)
            elif prm.kind == "select":
                opts = list(prm.options)
                p[prm.key] = st.selectbox(label, opts, key=key, help=help_txt,
                                          format_func=lambda o, prm=prm: prm.options[o])
            else:
                if prm.min == prm.max:
                    st.caption(f"{label}: **{prm.default}** ({SRC_BADGE.get(prm.source)})")
                    p[prm.key] = prm.default
                    continue
                is_int = all(float(v).is_integer() for v in (prm.min, prm.max, prm.step, prm.default))
                cast = int if is_int else float
                p[prm.key] = st.slider(label, cast(prm.min), cast(prm.max), step=cast(prm.step),
                                       key=key, help=help_txt)
            if p[prm.key] != prm.default and prm.kind != "select":
                st.caption(f"↳ Standard: {prm.default} ({SRC_BADGE.get(prm.source)})")

ch = CONSOLIDATION_HUBS[ch_key]

# --------------------------------------------------------------------------- compute
ships = build_shipments(p)
if not ships:
    st.warning("Keine Kunden ausgewählt – erhöhe die Teilnahme.")
    st.stop()
cands = evaluate_candidates(p, CST, ch, ships)
best_auto = best_candidate(cands, p["enforce_ring"])
if dh_choice == "auto":
    if best_auto:
        dh_key = best_auto.key
    else:
        eligible = [r for r in cands if r.in_ring or not p["enforce_ring"]]
        if not eligible:
            st.error("Kein Distributionshub-Kandidat erfüllt die Ring-Bedingung. Ring lockern oder abschalten.")
            st.stop()
        dh_key = eligible[0].key
        st.warning("Die Hub-Kette ist bei allen zulässigen Kandidaten nicht lieferfähig. "
                   f"Detailansicht für {DH_CANDIDATES[dh_key].name}.")
else:
    dh_key = dh_choice
dh = DH_CANDIDATES[dh_key]
R = evaluate(p, CST, ch, dh, ships)
road, hub = R.road, R.hub
X = R.x_max

# --------------------------------------------------------------------------- header
st.title("Letzte Meile ab Distributionshub – Hub-Modell vs. direkter LKW")
basis = "Vollkosten" if p["cost_basis"] == "full" else "Marktpreise"
st.caption(f"Kostenbasis **{basis}** · Konsolidierungshub **{ch.name}** · Distributionshub **{dh.name}** "
           f"({KIND_LABELS.get(dh.kind, dh.kind)}) · Hauptlauf {chf(hub.extra['L_main_km'], 1)} km · "
           f"{len(set(s.customer for s in ships))} Kunden · {chf(road.eup_day, 1)} EUP/Tag")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Strasse: Kosten pro EUP", price_label(road.per_eup if road.feasible else None))
k2.metric("Hub-Kette ohne Hauptlauf", price_label(hub.per_eup if hub.feasible else None))
k3.metric("🎯 Max. zulässiger Hauptlauf X", price_label(X))
k4.metric("Ø Durchlaufzeit Strasse", f"{chf(road.lead_time_h, 1)} h" if road.lead_time_h is not None else "—")
time_delta = None if X is None else f"{chf(hub.lead_time_h - road.lead_time_h, 1)} h vs. Strasse"
k5.metric("Ø Durchlaufzeit Hub", f"{chf(hub.lead_time_h, 1)} h" if hub.lead_time_h is not None else "—",
          delta=time_delta, delta_color="inverse")
for n in road.notes + hub.notes:
    st.info(n)

tabs = st.tabs(["💰 Kosten & Hauptlauf", "🗺️ Hub-Standort & Karte", "🚐 Touren (OR-Tools)",
                "📈 Sensitivität & Break-even", "🕐 Betriebskonzept & Nutzen", "📋 Annahmen & Formeln"])

# =========================================================================== TAB 1
with tabs[0]:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Kosten pro Palette (EUP)")
        ri = road.items_per_eup() if road.feasible else {}
        hi = hub.items_per_eup() if hub.feasible else {}
        fig = go.Figure()
        palette = ["#1f4e79", "#2e75b6", "#9dc3e6", "#c55a11", "#f4b183", "#70ad47", "#a9d18e"]
        for i, (k, v) in enumerate(ri.items()):
            fig.add_bar(name=k, x=["Strasse"], y=[v], marker_color=palette[i % 3])
        for i, (k, v) in enumerate(hi.items()):
            fig.add_bar(name=k, x=["Hub-Kette"], y=[v], marker_color=palette[3 + i % 4])
        if X is not None and X > 0:
            fig.add_bar(name="Spielraum Hauptlauf X", x=["Hub-Kette"], y=[X], marker_color="rgba(0,0,0,0)",
                        marker_line=dict(color="#c00000", width=2), marker_pattern_shape="/")
        fig.update_layout(barmode="stack", height=430, yaxis_title="CHF pro EUP",
                          legend=dict(orientation="h", y=-0.15), margin=dict(t=10))
        if fig.data:
            st.plotly_chart(fig, width="stretch")
    with c2:
        st.subheader("Rechenweg")
        st.latex(r"X_{max} = c_{Strasse} - c_{Hub}")
        if X is None:
            st.warning("X max entfällt, da mindestens eine Kette nicht lieferfähig ist.")
        else:
            st.latex(rf"X_{{max}} = {road.per_eup:.2f} - {hub.per_eup:.2f} = \mathbf{{{X:.2f}}}\ \text{{CHF/EUP}}")
            if X >= 0:
                st.markdown(f"Bis **CHF {chf(X)} pro Palette** für den Hauptlauf bleibt die Hub-Kette "
                            "im Kostenvergleich gleichauf oder günstiger.")
            else:
                st.markdown("Die Hub-Kette kostet bereits ohne Hauptlauf mehr als die Strasse.")
        df = pd.DataFrame(
            [("Strasse", k, v) for k, v in ri.items()] + [("Hub-Kette", k, v) for k, v in hi.items()],
            columns=["Kette", "Position", "CHF/EUP"])
        if not df.empty:
            st.dataframe(df.style.format({"CHF/EUP": "{:.2f}"}), hide_index=True, width="stretch")
        if hub.feasible:
            st.caption(f"DH-Entladen {chf(hub.extra['unload_rate'])} CHF/Behälter · "
                       f"Kommissionieren/Beladen {chf(hub.extra['handling_rate_amb'])} CHF/EUP · "
                       f"{hub.extra['steps']} DH-Umschläge · "
                       f"Fläche {chf(hub.extra['area_m2'], 0)} m² à {chf(hub.extra['m2_cost'], 0)} CHF/m²·a")

    st.subheader("Touren je Zeitfenster (analytisch)")
    rows = []
    for chain in (road, hub):
        for b in chain.blocks:
            rows.append({"Kette": chain.name, "Gruppe": b.label, "Fenster": WINDOW_LABELS[b.window],
                         "Lieferstatus": "lieferfähig" if b.feasible else NOT_DELIVERABLE,
                         "Stopps": b.n_stops, "EUP": round(b.eup, 1), "Touren": b.tours,
                         "davon wegen Kapazität": b.m_cap, "wegen Zeitfenster": b.m_win,
                         "Fahrzeuge": b.vehicles, "Abfahrt": fmt_h(b.t_dep), "Ankunft Gebiet": fmt_h(b.t_arr),
                         "km": round(b.km, 1), "Std.": round(b.hours, 1),
                         "Off-Hours-Anteil": f"{b.offhours_share:.0%}",
                         "Kosten CHF": round(b.cost) if b.feasible else None,
                         "CHF/EUP": round(b.cost / b.eup, 2) if b.feasible and b.eup else None})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with st.expander("Formeln der Tourenberechnung (Continuum Approximation)"):
        st.markdown(r"""
Für jede Gruppe (Versender × Zeitfenster) mit $n$ Stopps, $E$ Paletten, $W$ kg, Gebietsfläche $A$:

* lokale Tourlänge (Daganzo): $L = k \cdot \sqrt{n \cdot A} \cdot f_{Umweg}$
* Servicezeit: $S = n \cdot t_{Stopp} + W/1000 \cdot t_{Entladen/t}$
* Abfahrt: $t_{ab} = \max(t_{Ladebeginn} + t_{Laden},\, a - d/v)$, für schwere Fahrzeuge frühestens 05:00 Uhr
* nutzbare Fensterzeit: $U = b - (t_{ab} + d/v)$
* lieferfähig, wenn $U$ für die lokale Fahrt $L/(n\,v_{Stadt})$ plus Service am längsten Stopp reicht
* Touren: $m = \max\big(\lceil \max(E/Q_{EUP},\, W/Q_{kg}) \rceil,\ \lceil (L/v_{Stadt} + S)/U \rceil\big)$
* Kosten: $C = km \cdot c_{km} + h \cdot c_{h} \cdot (1 + z_{off} \cdot \text{Off-Hours-Anteil})$
* Strasse mit anteiliger Anfahrt: Anfahrt wird nur für $\max(E/(Q\cdot\text{Auslastung}),\ (L/v+S)/U)$ Touren verrechnet.
""")

# =========================================================================== TAB 2
with tabs[1]:
    c1, c2 = st.columns([3, 2])
    with c1:
        view = st.radio("Kartenausschnitt", ["Zürich (Distributionshubs)", "Übersicht (Ring um Konsolidierungshub)"],
                        horizontal=True)
        zoom_city = view.startswith("Zürich")
        m = folium.Map(location=[47.38, 8.51] if zoom_city else [47.34, 8.15],
                       zoom_start=13 if zoom_city else 9, tiles="OpenStreetMap")
        for ring in kreis4_boundary():
            folium.Polygon(ring, color="#444", weight=2, fill=True, fill_opacity=0.04,
                           tooltip="Kreis 4 (Liefergebiet)").add_to(m)
        for rad, dash in ((p["ring_min"], "6"), (p["ring_max"], "6")):
            folium.Circle([ch.lat, ch.lon], radius=rad * 1000, color="#c00000", weight=2, fill=False,
                          dash_array=dash, tooltip=f"{rad} km um {ch.name}").add_to(m)
        for k, c in CONSOLIDATION_HUBS.items():
            folium.Marker([c.lat, c.lon], tooltip=f"Konsolidierungshub: {c.name}<br>{c.kind}",
                          icon=folium.Icon(color="darkred" if k == ch_key else "gray", icon="industry",
                                           prefix="fa")).add_to(m)
        costs = [r.hub_per_eup for r in cands if r.feasible]
        lo, hi_ = min(costs, default=0), max(costs, default=0)
        for r in cands:
            t = (r.hub_per_eup - lo) / (hi_ - lo) if r.feasible and hi_ > lo else 0
            color = f"#{int(40 + 200 * t):02x}{int(170 - 120 * t):02x}50" if r.feasible else "#888"
            ok = r.in_ring or not p["enforce_ring"]
            folium.CircleMarker(
                [r.loc.lat, r.loc.lon], radius=14 if r.key == dh_key else 9, color="#000" if r.key == dh_key else color,
                weight=3 if r.key == dh_key else 1, fill=True, fill_color=color, fill_opacity=0.9 if ok else 0.25,
                tooltip=(f"<b>{r.loc.name}</b><br>{KIND_LABELS[r.loc.kind]}<br>Distanz zum KH: {r.dist_ch_km:.1f} km"
                         f" {'✅' if r.in_ring else '❌ ausserhalb Ring'}"
                         f"<br>Hub-Kette: {price_label(r.hub_per_eup if r.feasible else None)}"
                         f"<br>X max: {price_label(r.x_max)}")).add_to(m)
        folium.PolyLine([[ch.lat, ch.lon], [dh.lat, dh.lon]], color="#7030a0", weight=3, dash_array="10",
                        tooltip=f"Freight Funicular {hub.extra['L_main_km']:.1f} km").add_to(m)
        for s in merge_by_customer(ships):
            folium.CircleMarker([s.lat, s.lon], radius=2 + 3 * math.sqrt(s.eup),
                                color="#2e75b6" if s.segment == "grocer" else "#ed7d31", fill=True,
                                fill_opacity=0.8, weight=0,
                                tooltip=f"{s.name} ({'Händler' if s.segment == 'grocer' else 'Restaurant'})"
                                        f"<br>{s.eup:.2f} EUP · {s.kg:.0f} kg · Fenster {WINDOW_LABELS[s.window]}"
                                ).add_to(m)
        st_folium(m, height=560, use_container_width=True, returned_objects=[])
        st.caption("🔵 Händler · 🟠 Restaurants · Kreise = Hub-Kandidaten (grün = günstig, rot = teuer, "
                   "grau = Hub-Kette nicht lieferfähig, blass = "
                   "ausserhalb Ring) · rote Ringe = 45/55 km um den Konsolidierungshub · lila = Funicular. "
                   "Kartendaten © OpenStreetMap-Mitwirkende.")
    with c2:
        st.subheader("Bewertung der Hub-Kandidaten")
        cdf = pd.DataFrame([{
            "Standort": r.loc.name, "Lage": KIND_LABELS[r.loc.kind], "Distanz KH [km]": round(r.dist_ch_km, 1),
            "im Ring": "✅" if r.in_ring else "❌",
            "Hub-Kette": price_label(r.hub_per_eup if r.feasible else None),
            "X max": price_label(r.x_max),
            "Durchlaufzeit h": round(r.lead_time_h, 2) if r.lead_time_h is not None else None}
            for r in sorted(cands, key=lambda r: (not r.feasible, r.hub_per_eup))])
        st.dataframe(cdf, hide_index=True, width="stretch", height=400)
        if best_auto:
            st.success(f"Optimal im Ring: **{best_auto.loc.name}** – Hub-Kette CHF {chf(best_auto.hub_per_eup)}/EUP, "
                       f"X max: {price_label(best_auto.x_max)}")
        eligible = [r for r in cands if r.feasible and (r.in_ring or not p["enforce_ring"])]
        inner = [r for r in eligible if r.loc.kind == "inner_city"]
        edge = [r for r in eligible if r.loc.kind == "city_edge"]
        if inner and edge:
            bi, be = min(inner, key=lambda r: r.hub_per_eup), min(edge, key=lambda r: r.hub_per_eup)
            st.markdown(f"**Hub-Lage (Jury-Frage):** bester Innenstadt-Hub CHF {chf(bi.hub_per_eup)}/EUP vs. "
                        f"bester Stadtrand-Hub CHF {chf(be.hub_per_eup)}/EUP → Differenz "
                        f"**CHF {chf(be.hub_per_eup - bi.hub_per_eup)}/EUP**. Höhere Miete in der Innenstadt wird "
                        f"durch kürzere Anfahrt der letzten Meile überkompensiert, solange die Differenz positiv ist.")
        st.caption("Konsolidierungshubs: CST-Hub-Perimeter der 1. Teilstrecke (Sachplan Verkehr, Teil unterirdischer "
                   "Gütertransport; RRB SO 2024/1033). Koordinaten und Kandidaten: Annahmen.")

# =========================================================================== TAB 3
with tabs[2]:
    st.subheader("Optimierte Touren mit Zeitfenstern und Kapazitäten (Google OR-Tools)")
    c1, c2, c3 = st.columns(3)
    which = c1.radio("Kette", ["Hub (letzte Meile)", "Strasse (pro Versender, ohne Anteilsrechnung)"])
    tlimit = c2.slider("Rechenzeit Solver [s]", 2, 30, 6)
    run = c3.button("▶ Touren optimieren", type="primary", width="stretch")
    if run:
        out = []
        if which.startswith("Hub"):
            veh = vehicle_spec(p["lm_vehicle"], p)
            stops = merge_by_customer(ships) if p["bundling"] else ships
            groups = {"gebündelt": stops} if p["bundling"] else {
                s: [x for x in stops if x.shipper == s] for s in sorted({x.shipper for x in stops})}
            load_h = p["load_time_lm"]
            first_load = hub.extra["earliest_load_h"]
            if veh.heavy:
                first_load = max(first_load, p["night_ban_end"] - load_h)
            for g, st_list in groups.items():
                rr = solve_vrptw((dh.lat, dh.lon), st_list, veh, p, depot_detour=p["city_detour"],
                                 depot_speed=veh.v_city, earliest_dep=first_load, load_h=load_h, time_limit_s=tlimit)
                out.append((g, rr, (dh.lat, dh.lon)))
        else:
            veh = vehicle_spec(p["road_vehicle"], p)
            load_h = p["load_time_road"]
            first_load = road.extra["earliest_load_h"]
            if veh.heavy:
                first_load = max(first_load, p["night_ban_end"] - load_h)
            for s_ in sorted({x.shipper for x in ships}):
                st_list = [x for x in ships if x.shipper == s_]
                rr = solve_vrptw((ch.lat, ch.lon), st_list, veh, p, depot_detour=p["road_detour"],
                                 depot_speed=p["v_motorway"] / p["congestion_factor"],
                                 earliest_dep=first_load, load_h=load_h, time_limit_s=tlimit)
                out.append((f"Versender {s_}", rr, (ch.lat, ch.lon)))
        st.session_state["routing"] = (which, out, p["lm_vehicle"] if which.startswith("Hub") else p["road_vehicle"])
    if "routing" in st.session_state:
        which_s, out, vkey = st.session_state["routing"]
        tot_cost = sum(rr.cost for _, rr, _ in out)
        tot_eup = sum(sum(s.eup for s in rr.stops) for _, rr, _ in out)
        unserved = sum(len(rr.unserved) for _, rr, _ in out)
        a, b, c, d_ = st.columns(4)
        a.metric("Touren", sum(rr.tours for _, rr, _ in out))
        b.metric("Fahrzeuge (Touren verkettet)", sum(vehicles_needed(rr.routes) for _, rr, _ in out))
        c.metric("Kosten Fahrzeuge pro EUP", f"CHF {chf(tot_cost / tot_eup if tot_eup else 0)}")
        d_.metric("Nicht bedient", unserved)
        if which_s.startswith("Hub") and hub.feasible:
            ana = hub.items_per_eup().get("Letzte Meile: Fahrt & Stunden", 0)
            st.caption(f"Vergleich analytisches Modell: CHF {chf(ana)}/EUP. Kalibrierung k: "
                       + ", ".join(f"{g}: lokale km OR-Tools {rr.local_km:.1f}" for g, rr, _ in out))
        mm = folium.Map(location=[47.378, 8.525], zoom_start=14, tiles="OpenStreetMap")
        for ring in kreis4_boundary():
            folium.Polygon(ring, color="#444", weight=1, fill=False).add_to(mm)
        colors = ["#e6194b", "#3cb44b", "#4363d8", "#f58231", "#911eb4", "#46f0f0", "#f032e6", "#bcf60c",
                  "#008080", "#9a6324", "#800000", "#808000", "#000075", "#808080"]
        rows, ci = [], 0
        for g, rr, depot in out:
            for ri_, rt in enumerate(rr.routes):
                col = colors[ci % len(colors)]
                ci += 1
                pts = [depot] + [(rr.stops[k].lat, rr.stops[k].lon) for k in rt.stops]
                if which_s.startswith("Hub"):
                    pts = pts + [depot]
                else:
                    pts = pts[1:]
                folium.PolyLine(pts, color=col, weight=3, opacity=0.85,
                                tooltip=f"{g} Tour {ri_ + 1}: {fmt_h(rt.start_h)}–{fmt_h(rt.end_h)}").add_to(mm)
                for k in rt.stops:
                    s = rr.stops[k]
                    folium.CircleMarker([s.lat, s.lon], radius=4, color=col, fill=True, fill_opacity=1,
                                        tooltip=f"{s.name} · {s.eup:.2f} EUP · {WINDOW_LABELS[s.window]}").add_to(mm)
                rows.append({"Gruppe": g, "Tour": ri_ + 1, "Start": fmt_h(rt.start_h), "Ende": fmt_h(rt.end_h),
                             "Stopps": len(rt.stops), "EUP": round(rt.eup, 2), "kg": round(rt.kg),
                             "km": round(rt.km, 1), "Std.": round(rt.hours, 2), "Kosten CHF": round(rt.cost)})
        if which_s.startswith("Hub"):
            folium.Marker([dh.lat, dh.lon], tooltip=dh.name, icon=folium.Icon(color="purple", icon="warehouse",
                                                                               prefix="fa")).add_to(mm)
        st_folium(mm, height=520, use_container_width=True, returned_objects=[])
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    else:
        st.info("Klicke auf **Touren optimieren**. Der Solver plant echte Touren zu den OSM-Kunden mit harten "
                "Zeitfenstern, Paletten- und Gewichtskapazität und dem Nachtfahrverbot.")

# =========================================================================== TAB 4
with tabs[3]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Tornado: Einfluss auf X max (±20 %)")
        if X is None:
            st.info("Das Ausgangsszenario ist nicht lieferfähig.")
        else:
            tor = tornado(p, CST, ch, dh, 0.2, PARAMS)
            fig = go.Figure()
            missing = []
            for key, label, color in (("low", "−20 %", "#c55a11"), ("high", "+20 %", "#2e75b6")):
                valid = [r for r in tor if r[key] is not None]
                missing.extend(f"{r['param']} ({label})" for r in tor if r[key] is None)
                fig.add_bar(y=[r["param"] for r in valid], x=[r[key] - X for r in valid], base=X,
                            orientation="h", name=label, marker_color=color)
            fig.add_vline(x=X, line_dash="dot")
            fig.update_layout(barmode="overlay", height=480, xaxis_title="X max [CHF/EUP]", margin=dict(t=10),
                              legend=dict(orientation="h"))
            st.plotly_chart(fig, width="stretch")
            if missing:
                st.caption("Nicht lieferfähig · " + " · ".join(missing))
    with c2:
        st.subheader("Break-even: X max nach Abgabemenge und Volumen")
        eups = [0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0]
        shares = [10, 20, 30, 40, 60, 80, 100]
        grid = breakeven_grid(p, CST, ch, dh, eups, shares)
        hm = go.Figure(go.Heatmap(z=grid, x=[str(e) for e in eups], y=[f"{s}%" for s in shares],
                                  colorscale="RdYlGn", zmid=0, colorbar_title="X max",
                                  hoverongaps=False, texttemplate="%{z:.0f}"))
        hm.update_layout(height=480, xaxis_title="Paletten pro Restaurant-Stopp [EUP]",
                         yaxis_title="Teilnahme Restaurants (Tagesvolumen)", margin=dict(t=10),
                         plot_bgcolor="#dddddd")
        st.plotly_chart(hm, width="stretch")
        if any(v is None for row in grid for v in row):
            st.caption("Graue Felder sind nicht lieferfähig.")
    st.subheader("Bündelungseffekt")
    rows = []
    for ov in (0, 30, 60, 100):
        for bund in (False, True):
            q = dict(p, overlap=ov, bundling=bund)
            rr = evaluate(q, CST, ch, dh)
            x_max = rr.x_max
            rows.append({"Überlappung Versender": f"{ov}%", "Bündelung": "ja" if bund else "nein",
                         "Hub-Kette CHF/EUP": round(rr.hub.per_eup, 2) if rr.hub.feasible else None,
                         "Strasse CHF/EUP": round(rr.road.per_eup, 2) if rr.road.feasible else None,
                         "X max": round(x_max, 2) if x_max is not None else None,
                         "Lieferstatus": "lieferfähig" if x_max is not None else NOT_DELIVERABLE,
                         "Stopps Hub": rr.hub.extra["stops"],
                         "Touren Hub": rr.hub.city_tours_day})
    bdf = pd.DataFrame(rows)
    fig = go.Figure()
    for bund, col in (("nein", "#9dc3e6"), ("ja", "#1f4e79")):
        d_ = bdf[bdf["Bündelung"] == bund]
        fig.add_scatter(x=d_["Überlappung Versender"], y=d_["X max"], mode="lines+markers",
                        name=f"Bündelung {bund}", line_color=col)
    fig.update_layout(height=320, yaxis_title="X max [CHF/EUP]", xaxis_title="Anteil Restaurants mit beiden Versendern",
                      margin=dict(t=10))
    c1, c2 = st.columns([2, 3])
    c1.plotly_chart(fig, width="stretch")
    c2.dataframe(bdf, hide_index=True, width="stretch")

# =========================================================================== TAB 5
with tabs[4]:
    st.subheader("Ein typischer Tag – Betriebskonzept")
    veh_lm = vehicle_spec(p["lm_vehicle"], p)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fahrzeuge letzte Meile", hub.extra["drivers"] if hub.feasible else "—")
    c2.metric("Fahrer (≈ Fahrzeuge, 1 Schicht)", hub.extra["drivers"] if hub.feasible else "—")
    c3.metric("Hub-Personal", f"{chf(hub.extra['fte'], 1)} FTE" if hub.feasible else "—",
              help="8-h-Schichten. Kosten im Umschlagsatz.")
    c4.metric("Funicular-Auslastung (eine Richtung)", f"{hub.extra['funicular_load_share']:.2%}")
    gantt = []
    for chain, label, load_h in ((hub, "Hub", p["load_time_lm"]), (road, "Strasse", p["load_time_road"])):
        for b in chain.blocks:
            if b.feasible:
                gantt.append(dict(Task=f"{label} · {b.label} · {WINDOW_LABELS[b.window]} ({b.vehicles} Fz.)",
                                  Start=b.t_dep - load_h, End=b.t_end, Kette=label))
    gantt.append(dict(Task="Funicular-Anlieferung in den Hub", Start=hub.extra["t_funicular_dep"],
                      End=hub.extra["t_funicular_arr"], Kette="Hub"))
    fig = go.Figure()
    for g in gantt:
        fig.add_bar(y=[g["Task"]], x=[g["End"] - g["Start"]], base=[g["Start"]], orientation="h",
                    marker_color="#1f4e79" if g["Kette"] == "Hub" else "#c55a11", showlegend=False,
                    hovertext=f"{fmt_h(g['Start'])}–{fmt_h(g['End'])}")
    for x0, x1, lab in ((p["ops_start"], p["early_end"], "Früh"), (p["early_end"], p["morning_end"], "Morgen"),
                        (p["morning_end"], p["day_end"], "Tag")):
        fig.add_vrect(x0=x0, x1=x1, fillcolor="#eee", opacity=0.35, line_width=0, annotation_text=lab)
    fig.add_vline(x=p["night_ban_end"], line_dash="dash", line_color="red",
                  annotation_text="Ende Nachtfahrverbot > 3,5 t")
    fig.update_layout(height=60 + 34 * len(gantt), xaxis=dict(title="Uhrzeit", dtick=1),
                      margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")
    st.subheader("Durchlaufzeit pro Palette (ab «Ware bereit am Konsolidierungshub»)")
    time_parts = {name: chain.lead_time_parts for name, chain in (("Strasse", road), ("Hub", hub))
                  if chain.lead_time_parts}
    if time_parts:
        fig = go.Figure()
        for key, label, color in (("wait", "Warten", "#bfbfbf"), ("load", "Beladen", "#7030a0"),
                                  ("main", "Hauptstrecke", "#2e75b6"), ("handling", "Umschlag & Puffer", "#c55a11"),
                                  ("local", "Lokale Fahrt & Zustellung", "#70ad47")):
            fig.add_bar(y=list(time_parts), x=[parts[key] for parts in time_parts.values()],
                        name=label, orientation="h", marker_color=color)
        fig.update_layout(barmode="stack", height=230, xaxis_title="Stunden", margin=dict(t=10),
                          legend=dict(orientation="h"))
        st.plotly_chart(fig, width="stretch")
    if X is None:
        st.info("Durchlaufzeit und öffentlicher Nutzen im Kettenvergleich entfallen, "
                "da mindestens eine Kette nicht lieferfähig ist.")
    st.subheader("Öffentlicher Nutzen (pro Tag, Kreis 4)")
    if X is not None:
        c1, c2, c3 = st.columns(3)
        c1.metric("Fahrzeugtouren in der Stadt", f"{hub.city_tours_day}",
                  delta=f"{hub.city_tours_day - road.city_tours_day} vs. Strasse", delta_color="inverse")
        road_heavy = (sum(b.tours for b in road.blocks if "Lieferwagen" not in b.label)
                      if vehicle_spec(p["road_vehicle"], p).heavy else 0)
        c2.metric("Schwere LKW-Fahrten ins Quartier", f"{hub.city_tours_day}" if veh_lm.heavy else "0",
                  delta=f"−{road_heavy} vs. Strasse" if not veh_lm.heavy else None)
        c3.metric("CO₂e Betrieb", f"{chf(hub.co2_kg_day, 0)} kg",
                  delta=f"{chf(hub.co2_kg_day - road.co2_kg_day, 0)} kg vs. Strasse", delta_color="inverse")
        st.caption("CO₂e aus dem Betrieb (Strom ewz / Diesel). Der LKW-18-t-Faktor ist ein Platzhalter "
                   "bis zum Eintrag aus mobitool v3.1. Strasse inkl. anteiliger Anfahrt.")

# =========================================================================== TAB 6
with tabs[5]:
    st.subheader("Alle Variablen – CST-Daten vs. eigene Annahmen")
    st.caption(f"CST-Datei: `{CST.source_file}` (lokal, nicht im Repository). Legende: 🟦 CST · ⚖️ Regel · "
               "🟩 Team-Entscheid · 🟨 eigene Annahme")
    adf = pd.DataFrame([{"Gruppe": x.group, "Variable": x.label, "Wert": p[x.key], "Standard": x.default,
                         "Einheit": x.unit, "Quelle": SRC_BADGE.get(x.source, x.source), "Begründung": x.note}
                        for x in PARAMS.values()])
    adf["Wert"] = adf["Wert"].astype(str)
    adf["Standard"] = adf["Standard"].astype(str)
    st.dataframe(adf, hide_index=True, width="stretch", height=600)
    st.markdown("Formeln und Ergebnisse für v1.0.1 stehen in `docs/version-1.0.1.md`.")
