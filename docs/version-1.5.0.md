# Version 1.5.0 – Bündelung, Zusatzerträge, Verkehrs-Backtest

Basis: `prototype/v1.4.1`. Zusammengeführt: `feat/better-bundling`, `feat/revenue-streams`, `feat/traffic-backtest` (PR #7).

## Neue Funktionen

| Feature | Inhalt | Doku |
|---|---|---|
| Bessere Bündelung | Liefergruppen nach Temperaturzone (`delivery_groups`), Kühlmodi `legacy` / `separate` / `chamber` / `boxes`, faire Kostenzuordnung bei gepoolten Touren | `docs/v1.5-buendelung.md` |
| Zusatzerträge | Tab «🧾 Zusatzerträge»: weitere Ertragsquellen pro EUP, Margin inkl. Zusatzerträgen (`x_max_with_extras`) | `docs/v1.5-zusatzertraege.md` |
| Verkehrs-Backtest | Tab «📊 Backtest Verkehr»: Stundenwerte der Woche 28.11.–04.12.2026 (Stadt Zürich DAV, CC0), BPR-Stauzuschlag F = 1 + 0.15·(V/C)⁴, C = 4000 Fz/h Autobahn bzw. 900 Fz/h Stadt | `docs/v1.5-verkehrs-backtest.md` |

## Integrationsfix

Bei der Zusammenführung fiel auf: `evaluate()` ignorierte den Kühlmodus, wenn Sendungen von aussen übergeben wurden (App und Backtest tun das immer). Der Anteil gekühlter Ware wird jetzt auch auf übergebene Sendungen angewendet. Ein Regressionstest (`test_cooling_mode_applies_to_supplied_shipments`) sichert das ab.

## Kennzahlen (Standardszenario Kreis 4, CHF/EUP)

| | v1.4.1 | v1.5.0 |
|---|---:|---:|
| Strasse | 148.75 | 137.33 |
| Hub | 52.49 | 51.27 |
| Margin | 96.26 | 86.06 |
| Margin inkl. Zahlungsbereitschaft | – | 92.15 |

Margin sinkt, weil die neue Bündelung auch die Strassenkette fairer (gepoolt) rechnet: der Direkt-LKW wird günstiger, der Vorsprung des Hubs kleiner.

## Backtest (Woche 28.11.–04.12.2026)

| Kühlmodus | vergleichbare Fälle | Ø Zeitersparnis Hub | CHF/EUP | Margin P10 / P50 / P90 |
|---|---:|---:|---:|---|
| legacy | 20 | 11.4 min | 119.69 | 89.19 / 89.74 / 208.69 |
| chamber | 20 | 11.4 min | 117.18 | – |

## Tests

- `pytest`: 182 bestanden (mit lokalen CST-Daten)
- Streamlit-AppTest: 11 Tabs, keine Exceptions

## Grenzen

- BPR-Parameter nicht kalibriert; A1L Schwamendingen dient als Proxy für die A1.
- Nur ein Teil der Backtest-Läufe ist für beide Ketten lieferbar (Zeitfenster).
- «Ganz Zürich» braucht weiterhin ~214 s pro Lauf.
