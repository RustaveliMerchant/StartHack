# Website source (snapshot from Lovable)

Source code of the published site **https://cst-last-mile-zurich.lovable.app**.

- Snapshot date: 2026-12-06, copied file by file from the Lovable project
  (`fb2bedbb-6c1c-4c70-8505-0ebde1df4fa6`). Lovable stays the editing tool; this
  folder is a read-only copy and does **not** sync back.
- Stack: TanStack Start, React 19, Tailwind v4, recharts, Leaflet + MapLibre (OpenFreeMap tiles).

## Run locally

```sh
cd web
npm install        # or: bun install
npm run dev
npx vitest run     # tests
```

## Data

| File | Source |
| --- | --- |
| `src/data/results.json` | `scripts/export_web.py` (repo root), model v1.6.1 export as uploaded to Lovable |
| `src/data/results-summary.json` | same without `scopes.*.tours` |
| `src/data/road-paths.json` | `web/scripts/road-paths.py` (OSRM geometry for truck tours) |
| `src/data/cases.json` | demo race cases (District 4 and 7) |

All files contain model results only, no CST raw data. If you regenerate
`results.json`, regenerate `road-paths.json` as well (tour order must match).

## Not copied

- 45 unused shadcn components in `src/components/ui/` (only `button.tsx` is imported)
- `bun.lock` (regenerated on install), `public/favicon.ico` (binary), `.lovable/project.json`
