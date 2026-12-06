# Gewerbliches Hygienepapier über CST in der Stadt Zürich

Bei vollständiger Umstellung des geschätzten gewerblichen Markts kommen im mittleren Szenario **32 Europaletten (EUP) pro Betriebstag** hinzu. Das erhöht die jährliche Transportkostenersparnis gegenüber der Strasse um **CHF 410’000**, von **CHF 4,46 Mio. auf CHF 4,87 Mio.** Bei 50 % Umstellung sind es **16 EUP pro Betriebstag** und **CHF 205’000** zusätzliche Ersparnis. Die Rechnung setzt CHF 60 Tunnelkosten je EUP und dieselbe Kostendifferenz vor dem Tunnel wie im Lebensmittelmodell an.

![Zusätzliche modellierte Transportkostenersparnis bei wachsendem Anteil gewerblicher Hygienepapierlieferungen über CST](zurich_professional_tissue_savings.png)

## Was durch den Tunnel fährt

Der Haupt-Hub im Raum Härkingen/Niederbipp bündelt Paletten mit Toilettenpapier und Papierhandtüchern verschiedener Lieferanten. Der Zürcher Distribution Hub sortiert Bestellungen nach Tour. E-Lieferwagen bedienen Hotels, Büros, Schulen, Spitäler und andere Grossverbraucher. Die Ware ist lagerfähig und braucht keine Kühlkette. Vollpaletten können bis zum Distribution Hub gebündelt fahren, auch wenn dort Kartons für einzelne Empfänger kommissioniert werden. Tela produziert bereits Hygienepapier in Niederbipp und wäre ein naheliegender Gesprächspartner für Hersteller- und Lieferdaten. [Tela/Cartaseta, Produkte und Standort](https://tela-cartaseta.ch/) · [CST, Logistikkonzept](https://www.cst.ch/projekt-cst/)

## Herleitung des Zürcher Palettenvolumens

| Schritt | Wert | Grundlage |
|---|---:|---|
| Schweizer Verbrauch Hygiene- und Haushaltspapier 2025 | 161’637 t/Jahr | [Recycling Papier + Karton, Jahresbericht 2025, S. 2](https://www.altpapier.ch/_files/ugd/d75519_e44abee4cbf7498ba0cc44a9fc8acfeb.pdf#page=2) |
| Bevölkerungsanteil der Stadt Zürich | 4,83 % | 440’935 von 9’127’125 ständigen Einwohnern. [BFS STATPOP, Städte und Kantone](https://statistik.admin.ch/de/asset/36681713) · [BFS, definitive Ergebnisse Schweiz 2025](https://statistik.admin.ch/de/news/2026-0167) |
| Geschätzter Gesamtverbrauch in Zürich | 7’809 t/Jahr | Schweizer Verbrauch × Zürcher Bevölkerungsanteil als Näherung |
| Geschätzter gewerblicher Anteil nach Gewicht | 25 % | AFRY schätzt für 2024 rund 25 % des europäischen Tissue-Volumens als «Away from Home». Dieser Anteil dient als Näherung für Zürich. [AFRY-Analyse in Tissue World](https://www.tissueworldmagazine.com/departments/exitissues/exitissues-sustainability-in-a-tightening-tissue-market-how-much-of-a-competitive-edge-is-it/) |
| Geschätzter gewerblicher Verbrauch in Zürich | 1’952 t/Jahr | Zürcher Gesamtverbrauch × 25 % |
| Nettogewicht je EUP | 235 kg | Szenariowert. Ein Tork-Mini-Jumbo-Artikel enthält 233,82 kg Papier auf 1’200 × 800 mm. [Tork, Lieferdaten Art. 110255](https://www.torkglobal.com/nl/nl/product/toiletpapier/vullingen/jumbo-toiletpapier/110255) |
| Gewerbliches Potenzial bei 100 % Umstellung | **8’307 EUP/Jahr · 32 EUP/Betriebstag** | 1’952’187 kg ÷ 235 kg/EUP ÷ 260 Betriebstage |

Die rund 150 Paletten pro Tag aus der ersten Überschlagsrechnung bezogen sich auf den Gesamtmarkt inklusive Haushalte und nutzten 200 kg/EUP. Hier wird der gewerbliche Anteil eigens modelliert. Pendler, Hotellerie und Spitäler können den Zürcher Pro-Kopf-Verbrauch gegenüber dem Schweizer Mittel verschieben. Die Marktanteile im Plot beziehen sich auf das geschätzte gewerbliche Gewicht bei konstantem Produktmix.

## Einsparungen mit unseren Werten

Das Szenario «Ganz Zürich» enthält **348 EUP pro Betriebstag**, **CHF 165,012/EUP** für direkte LKW-Belieferung und **CHF 55,707/EUP** für die CST-Kette mit Hub und letzter Meile vor dem Tunnelhauptlauf. Daraus ergeben sich **CHF 109,305/EUP** Spielraum für den Hauptlauf. Bei angenommenen **CHF 60/EUP** für den Tunnel bleiben **CHF 49,305/EUP** Kostenersparnis gegenüber der Strasse. Diesen Stückwert übernehmen wir als Vergleichswert für die zusätzlichen Papierpaletten. Das Modell schreibt keine Zusatzgewinne aus gemeinsamen Touren gut und rechnet keine separaten Infrastrukturinvestitionen. [CST-Pitch-Kennzahlen](../pitch/KENNZAHLEN.md) · [Modellexport](../pitch/kennzahlen.json)

| Gewerbliches Volumen über CST | Papier zusätzlich, EUP/Tag | Papier allein, CHF/Jahr | Insgesamt mit Lebensmitteln und Gastronomie, CHF Mio./Jahr |
|---|---:|---:|---:|
| 0 % | 0 | 0 | 4,46 |
| 25 % | 8 | 102’000 | 4,56 |
| 50 % | 16 | 205’000 | 4,67 |
| 75 % | 24 | 307’000 | 4,77 |
| **100 %** | **32** | **410’000** | **4,87** |

Im mittleren Vollmarktszenario steigt das gesamte modellierte Frachtvolumen von **348 auf 380 EUP pro Betriebstag** (+9 %). Die zusätzlichen 32 EUP pro Tag sind im Verhältnis zum veröffentlichten technischen Spitzendurchsatz von bis zu 1’800 Paletten pro Stunde und Richtung klein. Für den Betrieb zählen die tatsächlich freien Slots, die Umschlagleistung und die Lieferfenster. [CST, Leistungskennzahlen](https://www.cst.ch/projekt-cst/)

## Sensitivität und Grenzen

| Szenario bei 100 % Umstellung | Gewerblicher Anteil | Netto kg/EUP | Zusätzliche EUP/Tag | Zusätzliche Ersparnis/Jahr |
|---|---:|---:|---:|---:|
| Unteres Volumen | 15 % | 270 | 17 | CHF 214’000 |
| Mittleres Volumen | 25 % | 235 | 32 | CHF 410’000 |
| Oberes Volumen | 35 % | 200 | 53 | CHF 674’000 |

Die Bandbreite variiert den gewerblichen Mengenanteil und das Palettengewicht gemeinsam. Sie bildet keine statistische Unsicherheitsspanne ab. Bei mittlerem Volumen und **CHF 40 / 60 / 80** Hauptlaufkosten je EUP ergibt sich für Papier eine zusätzliche Jahresersparnis von **CHF 576’000 / 410’000 / 243’000**. Wenn der Kostenvorteil vor Tunnel bei Papier um CHF 20/EUP kleiner ist als bei Lebensmitteln, sinkt der Papierbeitrag bei CHF 60 Hauptlaufkosten ebenfalls auf **CHF 243’000**.

Für eine belastbare Schätzung braucht es Frachtlisten mit Zieladresse, Palettenhöhe und bestehendem Transportpreis. Die 100-%-Stufe setzt voraus, dass das geschätzte Volumen auf dem Härkingen–Zürich-Korridor liegt, die Ware im CST-Ladungsträger Platz findet und die Lieferungen zusätzlich zur Lebensmittel-Baseline anfallen. Besonders hohe Herstellerpaletten müssen gegebenenfalls umgepackt werden. Überschneidungen mit bereits erfassten Grosshändlerlieferungen an Restaurants müssten in den Frachtlisten abgezogen werden.

## Text für die Folie

> Professional tissue deliveries to Zürich’s hotels, offices, schools and hospitals could add 32 pallets per operating day. At full coverage and CHF 60 per pallet for the tunnel, the model projects CHF 0.41m in additional annual transport savings, bringing the total to CHF 4.87m.

## Plot reproduzieren

```bash
python -m pip install -r pitch/requirements.txt
python -m scalability.build_tissue_projection
```
