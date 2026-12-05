<div align="center">

# Cargo sous terrain · Letzte Meile Zürich

**Wie viel darf der Tunnel kosten, damit er günstiger ist als der LKW?**

START Hack 2026 · Prototyp v1.6.1

<img src="docs/img/demo-race.gif" alt="Demo: LKW gegen CST in Kreis 4" width="800">

<sub>Kreis 4 im Wettrennen: Der LKW steht um 05:24 noch auf der A1. Die CST-Lieferwagen fahren schon vom Distributionshub aus.</sub>

</div>

---

## Ergebnis

> **X max = Kosten LKW − Kosten CST-Kette ohne Hauptlauf.**
> So viel darf der Hauptlauf pro Palette kosten, ohne dass CST teurer wird als der LKW.

| | Kreis 4 | Kreis 7 | Ganz Zürich |
|---|---:|---:|---:|
| LKW heute | 137 CHF | 232 CHF | 165 CHF |
| CST-Kette ohne Hauptlauf | 52 CHF | 96 CHF | 56 CHF |
| **X max pro Palette** | **86 CHF** | **136 CHF** | **109 CHF** |
| Frühfenster fertig (LKW → CST) | 06:56 → 06:35 | 06:59 → 06:08 | – |
| CO₂e im Stadtverkehr pro Tag | −1.6 t | −0.9 t | −12.9 t |

Für ganz Zürich ergibt das ein Budget von **9.9 Mio. CHF pro Jahr** für den Hauptlauf. Gleichzeitig fallen **76 schwere LKW-Fahrten pro Tag** weg. Mit den Grossverteilern (2'797 Paletten pro Tag) ist der Funicular erst zu **6 %** ausgelastet.

## So funktioniert's

```mermaid
flowchart LR
    KH["Härkingen<br/>Konsolidierungshub"] -- "Funicular · 70 km · 1.9 h<br/>kein Nachtfahrverbot" --> DH["Distributionshub<br/>Kreis 4, Lagerstrasse"]
    DH -- "E-Lieferwagen<br/>gebündelte Touren" --> K["Läden &<br/>Restaurants"]
    KH -. "heute: LKW 18 t ab 05:00" .-> K
```

1. **Nachfrage:** Läden, Restaurants und Grossverteiler-Filialen aus OpenStreetMap, mit Paletten pro Tag und Lieferfenster.
2. **Hub-Standort:** Wir testen 10 Kandidaten im Ring von 45–55 km und wählen den günstigsten lieferfähigen.
3. **Kosten und Zeit:** Fahrzeit, Umschlag, Fläche und Personal mit CST-Kostensätzen, inklusive gesetzlicher Pausen.
4. **Touren:** Echte Strassenrouten (OSRM), geprüft mit OR-Tools.
5. **Absicherung:** Backtest mit einer Woche Zürcher Verkehrsdaten, dazu Sensitivitäten und eine Hub-Simulation mit Störfällen.

## Starten

```bash
pip install -r requirements.txt
streamlit run app.py          # App mit 12 Tabs
python -m pytest -q tests     # Tests
python -m pitch.build_pitch   # Pitch-Grafiken und Kennzahlen
```

Die CST-Daten liegen lokal unter `data/` und sind nicht im Repo. Die App liest sie zur Laufzeit.

## Die App

| Tab | Inhalt |
|---|---|
| 💰 Kosten & Hauptlauf | Kosten pro Palette, X max |
| 🗺️ Hub-Standort & Karte | Kandidaten, Distanzring, Karte |
| 🚐 Touren | Tourenplanung mit OR-Tools |
| 📈 Sensitivität | Tornado, Break-even |
| 🕐 Betriebskonzept | Zeitachse, Fahrzeuge, Personal |
| 🏭 Hub-Simulation | Betriebstag mit Störfällen |
| 💰 Zahlungsbereitschaft · 🧾 Zusatzerträge | Mehrerlös über den Preis hinaus |
| 📊 Backtest Verkehr | Woche mit echten Verkehrsdaten |
| 🏬 Grossverteiler | Bedarf und optimale Hubs für Coop, Migros, Aldi … |

## Daten

| Quelle | Wofür |
|---|---|
| CST-Datenpaket | Kostensätze, Funicular, Mieten, Emissionen |
| OpenStreetMap / OSRM | Kunden, Filialen, Strassenrouten |
| Stadt Zürich (DAV, Statistik) | Verkehrszählungen, Kreisgrenzen, Bevölkerung |
| BFS / Agristat | Lebensmittelverbrauch pro Kopf |

Jede Zahl ist mit Quelle oder Herleitung im Tab **📋 Annahmen & Formeln** belegt.

## Mehr

- [Pitch: Grafiken und Kennzahlen](pitch/README.md)
- [Modell und Theorie](docs/version-1.0.0.md) · [Changelog v1.6.1](docs/version-1.6.1.md)
- [Grossverteiler](docs/v1.6-grossverteiler.md) · [Verkehrs-Backtest](docs/v1.5-verkehrs-backtest.md) · [Hub-Simulation](docs/v1.1-hub-simulation.md)

<sub>Die CST-Daten sind nur für den Hack bestimmt und werden nach dem Event gelöscht. Kartendaten © OpenStreetMap-Mitwirkende (ODbL).</sub>
