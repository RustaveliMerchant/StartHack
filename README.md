<div align="center">

# 🚇 Cargo sous terrain · Last Mile Zürich

### How much may the tunnel cost and still beat the truck?

![START Hack 2026](https://img.shields.io/badge/START_Hack-2026-ff5a1f?style=for-the-badge)
![Prototype](https://img.shields.io/badge/prototype-v1.7.0-1f6feb?style=for-the-badge)
![Python](https://img.shields.io/badge/python-3.12%2B-3776ab?style=for-the-badge&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/streamlit-app-ff4b4b?style=for-the-badge&logo=streamlit&logoColor=white)
![OR-Tools](https://img.shields.io/badge/OR--Tools-routing-34a853?style=for-the-badge&logo=google&logoColor=white)

<img src="docs/img/demo-race.gif" alt="Demo: truck vs. CST in District 4" width="800">

<sub>🏁 <b>The District 4 race.</b> At 05:24 the truck is still on the A1 motorway, while the CST vans are already leaving the distribution hub.</sub>

<br>

| 💰 **CHF 109** | 📅 **CHF 9.9 m** | 🚛 **−76** | 🌱 **−12.9 t** |
|:---:|:---:|:---:|:---:|
| max. main-haul cost per pallet<br>(all of Zürich) | main-haul budget<br>per year | heavy-truck trips<br>per day | CO₂e per day<br>in city traffic |

</div>

---

## 🧭 Contents

[The problem](#-the-problem) · [Our idea](#-our-idea) · [Results](#-results) · [Key insights](#-key-insights) · [How the model works](#%EF%B8%8F-how-the-model-works) · [Run it](#-run-it) · [The app](#%EF%B8%8F-the-app) · [Data & assumptions](#-data--assumptions)

---

## 🚧 The problem

Cargo sous terrain (CST) will move goods underground from **Härkingen** to Zürich, around the clock. The tunnel itself is fast and clean, but the chain gains an extra step: at the city end, every pallet has to be **unloaded, sorted and loaded** onto a city vehicle again. Today's truck skips that step.

So the question for CST is not just *"Is the tunnel cheaper?"* but:

> [!IMPORTANT]
> **Can the last mile from the urban hub be organised so that the whole chain stays competitive per pallet, in cost and in time, with today's direct truck?**

There is one more problem: **CST does not know its own main-haul cost yet.** We cannot compare two finished prices, so we flip the question around.

## 💡 Our idea

We calculate the **maximum price the main haul may cost**, so that CST is still not more expensive than the truck:

<div align="center">

### Margin = 🚛 truck cost − 🚇 CST chain cost (without main haul)

</div>

If CST can run the tunnel for less than **Margin**, it wins. Every franc of Margin is room for the tunnel operator.

What makes CST faster and cheaper on the last mile:

- 🌙 **No night driving ban underground.** Trucks over 3.5 t may not drive in Switzerland between 22:00 and 05:00. The funicular runs at night, so the goods are already in the city when the early window opens.
- 📦 **Bundling.** Two wholesalers deliver the same streets with separate trucks today. At the hub, both share one tour.
- ⚡ **Small electric vans** start right in the city. They have no long approach, are not affected by the ban and produce no local emissions.

```mermaid
flowchart LR
    KH(["🏭 Härkingen<br/>consolidation hub"]):::hub
    DH(["📦 Distribution hub<br/>District 4, Lagerstrasse"]):::cst
    K(["🏪 Shops &<br/>🍽️ restaurants"]):::cust
    KH == "🚇 Funicular · 70 km · 1.9 h<br/>runs at night" ==> DH
    DH == "⚡ E-vans · bundled tours<br/>from 05:15" ==> K
    KH -. "🚛 18 t truck today<br/>not before 05:00" .-> K
    classDef hub fill:#334155,stroke:#0f172a,color:#fff
    classDef cst fill:#1f6feb,stroke:#0b3d91,color:#fff
    classDef cust fill:#16a34a,stroke:#14532d,color:#fff
```

## 📊 Results

<table>
<tr>
<th></th><th>🟦 District 4</th><th>🟪 District 7</th><th>🟩 All of Zürich</th>
</tr>
<tr><td>Pallets per day</td><td align="right">52.8</td><td align="right">15.6</td><td align="right">348</td></tr>
<tr><td>🚛 Truck today</td><td align="right">CHF 137</td><td align="right">CHF 232</td><td align="right">CHF 165</td></tr>
<tr><td>🚇 CST chain without main haul</td><td align="right">CHF 52</td><td align="right">CHF 96</td><td align="right">CHF 56</td></tr>
<tr><td><b>🎯 Margin per pallet</b></td><td align="right"><b>CHF 86</b></td><td align="right"><b>CHF 136</b></td><td align="right"><b>CHF 109</b></td></tr>
<tr><td>➕ with willingness to pay & extra revenue</td><td align="right">CHF 96</td><td align="right">CHF 148</td><td align="right">CHF 119</td></tr>
<tr><td>⏱️ Early window done (truck → CST)</td><td align="right">06:56 → 06:35</td><td align="right">06:59 → 06:08</td><td align="right">–</td></tr>
<tr><td>🌱 CO₂e saved per day</td><td align="right">1.6 t</td><td align="right">0.9 t</td><td align="right">12.9 t</td></tr>
</table>

### Where the margin comes from

The truck costs CHF 165 per pallet today. The CST chain spends most of its share on the last mile (CHF 40). Hub space, picking and unloading the containers cost little. What remains is **CHF 109** for the main haul, plus around CHF 10 from willingness to pay and extra revenue.

<img src="pitch/img/02_wasserfall_zuerich.png" alt="Waterfall: where the margin comes from" width="800">

### Every district works

Each of the 12 districts has a positive margin, from CHF 82 (District 5) to CHF 136 (District 7). Each district is calculated with its own best distribution hub.

<img src="pitch/img/06_kreise.png" alt="Margin per district" width="800">

### 🏬 New customer group: retail chains

Coop, Migros, Denner, Aldi, Lidl and others run **243 stores** in Zürich. They need about **2,797 pallets per delivery day**, eight times our small customers. Full trucks are already efficient for them, so the margin is smaller (**CHF 22 per pallet**). The volume is large, though: about **CHF 62,000 per day** for the main haul. One central hub is enough. More hubs only pay off when floor space is limited.

<img src="pitch/img/13_grossverteiler_hubs.png" alt="Retail chains: optimal distribution hubs" width="800">

> [!NOTE]
> Even with small customers and retail chains together (≈ 3,500 containers per day), the funicular uses only **about 6 %** of its capacity of 60,000 containers per day. There is plenty of room to grow.

## 🔑 Key insights

| | Insight |
|---|---|
| ⏰ | **Time beats cost.** The night driving ban is CST's biggest advantage. The goods are in the city before the truck is even allowed to leave. |
| 🚗 | **The road decides.** Congestion and truck speed on the approach move the margin the most. Every traffic jam on the A1 makes CST more attractive. |
| 📦 | **Bundling is the biggest lever and the biggest risk.** Today every wholesaler sends its own truck, and CST lets them share one tour. If they bundled on the road as well, the margin would fall to about a quarter. CST is neutral infrastructure that makes bundling possible between competitors. |
| 🏙️ | **City policy matters.** Reserved loading zones, mobility pricing or more truck parking search raise the margin. Relaxing the night driving ban is the main risk (−CHF 43). |
| 📈 | **Scale helps.** The bigger the area, the more evenly the hub and vans are used. All of Zürich yields CHF 9.9 m per year for the main haul. |

<details>
<summary><b>📈 Which levers matter most?</b> (click to expand)</summary>
<br>

Each variable moved by 20 % in its favourable direction, ranked by effect on the margin.

<img src="pitch/img/11_hebel.png" alt="Levers ranked by effect" width="800">

</details>

<details>
<summary><b>🏙️ City policy as a lever</b> (click to expand)</summary>
<br>

Each measure on its own against the base case. Very large effects come from a time window tipping over and should be read as orders of magnitude.

<img src="pitch/img/09_politik.png" alt="City policy and its effect on the margin" width="800">

</details>

## ⚙️ How the model works

```mermaid
flowchart TB
    A["🏪 <b>1 · Demand</b><br/>shops, restaurants, retail stores<br/>pallets per day, delivery windows"]:::step
    B["📍 <b>2 · Hub location</b><br/>10 candidates in the 45–55 km ring<br/>cheapest one that delivers on time"]:::step
    C["🧮 <b>3 · Cost & time chain</b><br/>driving, handling, space, staff<br/>CST cost rates, legal breaks"]:::step
    D["🗺️ <b>4 · Tours</b><br/>real road routes (OSRM)<br/>checked with OR-Tools"]:::step
    E["✅ <b>5 · Validation</b><br/>traffic backtest, sensitivities<br/>hub simulation with disruptions"]:::check
    A --> B --> C --> D --> E
    classDef step fill:#eff6ff,stroke:#1f6feb,color:#0b3d91
    classDef check fill:#f0fdf4,stroke:#16a34a,color:#14532d
```

- **Fair comparison.** Truck and CST deliver the same customers in the same time windows, with the same stop times and the same full-cost basis.
- **Real geography.** Customers come from OpenStreetMap, distances from real road routes, and districts from official city boundaries.
- **Legal limits included.** The night driving ban, break rules and maximum working hours are part of every schedule.
- **Validated with real traffic.** A whole week of hourly traffic counts from the City of Zürich is replayed. In District 4, CST arrived 11 minutes earlier on average in the cases where both chains could deliver.
- **No hidden numbers.** Every value has a source or a derivation. CST data is read at runtime and never written into code.

## 🚀 Run it

```bash
pip install -r requirements.txt
streamlit run app.py          # 🖥️ app with 12 tabs
python -m pytest -q tests     # 🧪 tests
python -m pitch.build_pitch   # 📊 pitch charts and key figures
```

> [!WARNING]
> The CST data pack is **not part of this repo**. Put it into `data/` locally. It is for this hackathon only and will be deleted after the event.

## 🖥️ The app

The app interface is in German.

| Tab | What it shows |
|---|---|
| 💰 Kosten & Hauptlauf | Cost per pallet for both chains, Margin |
| 🗺️ Hub-Standort & Karte | Candidate sites, distance ring, map with routes |
| 🚐 Touren (OR-Tools) | Optimised tours from the hub |
| 📈 Sensitivität & Break-even | Tornado chart, break-even curves |
| 🕐 Betriebskonzept & Nutzen | Timeline, vehicles, staff, CO₂ |
| 📋 Annahmen & Formeln | Every number with its source |
| 📍 Destinationen | Pick and route your own customers |
| 🏭 Hub-Simulation | One operating day with disruptions (SimPy) |
| 💰 Zahlungsbereitschaft | Willingness to pay per customer segment |
| 🧾 Zusatzerträge | Returns, empties, floor space rental |
| 📊 Backtest Verkehr | One week of real Zürich traffic |
| 🏬 Grossverteiler | Demand and optimal hubs for retail chains |

## 📚 Data & assumptions

| | Source | Used for |
|---|---|---|
| 🚇 | CST data pack | Cost rates, funicular capacity, rents, emissions |
| 🗺️ | OpenStreetMap / OSRM | Customers, stores, road routes |
| 🏛️ | City of Zürich | Traffic counts, district boundaries, population |
| 🥖 | Swiss Federal Statistical Office / Agristat | Food consumption per person |
| ⚖️ | Swiss law (ARV 1, Labour Act) | Night driving ban, breaks, working hours |

## 📁 Repository

```text
app.py              Streamlit app
cst/                model: costs, hubs, routing, simulation, backtest, retail
config/             adjustable starting values
pitch/              pitch charts and key figures (generated)
docs/               theory and changelog per version
tests/              pytest suite
scripts/            data fetchers (traffic counts, retail stores)
```

## 📖 More

The linked docs are in German.

- 📊 [Pitch: all charts and key figures](pitch/README.md)
- 🧮 [Model and theory](docs/version-1.0.0.md) · 📝 [Changelog v1.7.0](docs/version-1.7.0.md)
- 🏬 [Retail chains](docs/v1.6-grossverteiler.md) · 🚦 [Traffic backtest](docs/v1.5-verkehrs-backtest.md) · 🏭 [Hub simulation](docs/v1.1-hub-simulation.md)

<div align="center">
<sub>Built at START Hack 2026 · Map data © OpenStreetMap contributors (ODbL) · Traffic data © City of Zürich (CC0)</sub>
</div>
