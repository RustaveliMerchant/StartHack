# StartHack 2026 – CST Letzte Meile

Prototyp **v1.5.0** für den Cargo-sous-terrain-Case: Kostenmodell (TCO pro Palette, Hub-Kette vs. direkter LKW, max. zulässige Hauptlaufkosten), Routenoptimierung mit OR-Tools und Optimierung der Distributionshub-Standorte für Kreis 4 Zürich. Die SimPy-Simulation untersucht einen Betriebstag am Hub und auf der letzten Meile mit verschiedenen Störfällen (Tab «🏭 Hub-Simulation»).

```bash
pip install -r requirements.txt
streamlit run app.py
python -m pytest -q tests
```

Machbarkeit, gemeinsame Zeitachse und Umschlagsätze: [docs/version-1.0.1.md](docs/version-1.0.1.md). Ursprüngliche Theorie: [docs/version-1.0.0.md](docs/version-1.0.0.md)

Hub-Simulation: [docs/v1.1-hub-simulation.md](docs/v1.1-hub-simulation.md)

Tourenvergleich, Solver-Zeitbudget und Daganzo-Kalibrierung: [docs/v1.1-routing.md](docs/v1.1-routing.md)

Strassendistanzen und -geometrien mit OSRM, Offline-Cache und Umwegfaktoren: [docs/v1.2-real-roads.md](docs/v1.2-real-roads.md)

Matrix der Zahlungsbereitschaft je Kundensegment (Tab «💰 Zahlungsbereitschaft»): [docs/v1.3-zahlungsbereitschaft.md](docs/v1.3-zahlungsbereitschaft.md)

Zusatzerträge (Retouren, Leergut, Hubflächen, Gemeindedienste) und X max inkl. Mehrerlös und Zusatzerträgen (Tab «🧾 Zusatzerträge»): [docs/v1.5-zusatzertraege.md](docs/v1.5-zusatzertraege.md)

CST-Daten werden zur Laufzeit aus der lokalen Excel-Datei gelesen (siehe `cst/cst_data.py`). Die CST-Dateien nur für den Hack verwenden und nach dem Event löschen.

**Neu in v1.1.0:** CST-Datenwerte sind fix statt einstellbar (`cst/static_params.py`), Destinationen lassen sich auf der Karte auswählen und routen (`cst/destinations.py`), Fahrerbedarf mit Fahrtenlimit (`cst/drivers.py`) und ein ständig sichtbarer Vergleich mit dem direkten LKW (`cst/baseline.py`). Integrationsnotizen: `docs/integration-*.md`.

### Liefergebiet und Distributionshub

Unter **Liefergebiet** einen oder mehrere Stadtkreise wählen oder mit **Ganz Zürich**
alle zwölf einbeziehen. Die Kreisgrenzen stammen von der [Stadt Zürich](https://www.stadt-zuerich.ch/geodaten/download/Stadtkreise)
und für Kreis 4 aus dem ursprünglichen OSM-Datensatz des Prototyps. Die Kundenstandorte
stammen von [OpenStreetMap-Mitwirkenden](https://www.openstreetmap.org/copyright) (ODbL).

Unter **Distributionshub** einen Standort festlegen und im Tab **Touren (OR-Tools)**
die Lieferungen ab diesem Depot planen. Bei **Aus bestehender Route** eine GeoJSON-Datei
mit einer WGS84-LineString hochladen. Die App wählt einen lieferfähigen Hub mit möglichst
kurzer Anfahrt zum Start und Rückfahrt ab dem Ende. Sie schätzt die beiden Strecken
mit Luftlinie und Umwegfaktor und berücksichtigt den Distanzring, wenn er aktiv ist.
Die Karte zeigt die hochgeladene Route mit ihrer schematischen Hub-Anbindung.

### Verkehrs-Backtest

Der Tab **📊 Backtest Verkehr** vergleicht LKW und CST über eine Woche Zürcher
Verkehrszählungen. Der Snapshot ist für die Offline-Demo enthalten. Datenabdeckung,
Ergebnisse und Aktualisierung sind in der [Verkehrs-Backtest-Dokumentation](docs/v1.5-verkehrs-backtest.md) beschrieben.
