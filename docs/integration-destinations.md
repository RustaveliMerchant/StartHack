# Integration: Destinationen auswählen (`cst/destinations.py`)

1. Import in app.py: `from cst.destinations import filter_shipments, render_destination_picker, render_selected_routes, solve_selected`.
2. Neuen Tab `"📍 Destinationen"` an `st.tabs([...])` anhängen; darin `sel = render_destination_picker(ships)` (Zustand in `st.session_state["dest"]`, leer = alle Kunden).
3. Darunter Flotte wie in TAB 3 (`hub_fleet`) und Button „▶ Route für Auswahl berechnen“ → `res = solve_selected(p, dh, filter_shipments(ships, sel), hub_fleet, tlimit, solve=cached_vrptw)`; Ergebnis in `st.session_state` ablegen und mit `render_selected_routes(dh, res)` anzeigen.
4. Optional Toggle „Nur Auswahl rechnen“ in der Sidebar: direkt nach `ships = build_shipments(p)` → `ships = filter_shipments(ships, st.session_state.get("dest"))`, dann rechnen Kosten, Hub-Standort und TAB 3 nur mit der Auswahl.
   Achtung: Der Picker braucht dafür die *ungefilterte* Liste (`all_ships`), sonst verschwinden abgewählte Kunden von der Karte.
5. Map-Keys `dest_map_<n>` und `dest_routes_map` sind reserviert; Kartenklick schaltet Kunden um (Toleranz 40 m).
