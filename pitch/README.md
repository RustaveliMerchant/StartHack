# Pitch: was der Hauptlauf kosten darf

Dieser Ordner enthält alle Erkenntnisse aus dem Modell für den Pitch: Grafiken, Zahlen und Begründungen. Alle Zahlen sind gerechnet, keine ist von Hand eingetippt.

```
pip install -r pitch/requirements.txt
python -m pitch.build_pitch        # erzeugt img/*.png, kennzahlen.json, KENNZAHLEN.md, index.html
```

- **[index.html](index.html):** Übersichtsseite mit allen Grafiken. Im Browser öffnen.
- **[img/](img/):** Grafiken einzeln als PNG für die Folien.
- **[KENNZAHLEN.md](KENNZAHLEN.md):** alle Werte als Tabellen.
- **[analysis.py](analysis.py):** welche Szenarien gerechnet werden.

Grundlage ist Prototyp v1.6.0 mit Startwerten: Härkingen → Distributionshub (DH) → letzte Meile, Vollkosten. Die Zahlen unten sind auf ganze Franken gerundet. Ändert sich das Modell, das Skript neu laufen lassen; die Zahlen in diesem Text dann mit KENNZAHLEN.md abgleichen.

---

## 1. Die Kernaussage

**Margin = Kosten Strasse − Kosten CST-Kette ohne Hauptlauf.** Margin ist der Betrag pro EUP, den Hauptlauf und Funicular kosten dürfen, damit CST für den Versender nicht teurer ist als der LKW.

![KPIs](img/01_kpis.png)

| | Kreis 4 | Ganz Zürich |
|---|---:|---:|
| Strasse (heute, LKW direkt) | 137 CHF/EUP | 165 CHF/EUP |
| CST-Kette ohne Hauptlauf | 51 CHF/EUP | 55 CHF/EUP |
| **Margin** | **86 CHF/EUP** | **110 CHF/EUP** |
| + Zahlungsbereitschaft (Zeitfenster, emissionsfrei …) | +6 | +6 |
| + Zusatzerträge (Retouren, Leergut, Fläche) | +4 | +4 |
| **Margin inkl. Erträgen** | **96 CHF/EUP** | **119 CHF/EUP** |
| Budget für den Hauptlauf pro Jahr | 1,2 Mio. CHF | 9,9 Mio. CHF |
| Weniger schwere LKW-Fahrten im Gebiet | 11 pro Tag | 76 pro Tag |
| CO₂e im Betrieb (Stadtverkehr) | −1,6 t pro Tag | −12,9 t pro Tag |

**Pitch-Satz:** «Für ganz Zürich darf der Tunnel bis 110 CHF pro Palette kosten und ist trotzdem günstiger als der LKW. Das sind rund 10 Mio. CHF pro Jahr, und gleichzeitig verschwinden 76 schwere LKW-Fahrten pro Tag aus der Stadt.»

## 2. Woher der Spielraum kommt

![Wasserfall Kreis 4](img/02_wasserfall_kreis4.png)
![Wasserfall Zürich](img/02_wasserfall_zuerich.png)

- **Der LKW ist teuer, weil er Fahrzeit bezahlt.** Fahrzeug- und Fahrerkosten machen 127 von 137 CHF/EUP aus (Kreis 4), Treibstoff 10. Er fährt ab Härkingen, steht im Stau, sucht Parkplätze und muss vor Ende des Nachtfahrverbots-Fensters fertig sein.
- **Bei CST bleibt fast nur die letzte Meile.** Die E-Lieferwagen kosten 36 CHF/EUP (Zürich: 40), Hubfläche, Kommissionieren und Behälter umladen zusammen etwa 15 CHF/EUP.
- **Zahlungsbereitschaft und Zusatzerträge sind ein Bonus, nicht die Basis.** Zusammen +10 CHF/EUP; die Mengen dahinter sind Annahmen (siehe docs/v1.5-zusatzertraege.md).

## 3. Pro und Contra: alle Erkenntnisse

![Pro und Contra](img/03_pro_contra.png)

Jede Zeile ändert genau eine Sache gegenüber den Startwerten. Balken = Kreis 4, Raute = ganz Zürich.

### Was für CST spricht (Margin steigt)

| Erkenntnis | ΔX Kreis 4 | ΔX Zürich | Warum |
|---|---:|---:|---|
| Strenge Lieferfenster (bis 06:30) | +90 | +126 | Der LKW schafft das Fenster nur mit mehr Fahrzeugen. CST liefert vom DH aus in Minuten. |
| Mehr Stau auf der Zufahrt | +63 (+30 %) | +89 | Nur der LKW fährt die 50 km über Autobahn und Stadtachsen. CST ist davon nicht betroffen. |
| Längere Stoppzeit LKW (Parkplatz, Ladezone) | +21 (+20 %) / +30 (+3 min) | +23 / +34 | Grosse Fahrzeuge brauchen länger zum Halten und Entladen. |
| Zufahrtsverbot > 3,5 t im Quartier | +30 | ±0 | In Kreis 4 muss der LKW auf Lieferwagen umsteigen. In ganz Zürich fährt das Modell schon mit gemischter Flotte. |
| LKW fährt nur fürs Gebiet (keine geteilte Anfahrt) | +18 | +4 | Ohne geteilte Tour muss der LKW die ganze Anfahrt allein tragen. |
| Mobility Pricing / LSVA +20 % | +7 | +9 | Wirkt nur auf Diesel-LKW-km. |
| Reservierte Ladezonen für E-Lieferwagen | +7 | +6 | Spart CST-Stoppzeit. |
| Marktpreise statt Vollkosten | +6 | +7 | Marktpreise für Umschlag und Fläche liegen unter den Vollkosten. |
| Günstige Hubfläche / Neubau | +1 | +1 | Fläche ist ein kleiner Posten. |

### Was gegen CST spricht (Margin sinkt)

| Erkenntnis | ΔX Kreis 4 | ΔX Zürich | Warum |
|---|---:|---:|---|
| Nachtfahrverbot gelockert (LKW ab 04:00) | −32 | −43 | **Grösstes politisches Risiko.** Dann hat der LKW mehr Zeit und braucht weniger Fahrzeuge. |
| Alle Empfänger akzeptieren ein gemeinsames Fenster | −30 | −51 | Die Strasse kann dann auch bündeln: Der Vorteil «CST bündelt, LKW nicht» schrumpft. |
| Schnellerer LKW auf der Autobahn (+20 %) | −18 | −24 | Kürzere Fahrzeit = günstiger LKW. Umgekehrt (−20 %): +47 bzw. +68. |
| E-Cargo-Bike statt E-Lieferwagen | −15 | −19 | Kleine Kapazität = viele Fahrten. Für Paletten ungeeignet. |
| Mehr Paletten je Laden / Restaurant (+20 %) | −10 / −7 | −13 / −9 | Grössere Mengen füllen den LKW besser. |
| Strasse bündelt ebenfalls (Kooperation der Grosshändler) | −7 | −10 | Wie oben: gleicher Bündelungseffekt für den LKW. |
| 3. Umschlag am Hub | −6 | −6 | Jeder Umschlag kostet. |
| Längere Stoppzeit letzte Meile (+20 %) | −4 | −5 | |
| E-LKW 18 t / Diesel-Lieferwagen statt E-Lieferwagen | −4 / −2 | −5 / −2 | Der E-Lieferwagen ist schon die günstigste Wahl. |
| Bündelung aus | −2 | −4 | Die Bündelung bringt allein wenig, weil die Touren kapazitätsgebunden sind. |
| Gesetzliche Pausen aus | −0,4 | −0,3 | Pausen treffen den LKW stärker als CST. Ohne Pausen verliert CST etwas. |

## 4. Impact der Variablen

![Impact Kreis 4](img/04_impact_kreis4.png)
![Impact Zürich](img/04_impact_zuerich.png)

Jede Zahl ±20 %, Rest bei den Startwerten. Das Ergebnis lässt sich in drei Gruppen teilen:

1. **Umfeld der Strasse (sehr stark, nicht steuerbar):** Tempo auf der Autobahn, Stau, Stoppzeit LKW. Diese drei bestimmen Margin mehr als alles andere. Daraus folgt: **CST lebt vom Stau und von engen Zeitfenstern.** Wird der LKW schneller, schrumpft der Vorteil.
2. **Mengen pro Kunde (mittel):** Paletten pro Laden oder Restaurant. Grosse Mengen pro Stopp helfen dem LKW.
3. **CST-Betrieb (klein bis mittel, steuerbar):** Stoppzeit letzte Meile, Beladen am Hub, Fahrzeugkapazität. Umschlagkosten, Miete und Löhne sind jeweils unter 1 CHF/EUP. **Die Hubkosten sind nicht das Problem.**

## 5. Was maximiert werden muss

![Hebel](img/11_hebel.png)

| Priorität | Ziel | Hebel | Wirkung |
|---|---|---|---|
| 1 | **Fahrzeit des LKW einsparen** | Gebiete mit langer Anfahrt und viel Stau wählen; Zufahrt über Stadtachsen meiden | bis +60 CHF/EUP |
| 2 | **Zeitfenster als Produkt verkaufen** | Anlieferung vor dem Morgenverkehr garantieren | +90 bis +126, wenn die Stadt das Fenster durchsetzt |
| 3 | **Stoppzeit der letzten Meile senken** | Ladezonen, Rollcontainer statt Paletten, eingespielte Fahrer | +5 bis +7 je 3 min |
| 4 | **Exklusive Bündelung über mehrere Versender** | Mehr Grosshändler auf dieselben Adressen | +23 (Kreis 4, 6 Versender), solange die Strasse nicht ebenfalls bündelt |
| 5 | **Nicht-Fahrkosten klein halten** | Keine zusätzlichen Umschläge, kein Neubau nötig | je bis −6 vermeiden |
| 6 | **Erträge dazunehmen** | Retouren, Leergut, Fläche, Zahlungsbereitschaft | +10 CHF/EUP |

Kurz: **Maximiert werden müssen die Fahrzeit, die der LKW einspart, und die Exklusivität der Bündelung.** Die Hubkosten zu senken bringt fast nichts.

## 6. Skalierungseffekt

### Kreis 4 → ganz Zürich

![Kreis 4 vs Zürich](img/05_kreis4_vs_zuerich.png)

| | Kreis 4 | Ganz Zürich | Faktor |
|---|---:|---:|---:|
| Fläche | 2,9 km² | 91 km² | ×32 |
| Kunden | 78 | 499 | ×6,4 |
| EUP/Tag | 53 | 348 | ×6,6 |
| Strasse CHF/EUP | 137 | 165 | +20 % |
| CST-Kette CHF/EUP | 51 | 55 | +8 % |
| **Margin** | **86** | **110** | **+27 %** |
| Budget Hauptlauf pro Jahr | 1,2 Mio. | 9,9 Mio. | ×8,4 |
| Touren LKW / CST pro Tag | 11 / 21 | 76 / 131 | |

**Warum ganz Zürich besser ist:** Der LKW muss in der grösseren Fläche länger durch die Stadt fahren, und seine Kosten pro EUP steigen um 20 %. Die CST-Kette fährt vom zentralen DH aus und steigt nur um 8 %. Das Jahresbudget wächst sogar stärker als die Menge (×8,4 gegenüber ×6,6), weil X pro EUP mitsteigt.

### Alle Kreise einzeln

![Kreise](img/06_kreise.png)

| Kreis | Kunden | EUP/Tag | Strasse | CST | Margin |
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

**Ehrliche Erkenntnis:** Kreis 4 ist für CST **nicht** das beste Pilotgebiet, gemessen an X pro EUP. Kreis 4 ist dicht, nahe am DH und hat viele Kunden. Dort ist auch der LKW effizient. Den grössten Spielraum pro EUP haben grosse, dünn belieferte Kreise (7, 2, 10), weil der LKW dort lange Wege mit wenig Ladung fährt. Für den Pilot spricht in Kreis 4 trotzdem die Menge (53 EUP/Tag) und der kurze Weg vom DH.

### Mehr Kunden im selben Gebiet

![Volumen](img/07_volumen.png)

| Teilnahme Läden und Restaurants | 10 % | 30 % | 60 % | 100 % |
|---|---:|---:|---:|---:|
| Kreis 4: EUP/Tag | 10 | 36 | 76 | 117 |
| Kreis 4: Margin | 83 | 83 | 80 | 79 |
| Ganz Zürich: EUP/Tag | 79 | 238 | 483 | 803 |
| Ganz Zürich: Margin | 130 | 106 | 99 | 93 |

**Ehrliche Erkenntnis:** Mehr Kunden helfen beiden Ketten, **dem LKW aber stärker.** Er fährt dann dichtere Touren. X pro EUP sinkt also mit der Teilnahme, das Jahresbudget (X × Menge) wächst aber stark: Für ganz Zürich bei 100 % Teilnahme etwa 93 × 803 × Betriebstage. Pro EUP ist CST in dünnen Märkten am stärksten, in Franken pro Jahr in dichten.

### Genereller Vergleich

| Frage | Kreis 4 | Ganz Zürich | Allgemein |
|---|---|---|---|
| Wann lohnt CST pro EUP am meisten? | dicht, nahe: knapp | grosse Fläche: deutlich | lange Wege, wenig Ladung pro Stopp, viel Stau |
| Wann lohnt CST absolut am meisten? | 1,2 Mio./Jahr | 9,9 Mio./Jahr | grosse Menge im ganzen Stadtgebiet |
| Wer gewinnt durch Dichte? | beide, der LKW mehr | beide, der LKW mehr | Dichte allein ist kein CST-Argument |
| Was skaliert schlecht? | – | DH-Kapazität: 63 Fahrzeuge an einem Hub | ab einer Stadtgrösse mehrere DH nötig |

**Pitch-Satz:** «CST gewinnt nicht durch Dichte, sondern dort, wo der LKW Zeit verliert. In Zürich ist das die ganze Stadt.»

## 7. Bündelung: der grösste Hebel und sein grösstes Risiko

![Versender](img/08_versender.png)

| Versender auf denselben Adressen | 1 | 2 | 4 | 6 |
|---|---:|---:|---:|---:|
| Kreis 4, LKW fährt getrennt (heute) | 79 | 93 | 100 | 102 |
| Kreis 4, LKW bündelt ebenfalls | 79 | 43 | 27 | 22 |
| Zürich, LKW fährt getrennt | 100 | 115 | 122 | 125 |
| Zürich, LKW bündelt ebenfalls | 100 | 46 | 26 | 20 |

- **Pro:** Jeder weitere Versender bringt mehr X, solange jeder Grosshändler heute seinen eigenen LKW schickt.
- **Contra:** Bündeln die Grosshändler auf der Strasse ebenfalls, fällt X auf ein Viertel. **Der Vorteil von CST ist zum grossen Teil die Bündelung, nicht der Tunnel.**
- **Konsequenz für den Pitch:** Nicht behaupten, CST sei per se günstiger. Sagen: «CST macht Bündelung möglich, die auf der Strasse aus Wettbewerbsgründen nicht stattfindet: neutrale Infrastruktur statt Kooperation unter Konkurrenten.»

## 8. Hebel maximieren: Stadtpolitik und Regulierung

![Politik](img/09_politik.png)

| Massnahme | Instrument | ΔX Kreis 4 | ΔX Zürich | Einordnung |
|---|---|---:|---:|---|
| **Lieferfenster Innenstadt bis 06:30** | Verkehrsanordnung der Stadt (Zeitfenster für Anlieferung) | +90 | +126 | Stärkster Hebel. Schwelleneffekt: Der LKW braucht plötzlich viel mehr Fahrzeuge. Als Grössenordnung lesen. |
| **Mehr Stau / Kapazitätsabbau** | Tempo 30, Busspuren, Velovorzugsrouten | +63 | +89 | Kein Ziel an sich, aber städtische Verkehrspolitik wirkt in diese Richtung. |
| **Parkraum für LKW reduzieren** | Ladezonen umwidmen, Begegnungszonen | +30 | +34 | Je Stopp +3 min. |
| **Zufahrtsverbot > 3,5 t** | Gewichtsbeschränkung im Quartier | +30 | ±0 | Wirkt dort, wo heute schwere LKW fahren. |
| **Mobility Pricing / höhere LSVA** | Bund (LSVA), Pilotprojekte Mobility Pricing | +7 | +9 | Wirkt, aber schwächer als erwartet: km-Kosten sind ein kleiner Teil. |
| **Reservierte Ladezonen für E-Fahrzeuge** | Signalisation, Parkierungsverordnung | +7 | +6 | Direkt in der Hand der Stadt, schnell umsetzbar. |
| **Hubfläche günstig bereitstellen** | Baurecht auf städtischem oder SBB-Areal | +1 | +1 | Hilft beim Standort, kaum bei den Kosten. |
| **Frühfenster ab 04:00 für E-Fahrzeuge** | Ausnahme vom Nachtfahrverbot | ±0 | ±0 | Bringt nichts, weil CST ohnehin rechtzeitig fertig ist. Nicht fordern. |
| **Risiko: Nachtfahrverbot lockern** | Bundesrecht (Nachtfahrverbot SVG Art. 2, VRV Art. 91) | −32 | −43 | Bekäme der LKW ab 04:00 Zugang, schrumpft der Vorteil um ein Drittel. **Gegen Lockerungen lobbyieren.** |

### Massnahmenpaket

![Paket](img/10_massnahmenpaket.png)

| Schritt (kumuliert) | Kreis 4 | Zürich |
|---|---:|---:|
| Heute | 86 | 110 |
| + Ladezonen für E-Lieferwagen | 93 | 116 |
| + Mobility Pricing Diesel-LKW | 100 | 125 |
| + weniger Parkraum für LKW | 132 | 161 |
| + Lieferfenster bis 06:30 | 250 | 324 |

**Forderungen an die Stadt (Reihenfolge nach Umsetzbarkeit):**

1. **Ladezonen für emissionsfreie Lieferfahrzeuge reservieren.** Schnell, günstig, +7 CHF/EUP.
2. **Ladezonen und Parkraum für schwere LKW in der Innenstadt reduzieren.** Passt zur Verkehrsberuhigung, +30.
3. **Anlieferzeitfenster vor dem Morgenverkehr festlegen** (Innenstadt, Fussgängerzonen). Grösster Hebel; politisch heikel, weil es auch das lokale Gewerbe trifft. CST bietet dafür die Alternative.
4. **Mobility Pricing und eine LSVA nach km und Emission unterstützen** (Bund, Pilotversuche).
5. **Bundesebene:** Nachtfahrverbot für Diesel-LKW nicht lockern, emissionsfreie Logistik nicht dem LKW gleichstellen.

## 9. Neue Kundengruppe: Grossverteiler

![Grossverteiler Volumen](img/12_grossverteiler_volumen.png)
![Grossverteiler Hubs](img/13_grossverteiler_hubs.png)

Die Kleinkunden in ganz Zürich bringen rund 350 EUP pro Tag; das Funicular kann deutlich mehr. Die nächste Kundengruppe sind die **243 Filialen der Grossverteiler** in den 12 Kreisen (Coop, Migros, Denner, Aldi, Lidl, Spar, avec, Manor, Globus; OpenStreetMap). Code: `cst/retail.py`, Tab «🏬 Grossverteiler», Details: docs/v1.6-grossverteiler.md.

| | Kleinkunden (ganz Zürich) | Grossverteiler |
|---|---:|---:|
| Paletten pro Liefertag | 348 | **2'797** (× 8) |
| Strasse (LKW direkt) | 165 CHF/EUP | 48 CHF/EUP |
| CST-Kette ohne Hauptlauf | 55 CHF/EUP | 26 CHF/EUP |
| **Margin** | **110 CHF/EUP** | **22 CHF/EUP** |
| Budget Hauptlauf pro Liefertag | ~38'000 CHF | **~62'000 CHF** |

- **Bedarf top-down:** 448'664 Einwohner × 1.1 (Pendler, Touristen) × 2.0 kg/Tag × 85 % Marktanteil ÷ 350 kg/EUP × 7/6 Liefertage. Verteilt nach Ladenformat; ein Supermarkt erhält ~17 EUP/Tag.
- **Wenig Marge, viel Menge.** Volle Ladungen sind per LKW schon effizient, deshalb nur ~22 CHF/EUP Spielraum. Durch die Menge ist das Budget für den Hauptlauf trotzdem grösser als bei den Kleinkunden.
- **Ein zentraler Hub reicht** (Kreis 4 Lagerstrasse, ~10'700 m², 169 E-LKW). Ist so viel Fläche nicht verfügbar: max. 6'000 m² → 2 Hubs (Binz + Hardturm, Margin 20.4), max. 4'000 m² → 4 Hubs (Margin 19.3).
- **Pitch-Satz:** «Mit den Grossverteilern füllen wir das Funicular: achtmal mehr Paletten und das grösste Budget für den Hauptlauf, auch wenn die Marge pro Palette klein ist.»

## 10. Ab wann lohnt es sich nicht mehr? Startzeit am Hub

![Startzeit](img/14_startzeit.png)

Variiert wird der früheste Ladebeginn am Distributionshub (Startwert 05:00). Das Frühfenster beim Kunden (05:00–07:00) und die Strasse bleiben gleich.

| Ladebeginn | Kreis 4 | Ganz Zürich |
|---|---:|---:|
| 03:00–05:00 | 86 | 110 |
| 05:15 | 86 | 107 |
| 05:30–06:00 | 84 | 107 |
| 06:15 | 83 | 104 |
| 06:30 | 72 | **nicht lieferfähig** |
| ab 06:45 | **nicht lieferfähig** | **nicht lieferfähig** |

- **Früher als 05:00 zu starten bringt nichts.** Zugestellt wird erst ab Beginn des Frühfensters.
- **Bis etwa 06:00 kostet ein späterer Start wenig** (−2 bis −3 CHF/EUP): Pro Fahrzeug passen weniger Runden ins Frühfenster, es braucht etwas mehr Fahrzeuge.
- **Dann kippt es.** Ganz Zürich muss spätestens um 06:15 laden, Kreis 4 um 06:30. Danach erreicht die CST-Kette nicht mehr alle Frühkunden rechtzeitig. Für den Betrieb heisst das: Der Hauptlauf muss die Container bis etwa 06:00 am DH haben, sonst ist der Vorteil weg.

**Pitch-Satz:** «Der Tunnel muss bis 06:00 liefern. Danach ist das Frühfenster verloren, und mit ihm das Geschäft.»

## 11. Was generiert Einkommen?

![Einkommen](img/15_einkommen.png)

Annahme: Die Versender zahlen den Preis, den der LKW heute kostet, plus Aufpreise für Services. Von jeder Palette geht dann:

| Quelle | Kreis 4 | Ganz Zürich | Mio. CHF/Jahr (Zürich) |
|---|---:|---:|---:|
| Deckt die CST-Kette (letzte Meile, Hub, Umschlag) | 51 | 55 | – |
| **Kostenvorsprung zum LKW (Margin)** | **86** | **110** | **9,9** |
| Service: enge Zeitfenster | 5,2 | 5,0 | 0,5 (alle Services) |
| Service: Nacht-/Frühlieferung | 0,9 | 0,9 | |
| Service: kein Lager in der Stadt | 0,05 | 0,05 | |
| Service: emissionsfreie Lieferung | 0 | 0 | noch ohne Preisanker |
| Zusatzertrag: Retouren | 1,4 | 1,9 | 0,3 (alle Zusatzerträge) |
| Zusatzertrag: Leergut und Ladungsträger | 1,4 | 1,6 | |
| Zusatzertrag: Vermietung Hubfläche | 1,1 | 0,2 | |
| **Total je EUP** | **147** | **175** | |
| Nicht verrechnet: Nutzen der Empfänger | 6,1 | 6,0 | |

- **Das Geld kommt zu rund 90 % aus dem Kostenvorsprung zum LKW.** Services und Zusatzerträge sind zusammen etwa 10 CHF/EUP, also eine Ergänzung und keine Grundlage für das Geschäftsmodell.
- **Der wichtigste Service ist das enge Zeitfenster** (5 CHF/EUP). Emissionsfreie Lieferung ist noch nicht bepreist; eine Befragung der Versender könnte hier mehr zeigen.
- **Die Empfänger profitieren mit etwa 6 CHF/EUP mit** (kein Warten, kein Lager), zahlen aber nichts. Das ist ein Hebel für spätere Preismodelle.

**Pitch-Satz:** «Wir verkaufen keine Zusatzdienste, sondern eine günstigere Lieferung. Services sind das Sahnehäubchen.»

### Einkommensquellen pro Europalette

![Einkommen pro EUP](img/17_einkommen_pie.png)

| CHF pro EUP | Kreis 4 | Ganz Zürich |
|---|---:|---:|
| Lieferung (LKW-Preis + Service-Aufpreise) | 143,42 (97,4 %) | 170,97 (97,9 %) |
| Retouren | 1,35 (0,9 %) | 1,93 (1,1 %) |
| Leergut- und Ladungsträgermanagement | 1,41 (1,0 %) | 1,61 (0,9 %) |
| Vermietung von Hubflächen | 1,12 (0,8 %) | 0,17 (0,1 %) |
| **Total** | **147** | **175** |

Die Lieferung bringt fast 98 % des Einkommens. Die Zusatzerträge machen 2–3 % aus.

## 12. Mehr Kunden: weniger pro Palette, mehr Umsatz

![Mehr Kunden](img/16_mehr_kunden_umsatz.png)

| Ganz Zürich, Teilnahme | 10 % | 30 % | 60 % | 100 % |
|---|---:|---:|---:|---:|
| EUP/Tag | 79 | 238 | 483 | 803 |
| Margin CHF/EUP | 130 | 106 | 99 | 93 |
| Umsatz zum LKW-Preis, Mio. CHF/Jahr | 4,1 | 10,4 | 19,4 | 30,7 |
| **Budget Hauptlauf, Mio. CHF/Jahr** | **2,7** | **6,6** | **12,4** | **19,4** |

- **Margin pro EUP sinkt** von 130 auf 93 CHF, weil auch der LKW mit mehr Kunden dichtere Touren fährt (Kapitel 6).
- **Umsatz und Budget steigen trotzdem fast linear:** von 10 auf 100 % Teilnahme verzehnfacht sich die Menge, das Budget für den Hauptlauf wächst um das Siebenfache auf 19 Mio. CHF pro Jahr.
- **In Kreis 4** bleibt Margin zwischen 76 und 89 CHF/EUP, das Budget steigt von 0,2 auf 2,4 Mio. CHF/Jahr.
- **Mit den Grossverteilern** (Kapitel 9): Kleinkunden 9,9 Mio. + Grossverteiler 16,3 Mio. = **26 Mio. CHF pro Jahr**, bei durchschnittlich nur 32 CHF/EUP.

**Pitch-Satz:** «Pro Palette verdienen wir weniger, je mehr wir liefern. Aber jede zusätzliche Palette bringt Geld für den Tunnel.»

### Umsatz nach Kundengruppe

![Umsatz nach Kundengruppe](img/18_umsatz_kundengruppe.png)

| Ganz Zürich, pro Jahr | Kleinkunden | Grossverteiler | Zusammen |
|---|---:|---:|---:|
| EUP/Tag | 348 | 2'797 | 3'145 |
| Umsatz zum LKW-Preis | 14,9 Mio. | 34,9 Mio. | 49,8 Mio. |
| Margin (Budget Hauptlauf) | 9,9 Mio. | 16,3 Mio. | 26,2 Mio. |
| Margin pro EUP | 110 CHF | 22 CHF | 32 CHF |

Kleinkunden bringen die hohe Margin pro Palette, die Grossverteiler die Menge und den grösseren Umsatz.

## 13. Die drei wichtigsten Variablen der CST-Kette

Jede Variable wird über einen weiten Bereich verschoben, alles andere bleibt auf den Startwerten. Blau sind die Kosten der CST-Kette ohne Hauptlauf, braun ist der LKW. Die Fläche dazwischen ist die Margin für den Hauptlauf. Der Stern markiert die tiefsten CST-Kosten.

### Stoppzeit auf der letzten Meile

![Stoppzeit](img/19_stoppzeit.png)

- Heute 10 min pro Stopp. **Jede Minute weniger spart rund 2 CHF/EUP** (Kreis 4: 2,3; ganz Zürich: 2,0). Die Kosten steigen fast linear, es gibt keine Sättigung.
- Optimum: so kurz wie möglich, zum Beispiel mit reservierten Ladezonen, Rollcontainern und festen Übergabeplätzen.
- **Grenze: ab 48 min (Kreis 4) bzw. 57 min (ganz Zürich) ist die CST-Kette allein teurer als der LKW**, ohne Hauptlauf. Realistisch wird es aber schon früher eng, weil der Hauptlauf noch dazukommt.

### Beladen am Hub

![Beladen](img/20_beladen.png)

- Heute 15 min pro Tour. **Jede Minute weniger spart rund 0,7 CHF/EUP.** Bis etwa 60 min steigen die Kosten gleichmässig, danach steil.
- Optimum: 0 min, also Ware bereitgestellt (Cross-Dock), sodass das Fahrzeug sofort losfährt.
- **Grenze:** In Kreis 4 ist die Kette ab 101 min teurer als der LKW, ab 110 min nicht mehr lieferfähig. In ganz Zürich kippt das Frühfenster ab 105 min.

### Paletten je Kunde

![Paletten je Kunde](img/21_paletten_je_kunde.png)

- Heute rund 0,7 EUP pro Kunde und Tag. Läden und Restaurants werden gemeinsam skaliert.
- **Mehr Menge pro Kunde senkt die CST-Kosten, aber mit abnehmendem Nutzen:** Ab etwa 3,5 EUP je Kunde spart jede zusätzliche Palette weniger als 2 CHF/EUP.
- **Der LKW profitiert stärker:** Seine Kosten fallen von über 500 CHF/EUP (0,2 EUP je Kunde) auf rund 43 CHF/EUP (13 EUP je Kunde). Die Margin schrumpft mit der Menge von über 370 auf 16–18 CHF/EUP.
- Hier ist die LKW-Linie keine Konstante: Die gestrichelte Kurve zeigt den LKW bei gleicher Menge, die durchgezogene Linie den LKW heute.
- **Folgerung:** CST ist am stärksten bei vielen kleinen Lieferungen. Grosse Mengen pro Kunde (wie bei Grossverteilern) machen CST günstiger, den LKW aber noch mehr.

## 14. Grenzen der Aussagen

- **Schwelleneffekte:** Zeitfenster, Stau und Stoppzeit verändern die Zahl nötiger Fahrzeuge in Sprüngen. Die grossen Werte (+60 bis +126) sind als Grössenordnung zu lesen.
- **Ein DH für ganz Zürich** braucht 63 Fahrzeuge an einem Standort. Real sind wohl mehrere DH nötig; das senkt die Kosten der letzten Meile, erhöht aber die Fixkosten.
- **Bündelung:** Ob die Grosshändler auf der Strasse kooperieren würden, ist offen. Das Modell zeigt beide Fälle.
- **Zahlungsbereitschaft und Zusatzerträge** beruhen auf Annahmen zu Mengen und Akzeptanz (Evidenzstufe «Annahme»).
- **Grossverteiler:** Volumen top-down geschätzt, Formatgewichte und Fixkosten je Hub sind Annahmen. Die Grossverteiler fahren heute oft 40-t-Sattelzüge; mit der 18-t-Baseline ist Margin eher zu hoch.
- **Startzeit:** Gerechnet in Viertelstunden; das Frühfenster beim Kunden bleibt 05:00–07:00. Ein späteres Frühfenster verschiebt die Grenze.
- **Einkommen:** Preis auf heutigem LKW-Niveau angenommen. Senkt CST den Preis, um Kunden zu gewinnen, schrumpft der Kostenvorsprung entsprechend.
- **Nur Betriebs-CO₂ im Stadtverkehr**, ohne Hauptlauf und ohne Bau.
- **CST-Daten** gelten nur für den Hack und sind nicht Teil dieses Ordners. Das Skript liest sie zur Laufzeit.
