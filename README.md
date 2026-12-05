<div align="center">

# Cargo sous terrain · Last Mile Zürich

**How much may the tunnel cost and still beat the truck?**

START Hack 2026 · Prototype v1.6.1

<img src="docs/img/demo-race.gif" alt="Demo: truck vs. CST in District 4" width="800">

<sub>The District 4 race: at 05:24 the truck is still on the A1 motorway, while the CST vans are already leaving the distribution hub.</sub>

</div>

---

## Result

> **X max = truck cost − cost of the CST chain without the main haul.**
> This is how much the main haul may cost per pallet before CST becomes more expensive than the truck.

| | District 4 | District 7 | All of Zürich |
|---|---:|---:|---:|
| Truck today | CHF 137 | CHF 232 | CHF 165 |
| CST chain without main haul | CHF 52 | CHF 96 | CHF 56 |
| **X max per pallet** | **CHF 86** | **CHF 136** | **CHF 109** |
| Early window done (truck → CST) | 06:56 → 06:35 | 06:59 → 06:08 | – |
| CO₂e in city traffic per day | −1.6 t | −0.9 t | −12.9 t |

For all of Zürich this leaves a main-haul budget of **CHF 9.9 m per year** and removes **76 heavy-truck trips per day** from the city. Even with the major retailers added (2,797 pallets per day), the funicular runs at only **6 %** of its capacity.

## How it works

```mermaid
flowchart LR
    KH["Härkingen<br/>consolidation hub"] -- "Funicular · 70 km · 1.9 h<br/>no night driving ban" --> DH["Distribution hub<br/>District 4, Lagerstrasse"]
    DH -- "Electric vans<br/>bundled tours" --> K["Shops &<br/>restaurants"]
    KH -. "today: 18 t truck from 05:00" .-> K
```

1. **Demand:** Shops, restaurants and retail chain stores from OpenStreetMap, with pallets per day and delivery windows.
2. **Hub location:** We test 10 candidate sites in the 45–55 km ring and pick the cheapest one that delivers on time.
3. **Cost and time:** Driving time, handling, floor space and staff, priced with CST cost rates and including legal breaks.
4. **Tours:** Real road routes (OSRM), checked with OR-Tools.
5. **Validation:** A backtest on one week of Zürich traffic counts, plus sensitivity analysis and a hub simulation with disruptions.

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py          # app with 12 tabs
python -m pytest -q tests     # tests
python -m pitch.build_pitch   # pitch charts and key figures
```

The CST data lives locally in `data/` and is not part of the repo. The app reads it at runtime.

## The app

The app interface is in German.

| Tab | What it shows |
|---|---|
| 💰 Kosten & Hauptlauf | Cost per pallet, X max |
| 🗺️ Hub-Standort & Karte | Candidate sites, distance ring, map |
| 🚐 Touren | Tour planning with OR-Tools |
| 📈 Sensitivität | Tornado chart, break-even |
| 🕐 Betriebskonzept | Timeline, vehicles, staff |
| 🏭 Hub-Simulation | One operating day with disruptions |
| 💰 Zahlungsbereitschaft · 🧾 Zusatzerträge | Willingness to pay and extra revenue |
| 📊 Backtest Verkehr | One week of real traffic data |
| 🏬 Grossverteiler | Demand and optimal hubs for Coop, Migros, Aldi … |

## Data

| Source | Used for |
|---|---|
| CST data pack | Cost rates, funicular, rents, emissions |
| OpenStreetMap / OSRM | Customers, stores, road routes |
| City of Zürich (traffic department, statistics office) | Traffic counts, district boundaries, population |
| Swiss Federal Statistical Office / Agristat | Food consumption per person |

The tab **📋 Annahmen & Formeln** lists the source or derivation of every number.

## More

The linked docs are in German.

- [Pitch: charts and key figures](pitch/README.md)
- [Model and theory](docs/version-1.0.0.md) · [Changelog v1.6.1](docs/version-1.6.1.md)
- [Retail chains](docs/v1.6-grossverteiler.md) · [Traffic backtest](docs/v1.5-verkehrs-backtest.md) · [Hub simulation](docs/v1.1-hub-simulation.md)

<sub>The CST data is for this hackathon only and will be deleted after the event. Map data © OpenStreetMap contributors (ODbL).</sub>
