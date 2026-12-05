"""CST Last-Mile Prototype v1.1.0 – Streamlit app.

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
from cst.baseline import compare, render_comparison_banner
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import SHIPPER_LABELS, WINDOW_LABELS, build_shipments, merge_by_customer
from cst.destinations import (filter_shipments, render_destination_picker, render_selected_routes,
                              solve_selected)
from cst.drivers import DRIVER_PARAMS, drivers_from_routes
from cst.geo import kreis4_area_km2, kreis4_boundary
from cst.location import (CONSOLIDATION_HUBS, DH_CANDIDATES, KIND_LABELS, best_candidate,
                          evaluate_candidates)
from cst.model import breakeven_grid, evaluate, fmt_h, road_chain, tornado, vehicle_spec
from cst.params import GROUPS, VEHICLE_LABELS, build_params
from cst.roadnet import ATTRIBUTION, GEOMETRY_LEGEND, detour_factors, road_network
from cst.routing import SOLVER_PARAMS, calibrate_k, shipment_groups, solve_hub_routes, solve_vrptw, vehicles_needed
from cst.static_params import render_static_table, split_params, static_values

st.set_page_config(page_title=f"CST Letzte Meile v{__version__}", layout="wide", page_icon="🚚")


def chf(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "'")


@st.cache_data(show_spinner=False, max_entries=128, ttl=300)
def cached_routing_job(depot, stops, fleet, settings, depot_detour, depot_speed,
                       earliest_dep, load_h, time_limit_s):
    return solve_vrptw(depot, list(stops), fleet, dict(settings), depot_detour=depot_detour,
                       depot_speed=depot_speed, earliest_dep=earliest_dep, load_h=load_h,
                       time_limit_s=time_limit_s)


def cached_vrptw(depot, stops, fleet, p, *, depot_detour, depot_speed, earliest_dep, load_h, time_limit_s):
    settings = tuple((key, p[key]) for key in SOLVER_PARAMS)
    return cached_routing_job(depot, tuple(stops), fleet, settings, depot_detour, depot_speed,
                              earliest_dep, load_h, time_limit_s)


def routed_chain_cost(results, analytic, p, cst):
    """Reprice tours at their own rates and retain the analytical hub overhead."""
    cost = sum(value for item, value in analytic.items.items()
               if item in ("Umschlag am Hub", "Off-Hours-Zuschlag Hub-Personal", "Hubfläche"))
    for rr in results.values():
        for route in rr.routes:
            veh = vehicle_spec(route.vehicle, p)
            surcharge = 0.0
            if p["cost_basis"] == "market" and veh.key != "cargo_bike":
                surcharge += cst.congestion_surcharge
            if veh.diesel and (p["cost_basis"] == "market" or p["fuel_correction"]):
                surcharge += cst.fuel_surcharge
            cost += route.cost * (1 + surcharge)
    return cost


def apply_param(key, value):
    st.session_state[f"p_{key}"] = value


def slider_value(key, value):
    prm = PARAMS[key]
    steps = round((value - prm.min) / prm.step)
    return round(min(prm.max, max(prm.min, prm.min + steps * prm.step)), 10)


# --------------------------------------------------------------------------- data
@st.cache_resource
def get_cst():
    return load_cst_data()


try:
    CST = get_cst()
except CSTDataMissing as e:
    st.error(f"**CST-Datenpaket fehlt.** {e}")
    st.stop()

PARAMS = build_params(CST) | DRIVER_PARAMS
STATIC, ADJUSTABLE = split_params(PARAMS)


@st.cache_data(show_spinner=False)
def cached_static_values(source_file: str) -> dict:
    """Fixed CST values from the workbook, in the type of each parameter's default."""
    values = static_values(PARAMS, CST)
    return {k: int(v) if isinstance(PARAMS[k].default, int) and float(v).is_integer() else v
            for k, v in values.items()}


STATIC_VALUES = cached_static_values(CST.source_file)

# --------------------------------------------------------------------------- sidebar
st.sidebar.title("🚚 CST Letzte Meile")
st.sidebar.caption(f"Prototyp v{__version__} · Kreis 4 Zürich · Lebensmittelhändler + Restaurants")

if st.sidebar.button("↺ Alle Werte zurücksetzen", width="stretch"):
    for k, prm in ADJUSTABLE.items():
        st.session_state[f"p_{k}"] = prm.default
    st.rerun()

ch_key = st.sidebar.selectbox("Konsolidierungshub (fix, CST-Sachplan)", list(CONSOLIDATION_HUBS),
                              format_func=lambda k: CONSOLIDATION_HUBS[k].name)
dh_choice = st.sidebar.selectbox("Distributionshub", ["auto"] + list(DH_CANDIDATES),
                                 format_func=lambda k: "🔎 automatisch (optimal im Ring)" if k == "auto"
                                 else DH_CANDIDATES[k].name)

SRC_BADGE = {"CST": "🟦 CST", "CST-Spanne": "🟦 CST-Spanne", "Regel": "⚖️ Regel", "Team": "🟩 Team",
             "Annahme": "🟨 Annahme"}

p: dict = dict(STATIC_VALUES)
for group in GROUPS:
    group_params = [x for x in ADJUSTABLE.values() if x.group == group]
    if not group_params:
        continue
    with st.sidebar.expander(group, expanded=group in ("Kostenbasis", "Szenario & Nachfrage")):
        for prm in group_params:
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

with st.sidebar.expander("📌 Feste CST-Werte (Datenpaket)"):
    st.caption("Direkt aus dem CST-Datenpaket gelesen, daher nicht einstellbar.")
    render_static_table(PARAMS, CST)
main_haul = st.sidebar.number_input(
    "Hauptlauf-Preis für den Vergleich [CHF/EUP]", min_value=0.0, value=0.0, step=0.5, key="main_haul",
    help="🟨 Annahme · Preis des Freight Funicular pro Palette. Die Hub-Kette ist sonst ohne Hauptlauf gerechnet.")
only_selection = st.sidebar.toggle(
    "Nur ausgewählte Destinationen rechnen", key="dest_only",
    help="Auswahl im Tab 📍 Destinationen. Ohne Auswahl werden alle Kunden gerechnet.")

ch = CONSOLIDATION_HUBS[ch_key]

# --------------------------------------------------------------------------- compute
all_ships = build_shipments(p)
dest_ids = set(st.session_state.get("dest", set())) & {s.customer for s in all_ships}
ships = filter_shipments(all_ships, dest_ids) if only_selection else all_ships
if not ships:
    st.warning("Keine Kunden ausgewählt – erhöhe die Teilnahme.")
    st.stop()
cands = evaluate_candidates(p, CST, ch, ships)
if dh_choice == "auto":
    best = best_candidate(cands, p["enforce_ring"])
    if best is None:
        st.error("Kein Distributionshub-Kandidat erfüllt die Ring-Bedingung. Ring lockern oder abschalten.")
        st.stop()
    dh_key = best.key
else:
    dh_key = dh_choice
dh = DH_CANDIDATES[dh_key]
R = evaluate(p, CST, ch, dh, ships)
road, hub = R.road, R.hub
X = R.x_max

# --------------------------------------------------------------------------- header
st.title("Letzte Meile ab Distributionshub – Hub-Modell vs. direkter LKW")
basis = "Vollkosten" if p["cost_basis"] == "full" else "Marktpreise"
main_source = "OSRM-Strassenreferenz" if hub.extra["main_road_measured"] else "Näherung"
road_share = road.extra["road_distance_share"]
road_source = "OSRM" if road_share == 1 else "Näherung" if road_share == 0 else "OSRM + Näherung"
st.caption(f"Kostenbasis **{basis}** · Konsolidierungshub **{ch.name}** · Distributionshub **{dh.name}** "
           f"({KIND_LABELS.get(dh.kind, dh.kind)}) · Hauptlauf {chf(hub.extra['L_main_km'], 1)} km ({main_source}) · "
           f"{len(set(s.customer for s in ships))} Kunden · {chf(road.eup_day, 1)} EUP/Tag")
st.caption(f"Ø Hauptstrecke Direktbelieferung {chf(road.extra['d_km'], 1)} km ({road_source}) · {ATTRIBUTION}")

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Strasse: Kosten pro EUP", f"CHF {chf(road.per_eup)}")
k2.metric("Hub-Kette ohne Hauptlauf", f"CHF {chf(hub.per_eup)}")
k3.metric("🎯 Max. zulässiger Hauptlauf X", f"CHF {chf(X)}",
          delta="Kette konkurrenzfähig" if X > 0 else "Kette verliert", delta_color="normal" if X > 0 else "inverse")
k4.metric("Ø Durchlaufzeit Strasse", f"{chf(road.lead_time_h, 1)} h")
k5.metric("Ø Durchlaufzeit Hub", f"{chf(hub.lead_time_h, 1)} h",
          delta=f"{chf(hub.lead_time_h - road.lead_time_h, 1)} h vs. Strasse", delta_color="inverse")
for n in road.notes + hub.notes:
    st.info(n)
if only_selection and dest_ids:
    st.info(f"📍 Gerechnet wird nur mit {len(dest_ids)} ausgewählten Destinationen.")
CMP = compare(R, p, main_haul)
render_comparison_banner(CMP)

tabs = st.tabs(["💰 Kosten & Hauptlauf", "🗺️ Hub-Standort & Karte", "🚐 Touren (OR-Tools)",
                "📈 Sensitivität & Break-even", "🕐 Betriebskonzept & Nutzen", "📋 Annahmen & Formeln",
                "📍 Destinationen"])

# =========================================================================== TAB 1
with tabs[0]:
    c1, c2 = st.columns([3, 2])
    with c1:
        st.subheader("Kosten pro Palette (EUP)")
        ri, hi = road.items_per_eup(), hub.items_per_eup()
        fig = go.Figure()
        palette = ["#1f4e79", "#2e75b6", "#9dc3e6", "#c55a11", "#f4b183", "#70ad47", "#a9d18e"]
        for i, (k, v) in enumerate(ri.items()):
            fig.add_bar(name=k, x=["Strasse"], y=[v], marker_color=palette[i % 3])
        for i, (k, v) in enumerate(hi.items()):
            fig.add_bar(name=k, x=["Hub-Kette"], y=[v], marker_color=palette[3 + i % 4])
        if X > 0:
            fig.add_bar(name="Spielraum Hauptlauf X", x=["Hub-Kette"], y=[X], marker_color="rgba(0,0,0,0)",
                        marker_line=dict(color="#c00000", width=2), marker_pattern_shape="/")
        fig.update_layout(barmode="stack", height=430, yaxis_title="CHF pro EUP",
                          legend=dict(orientation="h", y=-0.15), margin=dict(t=10))
        st.plotly_chart(fig, width="stretch")
    with c2:
        st.subheader("Rechenweg")
        st.latex(r"X_{max} = c_{Strasse} - c_{Hub}")
        st.latex(rf"X_{{max}} = {road.per_eup:.2f} - {hub.per_eup:.2f} = \mathbf{{{X:.2f}}}\ \text{{CHF/EUP}}")
        st.markdown(
            "Die Hub-Kette ist konkurrenzfähig, solange der Hauptlauf (Freight Funicular) "
            f"**höchstens CHF {chf(X)} pro Palette** kostet.")
        df = pd.DataFrame(
            [("Strasse", k, v) for k, v in ri.items()] + [("Hub-Kette", k, v) for k, v in hi.items()],
            columns=["Kette", "Position", "CHF/EUP"])
        st.dataframe(df.style.format({"CHF/EUP": "{:.2f}"}), hide_index=True, width="stretch")
        st.caption(f"Umschlagsatz: {chf(hub.extra['handling_rate_amb'])} CHF/EUP pro Schritt "
                   f"(gekühlt {chf(hub.extra['handling_rate_chl'])}), {hub.extra['steps']} Schritte · "
                   f"Fläche {chf(hub.extra['area_m2'], 0)} m² à {chf(hub.extra['m2_cost'], 0)} CHF/m²·a")

    st.subheader("Touren je Zeitfenster (analytisch)")
    rows = []
    for chain in (road, hub):
        for b in chain.blocks:
            rows.append({"Kette": chain.name, "Gruppe": b.label, "Fenster": WINDOW_LABELS[b.window],
                         "Stopps": b.n_stops, "EUP": round(b.eup, 1), "Touren": b.tours,
                         "davon wegen Kapazität": b.m_cap, "wegen Zeitfenster": b.m_win,
                         "Fahrzeuge": b.vehicles, "Abfahrt": fmt_h(b.t_dep), "Ankunft Gebiet": fmt_h(b.t_arr),
                         "km": round(b.km, 1), "Std.": round(b.hours, 1),
                         "Off-Hours-Anteil": f"{b.offhours_share:.0%}", "Kosten CHF": round(b.cost),
                         "CHF/EUP": round(b.cost / b.eup, 2) if b.eup else 0})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    with st.expander("Formeln der Tourenberechnung (Continuum Approximation)"):
        st.markdown(r"""
Für jede Gruppe (Versender × Zeitfenster) mit $n$ Stopps, $E$ Paletten, $W$ kg, Gebietsfläche $A$:

* lokale Tourlänge (Daganzo): $L = k \cdot \sqrt{n \cdot A} \cdot f_{Umweg}$
* Servicezeit: $S = n \cdot t_{Stopp} + W/1000 \cdot t_{Entladen/t}$
* Abfahrt: $t_{ab} = \max(t_{frühest},\, a - d/v)$, schwere Fahrzeuge $t_{frühest} \ge 05{:}00$ (Nachtfahrverbot)
* nutzbare Fensterzeit: $U = b - (t_{ab} + d/v)$
* Touren: $m = \max\big(\lceil \max(E/Q_{EUP},\, W/Q_{kg}) \rceil,\ \lceil (L/v_{Stadt} + S)/U \rceil\big)$
* Kosten: $C = km \cdot c_{km} + h \cdot c_{h} \cdot (1 + z_{off} \cdot \text{Off-Hours-Anteil})$
* Strasse mit anteiliger Anfahrt: Anfahrt wird nur für $\max(E/(Q\cdot\text{Auslastung}),\ (L/v+S)/U)$ Touren verrechnet.
""")

# =========================================================================== TAB 2
with tabs[1]:
    c1, c2 = st.columns([3, 2])
    best_auto = best_candidate(cands, p["enforce_ring"])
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
        costs = [r.hub_per_eup for r in cands]
        lo, hi_ = min(costs), max(costs)
        for r in cands:
            t = (r.hub_per_eup - lo) / (hi_ - lo) if hi_ > lo else 0
            color = f"#{int(40 + 200 * t):02x}{int(170 - 120 * t):02x}50"
            ok = r.in_ring or not p["enforce_ring"]
            folium.CircleMarker(
                [r.loc.lat, r.loc.lon], radius=14 if r.key == dh_key else 9, color="#000" if r.key == dh_key else color,
                weight=3 if r.key == dh_key else 1, fill=True, fill_color=color, fill_opacity=0.9 if ok else 0.25,
                tooltip=(f"<b>{r.loc.name}</b><br>{KIND_LABELS[r.loc.kind]}<br>Distanz zum KH: {r.dist_ch_km:.1f} km"
                         f" {'✅' if r.in_ring else '❌ ausserhalb Ring'}<br>Hub-Kette: CHF {r.hub_per_eup:.2f}/EUP"
                         f"<br>X max: CHF {r.x_max:.2f}/EUP")).add_to(m)
        folium.PolyLine([[ch.lat, ch.lon], [dh.lat, dh.lon]], color="#7030a0", weight=3, dash_array="10",
                        tooltip=f"Hauptlauf schematisch · {hub.extra['L_main_km']:.1f} km ({main_source})").add_to(m)
        for s in merge_by_customer(ships):
            folium.CircleMarker([s.lat, s.lon], radius=2 + 3 * math.sqrt(s.eup),
                                color="#2e75b6" if s.segment == "grocer" else "#ed7d31", fill=True,
                                fill_opacity=0.8, weight=0,
                                tooltip=f"{s.name} ({'Händler' if s.segment == 'grocer' else 'Restaurant'})"
                                        f"<br>{s.eup:.2f} EUP · {s.kg:.0f} kg · Fenster {WINDOW_LABELS[s.window]}"
                                ).add_to(m)
        st_folium(m, height=560, use_container_width=True, returned_objects=[])
        st.caption("🔵 Händler · 🟠 Restaurants · Kreise = Hub-Kandidaten (grün = günstig, rot = teuer, blass = "
                   "ausserhalb Ring) · rote Ringe = 45/55 km um den Konsolidierungshub · lila = Funicular. "
                   "Kartendaten © OpenStreetMap-Mitwirkende.")
    with c2:
        st.subheader("Bewertung der Hub-Kandidaten")
        cdf = pd.DataFrame([{
            "Standort": r.loc.name, "Lage": KIND_LABELS[r.loc.kind], "Distanz KH [km]": round(r.dist_ch_km, 1),
            "im Ring": "✅" if r.in_ring else "❌", "Hub-Kette CHF/EUP": round(r.hub_per_eup, 2),
            "X max CHF/EUP": round(r.x_max, 2), "Durchlaufzeit h": round(r.lead_time_h, 2)}
            for r in sorted(cands, key=lambda r: r.hub_per_eup)])
        st.dataframe(cdf, hide_index=True, width="stretch", height=400)
        if best_auto:
            st.success(f"Optimal im Ring: **{best_auto.loc.name}** – Hub-Kette CHF {chf(best_auto.hub_per_eup)}/EUP, "
                       f"X max CHF {chf(best_auto.x_max)}/EUP")
        inner = [r for r in cands if r.loc.kind == "inner_city" and (r.in_ring or not p["enforce_ring"])]
        edge = [r for r in cands if r.loc.kind == "city_edge" and (r.in_ring or not p["enforce_ring"])]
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
    st.subheader("Optimierte Touren mit Zeitfenstern und Kapazitäten")
    fleet_param = PARAMS["routing_hub_fleet"]
    limit_param = PARAMS["routing_time_limit_s"]
    st.session_state.setdefault(f"p_{fleet_param.key}", fleet_param.default)
    st.session_state.setdefault(f"p_{limit_param.key}", limit_param.default)
    c1, c2, c3 = st.columns(3)
    fleet_keys = c1.multiselect(
        fleet_param.label, list(fleet_param.options), key=f"p_{fleet_param.key}",
        format_func=fleet_param.options.__getitem__,
        placeholder=VEHICLE_LABELS[p["lm_vehicle"]],
        help=f"{fleet_param.source} · {fleet_param.note}",
    )
    tlimit = c2.slider(f"{limit_param.label} [{limit_param.unit}]", limit_param.min, limit_param.max,
                       step=limit_param.step, key=f"p_{limit_param.key}",
                       help=f"{limit_param.source} · {limit_param.note}")
    p[fleet_param.key], p[limit_param.key] = fleet_keys, tlimit
    if c3.button("▶ Touren optimieren", type="primary", width="stretch"):
        st.session_state["routing_live"] = True

    with st.expander("Umwegfaktoren aus dem Strassennetz"):
        unique_stops = list(dict.fromkeys((stop.lat, stop.lon) for stop in ships))
        city_fit, road_fit = detour_factors((ch.lat, ch.lon), unique_stops)
        st.caption("Stadt: Verbindungen zwischen Kunden. Strasse: Hin- und Rückwege zum Konsolidierungshub. "
                   "Jeweils Summe der OSRM-km geteilt durch Summe der entsprechenden Luftlinien-km.")
        for column, key, label, fit in zip(st.columns(2), ("city_detour", "road_detour"),
                                           ("Stadt", "Strasse"), (city_fit, road_fit)):
            if fit is None:
                column.caption(f"{label} · keine OSRM-Messung verfügbar")
            else:
                slider_fit = slider_value(key, fit)
                column.metric(f"{label} · OSRM", f"{chf(fit, 2)} ×")
                column.button(f"Umwegfaktor {label} übernehmen ({chf(slider_fit)} ×)",
                              on_click=apply_param, args=(key, slider_fit))

    if st.session_state.get("routing_live"):
        road_groups = shipment_groups(ships, bundled=False)
        hub_groups = shipment_groups(ships, bundled=p["bundling"])
        group_budget = tlimit / (len(road_groups) + len(hub_groups))
        hub_fleet = tuple(vehicle_spec(key, p) for key in sorted(fleet_keys or [p["lm_vehicle"]]))
        road_fleet = (vehicle_spec(p["road_vehicle"], p),)
        hub_is_reference = hub_fleet == (vehicle_spec(p["lm_vehicle"], p),)
        delta_note = "" if hub_is_reference else f" · Hub gegen Referenz {VEHICLE_LABELS[p['lm_vehicle']]}"
        with st.spinner("Touren für Hub und Strasse berechnen …"):
            hub_results = solve_hub_routes(p, dh, hub_groups, hub_fleet, group_budget, solve=cached_vrptw)
            road_results = {
                label: cached_vrptw(
                    (ch.lat, ch.lon), stops, road_fleet, p, depot_detour=p["road_detour"],
                    depot_speed=p["v_motorway"] / p["congestion_factor"], earliest_dep=0.0,
                    load_h=p["load_time_road"], time_limit_s=group_budget,
                )
                for label, stops in road_groups.items()
            }

        dedicated_road = road_chain(ships, ch, p | {"road_shared": False}, CST, kreis4_area_km2())
        chains = [
            ("Strasse", road_results, ch, dedicated_road, "Fahrzeug: Fahrt & Stunden", "#a24f06"),
            ("Hub", hub_results, dh, hub, "Letzte Meile: Fahrt & Stunden", "#166d85"),
        ]
        comparison = {}
        complete_costs = {}
        statuses, unserved_rows, route_rows = [], [], []
        mm = folium.Map(location=[dh.lat, dh.lon], zoom_start=14, tiles="OpenStreetMap")
        for ring in kreis4_boundary():
            folium.Polygon(ring, color="#444", weight=1, fill=False).add_to(mm)

        for chain, results, depot, analytic, vehicle_item, color in chains:
            tours = sum(rr.tours for rr in results.values())
            visits = sum(len(rr.stops) for rr in results.values())
            missed = sum(len(rr.unserved) for rr in results.values())
            eup = sum(rt.eup for rr in results.values() for rt in rr.routes)
            complete = visits > 0 and missed == 0 and eup > 0
            routed_vehicle = sum(rr.cost for rr in results.values()) / eup if eup else None
            analytic_vehicle = analytic.items_per_eup().get(vehicle_item, 0)
            if complete:
                complete_costs[chain] = routed_chain_cost(results, analytic, p, CST) / eup

            staff = drivers_from_routes(results, p)
            comparison[chain] = {
                "Touren": str(tours),
                "Fahrzeuge (Touren verkettet)": str(sum(vehicles_needed(rr.routes) for rr in results.values())),
                "Fahrer (Fahrtenlimit)": f"{staff.drivers} · bindend: {staff.binding}",
                "Fahrerlohn inkl. Beiträge (CHF/Jahr)": chf(staff.cost_year, 0),
                "Fahrzeugstunden inkl. Beladung": chf(sum(rr.hours for rr in results.values())),
                "Teilladungen / Stopps bedient": f"{visits - missed} / {visits}",
                "EUP bedient": f"{chf(eup)} / {chf(analytic.eup_day)}",
                "Fahrt & Stunden OR-Tools (CHF/bediente EUP)": chf(routed_vehicle) if eup else "–",
                "Fahrt & Stunden analytisch (CHF/EUP)": chf(analytic_vehicle),
                f"Δ Fahrt & Stunden OR-Tools − analytisch (CHF/EUP){delta_note}":
                    f"{routed_vehicle - analytic_vehicle:+.2f}" if complete else "–",
                "Kettenkosten OR-Tools (CHF/EUP)": chf(complete_costs[chain]) if complete else "–",
                "Kettenkosten analytisch (CHF/EUP)": chf(analytic.per_eup),
                f"Δ Kettenkosten OR-Tools − analytisch (CHF/EUP){delta_note}":
                    f"{complete_costs[chain] - analytic.per_eup:+.2f}" if complete else "–",
            }
            layer = folium.FeatureGroup(name=chain).add_to(mm)
            folium.Marker([depot.lat, depot.lon], tooltip=depot.name).add_to(layer)
            for label, rr in results.items():
                group = f"Versender {label}" if label in SHIPPER_LABELS else label
                statuses.append({"Kette": chain, "Gruppe": group, "Plan": rr.status,
                                 "Solver": rr.solver_status.removeprefix("ROUTING_") or "–",
                                 "Distanzmatrix": rr.matrix_source or "–",
                                 "Nicht bedient": len(rr.unserved)})
                for k in rr.unserved:
                    stop = rr.stops[k]
                    unserved_rows.append({"Kette": chain, "Gruppe": group, "Stopp": stop.name,
                                          "Zeitfenster": WINDOW_LABELS[stop.window], "EUP": round(stop.eup, 3)})
                for i, route in enumerate(rr.routes, start=1):
                    depot_point = (depot.lat, depot.lon)
                    points = [depot_point] + [(rr.stops[k].lat, rr.stops[k].lon) for k in route.stops] + [depot_point]
                    vehicle = VEHICLE_LABELS[route.vehicle]
                    tooltip = f"{chain} · {group} · Tour {i} · {vehicle} · {fmt_h(route.start_h)}–{fmt_h(route.end_h)}"
                    for line, measured in road_network().geometry(points):
                        source = "OSRM" if measured else "Näherung"
                        folium.PolyLine(line, color=color, weight=3, opacity=0.8,
                                        dash_array=None if measured else "7 5",
                                        tooltip=f"{tooltip} · {source}").add_to(layer)
                    for point in points[1:-1]:
                        folium.CircleMarker(point, radius=3, color=color, fill=True, tooltip=tooltip).add_to(layer)
                    route_rows.append({"Kette": chain, "Gruppe": group, "Tour": i, "Fahrzeug": vehicle,
                                       "Start Beladung": fmt_h(route.start_h), "Ende": fmt_h(route.end_h),
                                       "Stopps": len(route.stops), "EUP": round(route.eup, 2), "kg": round(route.kg),
                                       "km": round(route.km, 1), "Std.": round(route.hours, 2),
                                       "Kosten CHF": round(route.cost, 2)})

        st.table(pd.DataFrame(comparison))
        st.caption("Strasse mit eigenen Touren pro Versender und voller Anfahrt. Der Hub übernimmt Umschlag und "
                   "Flächenkosten aus dem analytischen Modell. Die Hub-Kettenkosten gelten vor dem Funicular-Hauptlauf. "
                   "Die Hub-Analytik verwendet das Fahrzeug aus dem Regler Letzte Meile.")
        if len(complete_costs) == len(chains):
            st.metric("Max. Hauptlauf aus optimierten Touren (CHF/EUP)",
                      chf(complete_costs["Strasse"] - complete_costs["Hub"]))

        st.dataframe(pd.DataFrame(statuses), hide_index=True, width="stretch")
        if unserved_rows:
            st.warning("Die Touren lassen Teilladungen oder Stopps offen. Der Kettenvergleich und die "
                       "Kalibrierung benötigen vollständige Bedienung der jeweils verwendeten Kette.")
            st.dataframe(pd.DataFrame(unserved_rows), hide_index=True, width="stretch")

        k_fit = calibrate_k(p, ships, hub_results) if hub_is_reference else None
        with st.expander("Daganzo-Kalibrierung", expanded=True):
            st.latex(r"k = \frac{L_{\mathrm{lokal,\ OR\text{-}Tools}}}"
                     r"{f_{\mathrm{Stadt}} \sum_g \sqrt{n_g A}}")
            st.caption("Lokale km zählen zwischen Stopps, ohne Depotfahrten. Die Summe verwendet die analytischen "
                       "Versender- und Zeitfenstergruppen und zählt die Stopps vor der Aufteilung grosser Lieferungen.")
            if not hub_is_reference:
                st.info(f"Die Kalibrierung setzt eine Hub-Flotte nur aus dem Analytik-Fahrzeug "
                        f"{VEHICLE_LABELS[p['lm_vehicle']]} voraus.")
            elif k_fit is None:
                st.info("Für einen Schätzwert braucht der Hub vollständige Touren mit Verbindungen zwischen Stopps.")
            else:
                k_param = PARAMS["k_tsp"]
                slider_k = slider_value("k_tsp", k_fit)
                local_km = sum(rr.local_km for rr in hub_results.values())
                analytic_km = sum(block.km_local for block in hub.blocks)
                st.write(f"Lokale km · OR-Tools {chf(local_km)} · Analytik {chf(analytic_km)}  "
                         f"\nGeschätzt k = {chf(k_fit, 3)} · Regler {chf(p['k_tsp'])}")
                if not k_param.min <= k_fit <= k_param.max:
                    st.caption(f"Der Regler übernimmt den nächsten zulässigen Wert ({chf(slider_k)}).")
                st.button("k übernehmen", on_click=apply_param, args=("k_tsp", slider_k))

        folium.LayerControl().add_to(mm)
        st.caption(f"{GEOMETRY_LEGEND} · Orange = Strasse · Blau = Hub")
        st_folium(mm, height=520, use_container_width=True, returned_objects=[], key="routing_comparison")
        if route_rows:
            st.dataframe(pd.DataFrame(route_rows), hide_index=True, width="stretch")
    else:
        st.info("Touren optimieren startet den Vergleich. Danach werden Touren bei geänderten Annahmen neu berechnet.")

# =========================================================================== TAB 4
with tabs[3]:
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Tornado: Einfluss auf X max (±20 %)")
        tor = tornado(p, CST, ch, dh, 0.2, PARAMS)
        fig = go.Figure()
        fig.add_bar(y=[r["param"] for r in tor], x=[r["low"] - r["base"] for r in tor], base=[r["base"] for r in tor],
                    orientation="h", name="−20 %", marker_color="#c55a11")
        fig.add_bar(y=[r["param"] for r in tor], x=[r["high"] - r["base"] for r in tor], base=[r["base"] for r in tor],
                    orientation="h", name="+20 %", marker_color="#2e75b6")
        fig.add_vline(x=tor[0]["base"] if tor else 0, line_dash="dot")
        fig.update_layout(barmode="overlay", height=480, xaxis_title="X max [CHF/EUP]", margin=dict(t=10),
                          legend=dict(orientation="h"))
        st.plotly_chart(fig, width="stretch")
    with c2:
        st.subheader("Break-even: X max nach Abgabemenge und Volumen")
        eups = [0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1.0, 1.5, 2.0]
        shares = [10, 20, 30, 40, 60, 80, 100]
        grid = breakeven_grid(p, CST, ch, dh, eups, shares)
        hm = go.Figure(go.Heatmap(z=grid, x=[str(e) for e in eups], y=[f"{s}%" for s in shares],
                                  colorscale="RdYlGn", zmid=0, colorbar_title="X max",
                                  text=[[f"{v:.0f}" for v in row] for row in grid], texttemplate="%{text}"))
        hm.update_layout(height=480, xaxis_title="Paletten pro Restaurant-Stopp [EUP]",
                         yaxis_title="Teilnahme Restaurants (Tagesvolumen)", margin=dict(t=10))
        st.plotly_chart(hm, width="stretch")
    st.subheader("Bündelungseffekt")
    rows = []
    for ov in (0, 30, 60, 100):
        for bund in (False, True):
            q = dict(p, overlap=ov, bundling=bund)
            rr = evaluate(q, CST, ch, dh)
            rows.append({"Überlappung Versender": f"{ov}%", "Bündelung": "ja" if bund else "nein",
                         "Hub-Kette CHF/EUP": round(rr.hub.per_eup, 2), "Strasse CHF/EUP": round(rr.road.per_eup, 2),
                         "X max": round(rr.x_max, 2), "Stopps Hub": rr.hub.extra["stops"],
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
    c1.metric("Fahrzeuge letzte Meile", hub.extra["drivers"])
    c2.metric("Fahrer (≈ Fahrzeuge, 1 Schicht)", hub.extra["drivers"])
    c3.metric("Hub-Personal", f"{chf(hub.extra['fte'], 1)} FTE", help="8-h-Schichten; Kosten im Umschlagsatz")
    c4.metric("Funicular-Auslastung (eine Richtung)", f"{hub.extra['funicular_load_share']:.2%}")
    gantt = []
    for b in hub.blocks:
        a_, b_ = b.t_dep - p["load_time_lm"], b.t_dep + b.hours / max(1, b.tours) * math.ceil(b.tours / max(1, b.vehicles))
        gantt.append(dict(Task=f"Hub · {WINDOW_LABELS[b.window]} ({b.vehicles} Fz.)", Start=a_, End=b_, Kette="Hub"))
    for b in road.blocks:
        gantt.append(dict(Task=f"Strasse · {b.label} · {WINDOW_LABELS[b.window]} ({b.vehicles} LKW)",
                          Start=b.t_dep - p["load_time_road"], End=b.t_dep + b.hours / max(1, b.tours), Kette="Strasse"))
    gantt.append(dict(Task="Funicular-Anlieferung in den Hub", Start=p["ops_start"] - 3, End=p["ops_start"],
                      Kette="Hub"))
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
    fig.update_layout(height=60 + 34 * len(gantt), xaxis=dict(title="Uhrzeit", range=[1, 19], dtick=1),
                      margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")
    st.subheader("Durchlaufzeit pro Palette (ab «Ware bereit am Konsolidierungshub»)")
    lt = pd.DataFrame([
        {"Kette": "Strasse", "Warten auf Abfahrt": p["road_dep_wait"], "Hauptstrecke": road.transport_time_h,
         "Umschlag & Puffer": 0.0, "Ø Weg im Gebiet": road.lead_time_h - p["road_dep_wait"] - road.transport_time_h},
        {"Kette": "Hub", "Warten auf Abfahrt": 0.0, "Hauptstrecke": hub.extra["t_main_h"],
         "Umschlag & Puffer": hub.extra["steps"] * p["unload_min"] / 60 + p["dwell_h"],
         "Ø Weg im Gebiet": hub.lead_time_h - hub.extra["t_main_h"] - hub.extra["steps"] * p["unload_min"] / 60 - p["dwell_h"]},
    ])
    fig = go.Figure()
    for col, color in zip(["Warten auf Abfahrt", "Hauptstrecke", "Umschlag & Puffer", "Ø Weg im Gebiet"],
                          ["#bfbfbf", "#2e75b6", "#c55a11", "#70ad47"]):
        fig.add_bar(y=lt["Kette"], x=lt[col], name=col, orientation="h", marker_color=color)
    fig.update_layout(barmode="stack", height=230, xaxis_title="Stunden", margin=dict(t=10),
                      legend=dict(orientation="h"))
    st.plotly_chart(fig, width="stretch")
    st.subheader("Öffentlicher Nutzen (pro Tag, Kreis 4)")
    c1, c2, c3 = st.columns(3)
    c1.metric("Fahrzeugtouren in der Stadt", f"{hub.city_tours_day}", delta=f"{hub.city_tours_day - road.city_tours_day} vs. Strasse",
              delta_color="inverse")
    road_heavy = sum(b.tours for b in road.blocks if "Lieferwagen" not in b.label) if vehicle_spec(p["road_vehicle"], p).heavy else 0
    c2.metric("Schwere LKW-Fahrten ins Quartier", "0" if veh_lm.heavy is False else f"{hub.city_tours_day}",
              delta=f"−{road_heavy} vs. Strasse" if not veh_lm.heavy else None)
    c3.metric("CO₂e Betrieb", f"{chf(hub.co2_kg_day, 0)} kg", delta=f"{chf(hub.co2_kg_day - road.co2_kg_day, 0)} kg vs. Strasse",
              delta_color="inverse")
    st.caption("CO₂e: Betriebsemissionen (Strom ewz / Diesel); LKW-18-t-Faktor ist ein Platzhalter bis mobitool v3.1 "
               "eingetragen ist. Strasse inkl. anteiliger Anfahrt.")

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
    st.markdown("Vollständige Theorie, Formeln und Quellen: `docs/version-1.0.0.md`.")

# =========================================================================== TAB 7
with tabs[6]:
    st.subheader("Destinationen auswählen und optimale Route berechnen")
    st.caption("Kunden auf der Karte anklicken (nochmals klicken = abwählen) oder unten in der Liste wählen. "
               "Mit dem Schalter in der Sidebar rechnet das ganze Modell nur mit dieser Auswahl.")
    selected = render_destination_picker(all_ships, key="dest")
    fleet_keys = st.session_state.get(f"p_{PARAMS['routing_hub_fleet'].key}") or [p["lm_vehicle"]]
    dest_fleet = tuple(vehicle_spec(key, p) for key in sorted(fleet_keys))
    st.caption(f"Depot: **{dh.name}** · Flotte: {', '.join(VEHICLE_LABELS[k] for k in sorted(fleet_keys))} "
               "(änderbar im Tab 🚐 Touren)")
    if st.button("▶ Route für Auswahl berechnen", type="primary", disabled=not selected):
        with st.spinner("Touren für die Auswahl berechnen …"):
            st.session_state["dest_routes"] = (
                frozenset(selected), dh_key,
                solve_selected(p, dh, filter_shipments(all_ships, selected), dest_fleet,
                               st.session_state.get(f"p_{PARAMS['routing_time_limit_s'].key}",
                                                    PARAMS["routing_time_limit_s"].default),
                               solve=cached_vrptw))
    stored = st.session_state.get("dest_routes")
    if stored and stored[0] == frozenset(selected) and stored[1] == dh_key:
        render_selected_routes(dh, stored[2])
    elif stored:
        st.caption("Auswahl oder Depot geändert – Route neu berechnen.")
