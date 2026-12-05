# Test: Strasse ab heutigen Depots statt ab Konsolidierungshub

Branch `test/realistic-road-baseline`, Tab **🚚 Realistische Baseline**. Abweichung von Handbuch-Regel 3 (beide Ketten starten am KH), deshalb nur als Test- und Argumentationsansicht.

## Idee

Heute beliefern die Grosshändler Kreis 4 nicht aus dem Gäu, sondern aus eigenen Verteilzentren nahe Zürich. Die Strasse wird pro Versender mit denselben Formeln wie bisher (`road_chain`) gerechnet, nur ab dem heutigen Depot. Die CST-Kette bleibt unverändert.

| Grösse | Formel |
|---|---|
| X max nach Regel 3 | `c_Strasse(ab KH) − c_Hub` |
| X max realistisch | `c_Strasse(ab Depots) − c_Hub` |
| X max realistisch inkl. Vorlauf | `X max realistisch − Vorlauf`, Vorlauf = Hin- und Rückfahrt Depot → KH mit dem Strassenfahrzeug, inkl. Be-/Entladen, geteilt durch Kapazität × Auslastung, EUP-gewichtet über die Versender |

## Depots (wählbar)

| Depot | Versender (Standard) | Quelle |
|---|---|---|
| Volg Konsumwaren AG, Winterthur | A – Lebensmittel für Quartierläden | Volg-Medienmitteilungen 2024/2025: beliefert rund 200 freie Detaillisten («Prima»). Koordinate: Sitz Schützenstrasse 15 (Verteilzentrum in Winterthur angenommen). |
| Transgourmet Schweiz, Winterthur-Hegi | B – Gastronomie | Stelleninserate Chauffeur/Kommissionierer: Stegackerstrasse 22, 8409 Winterthur. Transgourmet ist Marktführer im Gastro-Grosshandel. |
| Saviva (Transgourmet), Regensdorf | Alternative B | Saviva-Präsentation 2019: Zentrale Regensdorf; seit 2024 Teil von Transgourmet. Koordinate: Industriegebiet Riedthof (Annahme). |
| Pistor AG, Rothenburg LU | Alternative | Hasenmoosstrasse 31, Rothenburg; Nr. 2 im Gastro-Grosshandel. |

Koordinaten: OpenStreetMap Nominatim. Strassen-km: OSRM, im mitgelieferten Cache `cst/assets/osrm_demo.json` ergänzt (offline nutzbar).

## Ergebnis (Standardwerte, KH Härkingen, DH Lagerstrasse)

| | CHF/EUP |
|---|---|
| Strasse ab KH (Regel 3) | 148.05 |
| Strasse ab heutigen Depots (Volg + Transgourmet, Winterthur) | 78.74 |
| CST-Kette ohne Hauptlauf | 52.16 |
| **X max nach Regel 3** | **95.88** |
| **X max realistisch** | **26.58** (−69.31) |
| X max realistisch inkl. Vorlauf Winterthur → Härkingen (≈ 91–95 km) | −29.66 |

Grund: Aus Winterthur (≈ 25–29 km) ist der LKW um 05:25 statt 06:10 im Gebiet (ab Härkingen ≈ 70 Strassen-km). Im Frühfenster braucht er 3 statt 6 Touren, und jede Anfahrt ist dreimal kürzer.

## Grenzen

- Depot-Zuordnung und Verteilzentrum-Koordinaten sind Annahmen auf Basis öffentlicher Quellen; mit Mentoren bzw. Versendern verifizieren.
- Vorlauf mit 18-t-LKW gerechnet (konservativ); ein Sattelzug mit 33 EUP würde ihn etwa halbieren. Ob ein Vorlauf überhaupt anfällt, hängt davon ab, ob Lieferanten direkt an den KH liefern.
