# Version 1.7.0 – Pitch-Material, Website-Export, Touren-Prüfung, «Margin»

Basis: `prototype/v1.6.1` (main, e506e9c). Die Rechenlogik und alle Startwerte sind unverändert, die Kennzahlen
entsprechen v1.6.1.

## Begriff

| Vorher | Neu | Wo |
|---|---|---|
| X max | **Margin** | App, Charts, Dokumente, Tests (`x_max` bleibt als Name im Code) |

Margin = so viel darf der Hauptlauf im Funicular pro Palette höchstens kosten, damit die CST-Kette nicht teurer
ist als der direkte LKW: `Margin = c_Strasse − c_Hub ohne Hauptlauf`.

## Neu

| Was | Datei | Ausgabe |
|---|---|---|
| Betriebskonzept Kreis 4 (Gantt) | `scripts/chart_betriebskonzept.py` | `docs/img/betriebskonzept_kreis4.png` |
| Hub in der Stadt vs. Stadtrand | `scripts/chart_hublage.py [zuerich\|4\|7]` | `docs/img/hublage_*.png` |
| Break-even (4 Bedingungen) | `scripts/chart_breakeven.py` | `docs/img/breakeven_kreis4.png` |
| Ladungsträger | `scripts/chart_ladungstraeger.py` | `docs/img/ladungstraeger_kreis4.png` |
| Szenario Frische + Gastro | `scripts/chart_szenario.py` | `docs/img/szenario_kreis4.png` |
| Nutzen für die Stadt | `scripts/chart_nutzen.py` | `docs/img/nutzen_stadt.png` |
| Q&A für die Fragerunde | – | `docs/pitch-qa.md` |
| Export für die Website | `scripts/export_web.py` | `data/web/results.json` (nicht im Repo) |
| Prüfung Analytik vs. OR-Tools | `scripts/check_routing.py` | `docs/routing-check.md` |

Alle Skripte: `PYTHONPATH=. python scripts/<name>.py`.

## Änderungen im Code

- `cst/routing.py`: `solve_vrptw` und `solve_hub_routes` nehmen optional `solution_limit`. Der Solver stoppt dann
  nach einer festen Zahl Lösungen; gleiche Eingabe gibt gleiche Touren. Ohne Angabe verhält er sich wie bisher.
- `cst/retail_ui.py`: Karte im Tab «Grossverteiler» mit OpenStreetMap-Kacheln (CartoDB verlangt jetzt einen API-Key).

## Befund aus der Touren-Prüfung

Mit optimierten OR-Tools-Touren in beiden Ketten statt der Formel:

| | Margin Formel | Margin OR-Tools |
|---|---:|---:|
| Kreis 4 | 85.74 | 49.85 |
| Kreis 7 | 136.38 | 99.79 |
| Ganz Zürich | 109.30 | 43.19 |

Die CST-Seite stimmt (k ≈ 0.77–0.79 statt 0.75). Die Formel braucht auf der LKW-Seite deutlich mehr Touren, weil
sie jedes Zeitfenster getrennt plant. Die Margin hängt also davon ab, wie gut die LKW heute planen. Details:
`docs/routing-check.md`. Das Modell ist nicht angepasst; die Website zeigt beide Werte als Spanne.

## Tests

- `pytest`: 196 bestanden.
