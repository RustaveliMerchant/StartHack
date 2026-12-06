# Version 1.6.1 – CO₂-Faktor LKW und Behälterzählung

Basis: `prototype/v1.6.0` (inkl. Pitch-Änderungen bis 18:52).

## Korrekturen

| Was | Vorher | Neu | Begründung |
|---|---|---|---|
| CO₂-Faktor LKW 18 t Diesel | 0.95 kg CO₂e/km (Platzhalter) | 1.191 kg CO₂e/km aus CST-Daten | Datenpaket Blatt 8 B16: mobitool v3.0, LKW 3,5–7,5 t Diesel. Für 18 t liefert das Paket keinen Wert pro Fahrzeug-km; ein schwererer LKW stösst pro km mehr aus, der Wert ist eine konservative Untergrenze. Kein Wert mehr im Code. |
| CST-Behälter | Paletten als Bruchteile (EUP ÷ 1) | Physische Behälter | Paletten je Auftrag auf ganze Paletten gerundet; Restaurantaufträge als Rollcontainer (2 pro EUP, aufgerundet), 2 Rollcontainer teilen sich einen Behälter (Blatt 5). Wirkt auf «DH: CST-Behälter entladen» und die Auslastung des Funiculars. |

## Neue Kennzahlen (Startwerte)

| | v1.6.0 | v1.6.1 |
|---|---:|---:|
| Kreis 4: CST ohne Hauptlauf / Margin | 51.27 / 86.06 | 51.59 / 85.74 |
| Kreis 7: Margin | 136.63 | 136.38 |
| Ganz Zürich: Margin | 109.59 | 109.30 |
| Grossverteiler: Margin | 22.37 | 22.06 |
| CO₂ LKW Kreis 4 / ganz Zürich | 1'251 / 10'335 kg/Tag | 1'568 / 12'949 kg/Tag |
| Behälter pro Tag Kleinkunden + Grossverteiler | 3'145 (EUP) | 3'498 |
| Auslastung Funicular (60'000 Behälter/Tag) | 5.2 % | 5.8 % |
| Förderzeit pro Tag (1'800 Behälter/h) | 1.75 h | 1.94 h |

Die Pitch-Grafiken, `pitch/KENNZAHLEN.md` und `pitch/kennzahlen.json` sind mit `python -m pitch.build_pitch` neu erzeugt.

## Tests

- `pytest`: 196 bestanden (neu: Behälterzählung)
