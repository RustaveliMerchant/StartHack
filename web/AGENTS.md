<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.

## What Lovable manages

Rules outside this block are the project's own. Change the pieces below in
Lovable, not by hand. With the [Lovable MCP](https://mcp.lovable.dev)
connected, `send_message` asks Lovable to do it; otherwise ask the user to
use the editor.

- **Database.** Do not add or edit `supabase/migrations/` or `drizzle/`.
  Ask Lovable to change the schema.
- **Generated files.** Do not edit a file whose header says it is automatically
  generated.
- **AI gateway.** Keep model calls on Lovable's gateway, and keep
  `LOVABLE_API_KEY` out of browser code.
- **Connectors.** Lovable provides native connectors. `list_connectors` shows
  which are enabled; `add_connector` only returns the dashboard link. When a
  connector is enabled, calls go through the connector gateway and need
  `LOVABLE_API_KEY`. When Lovable does not provide one, users can bring their
  own key and store it in Secrets.
- **Secrets.** Lovable manages them. Do not put secret values in the repo.
<!-- LOVABLE:END -->

## Race demo
- Simulation lives in src/lib/sim.ts as a pure function of sim time and prepared case data; UI only advances the clock. Why: pause/speed/restart stay trivial and testable.
- Keep src/data/cases.json byte-identical to the supplied source; derive case coordinates, timings and financial values from it, with precomputed route lengths and nearest-point delivery thresholds. Why: both cases use one authoritative data source.
- Remount the race on case selection and chain the arrival camera through moveend. Why: state resets atomically and the delivery framing follows the hub zoom without timer races.
- Map is browser-only (src/components/RaceMap.tsx), lazy-loaded behind ClientOnly. Why: leaflet touches window at import.
- Basemap is OpenFreeMap positron via maplibre-gl-leaflet, not CARTO. Why: CARTO tiles need an API key since Sept 2026.
- Overview at / and race demo at /demo; shared top bar lives in __root.tsx. Why: demo component stays untouched.
- Analysis pages read every figure from src/data/results.json (byte-identical to upload) via src/lib/results.ts; scope lives in ?gebiet. Why: one data source, shareable views.
- Shared page pieces (Page, Section, KpiRow, Footer) live in src/components/site/ui.tsx; Hub map is browser-only like RaceMap. Why: consistent calm layout.
- Route maps (ToursMap, PlannerMap) share src/components/mapBase.ts; planner ordering lives in src/lib/routing.ts (pure, tested), OSRM called client-side with straight-line fallback. Why: no backend, one tile setup.

## Shared area and route playback
- Root route owns validated area search state; navigation preserves it and storage is read only after hydration. Why: one consistent area across tabs without SSR mismatches.
- Keep results.json byte-identical; generate results-summary.json by omitting only scope tours after each replacement; only the code-split route planner imports the full source via lib/tours.ts. Why: analysis pages do not download large tour paths.
- Tour timing and custom playback use pure distance/anchor helpers in lib/tourSimulation.ts; animation clocks use refs and maps update canvas layers through requestAnimationFrame. Why: city-wide playback avoids React renders per frame.

## Interactive analysis
- Keep pricing selection, lever lookup, annual budgets, and schedule activity in pure lib/analysis.ts helpers with tests; controls derive values from the summary data. Why: comparisons stay consistent across charts and readouts without changing source figures.
- Load district maps behind ClientOnly/React.lazy and share selections with their page through callbacks; count-up effects respect reduced motion. Why: maps remain SSR-safe and linked controls remain accessible.

## English presentation
- Translate source-data labels and simulation statuses through the presentation-only lib/english.ts lookup; keep source JSON and internal simulation values unchanged. Why: language changes must not alter case data, timing or playback rules.
- Truck tour geometry comes from generated src/data/road-paths.json (scripts/road-paths.py, OSRM), merged in lib/tours.ts. Why: source paths are too coarse to follow roads; results.json stays byte-identical.
