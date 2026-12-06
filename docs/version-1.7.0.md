# Version 1.7.0 – Pitch materials, website export, route validation and Margin

Based on `prototype/v1.6.1` (main, e506e9c). The calculations, default settings and key figures carry over from v1.6.1.

## Terminology

| Previous term | New term | Where |
|---|---|---|
| X max | **Margin** | App, charts, documents and tests. The code still uses `x_max` |

Margin is the maximum funicular main-haul cost per pallet at which CST remains competitive with direct trucking. It equals the road cost minus the CST cost before the main haul.

## New in this version

| Feature | Script | Output |
|---|---|---|
| District 4 operating plan (Gantt chart) | `scripts/chart_betriebskonzept.py` | `docs/img/betriebskonzept_kreis4.png` |
| City-centre and suburban hub comparison | `scripts/chart_hublage.py [zuerich\|4\|7]` | `docs/img/hublage_*.png` |
| Break-even under four conditions | `scripts/chart_breakeven.py` | `docs/img/breakeven_kreis4.png` |
| Load carriers | `scripts/chart_ladungstraeger.py` | `docs/img/ladungstraeger_kreis4.png` |
| Fresh food and food-service scenario | `scripts/chart_szenario.py` | `docs/img/szenario_kreis4.png` |
| Benefits for the city | `scripts/chart_nutzen.py` | `docs/img/nutzen_stadt.png` |
| Pitch Q&A | – | `docs/pitch-qa.md` |
| Website export | `scripts/export_web.py` | `data/web/results.json` (local output) |
| Analytical model and OR-Tools comparison | `scripts/check_routing.py` | `docs/routing-check.md` |

Run the scripts with `PYTHONPATH=. python scripts/<name>.py`.

## Code changes

- In `cst/routing.py`, `solve_vrptw` and `solve_hub_routes` accept an optional `solution_limit`. When set, the solver stops after a fixed number of solutions and produces the same routes for the same input. Otherwise it uses the previous stopping behaviour.
- In `cst/retail_ui.py`, the Retail Chains map uses OpenStreetMap tiles because CartoDB now requires an API key.

## Route validation results

Optimising routes for both chains with OR-Tools yielded the following results.

| Area | Analytical Margin | OR-Tools Margin |
|---|---:|---:|
| District 4 | 85.74 | 49.85 |
| District 7 | 136.38 | 99.79 |
| All of Zürich | 109.30 | 43.19 |

The CST estimates agree closely, with k ≈ 0.77–0.79 compared with 0.75 in the formula. The analytical model plans each delivery window separately and therefore estimates considerably more truck routes. Margin depends on how efficiently trucks are scheduled today. The website shows both estimates as a range using the existing model. See `docs/routing-check.md` for details.

## Tests

- `pytest` reported 196 passing tests for this release.
