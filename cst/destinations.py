"""Pick individual destinations and plan optimal tours for exactly that selection.

The selection is a set of customer ids (OSM ids, ``Shipment.customer``). An empty
selection means "all customers", which is the behaviour before this feature.

Pure helpers (filter, nearest customer, toggle, solve) carry no Streamlit state and
are unit tested. The ``render_*`` functions build the Streamlit/folium UI.
"""

from __future__ import annotations

import math
from collections import Counter

from .demand import WINDOW_LABELS, Shipment, merge_by_customer
from .geo import haversine_km, kreis4_boundary
from .model import Location, VehicleSpec, fmt_h
from .roadnet import GEOMETRY_LEGEND, road_network
from .routing import RoutingResult, shipment_groups, solve_hub_routes, solve_vrptw

CLICK_TOLERANCE_M = 40.0
TOUR_COLORS = ("#166d85", "#c55a11", "#7030a0", "#2e7d32", "#b71c1c", "#1f4e79", "#8d6e00", "#ad1457")
SEGMENT_LABELS = {"grocer": "Händler", "restaurant": "Restaurant"}


# --------------------------------------------------------------------------- pure helpers
def filter_shipments(ships: list[Shipment], selected_ids: set[str] | None) -> list[Shipment]:
    """Keep shipments of the selected customers; None or empty keeps all."""
    if not selected_ids:
        return list(ships)
    return [s for s in ships if s.customer in selected_ids]


def nearest_customer(ships: list[Shipment], lat: float, lon: float,
                     tolerance_m: float = CLICK_TOLERANCE_M) -> str | None:
    """Customer id closest to a clicked point, or None beyond the tolerance."""
    best, best_m = None, tolerance_m
    for s in ships:
        d_m = haversine_km(lat, lon, s.lat, s.lon) * 1000
        if d_m <= best_m:
            best, best_m = s.customer, d_m
    return best


def toggle(selection: set[str], customer: str) -> set[str]:
    return selection - {customer} if customer in selection else selection | {customer}


def solve_selected(p: dict, depot: Location, ships_selected: list[Shipment],
                   fleet: VehicleSpec | tuple[VehicleSpec, ...], time_limit_s: float,
                   solve=solve_vrptw, *, earliest_load_h: float | None = None) -> dict[str, RoutingResult]:
    """Tours from the depot for the selected shipments only.

    Groups follow the hub logic (bundled or per shipper, ``p["bundling"]``);
    time windows, capacities and shift limits come from ``solve_vrptw``.
    The time budget is shared evenly between the groups.
    """
    groups = shipment_groups(ships_selected, bundled=p["bundling"])
    if not groups:
        return {}
    fleet = (fleet,) if isinstance(fleet, VehicleSpec) else tuple(fleet)
    return solve_hub_routes(p, depot, groups, fleet, time_limit_s / len(groups),
                            earliest_load_h=earliest_load_h, solve=solve)


def route_rows(results: dict[str, RoutingResult]) -> list[dict]:
    """One table row per tour, stops in visiting order."""
    from .params import VEHICLE_LABELS

    rows = []
    n = 0
    for label, rr in results.items():
        for route in rr.routes:
            n += 1
            rows.append({
                "Tour": n, "Gruppe": label,
                "Fahrzeug": VEHICLE_LABELS.get(route.vehicle, route.vehicle),
                "Start": fmt_h(route.start_h), "Ende": fmt_h(route.end_h),
                "Stopps (Reihenfolge)": " → ".join(rr.stops[k].name for k in route.stops),
                "km": round(route.km, 1), "h": round(route.hours, 2), "CHF": round(route.cost, 2),
            })
    return rows


# --------------------------------------------------------------------------- Streamlit UI
def _customers(ships: list[Shipment]) -> list[Shipment]:
    return sorted(merge_by_customer(ships), key=lambda s: (s.name.lower(), s.customer))


def render_destination_picker(ships: list[Shipment], key: str = "dest", *, district_rings=None) -> set[str]:
    """Map + multiselect to choose destinations. Returns the selected customer ids.

    Clicking a marker toggles it. The selection lives in ``st.session_state[key]``.
    An empty selection means all customers.
    """
    import folium
    import streamlit as st
    from streamlit_folium import st_folium

    customers = _customers(ships)
    ids = {s.customer for s in customers}
    labels = {s.customer: f"{s.name} ({SEGMENT_LABELS.get(s.segment, s.segment)})" for s in customers}
    counts = Counter(labels.values())
    labels = {c: f"{lab} · {c}" if counts[lab] > 1 else lab for c, lab in labels.items()}
    ms_key, map_n_key = f"{key}_ms", f"{key}_map_n"
    # Drop customers that left the scenario (e.g. lower participation).
    st.session_state[key] = set(st.session_state.get(key, set())) & ids
    st.session_state.setdefault(map_n_key, 0)

    def set_selection(value: set[str]):
        st.session_state[key] = set(value)
        st.session_state[ms_key] = sorted(value, key=lambda c: labels[c].lower())

    def from_multiselect():
        st.session_state[key] = set(st.session_state[ms_key])

    c1, c2, c3 = st.columns([1, 1, 4])
    c1.button("Alle", key=f"{key}_all", on_click=set_selection, args=(ids,), width="stretch")
    c2.button("Keine", key=f"{key}_none", on_click=set_selection, args=(set(),), width="stretch")
    selected: set[str] = st.session_state[key]
    c3.caption(f"**{len(selected)}** von {len(ids)} Kunden ausgewählt"
               + (" – ohne Auswahl werden alle Kunden gerechnet." if not selected else "."))

    center = (sum(s.lat for s in customers) / len(customers), sum(s.lon for s in customers) / len(customers)) \
        if customers else (47.375, 8.52)
    m = folium.Map(location=center, zoom_start=14, tiles="OpenStreetMap")
    rings = kreis4_boundary() if district_rings is None else district_rings
    for ring in rings:
        folium.Polygon(ring, color="#444", weight=1, fill=False).add_to(m)
    if rings:
        m.fit_bounds([point for ring in rings for point in ring])
    for s in customers:
        on = s.customer in selected
        base = "#2e75b6" if s.segment == "grocer" else "#ed7d31"
        folium.CircleMarker(
            [s.lat, s.lon], radius=8 if on else 4 + 2 * math.sqrt(s.eup),
            color="#c00000" if on else base, weight=3 if on else 1, fill=True,
            fill_color="#c00000" if on else base, fill_opacity=0.9 if on else 0.5,
            tooltip=f"{'✅ ' if on else ''}{labels[s.customer]}<br>{s.eup:.2f} EUP · "
                    f"Fenster {WINDOW_LABELS[s.window]}<br><i>Klick: auswählen/abwählen</i>",
        ).add_to(m)
    # A fresh component key after each click resets last_object_clicked, so a
    # second click on the same marker toggles it back.
    out = st_folium(m, height=520, use_container_width=True, key=f"{key}_map_{st.session_state[map_n_key]}",
                    returned_objects=["last_object_clicked"])
    click = (out or {}).get("last_object_clicked")
    if click:
        hit = nearest_customer(customers, click["lat"], click["lng"])
        if hit:
            st.session_state[key] = toggle(selected, hit)
            st.session_state[map_n_key] += 1
            st.rerun()

    st.session_state[ms_key] = sorted(selected, key=lambda c: labels[c].lower())
    st.multiselect("Destinationen (Alternative zur Karte)", sorted(ids, key=lambda c: labels[c].lower()),
                   key=ms_key, format_func=labels.__getitem__, on_change=from_multiselect,
                   placeholder="Alle Kunden")
    st.caption("🔵 Händler · 🟠 Restaurants · 🔴 ausgewählt. Kartendaten © OpenStreetMap-Mitwirkende.")
    return set(st.session_state[key])


def render_selected_routes(depot: Location, results: dict[str, RoutingResult], *,
                           district_rings=None) -> None:
    """Map with one polyline per tour in visiting order, plus the tour table."""
    import folium
    import pandas as pd
    import streamlit as st
    from streamlit_folium import st_folium

    if not results or not any(rr.routes for rr in results.values()):
        st.info("Keine Touren berechnet.")
        return
    m = folium.Map(location=[depot.lat, depot.lon], zoom_start=14, tiles="OpenStreetMap")
    rings = kreis4_boundary() if district_rings is None else district_rings
    for ring in rings:
        folium.Polygon(ring, color="#444", weight=1, fill=False).add_to(m)
    if rings:
        m.fit_bounds([point for ring in rings for point in ring])
    folium.Marker([depot.lat, depot.lon], tooltip=f"Depot: {depot.name}",
                  icon=folium.Icon(color="darkblue", icon="warehouse", prefix="fa")).add_to(m)
    n = 0
    for label, rr in results.items():
        for route in rr.routes:
            n += 1
            color = TOUR_COLORS[(n - 1) % len(TOUR_COLORS)]
            points = [(depot.lat, depot.lon)] + [(rr.stops[k].lat, rr.stops[k].lon) for k in route.stops] \
                + [(depot.lat, depot.lon)]
            tip = f"Tour {n} · {fmt_h(route.start_h)}–{fmt_h(route.end_h)} · {route.km:.1f} km"
            for line, measured in road_network().geometry(points):
                source = "OSRM" if measured else "Näherung"
                folium.PolyLine(line, color=color, weight=4, opacity=0.85,
                                dash_array=None if measured else "7 5", tooltip=f"{tip} · {source}").add_to(m)
            for i, k in enumerate(route.stops, start=1):
                s = rr.stops[k]
                folium.Marker(
                    [s.lat, s.lon],
                    tooltip=f"Tour {n}, Stopp {i}: {s.name}<br>Ankunft {fmt_h(route.arrivals_h[i - 1])}"
                    if i <= len(route.arrivals_h) else f"Tour {n}, Stopp {i}: {s.name}",
                    icon=folium.DivIcon(html=f'<div style="background:{color};color:#fff;border-radius:50%;'
                                             f'width:20px;height:20px;text-align:center;font:bold 11px/20px '
                                             f'sans-serif">{i}</div>', icon_size=(20, 20), icon_anchor=(10, 10)),
                ).add_to(m)
        unserved = [rr.stops[k].name for k in rr.unserved]
        if unserved:
            st.warning(f"{label}: nicht bedient – {', '.join(unserved)}")
    st.caption(GEOMETRY_LEGEND)
    st_folium(m, height=520, use_container_width=True, returned_objects=[], key="dest_routes_map")
    df = pd.DataFrame(route_rows(results))
    st.dataframe(df, hide_index=True, width="stretch")
    st.caption(f"{n} Touren · {df['km'].sum():.1f} km · {df['h'].sum():.2f} h · CHF {df['CHF'].sum():.2f}")
