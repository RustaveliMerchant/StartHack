# Pitch – How much can the main haul cost?

This directory contains charts, figures and explanations for the pitch. The model calculates every figure.

```bash
pip install -r pitch/requirements.txt
python -m pitch.build_pitch        # generates img/*.png, kennzahlen.json, KENNZAHLEN.md and index.html
```

- Open [index.html](index.html) in a browser to see all charts.
- Download individual PNGs for slides from [img/](img/).
- Find all values in tables in [KENNZAHLEN.md](KENNZAHLEN.md).
- See which scenarios the model runs in [analysis.py](analysis.py).

These figures use prototype v1.6.0 with default inputs and full costs for the chain from Härkingen via the distribution hub (DH) to the last mile. Summary values are rounded to whole francs. After changing the model, rerun the script and check this text against `KENNZAHLEN.md`.

---

## 1. Main finding

**Margin = road cost − CST chain cost before the main haul.** This is how much the funicular main haul can cost per Euro pallet (EUP) while keeping CST competitive for shippers.

![Key figures](img/01_kpis.png)

| | District 4 | All of Zürich |
|---|---:|---:|
| Current road cost (direct truck) | CHF 137/EUP | CHF 165/EUP |
| CST chain before main haul | CHF 51/EUP | CHF 55/EUP |
| **Margin** | **CHF 86/EUP** | **CHF 110/EUP** |
| + Willingness to pay (delivery windows, zero-emission delivery and other services) | +6 | +6 |
| + Additional revenue (returns, empty carriers, floor space) | +4 | +4 |
| **Margin including additional revenue** | **CHF 96/EUP** | **CHF 119/EUP** |
| Annual main-haul budget | CHF 1.2 million | CHF 9.9 million |
| Fewer heavy truck trips in the area | 11 per day | 76 per day |
| Change in operational CO₂e from city traffic | −1.6 t per day | −12.9 t per day |

**Pitch.** “Across Zürich, the tunnel can cost up to CHF 110 per pallet and still beat the truck. That amounts to about CHF 10 million per year and takes 76 heavy truck trips per day off city streets.”

## 2. Where the Margin comes from

![District 4 waterfall](img/02_wasserfall_kreis4.png)
![Zürich waterfall](img/02_wasserfall_zuerich.png)

- Vehicle and driver time account for CHF 127 of the CHF 137/EUP road cost in District 4. Fuel accounts for CHF 10. The truck travels from Härkingen, encounters congestion and searches for parking. The night driving ban limits the time available to complete early deliveries.
- The last mile accounts for most CST costs. Electric vans cost CHF 36/EUP in District 4 and CHF 40/EUP across Zürich. Hub space, picking and container transfers together cost about CHF 15/EUP.
- Willingness to pay and additional revenue add about CHF 10/EUP under the model's volume assumptions. See `docs/v1.5-zusatzertraege.md`.

## 3. What raises or lowers Margin

![Factors that raise or lower Margin](img/03_pro_contra.png)

Each row varies one default assumption. Bars represent District 4 and diamonds represent all of Zürich.

### Factors that raise Margin

| Change | ΔX District 4 | ΔX Zürich | Explanation |
|---|---:|---:|---|
| Tight delivery deadline of 06:30 | +90 | +126 | Road needs more vehicles. CST delivers within minutes from the hub |
| More congestion on the approach | +63 (+30%) | +89 | The truck has a 50 km approach over motorways and urban arterials |
| Longer truck stops (parking, loading bay) | +21 (+20%) / +30 (+3 min) | +23 / +34 | Large vehicles take longer to park and unload |
| Neighbourhood access ban for vehicles over 3.5 t | +30 | ±0 | District 4 switches to vans. The citywide model already uses a mixed fleet |
| Truck serves only the study area | +18 | +4 | The area bears the entire approach cost |
| Mobility pricing or a 20% increase in the heavy vehicle charge (LSVA) | +7 | +9 | Applies to diesel truck kilometres |
| Reserved loading bays for electric vans | +7 | +6 | Reduces CST stop time |
| Market prices | +6 | +7 | Market rates for handling and space are below full costs |
| Inexpensive hub space or new construction | +1 | +1 | Floor space makes up a small share of costs |

### Factors that lower Margin

| Change | ΔX District 4 | ΔX Zürich | Explanation |
|---|---:|---:|---|
| Relaxed night driving ban (trucks can start at 04:00) | −32 | −43 | Largest policy risk. The truck gains time and needs fewer vehicles |
| All recipients accept a common window | −30 | −51 | Trucks can consolidate deliveries too |
| Trucks go 20% faster on the motorway | −18 | −24 | Travel costs fall. A 20% speed reduction raises Margin by 47 and 68, respectively |
| Electric cargo bikes replace electric vans | −15 | −19 | Small payloads require many trips for palletised goods |
| 20% more pallets per shop or restaurant | −10 / −7 | −13 / −9 | Larger orders fill trucks more efficiently |
| Wholesalers also bundle road deliveries | −7 | −10 | Trucks gain the same bundling effect |
| Third handling step at the hub | −6 | −6 | Every handling step adds cost |
| 20% longer last-mile stops | −4 | −5 | |
| 18 t electric trucks or diesel vans replace electric vans | −4 / −2 | −5 / −2 | Electric vans are already the cheapest modelled choice |
| Bundling disabled | −2 | −4 | Vehicle capacity limits the savings from bundling alone |
| Mandatory breaks disabled | −0.4 | −0.3 | Breaks affect the truck more than CST |

## 4. Sensitivity to model inputs

![District 4 sensitivity](img/04_impact_kreis4.png)
![Zürich sensitivity](img/04_impact_zuerich.png)

Each input varies by ±20% with the others held at their defaults.

1. **Road conditions have the largest effect.** Motorway speed, congestion and truck stop time dominate Margin. CST gains most where trucks face congestion and tight time windows.
2. **Volume per customer has a medium effect.** More pallets per shop or restaurant make the truck more efficient.
3. **CST operations have a small to medium effect.** Last-mile stop time, hub loading and vehicle capacity matter most among the controllable inputs. Changes to handling cost, rent and wages each affect Margin by under CHF 1/EUP.

## 5. Priorities

![Factors ranked by effect](img/11_hebel.png)

| Priority | Goal | Action | Effect |
|---|---|---|---|
| 1 | Save road travel time | Choose areas with long, congested approaches and avoid urban arterials on the CST last mile | Up to +60 CHF/EUP |
| 2 | Sell delivery windows as a service | Guarantee delivery before morning traffic | +90 to +126 if the city enforces the window |
| 3 | Shorten last-mile stops | Use loading bays, roll containers and experienced drivers | +5 to +7 per 3 min saved |
| 4 | Bundle across multiple shippers | Add wholesalers serving the same addresses | +23 in District 4 with six shippers if road deliveries remain separate |
| 5 | Limit non-driving costs | Keep handling steps to a minimum and use existing space | Avoid losses of up to 6 per measure |
| 6 | Add revenue | Returns, empty carriers, floor space and willingness to pay | +10 CHF/EUP |

Avoided truck travel time and access to bundling across shippers have the greatest effect. Reducing hub costs changes Margin only slightly.

## 6. Effects of scale

### District 4 → all of Zürich

![District 4 compared with all of Zürich](img/05_kreis4_vs_zuerich.png)

| | District 4 | All of Zürich | Change |
|---|---:|---:|---:|
| Area | 2.9 km² | 91 km² | ×32 |
| Customers | 78 | 499 | ×6.4 |
| EUP/day | 53 | 348 | ×6.6 |
| Road cost (CHF/EUP) | 137 | 165 | +20% |
| CST chain cost (CHF/EUP) | 51 | 55 | +8% |
| **Margin** | **86** | **110** | **+27%** |
| Annual main-haul budget | CHF 1.2 million | CHF 9.9 million | ×8.4 |
| Truck / CST routes per day | 11 / 21 | 76 / 131 | |

Across the larger area, trucks spend more time on city streets and cost 20% more per EUP. CST operates from the central distribution hub and its cost rises by 8%. The annual budget grows faster than volume (×8.4 versus ×6.6) because Margin per EUP also rises.

### Individual districts

![District results](img/06_kreise.png)

| District | Customers | EUP/day | Road | CST | Margin |
|---:|---:|---:|---:|---:|---:|
| 7 | 18 | 16 | 232 | 96 | **137** |
| 2 | 34 | 25 | 191 | 66 | 125 |
| 10 | 23 | 17 | 189 | 67 | 121 |
| 3 | 50 | 34 | 166 | 62 | 104 |
| 9 | 28 | 20 | 162 | 61 | 102 |
| 8 | 34 | 27 | 177 | 76 | 101 |
| 6 | 30 | 22 | 160 | 67 | 93 |
| 11 | 58 | 41 | 164 | 74 | 89 |
| 12 | 13 | 10 | 200 | 111 | 89 |
| 4 | 78 | 53 | 137 | 51 | 86 |
| 1 | 83 | 48 | 146 | 61 | 84 |
| 5 | 50 | 34 | 138 | 55 | 83 |

District 4 is dense, close to the DH and has many customers. Trucks can serve it efficiently too. Large districts with fewer deliveries (7, 2 and 10) offer the highest Margin per EUP because trucks cover long distances with light loads. District 4 remains a candidate for the pilot because of its volume (53 EUP/day) and short last mile.

### More customers in the same area

![Volume and participation](img/07_volumen.png)

| Shop and restaurant participation | 10% | 30% | 60% | 100% |
|---|---:|---:|---:|---:|
| District 4 EUP/day | 10 | 36 | 76 | 117 |
| District 4 Margin | 83 | 83 | 80 | 79 |
| All of Zürich EUP/day | 79 | 238 | 483 | 803 |
| All of Zürich Margin | 130 | 106 | 99 | 93 |

More customers improve route density for both chains, especially trucks. Margin per EUP falls as participation rises, while the annual main-haul budget grows with volume. At 100% participation in Zürich, it is about CHF 93 × 803 EUP/day × operating days. Sparse markets give CST the largest advantage per EUP. Dense markets give it the largest budget in francs per year.

### Overall comparison

| Question | District 4 | All of Zürich | General finding |
|---|---|---|---|
| Where is CST most attractive per EUP? | Smaller advantage in a dense area close to the hub | Larger advantage over a wider area | Long drives, small loads per stop and high congestion |
| Where is the absolute budget largest? | CHF 1.2 million/year | CHF 9.9 million/year | High volume across the city |
| Who benefits from density? | Both chains, especially trucks | Both chains, especially trucks | Density alone offers no particular CST advantage |
| What constrains scaling? | – | Distribution hub capacity, with 63 vehicles at one site | Larger cities can require multiple distribution hubs |

**Pitch.** “CST gains the most where trucks lose time. In Zürich, that means serving the entire city.”

## 7. Bundling and competition from road operators

![Shipper bundling](img/08_versender.png)

| Shippers serving the same addresses | 1 | 2 | 4 | 6 |
|---|---:|---:|---:|---:|
| District 4, road shippers operate separately (current practice) | 79 | 93 | 100 | 102 |
| District 4, road shippers also bundle | 79 | 43 | 27 | 22 |
| Zürich, road shippers operate separately | 100 | 115 | 122 | 125 |
| Zürich, road shippers also bundle | 100 | 46 | 26 | 20 |

- Each additional shipper raises Margin while each wholesaler sends a separate truck.
- If wholesalers also consolidate road trips, Margin falls to about a quarter. Bundling accounts for much of the CST advantage.
- **Pitch.** “CST gives competing wholesalers a neutral way to consolidate deliveries that they currently run separately.”

## 8. City policy and regulation

![Policy effects](img/09_politik.png)

| Measure | Instrument | ΔX District 4 | ΔX Zürich | Interpretation |
|---|---|---:|---:|---|
| **City-centre deliveries by 06:30** | Municipal order setting delivery windows | +90 | +126 | Largest effect. A vehicle-count threshold produces a jump. Treat the values as approximate magnitudes |
| **More congestion or less road capacity** | 30 km/h limits, bus lanes, priority cycle routes | +63 | +89 | A possible consequence of city transport policy |
| **Less truck parking** | Repurpose loading bays and introduce shared streets | +30 | +34 | Adds 3 min per stop |
| **Access ban over 3.5 t** | Neighbourhood weight limit | +30 | ±0 | Affects areas currently served by heavy trucks |
| **Mobility pricing or higher LSVA** | Federal heavy vehicle charge and mobility-pricing pilots | +7 | +9 | Per-kilometre costs are a small share of total costs |
| **Reserved electric vehicle loading bays** | Signs and local parking rules | +7 | +6 | The city can implement this quickly |
| **Inexpensive hub space** | Building rights on city or Swiss Federal Railways land | +1 | +1 | Helps secure a site with little direct impact on costs |
| **Electric vehicle deliveries from 04:00** | Exemption from the night driving ban | ±0 | ±0 | CST already meets the window |
| **Risk from relaxing the night ban** | Federal road traffic law (SVG Art. 2, VRV Art. 91) | −32 | −43 | Truck access from 04:00 reduces the advantage by about a third. The pitch's policy position is to oppose relaxation |

### Combined measures

![Combined measures](img/10_massnahmenpaket.png)

| Cumulative step | District 4 | Zürich |
|---|---:|---:|
| Today | 86 | 110 |
| + Loading bays for electric vans | 93 | 116 |
| + Mobility pricing for diesel trucks | 100 | 125 |
| + Less truck parking | 132 | 161 |
| + Delivery deadline of 06:30 | 250 | 324 |

**Policy requests, ordered by feasibility**

1. Reserve loading bays for zero-emission delivery vehicles. This is quick and inexpensive and adds CHF 7/EUP.
2. Reduce heavy truck loading bays and parking in the city centre as part of traffic calming. This adds CHF 30/EUP.
3. Set delivery windows before morning traffic in the city centre and pedestrian areas. This has the largest effect and also affects local businesses, which could use CST as a delivery option.
4. Support federal mobility-pricing pilots and distance- and emissions-based heavy vehicle charges.
5. Keep the federal night ban for diesel trucks and provide separate treatment for zero-emission logistics.

## 9. Retail chains

![Retail chain volume](img/12_grossverteiler_volumen.png)
![Retail chain distribution hubs](img/13_grossverteiler_hubs.png)

Small customers across Zürich generate roughly 350 EUP per day. The funicular has capacity for significantly more. The next group comprises **243 retail chain stores** in 12 districts, including Coop, Migros, Denner, Aldi, Lidl, Spar, avec, Manor and Globus. The OpenStreetMap-based analysis lives in `cst/retail.py` and appears in the Retail Chains tab. [Retail chain analysis](../docs/v1.6-grossverteiler.md)

| | Small customers across Zürich | Retail chains |
|---|---:|---:|
| Pallets per delivery day | 348 | **2,797** (×8) |
| Direct truck cost | CHF 165/EUP | CHF 48/EUP |
| CST chain before main haul | CHF 55/EUP | CHF 26/EUP |
| **Margin** | **CHF 110/EUP** | **CHF 22/EUP** |
| Main-haul budget per delivery day | ~CHF 38,000 | **~CHF 62,000** |

- Demand estimate = 448,664 residents × 1.1 (commuters and tourists) × 2.0 kg/day × 85% market share ÷ 350 kg/EUP × 7/6. Store formats determine the allocation. A typical supermarket receives about 17 EUP/day.
- Full truckloads already work efficiently, leaving about CHF 22/EUP in Margin. Higher volume gives retail chains a larger main-haul budget than small customers.
- One central hub at Lagerstrasse in District 4 can handle the volume (~10,700 m², 169 electric trucks). A cap of 6,000 m² per site requires two hubs (Binz and Hardturm, Margin 20.4). A cap of 4,000 m² requires four hubs (Margin 19.3).
- **Pitch.** “Retail chains bring eight times as many pallets and the largest main-haul budget, even with a small margin per pallet.”

## 10. How late can loading start at the hub?

![Hub loading start](img/14_startzeit.png)

The analysis varies the earliest loading time at the distribution hub from the 05:00 default. The early customer window (05:00–07:00) and the road scenario stay fixed.

| Loading starts | District 4 | All of Zürich |
|---|---:|---:|
| 03:00–05:00 | 86 | 110 |
| 05:15 | 86 | 107 |
| 05:30–06:00 | 84 | 107 |
| 06:15 | 83 | 104 |
| 06:30 | 72 | **Misses delivery windows** |
| 06:45 onward | **Misses delivery windows** | **Misses delivery windows** |

- Starting before 05:00 offers no gain because that is when the early delivery window opens.
- Delaying until around 06:00 costs CHF 2–3/EUP. Vehicles can fit fewer rounds into the early window, so the model needs slightly more vehicles.
- The citywide chain must start loading by 06:15 and District 4 by 06:30. Later starts mean some early customers miss their windows. The main haul therefore needs to deliver containers to the hub by about 06:00 to protect the early-delivery advantage.

**Pitch.** “The tunnel needs to deliver by 06:00 to keep the early delivery business.”

## 11. Sources of income

![Sources of income](img/15_einkommen.png)

The model assumes that shippers pay the current truck price plus service surcharges.

| Source | District 4 | All of Zürich | CHF million/year (Zürich) |
|---|---:|---:|---:|
| Covers CST last mile, hub and handling | 51 | 55 | – |
| **Cost advantage over direct trucks (Margin)** | **86** | **110** | **9.9** |
| Service: tight delivery windows | 5.2 | 5.0 | 0.5 for all services |
| Service: overnight or early deliveries | 0.9 | 0.9 | |
| Service: no city warehouse | 0.05 | 0.05 | |
| Service: zero-emission delivery | 0 | 0 | No reference price yet |
| Additional revenue from returns | 1.4 | 1.9 | 0.3 for all additional revenue |
| Additional revenue from empty items and load carriers | 1.4 | 1.6 | |
| Additional revenue from renting hub space | 1.1 | 0.2 | |
| **Total per EUP** | **147** | **175** | |
| Unbilled benefit to recipients | 6.1 | 6.0 | |

- About 90% of the funds available for the main haul come from the cost advantage over the truck. Services and additional revenue contribute another CHF 10/EUP.
- Tight time windows are the most valuable service at about CHF 5/EUP. A shipper survey could help price zero-emission delivery.
- Recipients save about CHF 6/EUP in waiting and storage, a possible source of revenue in later pricing models.

**Pitch.** “Lower delivery costs fund the tunnel. Service revenue adds to that budget.”

### Income per Euro pallet

![Income per EUP](img/17_einkommen_pie.png)

| CHF per EUP | District 4 | All of Zürich |
|---|---:|---:|
| Delivery (truck price plus service surcharges) | 143.42 (97.4%) | 170.97 (97.9%) |
| Returns | 1.35 (0.9%) | 1.93 (1.1%) |
| Empty items and load carrier management | 1.41 (1.0%) | 1.61 (0.9%) |
| Hub space rental | 1.12 (0.8%) | 0.17 (0.1%) |
| **Total** | **147** | **175** |

Delivery accounts for nearly 98% of income. Additional revenue accounts for 2–3%.

## 12. More customers lower Margin per pallet and raise revenue

![Revenue as customer participation rises](img/16_mehr_kunden_umsatz.png)

| All of Zürich, participation | 10% | 30% | 60% | 100% |
|---|---:|---:|---:|---:|
| EUP/day | 79 | 238 | 483 | 803 |
| Margin (CHF/EUP) | 130 | 106 | 99 | 93 |
| Revenue at truck prices (CHF million/year) | 4.1 | 10.4 | 19.4 | 30.7 |
| **Main-haul budget (CHF million/year)** | **2.7** | **6.6** | **12.4** | **19.4** |

- Margin falls from CHF 130 to CHF 93 per EUP because the truck also benefits from denser routes (section 6).
- From 10% to 100% participation, volume grows tenfold and the main-haul budget grows sevenfold to about CHF 19 million per year.
- In District 4, Margin stays between CHF 76 and CHF 89/EUP and the budget rises from CHF 0.2 million to CHF 2.4 million per year.
- Adding retail chains (section 9) gives **about CHF 26 million per year**, made up of CHF 9.9 million from small customers and CHF 16.3 million from retail chains. Average Margin is CHF 32/EUP.

**Pitch.** “At higher volumes, Margin per pallet falls and the annual tunnel budget grows.”

### Revenue by customer group

![Revenue by customer group](img/18_umsatz_kundengruppe.png)

| All of Zürich | Small customers | Retail chains | Combined |
|---|---:|---:|---:|
| EUP/day | 348 | 2,797 | 3,145 |
| Revenue at truck prices per year | CHF 14.9 million | CHF 34.9 million | CHF 49.8 million |
| Margin (annual main-haul budget) | CHF 9.9 million | CHF 16.3 million | CHF 26.2 million |
| Margin per EUP | CHF 110 | CHF 22 | CHF 32 |

Small customers contribute a high Margin per pallet. Retail chains contribute higher volumes and greater overall revenue.

## 13. The three most important CST chain variables

The charts vary each input over a wide range with the other inputs at default values. Blue shows the CST chain before the main haul, brown shows direct trucking, and the space between them shows Margin. The star marks the lowest CST cost.

### Last-mile stop time

![Last-mile stop time](img/19_stoppzeit.png)

- The default is 10 min per stop. Each minute saved reduces cost by about CHF 2/EUP (CHF 2.3 in District 4 and CHF 2.0 across Zürich). Costs rise almost linearly across the modelled range.
- Reserved loading bays, roll containers and fixed handover points can shorten stops.
- At 48 min in District 4 or 57 min across Zürich, CST costs more than the truck before adding the main haul. Including a main-haul price moves the break-even point earlier.

### Loading at the hub

![Hub loading time](img/20_beladen.png)

- The default is 15 min per route. Each minute saved reduces costs by about CHF 0.7/EUP. Costs rise steadily to around 60 min, then increase sharply.
- The model's minimum is 0 min, representing cargo staged for immediate departure in a cross-dock arrangement.
- In District 4, CST costs more from 101 min and misses delivery windows from 110 min. Across Zürich, the early window becomes infeasible from 105 min.

### Pallets per customer

![Pallets per customer](img/21_paletten_je_kunde.png)

- The default is about 0.7 EUP per customer per day. The model scales shops and restaurants together.
- Higher volumes per customer lower CST costs with diminishing returns. Beyond about 3.5 EUP per customer, an extra pallet saves less than CHF 2/EUP.
- Trucks benefit more. Road costs fall from over CHF 500/EUP at 0.2 EUP per customer to around CHF 43/EUP at 13 EUP per customer. Margin falls from over CHF 370 to CHF 16–18/EUP.
- The dashed line shows truck cost at the same volume. The solid line shows truck cost at current volume.
- CST has the largest per-pallet advantage with many small deliveries. Higher volumes per customer, as with retail chains, lower both chains' costs and improve direct trucking more.

## 14. Limitations

- Delivery windows, congestion and stop times change fleet requirements in steps. Large effects from +60 to +126 are estimates of scale.
- One DH for all of Zürich requires 63 vehicles at one site. Multiple hubs may be needed in practice. These reduce last-mile costs and raise fixed costs.
- The model tests both separate and consolidated road deliveries. Whether competing wholesalers would consolidate remains open.
- Willingness to pay and additional revenue rely on assumptions about uptake and volume.
- Retail demand is estimated top-down. Store-format weights and fixed costs per hub are assumptions. Retail chains often use 40 t articulated trucks today, so the 18 t baseline likely overstates Margin.
- Loading start times vary in 15-minute increments with a fixed 05:00–07:00 window. A later delivery window shifts the feasibility threshold.
- Revenue assumes today's truck prices. Discounts to attract customers reduce the cost advantage available to fund the main haul.
- CO₂ figures cover city traffic operations and exclude the main haul and construction.
- The CST data pack is restricted to the hackathon. The script reads it at runtime from outside this directory.
