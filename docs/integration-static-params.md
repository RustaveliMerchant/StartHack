# Feste CST-Werte in `app.py` einbinden

1. `split_params`, `static_values` und `render_static_table` aus `cst.static_params` importieren.
2. Nach `PARAMS = build_params(CST)` mit `_, adjustable = split_params(PARAMS)` die einstellbaren Parameter auswählen.
3. Die Sidebar-Widgets je Gruppe nur aus `adjustable.values()` erzeugen.
4. Den Reset-Button und `st.rerun()` beibehalten. Beim Reset die Standardwerte aus `adjustable.items()` setzen.
5. Unter `with st.sidebar.expander("📌 Feste CST-Werte"):` die Funktion `render_static_table(PARAMS, CST)` aufrufen.
6. Vor der ersten Modellberechnung `p.update(static_values(PARAMS, CST))` ausführen.
7. `handling_level` und `rent_level` bei 0–100 % belassen. Das Modell interpoliert damit zwischen den Excel-Grenzen.
