# CST Letzte Meile – Prototyp Version 1.0.0

> START Hack Zürich 2026, Case Cargo sous terrain (CST). Internes Teamdokument.
> Szenario: **Kreis 4 Zürich**, Empfänger **kleine Lebensmittelhändler + Restaurants**, Versender **Lebensmittel-Grosshändler (A)** und **Gastro-Grosshändler (B)**, Kostenbasis **Vollkosten**.

## 1. Was Version 1.0.0 kann

| Jury-Anforderung | Umsetzung in v1.0.0 | Datei |
|---|---|---|
| Kostenmodell (Pflicht): TCO pro EUP, Hub vs. Strasse, live änderbar | Geschlossene Formeln, reagiert sofort auf 70+ Regler; Ergebnis **Margin** = max. zulässige Hauptlaufkosten | `cst/model.py`, `app.py` |
| Routenoptimierung (Wahl-Pflicht) | Google OR-Tools CVRPTW: harte Zeitfenster, Kapazität in EUP **und** kg, Nachtfahrverbot, Split-Lieferungen | `cst/routing.py` |
| Hub-Lage | 10 Distributionshub-Kandidaten, Ring 50 ± 5 km um fixe Konsolidierungshubs, Kosten pro Kandidat auf der Karte, Optimum automatisch | `cst/location.py` |
| Bündelungseffekt | Schalter Bündelung + Überlappung der Versender; Vergleichstabelle | Tab «Sensitivität» |
| Break-even | Heatmap Margin über Paletten/Stopp × Tagesvolumen | Tab «Sensitivität» |
| Sensitivität | Tornado ±20 % für 12 Treiber | Tab «Sensitivität» |
| Durchlaufzeit | Ø Durchlaufzeit pro EUP ab «Ware bereit am Konsolidierungshub», zerlegt | Tab «Betriebskonzept» |
| Betriebskonzept | Fahrzeuge, Touren je Zeitfenster, Hub-Personal (FTE), Tagesablauf | Tab «Betriebskonzept» |
| Öffentlicher Nutzen | Touren, schwere LKW-Fahrten, CO₂e Betrieb | Tab «Betriebskonzept» |
| Daten vs. Annahmen (Regel 6) | Jede Variable mit Quelle: 🟦 CST · ⚖️ Regel · 🟩 Team · 🟨 Annahme | Tab «Annahmen», `cst/params.py` |

**Noch nicht drin (nächste Versionen):** SimPy-Hubsimulation, Backtest mit historischen Verkehrsdaten, Zahlungsbereitschaftsmatrix, Pilot-Kalkulation.

### Starten

```bash
pip install -r requirements.txt
streamlit run app.py          # http://localhost:8501
python -m pytest -q tests     # Handrechnung = Code, Regeln, Routing
```

Die CST-Excel-Datei wird **zur Laufzeit** gelesen (`cst/cst_data.py`). Gesucht wird in `CST_DATA_FILE`, `data/cst_data_*.xlsx` oder unter dem Originalnamen `CST_Case_Pitch_START_Hack_2026_*.pdf`. Achtung: Die Case-Dateien haben vertauschte Endungen; diese «.pdf» ist in Wirklichkeit die Excel-Datei. Im Code steht keine einzige CST-Zahl.

## 2. Systemgrenze und Ketten

Beide Ketten starten am Konsolidierungshub (Regel 3). Das Beladen am Konsolidierungshub zählt in beiden Ketten gleich und hebt sich auf (Schalter, falls die Mentoren das anders sehen).

```
Strasse:  KH ──LKW (Anfahrt d, Nachtfahrverbot >3,5 t)──► Touren in Kreis 4 ──► Kunde
CST:      KH ──Funicular (Hauptlauf, X CHF/EUP)──► DH ──2 Umschläge──► letzte Meile ──► Kunde
```

**Zentrale Ergebnisgrösse:**

$$\text{Margin} = c_{Strasse} - c_{Hub}\qquad[\text{CHF/EUP}]$$

Die CST-Kette ist konkurrenzfähig, solange der Hauptlauf höchstens $\text{Margin}$ pro Palette kostet (Regel 4).

## 3. Standorte

### Konsolidierungshubs (fix)

Die Konsolidierungshubs sind die **geplanten CST-Hub-Perimeter der ersten Teilstrecke Gäu – Zürich**. Quellen: Sachplan Verkehr, Teil unterirdischer Gütertransport (Bundesrat, Juni 2025) und Regierungsratsbeschluss Kanton Solothurn 2024/1033 (Hubs Neuendorf, Härkingen, Rickenbach als Zwischenergebnis, Niederbipp als Vororientierung). In Härkingen und Neuendorf stehen bereits grosse Verteil- und Paketzentren. Die Koordinaten sind Annahmen (ungefähre Zentren der Industriezonen).

| KH | Distributionshubs im Ring 45–55 km | Bester Hub | Margin |
|---|---|---|---|
| Härkingen (Standard) | 8 von 10 | Kreis 4 – Lagerstrasse | 86.9 |
| Neuendorf | 6 von 10 | Kreis 9 – Herdern | 81.9 |
| Rickenbach | 8 von 10 | Kreis 4 – Lagerstrasse | 78.6 |
| Niederbipp | 1 von 10 | Spreitenbach | 38.7 |

### Distributionshub-Kandidaten (optimiert)

10 Gewerbe- und Industrieflächen um Kreis 4, je mit Lagetyp (Innenstadt / Stadtrand). Der Lagetyp bestimmt die CST-Mietspanne (Datenpaket Blatt 3). **Ring-Bedingung (Team):** $45 \le d_{Luftlinie}(KH, DH) \le 55$ km, abschaltbar. Die Optimierung wählt im Ring den Kandidaten mit den tiefsten Hub-Kosten pro EUP:

$$DH^* = \arg\min_{DH \in Ring} c_{Hub}(DH)$$

Die Hauptlauf-Länge ist $L = d_{Luftlinie}(KH, DH) \cdot f_{Strecke}$ (Annahme $f = 1{,}1$), die Fahrzeit $L / 36$ km/h.

## 4. Nachfrage

- **Kunden:** echte POIs aus OpenStreetMap innerhalb der Kreis-4-Grenze (Cache `cst/assets/`, © OpenStreetMap-Mitwirkende, ODbL): **185 Restaurants, 43 kleine Lebensmittelhändler** (ohne Coop, Migros, Denner, Lidl, Aldi, Spar, Volg, Avec, Migrolino usw.). Fläche Kreis 4: 2,88 km².
- **Teilnahme** (Regler): deterministische Auswahl über einen Hash der OSM-ID. Mehr Teilnahme fügt nur Kunden hinzu, die Ergebnisse sind reproduzierbar.
- **Volumen:** Händler 1,0 EUP/Tag (350 kg/EUP), Restaurants 0,4 EUP/Tag in Rollcontainern (2 RC = 1 EUP, 250 kg/EUP). Alles Annahmen und als Regler einstellbar.
- **Versender:** A beliefert alle Händler sowie die «Überlappung» der Restaurants (je halbes Volumen), B beliefert alle Restaurants.
- **Zeitfenster** (Annahme):
  - Früh = [Tourstart 05:00, 07:00]
  - Morgen = [07:00, 10:00]
  - Tag = [10:00, 16:00]
  - 80 % der Händler im Frühfenster, 70 % der Restaurants im Morgenfenster.

## 5. Kostenmodell (Formeln)

### 5.1 Touren je Gruppe (Continuum Approximation)

Eine Gruppe besteht aus Versender (bzw. «gebündelt») × Zeitfenster $[a, b]$, mit $n$ Stopps, $E$ EUP, $W$ kg, Gebietsfläche $A$, Distanz Depot→Gebiet $d$, Fahrzeug mit Kapazität $Q_{EUP}, Q_{kg}$, Sätzen $c_{km}, c_h$ und Geschwindigkeiten $v_{Linie}, v_{Stadt}$.

| Grösse | Formel |
|---|---|
| Lokale Tourlänge (Daganzo) | $L = k \sqrt{n A} \cdot f_{Umweg,Stadt}$, $k = 0{,}75$ |
| Servicezeit | $S = n \cdot t_{Stopp} + \frac{W}{1000} \cdot t_{Entladen/t}$ (5 min/t: Swiss Post Cargo) |
| Frühester Start | schwere Fahrzeuge (> 3,5 t): $\max(t_{frühest}, 05{:}00)$ (Nachtfahrverbot 22–05 Uhr) |
| Abfahrt / Ankunft | $t_{ab} = \max(t_{frühest},\ a - d/v_{Linie})$, $t_{an} = t_{ab} + d/v_{Linie}$ |
| Nutzbare Fensterzeit | $U = b - t_{an}$ (≤ 0 → Fenster unerreichbar) |
| Touren | $m = \max\left(\left\lceil \max\left(\frac{E}{Q_{EUP}}, \frac{W}{Q_{kg}}\right)\right\rceil,\ \left\lceil \frac{L/v_{Stadt} + S}{U} \right\rceil\right)$ |
| Stunden | $h = m_{L}\,(t_{Laden} + 2d/v_{Linie}) + L/v_{Stadt} + S$ |
| Kilometer | $km = m_{L} \cdot 2d + L$ |
| Kosten | $C = km \cdot c_{km} + h \cdot c_h \cdot (1 + z_{off} \cdot \alpha_{off})$ |

- $z_{off}$ = Off-Hours-Zuschlag (CST/Citytrans), $\alpha_{off}$ = Anteil der Fahrzeugstunden vor 07:00 oder nach 22:00.
- $m_L$ = verrechnete Anfahrten: Beim Hub ist $m_L = m$.
- **Faire Strassen-Baseline:** Ein Stückgut-LKW bedient auf derselben Fahrt auch Kunden ausserhalb von Kreis 4. Deshalb wird nur der Anteil der Anfahrt verrechnet, den Kreis 4 belegt:
  $$m_L = \min\left(m,\ \max\left(\frac{E}{Q_{EUP}\,\rho},\ \frac{W}{Q_{kg}\,\rho},\ \frac{L/v_{Stadt}+S}{U}\right)\right)$$
  mit Auslastung $\rho = 80\,\%$ (abschaltbar).
- **Fahrzeuge:** Touren werden sequenziell verkettet, solange sie ins Fenster und in die Schicht (9 h) passen.

### 5.2 Strasse

$$c_{Strasse} = \frac{\sum_{Gruppen} C \cdot (1 + z_{Diesel})}{E_{Tag}}$$

- Fahrzeug: LKW 18 t Diesel (CST-Sätze, Fixsatz inkl. Chauffeur), 15 EUP. Anfahrt $d = d_{Luftlinie}(KH, \text{Kundenschwerpunkt}) \cdot 1{,}25$, $v = 60$ km/h / Stau-Faktor.
- **Stau unter Vollkosten:** als längere Fahrzeit (Stau-Faktor × Stunden × Satz), **nicht** als %-Zuschlag, sonst würde Stau doppelt gezählt. Unter Marktpreisen: CST-Stauzuschlag in %.
- **Treibstoffkorrektur** (CST, ASTAG-Tabelle) auf Dieselfahrzeuge, abschaltbar.
- Kann ein schwerer LKW ein Fenster wegen des Nachtfahrverbots nicht erreichen, weicht der Versender auf Diesel-Lieferwagen aus (Hinweis in der App).
- Zeitfenster-Zuschläge der Preisliste (z. B. «bis 08:00») sind **Preise**. Sie stehen nicht in der Vollkostenrechnung, dienen aber als Beleg für die Zahlungsbereitschaft.

### 5.3 Hub-Kette (ohne Hauptlauf)

$$c_{Hub} = \frac{C_{letzte\,Meile} + C_{Umschlag} + C_{Off\text{-}Hours,Personal} + C_{Fläche}}{E_{Tag}}$$

**Umschlag pro EUP und Schritt (Vollkosten)**, aus den CST-Kostenarten (Blatt 4), **exkl. Gebäude/Miete**, damit die Fläche nicht doppelt zählt:
$$u = \sum_{i \ne Miete} \left(lo_i + \lambda(hi_i - lo_i)\right)\cdot w_i,\qquad w_{Personal} = \frac{\text{Lohn}\cdot(1+\text{Sozial})/\text{Std.}}{\text{CST-Personalkosten/h}}$$

- $\lambda$ = Position in der CST-Spanne (Regler), $w_i = 1$ sonst. Der Lohnregler wirkt also direkt auf den Umschlag.
- **Gekühlter Umschlag:** $u \cdot (1 + 20\,\%)$ (Annahme, Referenz Kühlfahrzeuge +20 %).
- $C_{Umschlag} = E \cdot s \cdot \big((1-\kappa)\,u + \kappa\, u_{kühl}\big)$, $s = 2$ Schritte (Regel 5: Entladen CST-Behälter + Laden letzte Meile), $\kappa$ = Kühlanteil.
- **Off-Hours Hub-Personal:** $E_{früh} \cdot s \cdot u_{Personal} \cdot z_{off}$.
- **Fläche:** $(E \cdot a_{EUP} + \#Fz \cdot a_{Fz}) \cdot p_{m^2} / \text{Betriebstage}$. $p_{m^2}$ aus der CST-Mietspanne der Lage, gewichtet mit Kühlfläche ≥ 200 CHF/m². Alternativ Neubau: $\frac{I}{GF}\cdot \frac{i}{1-(1+i)^{-n}}$ (CST-Referenzhub City, 40 J., 4 %).
- **Marktpreise:** 7 CHF pro Palettenbewegung (Citytrans) statt Vollkosten; CST-Stauzuschlag auf die letzte Meile (ausser Cargo-Bike).

### 5.4 Durchlaufzeit (Ø pro EUP, ab «Ware bereit am KH»)

$$T_{Strasse} = t_{Warten} + d/v_{Linie} + \tfrac12 \cdot \text{Zeit im Gebiet pro Tour}$$
$$T_{Hub} = L/v_{Funicular} + s \cdot t_{Umschlag} + t_{Puffer} + d_{DH}/v_{Stadt} + \tfrac12 \cdot \text{Zeit im Gebiet pro Tour}$$

Die Funicular verschickt jede Palette sofort (Takt 2 s). Der LKW wartet auf Ladung oder eine feste Abfahrt (Annahme 2 h).

### 5.5 Routenoptimierung (OR-Tools)

CVRPTW mit Depot = DH (bzw. KH für die Strasse):
- **Distanzen:** Luftlinie × Umwegfaktor; Zeit = Distanz / Geschwindigkeit; Servicezeit wie oben.
- **Restriktionen:** Kapazität in EUP×100 und kg, harte Zeitfenster, Schichtdauer ≤ 9 h, Start ≥ 05:00 für schwere Fahrzeuge.
- **Zielfunktion:** $\sum km \cdot c_{km}$ + Einsatzdauer (inkl. Warten) $\cdot\, c_h$ + Fixkosten Beladen.
- Lieferungen grösser als eine Fahrzeugladung werden aufgeteilt (Cargo-Bike).
- **Validierung des analytischen Modells:** E-Lieferwagen OR-Tools **36,1** vs. Formel **36,9** CHF/EUP; E-LKW 40,1 vs. 42,9. Die Formel ist also verlässlich genug für die Live-Regler.

## 6. Ergebnisse v1.0.0 (Standardwerte, Vollkosten)

Konsolidierungshub Härkingen → Distributionshub Kreis 4 Lagerstrasse (Innenstadt), Hauptlauf 59 km (99 min), 87 Stopps, 52,8 EUP/Tag.

| | Strasse | Hub-Kette |
|---|---|---|
| Kosten pro EUP | **142.04** | **55.10** (ohne Hauptlauf) |
| davon Fahrzeuge | 131.52 + 10.52 Diesel | 36.86 letzte Meile |
| davon Umschlag / Fläche | – | 11.39 + 0.80 Off-Hours / 6.06 |
| Ø Durchlaufzeit | 4,1 h | 2,6 h |
| Touren in Kreis 4 | 13 schwere LKW | 21 E-Lieferwagen-Touren, 0 LKW |
| Hub-Personal | – | 0,7 FTE, 10 Fahrzeuge/Fahrer |

**→ Maximal zulässiger Hauptlauf: Margin ≈ 87 CHF/EUP.**

| Variante | Strasse | Hub | Margin |
|---|---|---|---|
| Standard | 142.0 | 55.1 | 86.9 |
| Nur Morgen- und Tagfenster | 83.5 | 47.8 | **35.8** |
| Ohne Bündelung | 142.0 | 61.0 | 81.0 |
| Marktpreise | 151.6 | 60.7 | 90.9 |
| Hub am Stadtrand (Altstetten) | 142.0 | 81.2 | 60.8 |
| Cargo-Bike | 142.0 | 69.4 | 72.7 |
| E-LKW 18 t letzte Meile | 142.0 | 59.8 | 82.2 |
| Strasse ohne anteilige Anfahrt | 175.2 | 55.1 | 120.1 |

**Interpretation:**
1. Der grösste Hebel ist das **Zeitfenster**. Vor 07:00 kommt der LKW wegen des Nachtfahrverbots nach 50+ km erst um ~06:00 an und braucht viele parallele Fahrzeuge. Ohne Frühfenster sinkt Margin von 87 auf 36 CHF.
2. Ein **Innenstadt-Hub** schlägt den Stadtrand deutlich (55 vs. 81 CHF/EUP). Die höhere Miete wird durch die kurze letzte Meile mehr als kompensiert.
3. **Bündelung** spart ~6 CHF/EUP; der Effekt wächst mit der Überlappung der Versender.
4. **Cargo-Bikes** sind für palettierte Lebensmittel teurer (viele Split-Fahrten); E-Lieferwagen sind die Standardwahl.
5. **Sensitivste Treiber** (Tornado): Umwegfaktor Strasse, LKW-Geschwindigkeit, Zeit pro Stopp, Stau. Das sind Annahmen der Strassen-Baseline, die der geplante Backtest mit historischen Verkehrsdaten absichern soll.

## 7. Grenzen und offene Punkte (ehrlich)

- **Continuum Approximation** statt exakter Touren im Kostenmodell (validiert gegen OR-Tools, siehe 5.5).
- **Distanzen** als Luftlinie × Umwegfaktor, noch kein Strassennetz (OpenRouteService/OSRM geplant).
- **Volumen** sind Annahmen. Die Kunden sind real (OSM), aber nicht alle sind tatsächliche Abnehmer.
- **Läuft die Funicular nachts?** Mentorenfrage; davon hängt das Frühfenster ab.
- Der **Emissionsfaktor LKW 18 t** ist ein Platzhalter bis zum Eintrag aus mobitool v3.1. Die CO₂e-Werte sind reine Betriebsemissionen.
- **Fahrer-Personalkosten** stecken im CST-Fixsatz; der Lohnregler wirkt nur auf das Hub-Personal.
- Koordinaten der Hubs sind ungefähr.

## 8. Roadmap ab v1.0.0

| Version | Inhalt |
|---|---|
| 1.1 | SimPy-Hubsimulation (zweiter Wahl-Pflichtteil): Behälterankünfte im 2-s-Takt, Umschlag, Personal, Engpässe, Störfälle (Funicular-Ausfall, Nachfragespitze) |
| 1.2 | Backtest Durchlaufzeit mit historischen Zähldaten Stadt Zürich (Stundenwerte seit 2012) + TomTom-Reisezeiten |
| 1.3 | Zahlungsbereitschaftsmatrix (Versender vs. Empfänger), Zusatzerträge, Pilot-Kalkulation |
| 1.4 | Strassennetz-Distanzen (OSRM), mobitool-v3.1-Faktoren, Feinschliff Pitch-Ansichten |

## 9. Quellen

- CST-Datenpaket START Hack 2026 (Blätter 1–8) und Case-Handbuch (lokal, nicht publizieren)
- Sachplan Verkehr, Teil unterirdischer Gütertransport (Bundesrat, 2025); RRB Kanton Solothurn 2024/1033
- OpenStreetMap-Mitwirkende (ODbL): POIs und Grenze Kreis 4
- Daganzo, C. F. (1984): *The length of tours in zones of different shapes*, Transportation Research B
- Google OR-Tools (Routing-Solver)
