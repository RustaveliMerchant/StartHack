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
from cst.backtest_ui import render_backtest_tab
from cst.baseline import compare, render_comparison_banner
from cst.controls import (MAIN_HAUL, MAIN_HAUL_RANGE, QUICK_PARAM_KEYS, QUICK_SECTIONS, RING, VARIABLES_FILE,
                          apply_variables, load_variables)
from cst.cst_data import CSTDataMissing, load_cst_data
from cst.demand import SHIPPER_LABELS, WINDOW_LABELS, build_shipments, merge_by_customer
from cst.destinations import (filter_shipments, render_destination_picker, render_selected_routes,
                              solve_selected)
from cst.drivers import DRIVER_PARAMS, drivers_from_routes
from cst.geo import DEFAULT_DISTRICTS, ZURICH_DISTRICTS, delivery_area_km2, district_boundary
from cst.location import (CONSOLIDATION_HUBS, DH_CANDIDATES, KIND_LABELS, best_candidate,
                          evaluate_candidates, read_reference_route, route_access_km)
from cst.chains import road_view
from cst.model import breakeven_grid, evaluate, fmt_h, road_chain, tornado, vehicle_spec
from cst.params import GROUPS, VEHICLE_LABELS, build_params
from cst.roadnet import ATTRIBUTION, GEOMETRY_LEGEND, detour_factors, road_network
from cst.routing import ROAD_SOLVER_PARAMS, SOLVER_PARAMS, calibrate_k, shipment_groups, solve_hub_routes, solve_vrptw, vehicles_needed
from cst.transfer_ui import render_transfer_costs, render_transfer_plan
from cst.transfers import ROAD_TRANSFER_ITEM
from cst.static_params import render_static_table, split_params, static_values
from cst.ui_sim import render_sim_tab
from cst.wtp_ui import render_wtp_tab

st.set_page_config(page_title=f"CST Letzte Meile v{__version__}", layout="wide", page_icon="🚚")


def chf(x: float, d: int = 2) -> str:
    return f"{x:,.{d}f}".replace(",", "'")


@st.cache_data(show_spinner=False, max_entries=128, ttl=300)
def cached_routing_job(depot, stops, fleet, settings, depot_detour, depot_speed,
                       earliest_dep, load_h, time_limit_s, transfers):
    return solve_vrptw(depot, list(stops), fleet, dict(settings), depot_detour=depot_detour,
                       depot_speed=depot_speed, earliest_dep=earliest_dep, load_h=load_h,
                       time_limit_s=time_limit_s, transfers=transfers)


def cached_vrptw(depot, stops, fleet, p, *, depot_detour, depot_speed, earliest_dep, load_h, time_limit_s,
                 transfers=()):
    settings = tuple((key, p[key]) for key in SOLVER_PARAMS)
    if depot_speed is not None:  # road: congestion on the legs to and from the consolidation hub
        settings += tuple((key, p[key]) for key in ROAD_SOLVER_PARAMS)
    if transfers:
        settings += (("handling_min_per_eup", p["handling_min_per_eup"]),)
    return cached_routing_job(depot, tuple(stops), fleet, settings, depot_detour, depot_speed,
                              earliest_dep, load_h, time_limit_s, transfers)


def routed_chain_cost(results, analytic, p, cst):
    """Reprice tours at their own rates and retain the analytical hub overhead."""
    cost = sum(value for item, value in analytic.items.items()
               if item.startswith(("DH:", "KH:", "Off-Hours-Zuschlag ")) or item == "Hubfläche")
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

PARAMS = build_params(CST) | DRIVER_PARAMS
STATIC, ADJUSTABLE = split_params(PARAMS)
# Start values of all adjustable assumptions come from config/variables.json.
PRESETS, SELECTION = load_variables()
ADJUSTABLE = apply_variables(ADJUSTABLE, PRESETS)
PARAMS = PARAMS | ADJUSTABLE


@st.cache_data(show_spinner=False)
def cached_static_values(source_file: str) -> dict:
    """Fixed CST values from the workbook, in the type of each parameter's default."""
    values = static_values(PARAMS, CST)
    return {k: int(v) if isinstance(PARAMS[k].default, int) and float(v).is_integer() else v
            for k, v in values.items()}


STATIC_VALUES = cached_static_values(CST.source_file)

# --------------------------------------------------------------------------- sidebar
st.sidebar.title("🚚 CST Letzte Meile")
st.sidebar.caption(f"Prototyp v{__version__} · Zürich · Lebensmittelhändler + Restaurants")

SRC_BADGE = {"CST": "🟦 CST", "CST-Spanne": "🟦 CST-Spanne", "Regel": "⚖️ Regel", "Team": "🟩 Team",
             "Annahme": "🟨 Annahme"}
UI_KEYS = ("p_ring", "main_haul", "ch_key", "dh_choice", "dest_only", "expert_mode", "delivery_scope", "delivery_districts")


def reset_all():
    for k, prm in ADJUSTABLE.items():
        st.session_state[f"p_{k}"] = prm.default
    st.session_state["p_ring"] = (ADJUSTABLE["ring_min"].default, ADJUSTABLE["ring_max"].default)
    st.session_state["main_haul"] = SELECTION[MAIN_HAUL]
    st.session_state["ch_key"], st.session_state["dh_choice"] = SELECTION["ch"], SELECTION["dh"]
    st.session_state["delivery_scope"] = "Kreise auswählen"
    st.session_state["delivery_districts"] = list(DEFAULT_DISTRICTS)


# Widgets in the hidden menu are not drawn on every run. Re-assigning their state keeps
# the values when the menu is closed (Streamlit would otherwise drop them).
for k in [k for k in st.session_state if str(k).startswith("p_") or k in UI_KEYS]:
    st.session_state[k] = st.session_state[k]
for k, prm in ADJUSTABLE.items():
    st.session_state.setdefault(f"p_{k}", prm.default)
st.session_state.setdefault("p_ring", (ADJUSTABLE["ring_min"].default, ADJUSTABLE["ring_max"].default))
st.session_state.setdefault("main_haul", SELECTION[MAIN_HAUL])
st.session_state.setdefault("ch_key", SELECTION["ch"])
st.session_state.setdefault("dh_choice", SELECTION["dh"])
st.session_state.setdefault("delivery_districts", list(DEFAULT_DISTRICTS))


def param_widget(prm, label: str, help_txt: str, fmt: str | None = None):
    key = f"p_{prm.key}"
    if prm.kind == "toggle":
        return st.toggle(label, key=key, help=help_txt)
    if prm.kind == "select":
        return st.selectbox(label, list(prm.options), key=key, help=help_txt,
                            format_func=lambda o, prm=prm: prm.options[o])
    if prm.min == prm.max:
        st.caption(f"{label}: **{prm.default}** ({SRC_BADGE.get(prm.source)})")
        return prm.default
    if prm.unit == "Uhr":
        steps = round((prm.max - prm.min) / prm.step)
        opts = [round(prm.min + i * prm.step, 4) for i in range(steps + 1)]
        return st.select_slider(label, opts, key=key, help=help_txt, format_func=fmt_h)
    is_int = all(float(v).is_integer() for v in (prm.min, prm.max, prm.step, prm.default))
    cast = int if is_int else float
    return st.slider(label, cast(prm.min), cast(prm.max), step=cast(prm.step), key=key, help=help_txt,
                     **({"format": fmt} if fmt else {}))


# --------------------------------------------------------------------------- sidebar
st.sidebar.title("🚚 CST Letzte Meile")
st.sidebar.caption(f"v{__version__} · Zürich · Läden + Restaurants")

p: dict = dict(STATIC_VALUES)
scope = st.sidebar.radio("Liefergebiet", ["Kreise auswählen", "Ganz Zürich"], key="delivery_scope")
if scope == "Ganz Zürich":
    districts = ZURICH_DISTRICTS
else:
    districts = tuple(sorted(st.sidebar.multiselect(
        "Zürcher Stadtkreise", ZURICH_DISTRICTS,
        format_func=lambda district: f"Kreis {district}", key="delivery_districts",
    )))
if not districts:
    st.info("Wähle mindestens einen Stadtkreis oder ganz Zürich.")
    st.stop()
p["delivery_districts"] = districts
area = delivery_area_km2(districts)
district_rings = [ring for district in districts for ring in district_boundary(district)]

dh_choice = st.sidebar.selectbox(
    "Distributionshub", ["auto", "route", *DH_CANDIDATES], key="dh_choice",
    format_func=lambda key: DH_CANDIDATES[key].name if key in DH_CANDIDATES else
    {"auto": "Automatisch nach Kosten", "route": "Aus bestehender Route"}[key],
)
reference_route = None
if dh_choice == "route":
    route_file = st.sidebar.file_uploader("Bestehende Route (GeoJSON)", type=["geojson", "json"])
    if route_file is None:
        st.info("Lade eine bestehende Route als GeoJSON-LineString hoch, um einen Hub auszuwählen.")
        st.stop()
    try:
        reference_route = read_reference_route(route_file.getvalue())
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

for section, quicks in QUICK_SECTIONS:
    st.sidebar.markdown(f"**{section}**")
    for q in quicks:
        with st.sidebar:
            if q.key == RING:
                lo, hi = ADJUSTABLE["ring_min"], ADJUSTABLE["ring_max"]
                p["ring_min"], p["ring_max"] = st.slider(
                    q.label, int(lo.min), int(hi.max), step=int(lo.step), key="p_ring", format=q.fmt,
                    help=f"{q.help} Standard {lo.default}–{hi.default} km · {SRC_BADGE[lo.source]} · {lo.note}")
            elif q.key == MAIN_HAUL:
                main_haul = st.slider(q.label, *MAIN_HAUL_RANGE[:2], step=MAIN_HAUL_RANGE[2], key="main_haul",
                                      format=q.fmt, help=f"{q.help} · 🟨 Annahme")
            else:
                prm = ADJUSTABLE[q.key]
                unit = f" · Einheit {prm.unit}" if prm.unit else ""
                p[q.key] = param_widget(prm, q.label, f"{q.help} Standard: {prm.default}{unit} · "
                                                      f"{SRC_BADGE.get(prm.source, prm.source)}", q.fmt)

# ---- hidden expert menu: every other assumption, preset from config/variables.json
st.sidebar.divider()
expert = st.sidebar.toggle("⚙️ Alle Annahmen", key="expert_mode",
                           help=f"Weitere Annahmen, voreingestellt in {VARIABLES_FILE.relative_to(VARIABLES_FILE.parents[1])}.")
if expert:
    st.sidebar.button("↺ Alles auf Startwerte", width="stretch", on_click=reset_all)
    st.sidebar.selectbox("Konsolidierungshub", list(CONSOLIDATION_HUBS), key="ch_key",
                         format_func=lambda k: CONSOLIDATION_HUBS[k].name)
for group in GROUPS:
    group_params = [x for x in ADJUSTABLE.values() if x.group == group and x.key not in QUICK_PARAM_KEYS]
    if not group_params:
        continue
    if not expert:
        p.update({x.key: st.session_state[f"p_{x.key}"] for x in group_params})
        continue
    with st.sidebar.expander(group):
        for prm in group_params:
            label = f"{prm.label}" + (f" [{prm.unit}]" if prm.unit else "")
            p[prm.key] = param_widget(prm, label, f"{SRC_BADGE.get(prm.source, prm.source)} · {prm.note}")
            if p[prm.key] != prm.default and prm.kind != "select":
                st.caption(f"↳ Startwert: {prm.default} ({SRC_BADGE.get(prm.source)})")
if expert:
    with st.sidebar.expander("📌 Feste CST-Werte (Datenpaket)"):
        st.caption("Direkt aus dem CST-Datenpaket gelesen, daher nicht einstellbar.")
        render_static_table(PARAMS, CST)
ch_key = st.session_state["ch_key"]
only_selection = st.session_state.get("dest_only", False)

ch = CONSOLIDATION_HUBS[ch_key]

# --------------------------------------------------------------------------- compute
all_ships = build_shipments(p)
dest_ids = set(st.session_state.get("dest", set())) & {s.customer for s in all_ships}
ships = filter_shipments(all_ships, dest_ids) if only_selection else all_ships
if not ships:
    st.warning("Keine Kunden ausgewählt – erhöhe die Teilnahme.")
    st.stop()
cands = evaluate_candidates(p, CST, ch, ships)
best_auto = best_candidate(cands, p["enforce_ring"])
route_distances = {}
if reference_route:
    route_distances = {r.key: route_access_km(r.loc, reference_route, p["city_detour"]) for r in cands}
    eligible = [r for r in cands if r.in_ring or not p["enforce_ring"]]
    if not eligible:
        st.error("Kein Distributionshub-Kandidat erfüllt die Ring-Bedingung. Ring lockern oder abschalten.")
        st.stop()
    dh_key = min(eligible, key=lambda r: (not r.feasible, route_distances[r.key], r.hub_per_eup)).key
    if not any(r.feasible for r in eligible):
        st.warning("Die Hub-Kette ist bei allen zulässigen Kandidaten nicht lieferfähig. "
                   "Angezeigt wird der Kandidat mit der kürzesten Routenanbindung.")
elif dh_choice == "auto":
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
main_source = "OSRM-Strassenreferenz" if hub.extra["main_road_measured"] else "Näherung"
road_share = road.extra["road_distance_share"]
road_source = "OSRM" if road_share == 1 else "Näherung" if road_share == 0 else "OSRM + Näherung"
st.caption(f"Kostenbasis **{basis}** · Konsolidierungshub **{ch.name}** · Distributionshub **{dh.name}** "
           f"({KIND_LABELS.get(dh.kind, dh.kind)}) · Hauptlauf {chf(hub.extra['L_main_km'], 1)} km ({main_source}) · "
           f"{len(set(s.customer for s in ships))} Kunden · {chf(road.eup_day, 1)} EUP/Tag")
st.caption(f"Ø Hauptstrecke Direktbelieferung {chf(road.extra['d_km'], 1)} km ({road_source}) · {ATTRIBUTION}")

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
if only_selection and dest_ids:
    st.info(f"📍 Gerechnet wird nur mit {len(dest_ids)} ausgewählten Destinationen.")
CMP = compare(R, p, main_haul)
render_comparison_banner(CMP)

tabs = st.tabs(["💰 Kosten & Hauptlauf", "🗺️ Hub-Standort & Karte", "🚐 Touren (OR-Tools)",
                "📈 Sensitivität & Break-even", "🕐 Betriebskonzept & Nutzen", "📋 Annahmen & Formeln",
                "📍 Destinationen", "🏭 Hub-Simulation", "💰 Zahlungsbereitschaft",
                "📊 Backtest Verkehr"])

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

    render_transfer_costs(R)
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
        for ring in district_rings:
            folium.Polygon(ring, color="#444", weight=2, fill=True, fill_opacity=0.04,
                           tooltip="Liefergebiet").add_to(m)
        if zoom_city:
            m.fit_bounds([point for ring in district_rings for point in ring]
                         + [(dh.lat, dh.lon)] + (reference_route or []))
        if reference_route:
            folium.PolyLine(reference_route, color="#166d85", weight=4,
                            tooltip="Bestehende Route").add_to(m)
            for endpoint in (reference_route[0], reference_route[-1]):
                folium.PolyLine([(dh.lat, dh.lon), endpoint], color="#166d85", dash_array="6",
                                tooltip="Hub-Anbindung (schematisch)").add_to(m)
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
                        tooltip=f"Hauptlauf schematisch · {hub.extra['L_main_km']:.1f} km ({main_source})").add_to(m)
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
                   "Kundenstandorte © OpenStreetMap-Mitwirkende (ODbL) · Kreisgrenzen Stadt Zürich / OSM.")
    with c2:
        st.subheader("Bewertung der Hub-Kandidaten")
        cdf = pd.DataFrame([{
            "Standort": r.loc.name, "Lage": KIND_LABELS[r.loc.kind], "Distanz KH [km]": round(r.dist_ch_km, 1),
            "im Ring": "✅" if r.in_ring else "❌",
            "Hub-Kette": price_label(r.hub_per_eup if r.feasible else None),
            "X max": price_label(r.x_max),
            "Durchlaufzeit h": round(r.lead_time_h, 2) if r.lead_time_h is not None else None}
            for r in sorted(cands, key=lambda r: (not r.feasible, r.hub_per_eup))])
        if reference_route:
            cdf["Anbindung ca. [km]"] = [
                round(route_distances[r.key], 2)
                for r in sorted(cands, key=lambda r: (not r.feasible, r.hub_per_eup))
            ]
            st.success(f"Routenbasierte Wahl: **{dh.name}** · "
                       f"ca. {chf(route_distances[dh_key], 2)} km für An- und Rückfahrt")
            st.caption("Anbindung geschätzt aus Luftlinie × Umwegfaktor. Die hochgeladene Route dient als Vorlage.")
        if best_auto and not reference_route:
            st.success(f"Optimal im Ring: **{best_auto.loc.name}** – Hub-Kette CHF {chf(best_auto.hub_per_eup)}/EUP, "
                       f"X max: {price_label(best_auto.x_max)}")
        st.dataframe(cdf, hide_index=True, width="stretch", height=400)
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
        city_fit, road_fit = detour_factors((ch.lat, ch.lon), unique_stops, fetch=districts == DEFAULT_DISTRICTS)
        st.caption("Stadt: Verbindungen zwischen Kunden. Strasse: Hin- und Rückwege zum Konsolidierungshub. "
                   "Jeweils Summe der OSRM-km geteilt durch Summe der entsprechenden Luftlinien-km.")
        for column, key, label, fit in zip(st.columns(2), ("city_detour", "road_detour"),
                                           ("Stadt (letzte Meile)", "Strasse"), (city_fit, road_fit)):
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
        road_p = road_view(p)  # the road solve only sees road and shared values
        road_fleet = (vehicle_spec(p["road_vehicle"], road_p),)
        hub_is_reference = hub_fleet == (vehicle_spec(p["lm_vehicle"], p),)
        delta_note = "" if hub_is_reference else f" · Hub gegen Referenz {VEHICLE_LABELS[p['lm_vehicle']]}"
        with st.spinner("Touren für Hub und Strasse berechnen …"):
            hub_results = solve_hub_routes(p, dh, hub_groups, hub_fleet, group_budget,
                                           earliest_load_h=hub.extra["earliest_load_h"], solve=cached_vrptw,
                                           transfers=R.transfers)
            road_results = {
                label: cached_vrptw(
                    (ch.lat, ch.lon), stops, road_fleet, road_p, depot_detour=p["road_detour"],
                    depot_speed=p["v_motorway"] / p["congestion_factor"], earliest_dep=road.extra["earliest_load_h"],
                    load_h=p["load_time_road"], time_limit_s=group_budget,
                )
                for label, stops in road_groups.items()
            }

        dedicated_road = road_chain(ships, ch, road_view(p | {"road_shared": False}), CST, area)
        transfer_costs = R.transfer_costs
        if transfer_costs:
            dedicated_road.items[ROAD_TRANSFER_ITEM] = transfer_costs.courier_cost
        chains = [
            ("Strasse", road_results, ch, dedicated_road, "Fahrzeug: Fahrt & Stunden", "#a24f06"),
            ("Hub", hub_results, dh, hub, "Letzte Meile: Fahrt & Stunden", "#166d85"),
        ]
        comparison = {}
        complete_costs = {}
        statuses, unserved_rows, route_rows = [], [], []
        mm = folium.Map(location=[dh.lat, dh.lon], zoom_start=14, tiles="OpenStreetMap")
        for ring in district_rings:
            folium.Polygon(ring, color="#444", weight=1, fill=False).add_to(mm)
        mm.fit_bounds([point for ring in district_rings for point in ring] + [(dh.lat, dh.lon)])

        for chain, results, depot, analytic, vehicle_item, color in chains:
            is_hub = chain == "Hub"
            tours = sum(rr.tours for rr in results.values())
            visits = sum(len(rr.stops) - 2 * len(rr.transfer_stops) for rr in results.values())
            missed = sum(len(rr.unserved) - 2 * len(rr.unserved_transfers) for rr in results.values())
            eup = sum(rt.eup for rr in results.values() for rt in rr.routes)
            complete = visits > 0 and eup > 0 and all(not rr.unserved for rr in results.values())
            routed_vehicle = sum(rr.cost for rr in results.values()) / eup if eup else None
            analytic_vehicle = analytic.items_per_eup()[vehicle_item] if analytic.feasible else None
            if complete:
                cost = routed_chain_cost(results, analytic, p, CST)
                if transfer_costs:
                    cost += transfer_costs.hub_handling if is_hub else transfer_costs.courier_cost
                complete_costs[chain] = cost / eup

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
                "Fahrt & Stunden analytisch (CHF/EUP)": chf(analytic_vehicle) if analytic_vehicle is not None else NOT_DELIVERABLE,
                f"Δ Fahrt & Stunden OR-Tools − analytisch (CHF/EUP){delta_note}":
                    f"{routed_vehicle - analytic_vehicle:+.2f}"
                    if complete and analytic_vehicle is not None and not (is_hub and transfer_costs)
                    else "–",
                "Kettenkosten OR-Tools (CHF/EUP)": chf(complete_costs[chain]) if complete else "–",
                "Kettenkosten analytisch (CHF/EUP)": chf(analytic.per_eup) if analytic.feasible else NOT_DELIVERABLE,
                f"Δ Kettenkosten OR-Tools − analytisch (CHF/EUP){delta_note}":
                    f"{complete_costs[chain] - analytic.per_eup:+.2f}" if complete and analytic.feasible else "–",
            }
            layer = folium.FeatureGroup(name=chain).add_to(mm)
            folium.Marker([depot.lat, depot.lon], tooltip=depot.name).add_to(layer)
            for label, rr in results.items():
                group = f"Versender {label}" if label in SHIPPER_LABELS else label
                transfer_nodes = {k for pair in rr.transfer_stops.values() for k in pair}
                missed_deliveries = [k for k in rr.unserved if k not in transfer_nodes]
                statuses.append({"Kette": chain, "Gruppe": group, "Plan": rr.status,
                                 "Solver": rr.solver_status.removeprefix("ROUTING_") or "–",
                                 "Distanzmatrix": rr.matrix_source or "–",
                                 "Nicht bediente Lieferstopps": len(missed_deliveries)})
                for k in missed_deliveries:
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
        if transfer_costs:
            st.caption("Der Kettenvergleich enthält den Rücklaufumschlag. Die Strasse verwendet für die "
                       "Transfers den analytischen Strassenkurier.")
        if len(complete_costs) == len(chains):
            st.metric("Max. Hauptlauf aus optimierten Touren (CHF/EUP)",
                      chf(complete_costs["Strasse"] - complete_costs["Hub"]))

        st.dataframe(pd.DataFrame(statuses), hide_index=True, width="stretch")
        if unserved_rows:
            st.warning("Die Touren lassen Teilladungen oder Stopps offen. Der Kettenvergleich und die "
                       "Kalibrierung benötigen vollständige Bedienung der jeweils verwendeten Kette.")
            st.dataframe(pd.DataFrame(unserved_rows), hide_index=True, width="stretch")

        k_fit = calibrate_k(p, ships, hub_results, area_km2=area) if hub_is_reference else None
        with st.expander("Daganzo-Kalibrierung", expanded=True):
            st.latex(r"k = \frac{L_{\mathrm{lokal,\ OR\text{-}Tools}}}"
                     r"{f_{\mathrm{Stadt}} \sum_g \sqrt{n_g A}}")
            st.caption("Lokale km zählen zwischen Stopps, ohne Depotfahrten. Die Summe verwendet die analytischen "
                       "Versender- und Zeitfenstergruppen und zählt die Stopps vor der Aufteilung grosser Lieferungen.")
            if R.transfers:
                st.info("Für die Kalibrierung den Anteil Kunden mit Abgabe auf 0 % setzen. "
                        "Die Transferstopps verändern die lokale Fahrstrecke.")
            elif not hub_is_reference:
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

        render_transfer_plan(R.transfers, p, hub_results, mm)
        folium.LayerControl().add_to(mm)
        st.caption(f"{GEOMETRY_LEGEND} · Orange = Strasse · Blau = Hub")
        st_folium(mm, height=520, use_container_width=True, returned_objects=[], key="routing_comparison")
        if route_rows:
            st.dataframe(pd.DataFrame(route_rows), hide_index=True, width="stretch")
    else:
        st.info("Touren optimieren startet den Vergleich. Danach werden Touren bei geänderten Annahmen neu berechnet.")
        render_transfer_plan(R.transfers, p)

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
    for x0, x1, lab in ((p["early_start"], p["early_end"], "Früh"), (p["early_end"], p["morning_end"], "Morgen"),
                        (p["morning_end"], p["day_end"], "Tag")):
        fig.add_vrect(x0=x0, x1=x1, fillcolor="#eee", opacity=0.35, line_width=0, annotation_text=lab)
    fig.add_vline(x=p["night_ban_end"], line_dash="dash", line_color="red",
                  annotation_text="Ende Nachtfahrverbot > 3,5 t")
    fig.update_layout(height=60 + 34 * len(gantt), xaxis=dict(title="Uhrzeit", dtick=1),
                      margin=dict(t=30))
    st.plotly_chart(fig, width="stretch")
    st.subheader("Durchlaufzeit pro Palette (ab Bereitstellung der Ware am Konsolidierungshub)")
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
    st.subheader("Öffentlicher Nutzen (pro Tag im Liefergebiet)")
    if X is not None:
        c1, c2, c3 = st.columns(3)
        c1.metric("Fahrzeugtouren in der Stadt", f"{hub.city_tours_day}",
                  delta=f"{hub.city_tours_day - road.city_tours_day} vs. Strasse", delta_color="inverse")
        road_heavy = (sum(b.tours for b in road.blocks if "Lieferwagen" not in b.label)
                      if vehicle_spec(p["road_vehicle"], road_view(p)).heavy else 0)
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

# =========================================================================== TAB 7
with tabs[6]:
    st.subheader("Destinationen auswählen und optimale Route berechnen")
    st.caption("Kunden auf der Karte anklicken (nochmals klicken = abwählen) oder unten in der Liste wählen.")
    st.toggle("Ganzes Modell nur mit dieser Auswahl rechnen", key="dest_only",
              help="Kosten, Hub-Wahl und X max gelten dann nur für die ausgewählten Kunden. "
                   "Ohne Auswahl werden alle Kunden gerechnet.")
    selected = render_destination_picker(all_ships, key="dest", district_rings=district_rings)
    fleet_keys = st.session_state.get(f"p_{PARAMS['routing_hub_fleet'].key}") or [p["lm_vehicle"]]
    dest_fleet = tuple(vehicle_spec(key, p) for key in sorted(fleet_keys))
    st.caption(f"Depot: **{dh.name}** · Flotte: {', '.join(VEHICLE_LABELS[k] for k in sorted(fleet_keys))} "
               "(änderbar im Tab 🚐 Touren)")
    dest_ships = filter_shipments(all_ships, selected)
    earliest_load_h = hub.extra["earliest_load_h"]
    dest_plan = (frozenset(selected), dh_key, tuple(dest_ships), dest_fleet, earliest_load_h,
                 tuple(p[key] for key in SOLVER_PARAMS), p["bundling"], p["load_time_lm"],
                 p["routing_time_limit_s"])
    if st.button("▶ Route für Auswahl berechnen", type="primary", disabled=not selected):
        with st.spinner("Touren für die Auswahl berechnen …"):
            st.session_state["dest_routes"] = (
                dest_plan, solve_selected(p, dh, dest_ships, dest_fleet, p["routing_time_limit_s"],
                                          solve=cached_vrptw, earliest_load_h=earliest_load_h))
    stored = st.session_state.get("dest_routes")
    if stored and stored[0] == dest_plan:
        render_selected_routes(dh, stored[1], district_rings=district_rings)
    elif stored:
        st.caption("Auswahl oder Toureneinstellungen geändert – Route neu berechnen.")

# =========================================================================== TAB 8
with tabs[7]:
    render_sim_tab(p, CST, R)

with tabs[8]:
    render_wtp_tab(p, CST, ships, X)

with tabs[9]:
    render_backtest_tab(p, CST, ch, dh, ships, main_haul)
