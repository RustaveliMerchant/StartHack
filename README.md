# StartHack 2026 – CST Letzte Meile

Prototyp **v1.0.1** für den Cargo-sous-terrain-Case: Kostenmodell (TCO pro Palette, Hub-Kette vs. direkter LKW, max. zulässige Hauptlaufkosten), Routenoptimierung mit OR-Tools und Optimierung der Distributionshub-Standorte für Kreis 4 Zürich.

```bash
pip install -r requirements.txt
streamlit run app.py
python -m pytest -q tests
```

Änderungen, Formeln und Ergebnisse stehen in [Version 1.0.1](docs/version-1.0.1.md). Die ursprüngliche Theorie steht in [Version 1.0.0](docs/version-1.0.0.md).

CST-Daten werden zur Laufzeit aus der lokalen Excel-Datei gelesen (siehe `cst/cst_data.py`). Die CST-Dateien nur für den Hack verwenden und nach dem Event löschen.
