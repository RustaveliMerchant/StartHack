# CST last mile – Prototype version 1.0.0

> START Hack Zürich 2026, Cargo sous terrain (CST) case. Internal team document.
> The scenario covers **District 4 in Zürich**, with **small grocers and restaurants** as recipients, **grocery wholesaler A** and **food-service wholesaler B** as shippers, and **full costs** as the cost basis.

## 1. Features in version 1.0.0

| Jury requirement | Implementation in v1.0.0 | Location |
|---|---|---|
| Cost model (mandatory) comparing total cost per EUP for road and hub chains with live inputs | Closed-form formulas respond immediately to 70+ controls. **Margin** is the maximum allowable main-haul cost | `cst/model.py`, `app.py` |
| Route optimisation (elective requirement) | Google OR-Tools CVRPTW with hard time windows, capacity in EUP and kg, night driving restrictions and split deliveries | `cst/routing.py` |
| Hub location | 10 candidate distribution hubs, 50 ± 5 km ring around fixed consolidation hubs, costs mapped by candidate and automatic selection | `cst/location.py` |
| Bundling | Bundling toggle, shipper overlap control and comparison table | Sensitivity tab |
| Break-even | Heatmap of Margin by pallets per stop and daily volume | Sensitivity tab |
| Sensitivity | Tornado chart varying 12 drivers by ±20% | Sensitivity tab |
| Lead time | Breakdown of mean lead time per EUP from freight readiness at the consolidation hub | Operating Plan tab |
| Operating plan | Vehicles, routes by window, hub staff in FTE and daily timeline | Operating Plan tab |
| Public benefits | Routes, heavy truck trips and operational CO₂e | Operating Plan tab |
| Data and assumptions (rule 6) | Each variable names its source (🟦 CST · ⚖️ rule · 🟩 team · 🟨 assumption) | Assumptions tab, `cst/params.py` |

Later versions were planned to add a SimPy hub simulation, historical traffic backtesting, a willingness-to-pay matrix and pilot costs.

### Running the prototype

```bash
pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
python -m pytest -q tests     # check calculations, rules and routing
```

The app reads the CST workbook at runtime through `cst/cst_data.py`. It checks `CST_DATA_FILE`, `data/cst_data_*.xlsx` and the original filename `CST_Case_Pitch_START_Hack_2026_*.pdf`. The case files have swapped extensions, so this `.pdf` is actually the workbook. The code contains no hard-coded CST data values.

## 2. System boundary and transport chains

Both chains start at the consolidation hub (rule 3). Loading costs at that hub cancel out because they are the same in both chains. A toggle allows a different treatment if mentors advise it.

```text
Road:  CH ── truck (approach d, night ban over 3.5 t) ──► District 4 routes ──► customer
CST:   CH ── funicular (main haul, X CHF/EUP) ──► DH ── two handling steps ──► last mile ──► customer
```

$$\text{Margin} = c_{Road} - c_{Hub}\qquad[\text{CHF/EUP}]$$

CST stays competitive if main-haul cost per pallet is at most the Margin (rule 4).

## 3. Locations

### Fixed consolidation hubs

The locations are the planned CST hub perimeters on the first Gäu–Zürich section. Sources are the Swiss Federal Council's Transport Sectoral Plan for Underground Freight Transport (June 2025) and Canton of Solothurn government resolution 2024/1033, which lists Neuendorf, Härkingen and Rickenbach as interim findings and Niederbipp as preliminary information. Härkingen and Neuendorf already have major distribution and parcel centres. Coordinates approximate the centres of industrial zones.

| Consolidation hub | Distribution hubs within 45–55 km | Best hub | Margin |
|---|---|---|---|
| Härkingen (default) | 8 of 10 | District 4 – Lagerstrasse | 86.9 |
| Neuendorf | 6 of 10 | District 9 – Herdern | 81.9 |
| Rickenbach | 8 of 10 | District 4 – Lagerstrasse | 78.6 |
| Niederbipp | 1 of 10 | Spreitenbach | 38.7 |

### Distribution hub candidates

The model considers 10 commercial and industrial sites around District 4. City-centre or suburban location determines the CST rent range (data pack sheet 3). The optional team-defined ring requires straight-line distance from CH to DH to fall between 45 and 55 km. The model picks the eligible candidate with the lowest hub cost per EUP.

$$DH^* = \arg\min_{DH \in Ring} c_{Hub}(DH)$$

Main-haul length is $L = d_{straight}(CH, DH) \cdot f_{route}$, with assumed $f_{route}=1.1$. Travel time is $L$ divided by 36 km/h.

## 4. Demand

- **Customers** are OpenStreetMap points of interest inside District 4 (cached in `cst/assets/`, © OpenStreetMap contributors, ODbL). The 2.88 km² district contains 185 restaurants and 43 small grocers in the model. Chains such as Coop, Migros, Denner, Lidl, Aldi, Spar, Volg, Avec and Migrolino are excluded.
- **Participation** uses a deterministic hash of the OSM ID. Raising participation only adds customers and the results are reproducible.
- **Volume** defaults to 1.0 EUP/day per grocer at 350 kg/EUP and 0.4 EUP/day per restaurant in roll containers at 250 kg/EUP (2 roll containers per EUP). These assumptions are adjustable.
- **Shipper A** supplies all grocers and overlaps with shipper B at some restaurants, with each shipper taking half the volume at overlapping stops. **Shipper B** supplies all restaurants.
- **Delivery windows** are early (route start 05:00–07:00), morning (07:00–10:00) and daytime (10:00–16:00). The model assigns 80% of grocers to the early window and 70% of restaurants to the morning window.

## 5. Cost model and formulas

### 5.1 Routes per group using a continuum approximation

A group combines a shipper (or bundled shippers) and a window $[a,b]$. Inputs are stops $n$, volume $E$ in EUP, weight $W$ in kg, area $A$, depot-to-area distance $d$, vehicle capacities $Q_{EUP},Q_{kg}$, cost rates $c_{km},c_h$ and approach and urban speeds $v_{line},v_{city}$.

| Quantity | Formula |
|---|---|
| Local route length (Daganzo) | $L = k \sqrt{n A} \cdot f_{urban\,detour}$, $k=0.75$ |
| Service time | $S = n \cdot t_{stop} + \frac{W}{1000} \cdot t_{unload/t}$ (5 min/t from Swiss Post Cargo) |
| Earliest start | Heavy vehicles over 3.5 t use $\max(t_{earliest},05{:}00)$ because of the 22:00–05:00 night ban |
| Departure and arrival | $t_{dep}=\max(t_{earliest},a-d/v_{line})$, $t_{arr}=t_{dep}+d/v_{line}$ |
| Usable window | $U=b-t_{arr}$. The window is infeasible at $U\le0$ |
| Routes | $m=\max\left(\left\lceil\max\left(\frac{E}{Q_{EUP}},\frac{W}{Q_{kg}}\right)\right\rceil,\left\lceil\frac{L/v_{city}+S}{U}\right\rceil\right)$ |
| Hours | $h=m_L(t_{load}+2d/v_{line})+L/v_{city}+S$ |
| Kilometres | $km=m_L \cdot 2d+L$ |
| Cost | $C=km\cdot c_{km}+h\cdot c_h\cdot(1+z_{off}\cdot\alpha_{off})$ |

- $z_{off}$ is the CST/Citytrans off-hours surcharge. $\alpha_{off}$ is the share of vehicle hours before 07:00 or after 22:00.
- $m_L$ counts billed approach trips. For the hub, $m_L=m$.
- The road baseline prorates the approach because a groupage truck also serves customers outside District 4. Utilisation $\rho$ defaults to 80%. This option can be disabled.

  $$m_L=\min\left(m,\max\left(\frac{E}{Q_{EUP}\,\rho},\frac{W}{Q_{kg}\,\rho},\frac{L/v_{city}+S}{U}\right)\right)$$

- A vehicle can run consecutive routes if they fit within the delivery window and the nine-hour shift.

### 5.2 Road chain

$$c_{Road}=\frac{\sum_{groups} C\cdot(1+z_{diesel})}{E_{day}}$$

- The baseline vehicle is an 18 t diesel truck carrying 15 EUP, with CST rates and driver labour in the fixed rate. The approach is 1.25 times the straight-line distance from the consolidation hub to the customer centroid, at 60 km/h divided by the congestion factor.
- Full costs capture congestion through additional travel time. The market-price view applies the CST percentage surcharge.
- Diesel vehicles use an optional fuel adjustment from CST's ASTAG table.
- If the night driving ban prevents a heavy truck from meeting a window, the shipper uses diesel vans. The app flags the fallback.
- Delivery deadline surcharges such as “by 08:00” are price signals used as evidence of willingness to pay. They are excluded from full costs.

### 5.3 Hub chain before main-haul costs

$$c_{Hub}=\frac{C_{last\,mile}+C_{handling}+C_{off\text{-}hours\,staff}+C_{space}}{E_{day}}$$

Full-cost handling per EUP and step uses the CST categories in sheet 4, excluding rent and building costs already covered under space.

$$u=\sum_{i\ne rent}\left(lo_i+\lambda(hi_i-lo_i)\right)\cdot w_i,\qquad w_{staff}=\frac{\text{wage}\cdot(1+\text{social contributions})/\text{hours}}{\text{CST staff cost per hour}}$$

- $\lambda$ selects the position in the CST cost range. All other $w_i$ equal 1, so changing the wage directly changes handling costs.
- Chilled handling costs $u\cdot(1+20\,\%)$, using the 20% surcharge for chilled vehicles as a reference assumption.
- $C_{handling}=E\cdot s\cdot((1-\kappa)u+\kappa u_{chilled})$, where $s=2$ (unloading CST containers and loading the last-mile vehicles under rule 5) and $\kappa$ is the chilled share.
- Off-hours staffing costs $E_{early}\cdot s\cdot u_{staff}\cdot z_{off}$.
- Daily floor-space costs are $(E\cdot a_{EUP}+N_{vehicles}\cdot a_{vehicle})\cdot p_{m^2}/\text{operating days}$. Rent uses the CST range for the location, weighted with refrigerated space priced at CHF 200/m² or more. The new-build alternative uses $\frac{I}{GF}\cdot\frac{i}{1-(1+i)^{-n}}$ for the CST city reference hub (40 years, 4%).
- Market pricing uses CHF 7 per pallet movement (Citytrans) and applies the CST congestion surcharge to the last mile except for cargo bikes.

### 5.4 Mean lead time per EUP from freight readiness at the consolidation hub

$$T_{Road}=t_{wait}+d/v_{line}+\tfrac12\cdot\text{time in area per route}$$
$$T_{Hub}=L/v_{Funicular}+s\cdot t_{handling}+t_{buffer}+d_{DH}/v_{city}+\tfrac12\cdot\text{time in area per route}$$

The funicular dispatches pallets immediately at two-second intervals. The truck waits for freight or a fixed departure, with an assumed two-hour wait.

### 5.5 Route optimisation with OR-Tools

The CVRPTW uses the distribution hub as the CST depot and the consolidation hub as the road depot.

- Distances use straight-line distance times a detour factor. Time is distance divided by speed, plus service time as above.
- Constraints include capacity in EUP × 100 and kg, hard delivery windows, shifts of at most nine hours and departures from 05:00 for heavy vehicles.
- The objective combines $\sum km\cdot c_{km}$, duty time including waiting multiplied by $c_h$, and fixed loading costs.
- Deliveries above vehicle capacity are split, for example on cargo-bike routes.
- For electric vans, OR-Tools gave CHF 36.1/EUP and the formula gave CHF 36.9/EUP. For electric trucks the figures were CHF 40.1 and CHF 42.9. The team used this agreement to validate the formula for live controls.

## 6. Results for v1.0.0 (default settings, full costs)

Härkingen consolidation hub → Lagerstrasse distribution hub in District 4 (city centre). The main haul covers 59 km (99 min), with 87 stops and 52.8 EUP/day.

| | Road | CST chain |
|---|---|---|
| Cost per EUP | **142.04** | **55.10** (excluding main haul) |
| Vehicle costs | 131.52 + 10.52 Diesel | 36.86 last mile |
| Handling / floor space | – | 11.39 + 0.80 Off-Hours / 6.06 |
| Mean lead time | 4.1 h | 2.6 h |
| Routes in District 4 | 13 heavy truck routes | 21 electric van routes, 0 truck routes |
| Hub staff | – | 0.7 FTE, 10 vehicles/drivers |

**→ Maximum main-haul cost: Margin ≈ 87 CHF/EUP.**

| Scenario | Road | Hub | Margin |
|---|---|---|---|
| Standard | 142.0 | 55.1 | 86.9 |
| Morning and daytime windows only | 83.5 | 47.8 | **35.8** |
| Without bundling | 142.0 | 61.0 | 81.0 |
| Market prices | 151.6 | 60.7 | 90.9 |
| Suburban hub (Altstetten) | 142.0 | 81.2 | 60.8 |
| Cargo-Bike | 142.0 | 69.4 | 72.7 |
| 18 t electric truck for the last mile | 142.0 | 59.8 | 82.2 |
| Road without prorating the approach | 175.2 | 55.1 | 120.1 |

### Interpretation

1. The delivery window has the greatest effect. With the night driving ban and an approach of over 50 km, the truck arrives around 06:00 and needs several vehicles in parallel to finish before 07:00. Removing the early window reduces Margin from CHF 87 to CHF 36.
2. A central hub costs CHF 55/EUP compared with CHF 81/EUP for a suburban site. The shorter last mile more than offsets higher rent.
3. Bundling saves about CHF 6/EUP. Savings increase as more shippers serve the same customers.
4. Electric vans are the default. Cargo bikes are more expensive for palletised groceries because deliveries require more split trips.
5. The tornado chart identifies the road detour factor, truck speed, time per stop and congestion as the most influential inputs. The planned historical traffic backtest would validate these road baseline assumptions.

## 7. Limitations and open questions

- The cost model uses a continuum approximation, validated against OR-Tools in section 5.5.
- Distances use straight-line distance times a detour factor. Road-network support through OpenRouteService or OSRM was planned.
- Demand volumes are assumptions. OpenStreetMap provides real businesses, some of which may never use the service.
- Mentors still needed to confirm whether the funicular would run at night. The early window depends on night operation.
- The 18 t truck emission factor is a placeholder pending a value from mobitool v3.1. CO₂e covers operating emissions only.
- The CST fixed rate includes driver labour. The wage slider affects hub staff only.
- Hub coordinates are approximate.

## 8. Roadmap from v1.0.0

| Version | Scope |
|---|---|
| 1.1 | SimPy hub simulation (second elective requirement), with container arrivals at 2-second intervals, handling, staffing, bottlenecks and disruptions (funicular outage and demand spike) |
| 1.2 | Lead-time backtest using City of Zürich traffic counts (hourly values since 2012) and TomTom travel times |
| 1.3 | Willingness-to-pay matrix for shippers and recipients, additional revenue and pilot cost estimates |
| 1.4 | Road-network distances (OSRM), mobitool v3.1 factors and refinements to the pitch views |

## 9. Sources

- START Hack 2026 CST data pack (sheets 1–8) and case handbook (local, for internal use)
- Transport Sectoral Plan, Underground Freight Transport (Swiss Federal Council, 2025) and Canton of Solothurn government resolution 2024/1033
- OpenStreetMap contributors (ODbL) for points of interest and the District 4 boundary
- Daganzo, C. F. (1984), *The length of tours in zones of different shapes*, Transportation Research B
- Google OR-Tools routing solver
