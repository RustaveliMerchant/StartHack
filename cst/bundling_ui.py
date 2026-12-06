"""Bundling comparison for the sensitivity tab."""

import pandas as pd
import streamlit as st

from .bundling import COOLING_LABELS, compare_stages, result_row
from .chains import hub_view
from .cooling import Cooling, with_chilled_share
from .model import evaluate, vehicle_spec
from .params import bundling_params
from .routing import shipment_groups, solve_vrptw


def render_bundling_section(p, cst, ch, dh):
    st.subheader("Bündelungseffekt")
    settings = bundling_params()
    left, middle, right = st.columns(3)
    count = left.slider("Versender bis", 1, 8, 5, key="bundling_count")
    added = middle.slider("Zusatzvolumen je Versender (% von A)", 10, 200, 100,
                          key="bundling_added")
    pool = settings["road_pooling"]
    pooled = right.checkbox(pool.label, value=p.get(pool.key, pool.default), help=pool.note, key="bundling_pool")
    window = settings["harmonized_share"]
    harmonized = st.slider(window.label, 0, 100, p.get(window.key, window.default), 5, help=window.note,
                           key="bundling_window")
    st.caption("A übernimmt die gesamte Ausgangsnachfrage. Jeder weitere Versender fügt "
               "Volumen an denselben Adressen hinzu. Die Stufenrechnung nutzt das Hub-Pooling.")

    q = dict(p, bundling=True, road_pooling=pooled, harmonized_share=harmonized)
    stages = compare_stages(q, cst, ch, dh, count, added)
    rows = [{"Versender": n, **result_row(result)} for n, result in enumerate(stages, 1)]
    data = pd.DataFrame(rows).set_index("Versender")
    cost_cols = ["Strasse CHF/EUP", "Hub CHF/EUP", "Margin"]
    st.line_chart(data[cost_cols].astype(float), x_label="Versender", y_label="CHF/EUP")
    st.dataframe(data.round(2), width="stretch")
    if any(result.x_max is None for result in stages):
        st.caption("Fehlende Kostenwerte kennzeichnen ein nicht lieferfähiges Szenario.")

    st.markdown("**Zeitfenster-Harmonisierung**")
    # At zero consent, show the full-adoption scenario as a reference.
    comparison_share = harmonized or 100
    reference_q = dict(q, harmonized_share=0)
    reference = evaluate(reference_q, cst, ch, dh)
    comparison = evaluate(dict(q, harmonized_share=comparison_share), cst, ch, dh)
    st.caption("A und B im Ausgangsszenario. Zustimmende Adressen wechseln ins Morgenfenster.")
    st.dataframe(pd.DataFrame([
        {"Gemeinsames Fenster": "0 %", **result_row(reference)},
        {"Gemeinsames Fenster": f"{comparison_share} %", **result_row(comparison)},
    ]).round(2), hide_index=True, width="stretch")

    st.markdown("**Kühloptionen**")
    with st.expander("Annahmen zu Fahrzeugen und Behältern"):
        columns = dict(zip(("road", "cst"), st.columns(2)))
        for prefix, column in columns.items():
            column.markdown("**Strasse**" if prefix == "road" else "**CST-Kette**")
            for key, prm in settings.items():
                if key.startswith(prefix + "_") and prm.kind == "slider":
                    q[key] = column.slider(f"{prm.label} ({prm.unit})", prm.min, prm.max,
                                           p.get(key, prm.default), prm.step, key=f"bundling_{key}",
                                           help=f"{prm.source} · {prm.note}")
    cold_demand = with_chilled_share(stages[-1].ships, q["chilled_share"])
    options = []
    for mode, label in COOLING_LABELS.items():
        cooling_q = dict(q, harmonized_share=0, road_cooling_mode=mode, cst_cooling_mode=mode)
        result = evaluate(cooling_q, cst, ch, dh, cold_demand)
        options.append({"Kühloption": label, **result_row(result)})
    st.dataframe(pd.DataFrame(options).round(2), hide_index=True, width="stretch")
    st.caption(f"Kühloptionen für {count} Versender. OR-Tools prüft die CST-Touren mit den gewählten Kapazitäten.")

    mode = st.selectbox("Kühloption für OR-Tools", list(COOLING_LABELS),
                        format_func=COOLING_LABELS.__getitem__, key="bundling_routing_mode")
    if st.button("CST-Kühltouren berechnen", key="bundling_solve") and cold_demand:
        view = hub_view(dict(q, cst_cooling_mode=mode))
        stops = shipment_groups(cold_demand, bundled=True)["gebündelt"]
        result = solve_vrptw(
            (dh.lat, dh.lon), stops, vehicle_spec(view["lm_vehicle"], view), view,
            depot_detour=view["city_detour"], depot_speed=None,
            earliest_dep=stages[-1].hub.extra["earliest_load_h"], load_h=view["load_time_lm"],
            cooling=Cooling.from_chain(view, "cst"), time_limit_s=5,
        )
        st.write(f"{len(result.routes)} Touren · {len(result.unserved)} offene Stopps · {result.status}")
        if not result.unserved:
            st.write(f"Letzte Meile laut Routenplan: {result.cost / stages[-1].hub.eup_day:.2f} CHF/EUP")
