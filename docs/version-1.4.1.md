# CST Letzte Meile · Prototyp v1.4.1

Patch-Release auf Basis von [version-1.4.0.md](version-1.4.0.md). Neu ist der Branch `feat/zurich-districts-hub-routing` (Commit `925f3b4`).

## Neu

- **Liefergebiet wählbar:** In der Sidebar lassen sich einzelne Kreise (1–12) oder «Ganz Zürich» wählen. Standard bleibt Kreis 4. Die Grenzen der Stadtkreise und die Kunden-POIs für die ganze Stadt liegen als OSM-Cache in `cst/assets/zurich_districts.json` und `cst/assets/zurich_pois.json` (ODbL).
- **Hubplanung über Routen:** Die Kandidaten für den Distributionshub werden mit Strassenrouten zum gewählten Gebiet bewertet (`cst/location.py`, `cst/roadnet.py`).

## Kennzahlen (Härkingen, Vollkosten, Standardregler)

| Liefergebiet | Strasse CHF/EUP | Hub CHF/EUP | Margin CHF/EUP |
|---|---:|---:|---:|
| Kreis 4 (Standard) | 148,75 | 52,49 | 96,26 |
| Kreise 3 + 5 | 170,25 | 55,85 | 114,39 |
| Ganz Zürich | 181,19 | 57,13 | 124,06 |

## Prüfung

- 144 Tests bestehen. Der Branch bringt keine eigenen Tests mit.
- Streamlit-AppTest ohne Exception für drei Fälle: Kreis 4, Kreise 3 + 5 und ganz Zürich.

## Bekannte Grenzen

- **Rechenzeit:** Kreis 4 rechnet in unter 1 s. Kreise 3 + 5 brauchen rund 46 s, ganz Zürich rund 214 s pro Rechenlauf (AppTest im Codespace). Für die Live-Demo vor der Jury ist das zu langsam. Nötig sind Caching bzw. ein vorberechneter Stadt-Cache oder eine Berechnung pro Kreis.
- Für das Liefergebiet fehlen noch eigene Tests: Kreiswahl, ganze Stadt, Flächen und POI-Filter.
