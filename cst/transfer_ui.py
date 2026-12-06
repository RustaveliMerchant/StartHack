"""Transfer costs, trip status and map overlays for the Streamlit app."""

from html import escape

import folium
import streamlit as st
from folium.plugins import PolyLineTextPath

from .demand import WINDOW_LABELS
from .model import ScenarioResult, fmt_h, window_bounds
from .roadnet import road_network
from .routing import RoutingResult
from .transfers import Transfer


def render_transfer_costs(scenario: ScenarioResult) -> None:
    costs = scenario.transfer_costs
    if costs is None:
        return
    st.subheader("Zusatzkosten der Warenweitergabe")
    delta = (costs.courier_cost - costs.hub_cost) / scenario.hub.eup_day
    st.metric("Einfluss auf Margin (CHF/EUP)", f"{delta:+.2f}")
    st.table([
        {"Alternative": label, "Zusatz-km/Tag": f"{km:.2f}", "Zusatz-h/Tag": f"{hours:.2f}",
         "Fahrt & Zeit CHF/Tag": f"{vehicle:.2f}", "Rücklaufumschlag CHF/Tag": f"{costs.hub_handling:.2f}",
         "CHF/EUP": f"{(vehicle + costs.hub_handling) / scenario.hub.eup_day:.2f}"}
        for label, km, hours, vehicle in (
            ("Hub-Touren", costs.hub_km, costs.hub_hours, costs.hub_driving),
            ("Separater Strassenkurier", costs.courier_km, costs.courier_hours, costs.courier_driving),
        )
    ])
    with st.expander("Formeln für Warenweitergabe"):
        st.markdown(
            "Die Näherung addiert pro Auftrag auf Hub-Touren die Strecke Abholung → Ziel. "
            "Der Strassenkurier fährt zusätzlich vom DH zur Abholung und vom Ziel zurück zum DH. "
            "Die Zusatzstunden setzen sich aus Fahrzeit und Service am Abhol- und Zielort zusammen. "
            "Rückläufe erhalten in beiden Varianten je EUP einen Umschlag zum Satz für ungekühlte Ware."
        )
        st.latex(r"C_{Transfer} = km cdot c_{km} + h cdot c_h cdot (1 + z_{off} cdot f_{off})"
                 r" + EUP_{Rücklauf} cdot c_{Umschlag}")
        st.latex(r"Delta \text{Margin} = rac{C_{Kurier} - C_{Hub,Transfer}}{EUP_{Hauptlauf}}")
        st.caption("Treibstoff- und Stauzuschläge richten sich nach der Kostenbasis. Zeitfenster, Kapazität "
                   "und Wartezeit prüft der Tourenplan für die Hub-Variante.")


def render_transfer_plan(transfers: list[Transfer], p: dict,
                         results: dict[str, RoutingResult] | None = None,
                         tour_map: folium.Map | None = None) -> None:
    if not transfers:
        return
    appointments = {}
    incompatible_windows = set()
    if results is not None:
        for label, result in results.items():
            incompatible_windows.update(result.incompatible_transfer_windows)
            visits = {}
            for i, route in enumerate(result.routes, 1):
                for position, node in enumerate(route.stops):
                    visits[node] = (i, route, position)
            for key, (pickup, delivery) in result.transfer_stops.items():
                if pickup in visits and delivery in visits:
                    i, route, start = visits[pickup]
                    _, _, end = visits[delivery]
                    appointments[key] = (f"{label} · Tour {i}", route.arrivals_h[start], route.arrivals_h[end],
                                         [(result.stops[k].lat, result.stops[k].lon)
                                          for k in route.stops[start:end + 1]])

    layer = folium.FeatureGroup(name="Warenweitergabe").add_to(tour_map) if tour_map is not None else None
    st.subheader("Warenweitergabe")
    served_count = "–" if results is None else str(len(appointments))
    st.metric("Transfers bedient", f"{served_count} / {len(transfers)}")
    if results is not None and len(appointments) < len(transfers):
        st.warning(f"{len(transfers) - len(appointments)} Transfers sind im Hub-Tourenplan offen.")

    rows = []
    for transfer in transfers:
        pickup, delivery = transfer.pickup, transfer.delivery
        kind = "Rücklauf zum DH" if transfer.returns_to_depot else "Geschäft → Geschäft"
        appointment = appointments.get(transfer.key)
        if appointment:
            tour, picked_h, delivered_h, points = appointment
            status, actual_times = "Bedient", f"{fmt_h(picked_h)} → {fmt_h(delivered_h)}"
        else:
            if results is None:
                status = "Offen (Touren berechnen)"
            elif transfer.key in incompatible_windows:
                status = "Nicht bedient (Zeitfenster unvereinbar)"
            else:
                status = "Nicht bedient"
            tour = actual_times = "–"
        row = {"Transfer": kind, "Abholung": pickup.name, "Ziel": delivery.name,
               "EUP": pickup.eup, "kg": round(pickup.kg, 1), "Status": status,
               "Tour": tour, "Abholung → Zustellung": actual_times}
        for label, stop in (("Abholfenster", pickup), ("Zustellfenster", delivery)):
            lo, hi = window_bounds(stop.window, p)
            row[label] = f"{WINDOW_LABELS[stop.window]} · {fmt_h(lo)}–{fmt_h(hi)}"
        rows.append(row)

        if layer is not None:
            color = "#7b3294" if transfer.returns_to_depot else "#008571"
            tooltip = escape(f"{pickup.name} → {delivery.name} · {status}")
            if appointment:
                for line, measured in road_network().geometry(points):
                    source = "OSRM" if measured else "Näherung"
                    path = folium.PolyLine(line, color=color, weight=5, opacity=0.8,
                                           dash_array=None if measured else "7 5",
                                           tooltip=f"{tooltip} · {source}").add_to(layer)
                    PolyLineTextPath(path, " ➜ ", repeat=True, offset=5,
                                     attributes={"fill": color, "font-size": "15"}).add_to(layer)
            else:
                color = "#666666"
            for label, stop, filled in (("Abholung", pickup, True), ("Zustellung", delivery, False)):
                folium.CircleMarker((stop.lat, stop.lon), radius=6 if filled else 8, color=color,
                                    fill=filled, fill_opacity=0.85, tooltip=f"{label} · {tooltip}").add_to(layer)
    if layer is not None:
        st.caption("Karte · Abholung gefüllt, Zustellung als Ring. Grün für Geschäft → Geschäft, "
                   "Violett für Rücklauf zum DH, Grau für offene Transfers.")
    st.dataframe(rows, hide_index=True, width="stretch")
