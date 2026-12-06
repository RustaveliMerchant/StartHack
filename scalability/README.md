# CST in der Stadt Zürich · Expansion in den Elektronikmarkt

Bei **100 % des geschätzten Zürcher Heimelektronikvolumens** steigt die modellierte jährliche Transportkostenersparnis gegenüber dem Strassentransport von **CHF 4,46 Mio. auf CHF 5,09 Mio.** Elektronik trägt im mittleren Szenario **CHF 0,63 Mio. pro Jahr** und **49 zusätzliche Europaletten (EUP) pro Betriebstag** bei. Das Szenario setzt CHF 60 Tunnelkosten pro EUP an und überträgt die Stückkosten des bestehenden Modells auf Elektronik.

![Projizierte jährliche Transportkostenersparnis bei 0 bis 100 Prozent des Zürcher Elektronikvolumens](zurich_electronics_savings.png)

## Vom Schweizer Markt zur Zürcher Frachtmenge

1. **Marktgrösse.** NIQ beziffert den Schweizer Heimelektronikmarkt 2025 auf rund CHF 5,3 Mrd. Die Abgrenzung umfasst technische Konsumgüter wie IT, Telekom, Unterhaltungselektronik und Elektrohaushalt. Im NIQ-Markt sind Privat- und Geschäftskunden enthalten. Industrieelektronik und weitere Märkte ausserhalb der NIQ-Abgrenzung bleiben ausserhalb dieser Rechnung. [NIQ, Schweizer Markt für Heimelektronik 2025](https://nielseniq.com/global/de/news-center/2026/schweizer-markt-fur-heimelektronik-2025-dank-starkem-schlussquartal-wieder-im-plus/)
2. **Nachfrage in der Stadt Zürich.** Zürich stellt 440’935 von 9’127’125 ständigen Einwohnern der Schweiz (4,83 %). Mit gleich hohem Umsatz pro Einwohner ergibt sich eine Zürcher Marktgrösse von rund **CHF 256 Mio. pro Jahr**. Der Bevölkerungsschlüssel ist eine Näherung für Waren mit Ziel in der Stadt. Zentrumsfunktion, Pendler und die räumliche Verteilung des B2B-Geschäfts können den Anteil verschieben. [BFS STATPOP, Städte und Kantone](https://statistik.admin.ch/de/asset/36681713) · [BFS, definitive Ergebnisse Schweiz 2025](https://statistik.admin.ch/de/news/2026-0167)
3. **Umrechnung in Paletten.** Im mittleren Szenario entsprechen **CHF 20’000 Umsatz einer EUP**, zum Beispiel rein rechnerisch 40 Geräte zu CHF 500 je Palettenäquivalent. CHF 10’000 und 40’000 je EUP testen einen sperrigeren bzw. wertdichteren Warenmix. Diese Werte sind unbelegte Szenarioannahmen. Packdaten zeigen, warum der Mix zählt: Monitore, Smartphones und Grossbildschirme brauchen unterschiedliche Lade- und Schutzkonzepte. Die Modellrechnung zählt je Warenfluss einmal eine gebündelte Anlieferung in die Stadt, einschliesslich gebündelt transportierter Onlinebestellungen. [CHG-MERIDIAN, IT-Logistik und Packhinweise](https://www.chg-meridian.com/de-en/services/end-of-lease/logistics/)
4. **Umstellung auf CST.** Das 100-%-Szenario setzt voraus, dass das gesamte geschätzte Volumen über Härkingen und den Zürcher Hub geführt werden kann. NIQ beziffert den Onlineanteil 2025 auf rund 57 % des Umsatzes. Filialnachschub lässt sich palettiert zum Hub bündeln. Für Onlinebestellungen muss zusätzlich geprüft werden, ob die Ware als gebündelte Sendung über denselben Korridor läuft und wie teuer Sortierung und Paket-Zustellung sind. Die Anteilsstufen im Plot modellieren eine Umstellung bei konstantem Warenmix. [NIQ, Onlineanteil und Vertriebsstruktur](https://nielseniq.com/global/de/news-center/2026/schweizer-markt-fur-heimelektronik-2025-dank-starkem-schlussquartal-wieder-im-plus/)

**Volumenrechnung.** CHF 5,3 Mrd. × 4,83 % ÷ CHF 20’000/EUP ≈ **12’802 zusätzliche EUP pro Jahr**. Das entspricht 49,2 EUP je Betriebstag bei 260 Tagen. Mit Lebensmitteln und Gastronomie steigt das Modellvolumen von 348 auf rund **397 EUP pro Tag** (+14 %).

## Rechnung mit unseren Transportkosten

| Modellwert für ganz Zürich | Wert |
|---|---:|
| Lebensmittel und Gastronomie | 348 EUP/Tag |
| Betriebstage | 260/Jahr |
| Direkter Strassentransport | CHF 165,012/EUP |
| CST mit Hub und letzter Meile, vor Tunnelhauptlauf | CHF 55,707/EUP |
| Differenz vor Tunnelhauptlauf | CHF 109,305/EUP |
| Tunnelhauptlauf, Szenarioannahme | CHF 60/EUP |
| Transportkostenersparnis im Szenario | **CHF 49,305/EUP** |

Die Baseline stammt aus dem exportierten Szenario «Ganz Zürich». Die Rechnung verwendet die Kostendifferenz ohne Zahlungsbereitschaft und Zusatzerträge. Die **CHF 9,89 Mio.** aus dem Pitch sind das jährliche Hauptlaufbudget der Baseline bei Kostengleichheit. Zieht man CHF 60/EUP für den Tunnel ab, bleiben **CHF 4,46 Mio.** jährliche Ersparnis für die Baseline. Die zusätzlichen Elektronikpaletten werden mit derselben Differenz multipliziert. Der Tunnelpreis ist ein angenommener Transportpreis. Eine separate Investitionsrechnung für den Tunnel sowie zusätzliche Effekte aus gemeinsamen Touren sind in der Projektion nicht quantifiziert. [Pitch-Kennzahlen](../pitch/KENNZAHLEN.md) · [Modellexport](../pitch/kennzahlen.json)

| Anteil des Zürcher Elektronikvolumens über CST | Zusätzliche EUP/Tag | Elektronik allein, CHF Mio./Jahr | Gesamtersparnis, CHF Mio./Jahr |
|---|---:|---:|---:|
| 0 % | 0 | 0,00 | 4,46 |
| 25 % | 12 | 0,16 | 4,62 |
| 50 % | 25 | 0,32 | 4,78 |
| 75 % | 37 | 0,47 | 4,93 |
| **100 %** | **49** | **0,63** | **5,09** |

## Welche Annahmen verändern das Ergebnis?

| Umsatz pro EUP bei 100 % Umstellung | Zusätzliche EUP/Tag | Elektronik allein, CHF Mio./Jahr | Gesamtersparnis, CHF Mio./Jahr |
|---|---:|---:|---:|
| CHF 40’000 | 25 | 0,32 | 4,78 |
| CHF 20’000 | 49 | 0,63 | 5,09 |
| CHF 10’000 | 98 | 1,26 | 5,72 |

Die Bandbreite variiert nur den Umsatz je Palette. Beim mittleren Volumen ergeben sich **CHF 7,16 / 5,09 / 3,03 Mio. pro Jahr** Gesamtersparnis bei **CHF 40 / 60 / 80** Tunnelkosten je EUP. Sind Direktbelieferung in der Elektronik günstiger oder CST-Handling und letzte Meile zusammen so viel teurer, dass der Vorteil vor Tunnel um **CHF 20/EUP** sinkt, bleiben bei einem Tunnelpreis von CHF 60/EUP noch **CHF 0,38 Mio.** zusätzliche Elektronikersparnis bzw. **CHF 4,84 Mio.** insgesamt. Bei einem um CHF 49,305/EUP geringeren Vorteil vor Tunnel erreicht Elektronik in diesem Szenario die Kostengleichheit.

## Was bedeutet das für die Tunnelauslastung?

CST nennt einen technischen Spitzenwert von bis zu **1’800 Paletten pro Stunde und Richtung**. Auf einen idealisierten 24-Stunden-Tag hochgerechnet entsprechen 348 EUP etwa **0,81 %** und 397 EUP etwa **0,92 %** dieses theoretischen Durchsatzes. Dafür wird ein Palettenplatz je EUP angesetzt. Die Rechnung vergleicht nur das hier modellierte Zürcher Volumen mit dem technischen Maximum. Verfügbare Slots hängen von den übrigen Kunden, dem Fahrplan und der Leistung der Hubs in den jeweiligen Lieferfenstern ab. Der Elektronikmarkt erhöht das Modellvolumen um rund 14 %, bei vergleichsweise kleinem zusätzlichem Bedarf an Tunnelkapazität. [Cargo sous terrain, Leistungskennzahlen](https://www.cst.ch/projekt-cst/)

## Text für die Folie

> Serving Zürich’s full home electronics market could add around 49 pallets per operating day, increasing our modelled volume by 14%. At an assumed tunnel cost of CHF 60 per pallet, total transport savings rise from CHF 4.46m to CHF 5.09m per year.

## Plot reproduzieren

```bash
python -m pip install -r pitch/requirements.txt
python scalability/build_projection.py
```

Das Skript liest die Baseline aus `pitch/kennzahlen.json` und erzeugt die englische 16:9-Grafik für PowerPoint.

## Weitere Warengruppe

Eine eigene Projektion mit Palettenvolumen, Transportkosten und PowerPoint-Plot ist für [gewerbliches Hygienepapier in Zürich](professional_tissue.md) verfügbar.
