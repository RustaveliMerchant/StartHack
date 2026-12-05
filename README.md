# StartHack 2026 – CST Letzte Meile

Prototyp **v1.4.0** für den Cargo-sous-terrain-Case: Kostenmodell (TCO pro Palette, Hub-Kette vs. direkter LKW, max. zulässige Hauptlaufkosten), Routenoptimierung mit OR-Tools und Optimierung der Distributionshub-Standorte für Kreis 4 Zürich. Die SimPy-Simulation untersucht einen Betriebstag am Hub und auf der letzten Meile mit verschiedenen Störfällen (Tab «🏭 Hub-Simulation»).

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

CST-Daten werden zur Laufzeit aus der lokalen Excel-Datei gelesen (siehe `cst/cst_data.py`). Die CST-Dateien nur für den Hack verwenden und nach dem Event löschen.

**Neu in v1.1.0:** CST-Datenwerte sind fix statt einstellbar (`cst/static_params.py`), Destinationen lassen sich auf der Karte auswählen und routen (`cst/destinations.py`), Fahrerbedarf mit Fahrtenlimit (`cst/drivers.py`) und ein ständig sichtbarer Vergleich mit dem direkten LKW (`cst/baseline.py`). Integrationsnotizen: `docs/integration-*.md`.
