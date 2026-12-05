# Einbindung in app.py

1. Importiere `DRIVER_PARAMS, drivers_from_routes` aus `cst.drivers` und `compare, render_comparison_banner` aus `cst.baseline`.
2. Setze vor den Sidebar-Widgets `PARAMS = build_params(CST) | DRIVER_PARAMS`. Die Gruppe „Personal“ rendert Fahrtenlimit und Bezugsperiode automatisch.
3. Ergänze `preis = st.sidebar.number_input("Hauptlauf (CHF/EUP)", min_value=0.0, value=0.0, step=0.1)`.
4. Rufe direkt nach den Header-KPIs und vor `st.tabs(...)` zuerst `cmp = compare(R, p, preis)`, dann `render_comparison_banner(cmp)` auf. So bleibt der Vergleich in jedem Tab sichtbar.
5. Verwende im Personaltab `cmp.road.staff` und `cmp.hub.staff` für Fahrer, Fahrzeuge, bindende Grenze und Jahreslohnkosten.
6. Ergänze im Routing-Tab innerhalb von `for chain, results, ...` die Vergleichstabelle mit `staff = drivers_from_routes(results, p)`, `staff.drivers`, `staff.binding` und `staff.cost_year` (CHF/Jahr). Bei Teilplänen beziehen sich diese Werte auf die geplanten Touren.
