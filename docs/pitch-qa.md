# Pitch Q&A: Antworten für kritische Fragen der Jury

Backup für die Fragerunde. Zahlen aus Modell v1.6.1 mit CST-Kostensätzen (Grundfall, Vollkosten,
260 Liefertage Mo–Fr). Margin = so viel darf der Hauptlauf pro Palette kosten, damit CST nicht teurer ist
als der direkte LKW.

| | Kreis 4 | Ganz Zürich |
|---|---:|---:|
| Margin Grundfall | 85.74 CHF/EUP | 109.30 CHF/EUP |
| Margin, wenn das Nachtfahrverbot gelockert wird (LKW ab 04:00) | 54.04 (−31.70) | 66.72 (−42.59) |
| Margin mit 3. Umschlag (Mikro-Hub) | 79.65 (−6.09) | 103.15 (−6.15) |

---

## 1. Sonntags- und Nachtfahrverbot

**Frage: «Euer Vorteil beruht auf dem Nachtfahrverbot. Was, wenn sich das ändert?»**

- **Heute gilt (Art. 91 VRV):** Fahrzeuge über 3.5 t Gesamtgewicht dürfen von 22:00 bis 05:00 und am
  Sonntag sowie an Feiertagen nicht fahren. Ausnahmen regelt Art. 91a, Bewilligungen für dringende Fahrten
  Art. 92 VRV.
- **CST ist davon nicht betroffen.** Das Funicular fährt unterirdisch, und die E-Lieferwagen auf der
  letzten Meile wiegen höchstens 3.5 t. Deshalb kann CST um 05:00 schon in der Stadt sein. Der LKW fährt
  erst um 05:00 in Härkingen los. Im Frühfenster ist CST in Kreis 4 deshalb **21 Minuten früher fertig**
  (Chart `docs/img/betriebskonzept_kreis4.png`).
- **Risiko, ehrlich benannt:** Seit dem 1. Juli 2026 gelten laut law.ch Ausnahmen vom Sonntags- und
  Nachtfahrverbot für Tiertransporte und Transporte verderblicher Güter. Der Schwerpunkt liegt auf dem
  Tierwohl. Ob es eine automatische Ausnahme oder eine Bewilligung ist und welche Bedingungen gelten, haben
  wir **nicht am Verordnungstext geprüft**. Die Quelle ist eine Zusammenfassung, nicht Fedlex.
  - Unser Stresstest «LKW fährt ab 04:00» senkt Margin um 32 CHF (Kreis 4) bzw. 43 CHF (Zürich).
  - **CST bleibt trotzdem deutlich im Plus.** Der grössere Teil des Vorteils kommt aus Bündelung, kurzen
    Wegen ab dem Hub in der Stadt und Wegfall der schweren Fahrten (Chart `pitch/img/09_politik.png`).
- **Sonntag als Chance:** CST darf auch sonntags liefern. Das interessiert zum Beispiel Restaurants mit
  Sonntagsbetrieb und Bäckereien. Im Modell rechnen wir konservativ nur mit Mo–Fr; Sonntagslieferungen
  wären zusätzliches Volumen für das Funicular.

**Kurzantwort:** «Unser Vorteil hängt nicht am Verbot. Auch wenn der LKW um 04:00 fahren dürfte, bleiben
54 CHF pro Palette Spielraum in Kreis 4. Und CST darf als einziges System auch sonntags in die Stadt.»

## 2. Schadensrisiko durch zusätzlichen Umschlag

**Frage: «Mehr Umschlag heisst mehr Schäden. Wie geht ihr damit um?»**

- **Fakt:** Die CST-Kette hat zwei Umschläge mehr als der direkte LKW (in den CST-Behälter am
  Konsolidierungshub und aus dem Behälter am Distributionshub). Die Kosten dafür sind im Modell voll
  enthalten (2.55 CHF pro Behälter Entladen plus 5.28 CHF/EUP Umschlag, Kühlware +20 %).
- **Warum das Risiko klein bleibt:**
  - Die Ware bleibt auf der Palette oder im Rollcontainer. Umgeladen wird der ganze Ladungsträger, nicht
    einzelne Kisten.
  - Der CST-Behälter ist geschlossen und standardisiert, und das Funicular fährt ohne Bremsmanöver,
    Schlaglöcher oder Kurven im Stadtverkehr.
  - Kühlware kann durchgehend in Kühlboxen bleiben (Chart `docs/img/ladungstraeger_kreis4.png`).
- **Was wir nicht wissen:** Das Datenpaket enthält keine Schadensquote, und wir erfinden keine. Für den
  Pilot schlagen wir eine Kennzahl vor: **Schäden pro 1'000 Paletten**, getrennt nach Umschlagspunkt und
  verglichen mit der heutigen LKW-Belieferung derselben Kunden.
- **Wie viel Puffer:** Selbst ein dritter Umschlag (Mikro-Hub) kostet nur rund 6 CHF pro Palette. Margin
  bleibt bei 80 (Kreis 4) bzw. 103 CHF (Zürich).

**Kurzantwort:** «Wir schlagen ganze Ladungsträger in geschlossenen Behältern um, nicht einzelne Kisten.
Die Kosten sind eingerechnet. Die Schadensquote messen wir im Pilot pro 1'000 Paletten gegen die heutige
LKW-Belieferung.»

## 3. Grossverteiler als Innovationsargument

**Frage: «Kleine Läden und Restaurants: Reicht das Volumen überhaupt für das Funicular?»**

- **Kleinkunden allein sind wenig.** In ganz Zürich kommen Läden und Restaurants auf rund 350 Paletten
  pro Tag. Das ist eine gute Grundlast für den Start, aber das Funicular kann viel mehr.
- **Grossverteiler sind der Hebel.** Die 243 Filialen von Coop, Migros, Denner, Aldi, Lidl und weiteren
  in der Stadt brauchen rund **2'800 Paletten pro Tag**, etwa achtmal so viel (Tab «🏬 Grossverteiler»,
  `docs/v1.6-grossverteiler.md`).
  - **Ein einziger Hub reicht:** Lagerstrasse in Kreis 4, rund 10'700 m².
  - **Margin 22 CHF/EUP:** tiefer als bei den Kleinkunden, weil Filialen ganze LKW-Ladungen erhalten.
  - **Spielraum:** über das Volumen gerechnet rund **62'000 CHF pro Tag** für den Hauptlauf.
  - **CO₂:** direkt per LKW rund 33 t pro Tag, mit der Hub-Kette praktisch null.
  - Charts: `pitch/img/12_grossverteiler_volumen.png` und `13_grossverteiler_hubs.png`.
- **Das Innovative daran:** Dieselbe Infrastruktur bedient zwei Welten. Die Grossverteiler bringen das
  Volumen, das das Funicular auslastet. Die Kleinkunden bringen den höchsten Spielraum pro Palette. Beide
  nutzen dieselben Behälter, Hubs und E-Fahrzeuge.
- **Vorsicht:** Der Bedarf der Grossverteiler ist top-down geschätzt (Einwohner × kg pro Kopf ×
  Marktanteil, mehrere Annahmen). Er ist eine Grössenordnung, keine Kundenzusage.

**Kurzantwort:** «Kleinkunden zeigen, wo CST pro Palette am meisten bringt. Grossverteiler bringen
achtmal mehr Volumen über denselben Hub und füllen das Funicular.»

## 4. Weitere wahrscheinliche Fragen

| Frage | Antwort in einem Satz | Beleg |
|---|---|---|
| Was kostet der Hauptlauf im Funicular? | Das wissen wir nicht. Wir rechnen deshalb rückwärts, wie viel er höchstens kosten darf: 86 CHF pro Palette in Kreis 4. | Wasserfall-Chart, `02_wasserfall_zuerich.png` |
| Ab wann lohnt sich der Umschlag? | Bei weniger als rund einer Palette pro Stopp und einem Hub nahe am Liefergebiet; ab ca. 17 km Hub-Distanz kippt es. | `docs/img/breakeven_kreis4.png` |
| Warum der Hub in der Stadt und nicht am Stadtrand? | Kurze Wege der letzten Meile sparen viel mehr, als die höhere Miete kostet: 12 CHF pro Palette Vorteil. | `docs/img/hublage_zuerich.png` |
| Warum Frische und Gastro? | Früh, klein, viele Versender an denselben Adressen, palettierbar und täglich: genau dort ist CST stark. | `docs/img/szenario_kreis4.png` |
| Was hat die Stadt davon? | In ganz Zürich 76 schwere LKW-Fahrten und 12.9 t CO₂e weniger pro Tag. | `docs/img/nutzen_stadt.png` |
| Ist der LKW im Modell nicht zu schlecht gerechnet? | Er fährt mit denselben Kunden, Zeitfenstern und CST-Kostensätzen; Fahrzeiten aus OSRM, im Backtest mit Verkehrsdaten geprüft. | `docs/v1.5-verkehrs-backtest.md` |
| Was kann die Stadt tun? | Ladezonen für E-Lieferwagen, Mobility Pricing für Diesel-LKW, weniger Parkraum für LKW und ein früheres Ende des Lieferfensters erhöhen den Spielraum weiter. | `pitch/img/10_massnahmenpaket.png` |

## Quellen

- ASTRA, Sonntags- und Nachtfahrten:
  https://www.astra.admin.ch/astra/de/home/fachleute/fahrzeuge/sonderbewilligungen/sonntags-nachtfahrten.html
- law.ch, Sonntags- und Nachtfahrverbot:
  https://law.ch/lawinfo/verkehrs-recht/arbeits-und-ruhezeiten-fuer-berufsfahrer/sonntags-und-nachtfahrverbot/
- law.ch, VRV-Änderung ab 1.7.2026 (Mai 2026, Zusammenfassung, nicht der Verordnungstext):
  https://law.ch/lawnews/2026/05/vereinfachung-der-ausnahmetransport-bewilligungen-fahrverbot-anpassungen/
- Kanton Wallis, Sonderbewilligung Nacht und Feiertage:
  https://www.vs.ch/de/web/scn/autorisation-speciale-de-nuit-et-jours-feries
