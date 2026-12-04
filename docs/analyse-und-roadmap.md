# CST-Case START Hack 2026: Analyse, Modellwahl und Roadmap

> Internes Teamdokument. Enthält Zahlen aus dem CST-Datenpaket, die nur für diesen Hack verwendet werden dürfen: nicht publizieren, nach dem Event löschen.

## 1. Der Case in einem Satz

Wir müssen zeigen, **wie die letzte Meile ab einem städtischen Distributionshub organisiert sein muss**, damit die gestufte CST-Kette (Konsolidierungshub, Freight Funicular, Distributionshub, letzte Meile) **pro Europalette bei Kosten und Durchlaufzeit** mit dem direkten LKW mithält. Ausserdem müssen wir herleiten, **was der Hauptlauf (Funicular) pro Palette höchstens kosten darf**.

Es geht also nicht um die Funicular selbst. Sie ist die Unbekannte, nach der wir auflösen.

## 2. Was die Jury bewertet (und was daraus folgt)

| Kriterium | Gewicht | Konsequenz für uns |
|---|---|---|
| Wirtschaftlichkeit | 35 % | Saubere, nachvollziehbare TCO-Rechnung, eine konsistente Kostenbasis, Sensitivitäten, klar hergeleiteter max. Hauptlaufpreis, Durchlaufzeitvergleich |
| Machbarkeit | 25 % | Heutige Fahrzeuge, Schweizer Arbeitsrecht, Nachtfahrverbot >3,5 t (22–05 Uhr), Sonntagsfahrverbot, Schichten realistisch |
| Prototyp | 15 % | Läuft live, die Jury ändert eine Annahme (z. B. Paletten pro Stopp) und sieht die Wirkung **sofort**; Logik nachvollziehbar |
| Innovation | 15 % | Geschäftsmodelle, Partnerschaften, Technologie geschickt kombiniert |
| Pilot | 10 % | Schnell, günstig, klare KPIs und Erfolgskriterien |

**60 % der Punkte** gehen an Rechnung und Machbarkeit. Erklärbarkeit und Live-Reaktion sind wichtiger als Modellraffinesse.

**Pflichtteile des Prototyps:** Kostenmodell **plus mindestens eines** von Routenoptimierung (VRP mit Zeitfenstern und Kapazitäten) und Simulation (Flüsse, Wartezeiten, Engpässe, Personal über einen Tag). Digital Twin (Streamlit) ist ein Bonus.

**Sechs Business-Fragen**, die das Modell beantworten muss: Break-even (Paletten pro Stopp, Stoppdistanz, Tagesvolumen), max. Hauptlaufkosten, Bündelungseffekt, Hub-Lage (Stadtrand vs. Innenstadt), Ladeeinheit (EUP, Rollcontainer, Micro-Hub-Box) inkl. Umschlagkosten, Zahlungsbereitschaft (Versender vs. Empfänger).

**Vier Deliverables plus Prototyp:** TCO-Vergleich mit Durchlaufzeit, Betriebskonzept (typischer Tag), Zahlungsbereitschaftsmatrix plus Zusatzerträge, Minimum Viable Pilot.

## 3. Datenlage

### Was CST liefert

| Blatt | Inhalt | Wichtigste Werte |
|---|---|---|
| 1_Strasse | LKW-Sätze und Zuschläge | 18 t Diesel 1.36 CHF/km + 90.92 CHF/h; Stau +7.28 %; Treibstoff +8 % (nur Diesel); Zustellung bis 08:00 **+80 CHF/Sendung**, bis 10:00 +50; Off-Hours +50 % auf Stundensätze |
| 2_Fahrzeugkosten | Letzte-Meile-Fahrzeuge | E-Lieferwagen 3,5 t: 0.48 CHF/km + 69.02 CHF/h, **Nutzlast nur 0,85 t**; E-LKW 18 t: 1.23 + 97.68, 6,8 t; E-Cargo-Bike: **unsere Annahme** |
| 3_Hubflaechen | Mieten pro m² und Jahr | Peripherie 70–110, Stadtrand 110–150, Innenstadt 150–260, Kühlung ≥ 200; zwei Referenz-Neubauten (Bauen vs. Mieten) |
| 4_Umschlag | Umschlagkosten | Vollkosten 4.05–9.30 CHF/EUP (exkl. Miete 3.25–7.30); Marktpreis 7 CHF pro Bewegung, also Cross-Dock 14 CHF |
| 5_System | Funicular | 1 EUP oder 2 Rollcontainer pro Behälter, Takt 2 s, 1'800 Behälter/h/Richtung, 10 m/s (1,67 min/km, 50 km in 83 min), Referenzdistanz 50 km |
| 6/7 | Hub, Gebiet, Volumen | **Leer, alles unsere Annahmen** |
| 8_Personal_Emissionen | Lohn, CO2 | Lagerlohn 58'300 CHF × 1,19 / 1'900 h = **36.51 CHF/h** (Markt 94 CHF/h); Diesel-Lieferwagen 0.38 kg CO2e/km, LKW 3,5–7,5 t 1.191; ewz-Strom 0.017 kg/kWh |

### Was fehlt (wir müssen es annehmen und kennzeichnen)

- Nachfrage: Paletten pro Tag, Kunden, Lieferfenster, Kühlanteil (aus OSM/BFS/Open Data Zürich ableiten)
- Hub-Standort, Fläche, Rampen, Ladeinfrastruktur
- E-Cargo-Bike-Kosten und -Kapazität, Palettenkapazität aller Fahrzeuge
- Umschlagzeiten, Entladen des CST-Behälters, gekühlter Umschlag
- Emissionsfaktoren 18 t/40 t, E-Fahrzeuge, Cargo-Bikes (mobitool v3.1 herunterladen)

**Wichtigste Folgerung:** Es gibt **keine historischen Daten**, nur Kostensätze und Annahmen. Das ist für jede Modellwahl entscheidend (siehe Abschnitt 5).

### Achtung: vertauschte Dateiendungen

Die Dateien im Repo haben falsche Endungen: «Pitch» (.pdf) ist die Excel-Datei mit den Daten, «Data Pack» (.xlsx) ist ein Word-Dokument (mobitool-Hinweis), «Emission factors» (.docx) ist das deutsche Handbuch (PDF). Vor dem Einlesen umbenennen.

## 4. Die ökonomische Kernlogik (der eigentliche Knackpunkt)

Beide Ketten starten am Konsolidierungshub. Pro Palette:

```
Strasse:   LKW-Vorlauf (2 × ~50 km, ~2 h)  + Stadttour  + Zuschläge (Stau, Diesel, Zeitfenster, Off-Hours)
Hub:       Hauptlauf (X)  + Umschlag am Distributionshub (Entladen CST-Behälter + Laden letzte Meile)  + Stadttour ab Hub
```

**Max. zulässiger Hauptlauf X = Strassenkosten − letzte Meile − zusätzlicher Umschlag.**

Grobrechnung mit CST-Sätzen (18 t, 14 EUP pro Tour, 50 km Distanz, Hub 5 km vom Gebiet, ohne Zeitfenster-Zuschläge):

| EUP pro Stopp | Strasse (CHF/EUP) | Letzte Meile E-18 t | Umschlag zu Vollkosten (≈ 10.60) | Umschlag zu Marktpreis (28) |
|---|---|---|---|---|
| 1 | 87.2 | 66.6 | **max. X ≈ 10** | **max. X ≈ −7** |
| 2 | 58.6 | 38.4 | **≈ 10** | **≈ −8** |
| 4 | 46.4 | 26.3 | **≈ 9** | **≈ −8** |

Was diese Tabelle zeigt:

1. **Mit gleichem Fahrzeug und gleicher Tour spart das Hub-Modell nur den Vorlauf, etwa 20 CHF/EUP.** Das reicht knapp für den Umschlag. Die Wahl der Kostenbasis (Vollkosten oder Marktpreise) dreht das Vorzeichen. Regel 6 verlangt, dass wir **eine** Basis durchziehen und begründen.
2. **Gewinnen kann die Kette nur über Hebel, die der direkte LKW nicht hat:**
   - **Bündelung:** Mehrere Versender teilen eine Tour; mehr Paletten pro Stopp an gemeinsamen Adressen; höhere Auslastung statt halbleerer Direkt-LKW.
   - **Zeitfenster und Nacht:** Der Strasse kostet «bis 08:00» +80 CHF pro Sendung und Off-Hours +50 %. LKW über 3,5 t dürfen von 22 bis 05 Uhr nicht fahren. Ein Hub mit E-Lieferwagen/Cargo-Bikes kann früh am Morgen liefern. Für Gastro und Bäckereien (vor 07:00) ist das **der grösste einzelne Hebel**.
   - **Mehr Touren pro Schicht:** Ein Fahrzeug, das nur in der Stadt fährt, schafft 2–3 Touren statt einer (kein 2-h-Vorlauf).
   - **Kein Stauzuschlag** auf Cargo-Bikes, keine Diesel-Zuschläge auf E-Fahrzeuge.
   - **Zusatzerträge:** Retouren, Leergut, Hubflächen-Vermietung, kommunale Dienste.
3. **Die Fahrzeugkapazität ist eng:** Ein E-Lieferwagen 3,5 t trägt nur 0,85 t, also realistisch 1–3 EUP. Die Ladeeinheit (EUP vs. Rollcontainer) ist deshalb eine echte Designentscheidung, nicht ein Detail.

## 5. Diskussion: GNN als grundlegendes Lösungsmodell?

### Was ein GNN hier leisten könnte

Ein Graph Neural Network arbeitet auf Graphen (Knoten = Kunden/Hubs, Kanten = Strassenverbindungen). Mögliche Einsätze im Case:

| Einsatz | Idee | Bewertung |
|---|---|---|
| **A. Routen lernen (Neural VRP)** | GNN/Attention-Modell erzeugt Touren statt OR-Tools | ❌ Schlechter als OR-Tools bei unseren Grössen (10–200 Stopps); Zeitfenster, Kapazität und Arbeitszeitregeln nur weich eingehalten; braucht Training auf synthetischen Instanzen |
| **B. Nachfrage schätzen** | GNN über OSM-Gebäude/POIs sagt Paletten pro Adresse voraus | ❌ Keine Labels (keine echten Liefervolumen); ein GNN würde nur unsere eigenen Annahmen nachlernen |
| **C. Surrogat für Tourkosten** | GNN lernt aus vielen OR-Tools-Läufen «Szenario → Kosten pro EUP», für sofortige Reaktion auf Schieberegler | ⚠️ Technisch sinnvoll, aber die analytische Continuum Approximation (siehe unten) leistet dasselbe exakt erklärbar und ohne Training |
| **D. Kanten vorfiltern für den Solver** | GNN sagt wahrscheinliche Kanten voraus und beschleunigt OR-Tools | ❌ Lohnt erst bei tausenden Stopps |

### Gegen ein GNN als Kern sprechen

1. **Keine Trainingsdaten.** Alles, was es gibt, sind Kostensätze und unsere Annahmen. Ein GNN würde nur lernen, was wir ihm vorher synthetisch eingegeben haben.
2. **Die Jury bewertet Nachvollziehbarkeit** (35 % Wirtschaftlichkeit, Prototyp «Logik nachvollziehbar»). «Kosten pro Palette = 41.20 CHF, weil das Netz das sagt» kostet Punkte. Jede Zahl muss sich auf CST-Sätze und gekennzeichnete Annahmen zurückführen lassen.
3. **Harte Restriktionen** (Zeitfenster, Kapazität, Nachtfahrverbot, Arbeitszeit) sind für exakte Optimierer Standard und für GNNs schwer garantierbar. Machbarkeit ist 25 %.
4. **Problemgrösse:** Ein Quartier mit 20–150 Stopps löst OR-Tools in Sekunden nahezu optimal. Ein GNN bringt keinen Geschwindigkeits- oder Qualitätsvorteil.
5. **Zeitbudget:** Ein GNN zu trainieren und zu validieren frisst einen grossen Teil des Hacks, ohne dass ein Pflichtteil erfüllt ist.

### Für ein GNN spricht

- Innovationspunkte (15 %), aber nur, wenn es ein echtes Problem löst und erklärbar bleibt.
- Skalierung auf die ganze Stadt/Schweiz als Zukunftsbild (viele Hubs, tausende Stopps).

### Empfehlung

**Kein GNN als Grundmodell.** Stattdessen ein dreistufiges, erklärbares Modell:

1. **Analytisches Kostenmodell (Kern, Pflicht):** Formeln direkt aus den CST-Sätzen. Für die Tourlänge die **Continuum Approximation nach Daganzo**: Tourlänge ≈ 2 × Distanz Hub-Gebiet × Anzahl Touren + k × √(Stopps × Fläche), mit k ≈ 0,7–0,9. Das reagiert sofort auf jeden Regler und lässt sich an der Tafel erklären.
2. **Routenoptimierung mit OR-Tools (VRPTW):** echte Touren mit Zeitfenstern, Kapazitäten (EUP und Gewicht), mehreren Fahrzeugtypen, Distanzen aus OpenRouteService/OSRM. Dient auch zur **Kalibrierung von k** im analytischen Modell.
3. **SimPy-Simulation des Hubs:** Ankünfte aus der Funicular (Takt 2 s), Entladen, Bereitstellung, Beladen, Personal und Schichten, Engpässe, Szenarien (Nachfragespitze, Funicular-Ausfall).

Damit sind **beide** wahlweisen Pflichtteile erfüllt (stärker als nur einer), und der Digital-Twin-Bonus fällt mit Streamlit fast nebenbei ab.

**Falls ihr trotzdem ML zeigen wollt:** Option C als **optionales Zusatzmodul ganz am Ende**, nur wenn alles andere steht. Ein kleines Modell lernt aus z. B. 2'000 OR-Tools-Läufen «Szenario → Kosten/EUP» und wird im Pitch **gegen die Formel validiert** («das Surrogat liegt im Mittel X % neben dem Optimum»). Das ist ehrlich und zeigt Skalierbarkeit, ohne das Kernmodell zu gefährden.

## 6. Empfohlenes Szenario

**Zürich, Kreis 1/4/5 (Altstadt, Langstrasse, Zürich-West): Gastronomiebedarf plus gekühlte Frischware**, exakt dem Beispiel im Handbuch nachgebaut:

- **Schritt 1:** Café- und Bäckereikette, 10 Filialen, je ca. 2 EUP vor 07:00.
- **Schritt 2:** Früchte- und Gemüsehändler kommt dazu, beliefert Restaurants und Läden im selben Quartier, teils dieselben Adressen. So lässt sich der **Bündelungseffekt** direkt zeigen.

Warum dieses Szenario:

- **Frühe Zeitfenster** sind der stärkste Hebel gegen die Strasse (+80 CHF/Sendung «bis 08:00», Off-Hours +50 %, Nachtfahrverbot >3,5 t).
- **Hohe Dichte** an Restaurants/Cafés (aus OSM messbar), enge Strassen, Lieferzonen, sinnvoll für E-Lieferwagen und Cargo-Bikes.
- **Kühlware** erzwingt die interessante Frage «gekühlt und ungekühlt auf einer Tour» (z. B. isolierte Rollcontainer mit Kühlakkus).
- **Rollcontainer** passen auf die letzte Meile besser als EUP (2 pro CST-Behälter, passen in Lieferwagen und Cargo-Trailer).
- Die Jury hat das Beispiel selbst geschrieben; wir zeigen, dass wir es zu Ende gerechnet haben.

Für die Frage **Hub-Lage** zwei Varianten rechnen: Stadtrand (z. B. Altstetten/Hardfeld, Miete 110–150 CHF/m²) vs. Innenstadt (150–260 CHF/m², kürzere Touren, Cargo-Bikes möglich).

## 7. Systemarchitektur des Prototyps

```
data/           Parameter (CST vs. Annahmen getrennt, jede Annahme mit Quelle), gitignored
model/
  params.py     zentrale Parameterklasse, Kennzeichnung CST/Annahme
  cost.py       TCO pro EUP Strasse vs. Hub, max. Hauptlauf, Durchlaufzeit
  approx.py     Continuum Approximation (Tourlänge, Touren, Fahrzeuge)
  routing.py    OR-Tools VRPTW (Zeitfenster, Kapazität EUP + kg, Flotte gemischt)
  sim.py        SimPy-Hub: Behälter-Ankünfte, Umschlag, Personal, Beladung
  demand.py     Nachfrage aus OSM (Overpass: amenity=restaurant/cafe/bakery …)
  emissions.py  mobitool-Faktoren, Lärm-/LKW-Fahrten-Bilanz für die Stadt
app.py          Streamlit: Regler, Kosten-Wasserfall, Karte mit Touren, Sim-Ansicht, Sensitivitäten
```

**Ansichten im Streamlit-Dashboard:**

1. **Kosten-Wasserfall** Strasse vs. Hub pro EUP, mit der **Linie des max. zulässigen Hauptlaufs**
2. **Regler**: Paletten pro Stopp, Tagesvolumen, Stundenlohn, Kostenbasis (Vollkosten/Markt), Distanz, Stauzuschlag, Fahrzeugmix, Hub-Lage, Anzahl Versender
3. **Tornado-Diagramm** der Sensitivitäten und **Break-even-Kurven** (EUP pro Stopp × Tagesvolumen)
4. **Karte** mit optimierten Touren (Folium/pydeck)
5. **Typischer Tag**: Gantt der Schichten und Fahrzeuge, Hub-Auslastung aus der Simulation
6. **Durchlaufzeit** Strasse vs. Hub (Funicular 1,67 min/km plus Umschlag- und Wartezeiten)
7. **Öffentlicher Nutzen**: eingesparte LKW-Fahrten, km, CO2e

## 8. Roadmap

Annahme: ca. 36 h Hackzeit, 4 Personen. Rollen: **A Ökonomie/Kostenmodell**, **B Routing/Daten**, **C Simulation/App**, **D Business/Pitch**.

### Phase 0: Klären und aufsetzen (h 0–3)

- [ ] Alle: Handbuch lesen, Szenario fixieren (Empfehlung oben)
- [ ] D: **Mentorfragen** sammeln und früh stellen (siehe Abschnitt 10)
- [ ] C: Repo-Gerüst, Python-Umgebung (ortools, simpy, streamlit, pandas, osmnx/requests), Dateien umbenennen und nach `data/` (gitignored)
- [ ] A: Parameterdatei mit allen CST-Werten und Kennzeichnung CST/Annahme
- **Meilenstein:** Szenario und Kostenbasis (Vollkosten vs. Markt) entschieden

### Phase 1: Kostenmodell als Rückgrat (h 3–10)

- [ ] A: Strassen-Benchmark pro EUP (Vorlauf, Tour, alle Zuschläge, Zeitfenster)
- [ ] A: Hub-Kette pro EUP (Umschlag, Hubfläche, Personal, letzte Meile) und **max. Hauptlauf X**
- [ ] A: Continuum Approximation für Tourlänge und Fahrzeugbedarf
- [ ] B: Nachfrage aus OSM für Kreis 1/4/5 (Cafés, Bäckereien, Restaurants, Läden) mit Volumenannahmen
- [ ] B: Fahrzeugannahmen recherchieren (Cargo-Bike-Kosten, Kapazitäten in EUP/Rollcontainern/kg)
- [ ] C: Streamlit-Grundgerüst mit Reglern und Wasserfall
- **Meilenstein (h 10):** Jury-Demo-Kern läuft: Regler ändern, Kosten pro EUP reagiert sofort

### Phase 2: Routing und Simulation (h 10–22)

- [ ] B: OR-Tools VRPTW mit Zeitfenstern, EUP- und Gewichtskapazität, gemischter Flotte; Distanzmatrix aus OpenRouteService/OSRM
- [ ] B: Bündelungsexperiment: 1 Versender → 2 → n auf denselben Touren
- [ ] A: k-Faktor der Approximation an OR-Tools kalibrieren; Hub-Lage Stadtrand vs. Innenstadt
- [ ] C: SimPy-Hub: Funicular-Ankünfte, Entladen, Bereitstellung, Beladung, Personalschichten; Engpässe und Wartezeiten
- [ ] D: Zahlungsbereitschaftsmatrix (Versender vs. Empfänger × Premium-Merkmale), Zusatzerträge
- **Meilenstein (h 22):** alle sechs Business-Fragen haben eine Zahl

### Phase 3: Integration und Szenarien (h 22–30)

- [ ] C: Routing-Karte, Tagesansicht (Gantt) und Sim-Ergebnisse in die App
- [ ] C: Szenarien-Buttons: Nachfragespitze, Funicular-Ausfall (Digital-Twin-Bonus)
- [ ] A: Sensitivitäten (Tornado), Break-even-Kurven, Durchlaufzeitvergleich
- [ ] B: Emissionen und öffentlicher Nutzen (mobitool v3.1)
- [ ] D: Pilot (Quartier, Dauer, Kosten, KPIs, Partner) und Pitch-Story
- [ ] Optional, nur wenn alles steht: ML-Surrogat (Abschnitt 5, Option C)
- **Meilenstein (h 30):** Feature-Freeze

### Phase 4: Härten und Pitch (h 30–36)

- [ ] Alle: Annahmen-Tabelle (CST vs. eigene, mit Quelle) fertig und in der App sichtbar
- [ ] Demo-Probe: die Jury ändert «Paletten pro Stopp», das Ergebnis muss stabil sein
- [ ] Folien: Szenario → TCO und max. Hauptlauf → Bündelung → Betriebskonzept → Zahlungsbereitschaft → Pilot
- [ ] Fallback: Screenshots/Video, falls Live-Demo hakt; App lokal ohne Internet lauffähig (Distanzmatrix cachen)

## 9. Risiken und Gegenmassnahmen

| Risiko | Wirkung | Gegenmassnahme |
|---|---|---|
| Ergebnis «Hub verliert» | Pitch wirkt schwach | Ehrlich zeigen, **unter welchen Bedingungen** er gewinnt (Break-even-Kurven); genau das fragt die Jury |
| Kostenbasis gemischt (Vollkosten vs. Markt) | Abzug bei Wirtschaftlichkeit | Eine Basis, umschaltbar in der App, im Pitch begründet |
| OpenRouteService-Limit/Ausfall bei der Demo | Demo bricht | Distanzmatrix vorab cachen, Fallback Haversine × Umwegfaktor 1,3 |
| Fahrzeugkapazität unterschätzt (0,85 t Lieferwagen) | Machbarkeit fraglich | Gewicht und Volumen als zwei Kapazitäten im VRP |
| Arbeitsrecht/Fahrverbote vergessen | Abzug Machbarkeit | Regeln als harte Restriktionen in Routing und Schichtplanung |
| Zu viel Scope (GNN, 3D-Twin) | Pflichtteile unfertig | Meilensteine einhalten; ML erst nach Feature-Freeze |
| CST-Daten im Repo committet | Regelverstoss | Daten in `data/` und `.gitignore`; nach dem Event löschen |

## 10. Offene Fragen an die CST-Mentoren

1. Welche Kostenbasis bevorzugt die Jury: Vollkosten (Spanne 4.05–9.30) oder Marktpreise (Cross-Dock 14 CHF)?
2. Zählt das Beladen des CST-Behälters am Konsolidierungshub als zusätzlicher Umschlag gegenüber dem Beladen des LKW, oder heben sich die beiden auf?
3. Wo sind Distributionshubs in Zürich realistisch geplant (Stadtrand vs. Innenstadt), und gibt es einen Zugang (Lift, unterirdische Verbindung) mit bekannten Umladezeiten?
4. Betriebszeiten der Funicular: läuft sie nachts (wichtig für Frühlieferungen vor 07:00)?
5. Dürfen wir annehmen, dass Rollcontainer ohne Umpacken vom CST-Behälter direkt auf die letzte Meile gehen?

## 11. Datenschutz und Regeln zum CST-Material

- CST-Dateien nur für diesen Hack verwenden, **nicht committen und nicht publizieren**, nach dem Event löschen.
- Empfehlung: Dateien nach `data/` verschieben und `data/` in `.gitignore` aufnehmen.
