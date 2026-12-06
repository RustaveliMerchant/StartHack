# Version 1.6.0 – Grossverteiler und Pitch

Basis: `prototype/v1.5.1`. Zusammengeführt: `feat/retail-hubs`, `feat/pitch`.

## Neu

| Feature | Inhalt | Doku |
|---|---|---|
| Grossverteiler | Tab «🏬 Grossverteiler»: 243 Filialen (OSM), Tagesbedarf top-down, günstigste Kombination von Distributionshubs (1–4 Standorte, Fixkosten je Standort, optionale Flächengrenze) | `docs/v1.6-grossverteiler.md` |
| Pitch | Ordner `pitch/`: alle Grafiken, Kennzahlen und Begründungen aus dem Modell, neu mit den Grafiken 12 und 13 zu den Grossverteilern | `pitch/README.md` |

## Kennzahlen Grossverteiler (Standard, KH Härkingen, ganz Zürich)

| | Wert |
|---|---:|
| Filialen | 243 |
| Bedarf | 2'797 EUP/Liefertag (× 8 gegenüber 348 EUP Kleinkunden) |
| Strasse | 47.95 CHF/EUP |
| CST-Kette ohne Hauptlauf | 25.57 CHF/EUP |
| Margin | 22.37 CHF/EUP |
| Beste Lösung | 1 Hub Kreis 4 Lagerstrasse (~10'700 m², 169 E-LKW) |

## Grafiken neu erzeugen

```
pip install -r pitch/requirements.txt
python -m pitch.build_pitch
```

## Tests

- `pytest`: 195 bestanden
- Streamlit-AppTest: 12 Tabs, keine Exceptions
