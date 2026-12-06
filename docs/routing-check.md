# Check: analytical tours vs. OR-Tools tours (model v1.6.1)

`PYTHONPATH=. python scripts/check_routing.py` prices both chains with OR-Tools tours (VRPTW, same customers,
windows, vehicles and cost rates) instead of the analytical formula. Hub handling, space and off-hours come from
the analytical model in both cases, as in the app's tours tab. The solver stops after 200 solutions, so the
result is reproducible.

| Scope | k fit (model 0.75) | Tours CST | Tours truck | CST CHF/EUP | Truck CHF/EUP | Margin |
|---|---:|---|---|---|---|---|
| District 4 | 0.774 | 21 → 21 | 11 → 7 | 51.59 → 49.68 | 137.33 → 99.52 | **85.74 → 49.85** |
| District 7 | 0.599 | 8 → 7 | 7 → 4 | 95.84 → 68.26 | 232.22 → 168.04 | **136.38 → 99.79** |
| All of Zürich | 0.786 | 131 → 139 | 76 → 47 | 55.71 → 62.50 | 165.01 → 105.69 | **109.30 → 43.19** |

All stops are served in every run.

## Reading

- **CST side:** the analytical model fits. k for the local tour length is close to 0.75 in District 4 and
  Zürich, and the cost per pallet differs by a few CHF.
- **Truck side:** the analytical model needs far more truck tours than OR-Tools, so it is 27–36 % more expensive.
  Two reasons, checked for District 4:
  - The analytical model plans every time window separately. OR-Tools lets one truck serve the early window
    and then continue into the morning window. Kept apart by window, OR-Tools still costs 107 CHF/EUP before
    the diesel correction, so this explains only part of the gap.
  - Within the early window (05:00–07:00, departure Härkingen 05:00) the analytical model sends 6 trucks;
    OR-Tools manages with 4.
- **Consequence:** Margin depends on how well today's trucks are planned. The analytical figure describes a
  carrier that plans by window and shipper. Against fully optimised truck tours, Margin is about 50 CHF/EUP in
  District 4 and 43 CHF/EUP for all of Zürich.

The model and its default results are unchanged. Whether to report a range or recalibrate the truck model is a
team decision.

## Other checks in this round

- **Rickenbach vs. Härkingen:** Rickenbach is closer to Zürich as the crow flies, but the road from Rickenbach
  is 72.8 km instead of 69.7 km (no direct motorway access). The truck is therefore more expensive and Margin
  higher. Not an error.
- **Retail map:** CartoDB tiles now require an API key; the map in the Grossverteiler tab uses OpenStreetMap
  tiles like the other tabs.
- **Website export:** `scripts/export_web.py` now stops OR-Tools after 200 solutions, so two runs give an
  identical `results.json`.
