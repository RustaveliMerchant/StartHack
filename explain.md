# Wie der Prototyp rechnet – Erklärung zu v1.1.0

> START Hack Zürich 2026 · Case Cargo sous terrain (CST) · Szenario Kreis 4 Zürich, kleine Lebensmittelhändler und Restaurants.
> Dieses Dokument erklärt alle Annahmen, die Mathematik dahinter, wie die Teile zusammenhängen und wie die Regler der Web-App funktionieren.
> Werte aus dem CST-Datenpaket stehen hier **nicht** als Zahl, sondern mit Verweis auf Blatt und Zelle (Handbuch Abschnitt 8: CST-Daten nicht veröffentlichen). Die App liest sie zur Laufzeit aus der Excel-Datei.

**Inhalt**

1. [Die Frage, die der Prototyp beantwortet](#1-die-frage-die-der-prototyp-beantwortet)
2. [Wie die Teile zusammenhängen](#2-wie-die-teile-zusammenhängen)
3. [Alle Annahmen](#3-alle-annahmen)
4. [Mathematischer Hintergrund: was wird wie berechnet](#4-mathematischer-hintergrund-was-wird-wie-berechnet)
5. [Durchgerechnetes Beispiel](#5-durchgerechnetes-beispiel)
6. [Wie die Regler der Web-App funktionieren](#6-wie-die-regler-der-web-app-funktionieren)
7. [Bekannte Schwächen und offene Punkte](#7-bekannte-schwächen-und-offene-punkte)
8. [Glossar](#8-glossar)

---

## 1. Die Frage, die der Prototyp beantwortet

Heute fährt ein LKW die Ware direkt vom Konsolidierungshub (KH) zu den Kunden in Zürich. In der CST-Kette fährt die Ware unterirdisch mit dem Freight Funicular zu einem Distributionshub (DH) in der Stadt und wird von dort mit kleinen Fahrzeugen verteilt. Dafür braucht es zwei zusätzliche Umschläge.

CST liefert **keine Kosten für den Hauptlauf** (Funicular). Deshalb berechnet der Prototyp nicht „was kostet die CST-Kette“, sondern:

$$\boxed{\text{Margin} = c_{Strasse} - c_{Hub\ ohne\ Hauptlauf}}\qquad[\text{CHF pro Palette (EUP)}]$$

$\text{Margin}$ ist der **höchste Preis pro Palette, den der Hauptlauf kosten darf**, damit die CST-Kette gleich teuer ist wie der direkte LKW (Handbuch Regel 4). Ist $\text{Margin}$ positiv und gross, hat die letzte Meile viel Spielraum erwirtschaftet. Ist es negativ, verliert die Kette schon ohne Hauptlauf.

```
Strasse:  KH ──LKW (Autobahn, Nachtfahrverbot > 3,5 t)──► Touren in Kreis 4 ──► Kunde
CST:      KH ──Funicular (= X, gesucht)──► DH ──2 Umschläge──► letzte Meile ──► Kunde
```

Systemgrenze (Regel 3): Beide Ketten starten am KH. Vorlauf zum KH ist ausgeschlossen. Das Beladen am KH (LKW bzw. CST-Behälter) gilt standardmässig als gleich und hebt sich auf.

> **Wichtig für den Pitch:** „Hub ohne Hauptlauf ist 61 % günstiger“ ist **keine** Ersparnis. Es ist der Spielraum für den Hauptlauf. Ein echter Kostenvergleich entsteht erst, wenn man im Feld „Hauptlauf-Preis“ einen Preis einsetzt.

---

## 2. Wie die Teile zusammenhängen

### 2.1 Datenfluss

```mermaid
flowchart TD
    XLS[CST-Excel<br/>cst_data.py] --> STAT[Feste CST-Werte<br/>static_params.py]
    XLS --> PAR[Parameter-Register<br/>params.py + drivers.py]
    PAR --> SB[Sidebar-Regler<br/>app.py]
    STAT --> P((p: alle Werte))
    SB --> P
    OSM[OSM-Kunden Kreis 4<br/>assets/osm_kreis4_pois.json] --> DEM[Nachfrage<br/>demand.py]
    P --> DEM
    DEM --> SHIPS[Lieferungen<br/>ships]
    SEL[Destinationen-Auswahl<br/>destinations.py] -. optional Filter .-> SHIPS
    SHIPS --> LOC[Hub-Standortwahl<br/>location.py]
    P --> LOC
    LOC --> DH[gewählter DH]
    SHIPS --> EV[evaluate: Strasse + Hub-Kette<br/>model.py]
    DH --> EV
    P --> EV
    EV --> X[Margin, Kosten, Durchlaufzeit, CO2]
    X --> BAN[Vergleichsbanner + Fahrer<br/>baseline.py, drivers.py]
    X --> TABS[Tabs: Kosten, Karte, Sensitivität, Betrieb]
    SHIPS --> VRP[OR-Tools-Touren<br/>routing.py]
    DH --> VRP
    VRP --> KAL[Vergleich + k-Kalibrierung]
    KAL -. Button .-> P
```

### 2.2 Die Module und ihre Rolle

| Modul | Rolle |
|---|---|
| `cst/cst_data.py` | Liest das CST-Datenpaket (Excel) zur Laufzeit in `CSTData`. Im Code steht keine CST-Zahl. |
| `cst/params.py` | Register aller Variablen (`Param`): Standardwert, Bereich, Einheit, Quelle, Begründung. Daraus baut die App die Regler. |
| `cst/static_params.py` | Legt fest, welche Werte direkt aus dem Excel kommen und **fix** sind (29 Werte), mit Blatt und Zelle. |
| `cst/demand.py` | Erzeugt Kunden und Lieferungen aus OpenStreetMap plus den Nachfrage-Annahmen. |
| `cst/model.py` | Das Kostenmodell: Touren (analytisch), Strasse, Hub-Kette, $\text{Margin}$, Sensitivität. |
| `cst/location.py` | Bewertet 10 DH-Kandidaten und wählt den günstigsten im Ring um den KH. |
| `cst/routing.py` | Echte Tourenplanung mit Google OR-Tools (CVRPTW) und Kalibrierung der Daganzo-Konstante. |
| `cst/drivers.py` | Fahrerbedarf mit Fahrtenlimit. |
| `cst/baseline.py` | Ständig sichtbarer Vergleich Strasse vs. Hub-Kette (ohne/mit Hauptlauf-Preis). |
| `cst/destinations.py` | Kunden auf der Karte auswählen und nur für diese die Route berechnen. |
| `cst/wtp.py`, `cst/wtp_ui.py` | Matrix der Zahlungsbereitschaft (Tab „💰 Zahlungsbereitschaft“), siehe [docs/v1.3-zahlungsbereitschaft.md](docs/v1.3-zahlungsbereitschaft.md). |
| `app.py` | Streamlit-Oberfläche: Regler, Banner, 9 Tabs. |

### 2.3 Wirkungsketten: was passiert, wenn man etwas ändert

Ein Regler wirkt nie isoliert. Drei typische Ketten:

- **Paletten pro Restaurant-Stopp ↑** → mehr EUP und kg pro Gruppe → mehr Touren wegen Kapazität ($m_{cap}$) → mehr Fahrzeugstunden. Gleichzeitig verteilen sich Anfahrt und Stoppzeit auf mehr Paletten → **CHF/EUP sinkt** in beiden Ketten, im Hub stärker, weil seine Anfahrt kurz ist. Umschlag und Fläche wachsen linear mit. Ergebnis: $\text{Margin}$ steigt meist.
- **Ende Frühfenster früher (z. B. 06:30)** → der LKW darf erst ab 05:00 fahren (Nachtfahrverbot) und ist um 06:07 im Gebiet → noch weniger nutzbare Zeit $U$ → mehr Touren wegen Zeitfenster ($m_{win}$), jede mit voller Autobahnfahrt → **Strasse wird teurer**. Der E-Lieferwagen ab Hub darf früher los und ist kaum betroffen. $\text{Margin}$ steigt. Ist das Fenster gar nicht erreichbar, weicht der Versender auf Diesel-Lieferwagen aus (Hinweis in der App).
- **Teilnahme Restaurants ↑** → mehr Stopps $n$ in derselben Fläche → Tourlänge wächst nur mit $\sqrt{n}$ (Daganzo), also sinkt die Strecke pro Stopp → Dichtevorteil. Zusätzlich wählt `location.py` eventuell einen anderen DH, weil sich der Kundenschwerpunkt verschiebt.

### 2.4 Strasse unabhängig von der CST-Kette (feat/independent-road)

Die Strasse ist die **heutige** Belieferung. Sie darf sich nicht bewegen, wenn man eine Annahme des CST-Designs ändert. Jede Variable trägt deshalb eine Kette (`chain` in `cst/params.py`):

| Kette | Beispiele | Wirkt auf |
|---|---|---|
| Beide Ketten | Nachfrage, Kundenzeitfenster (inkl. Beginn Frühfenster), Nachtfahrverbot, Schichtdauer, Entladezeit pro Tonne, Fahrzeugkostensätze, Off-Hours, Kostenbasis, Treibstoffkorrektur | Strasse und Hub |
| Nur Strasse (heute) | Abfahrt LKW am KH, Wartezeit, Beladen, LKW-Kapazität, Ausweich-Lieferwagen, Stadt-Tempo, Umwegfaktor Stadt, k und Zeit pro Stopp des LKW, Autobahn, Stau | nur Strasse |
| Nur CST-Kette | Ware bereit am KH, Ladebeginn am DH, Umschlag (Zeit und Kosten), Hub, Hauptlauf, Fahrzeug und Werte der letzten Meile, Lager-Lohn, Bündelung | nur Hub |

`cst/chains.py` gibt jeder Kette eine eigene Sicht auf die Parameter (`road_view`, `hub_view`). Liest eine Kette einen Wert der anderen, bricht die Rechnung mit `CouplingError` ab. `tests/test_chains.py` verstellt jeden CST-Wert einzeln und prüft, dass Kosten, Durchlaufzeit und CO₂e der Strasse gleich bleiben (und umgekehrt).

Was sich gegenüber v1.2.1 ändert:

- Der LKW fährt zur **heutigen Abfahrtszeit** (`road_departure_h`, 05:00), nicht mehr „Ware bereit am KH + Wartezeit + Beladen“. Wartezeit und Beladen zählen nur noch zur Durchlaufzeit.
- Der **Beginn des Frühfensters** ist ein Kundenwert (`early_start`). „Tourstart ab“ (`ops_start`) ist nur noch der früheste Ladebeginn am Hub.
- Zeit pro Stopp, Stadt-Tempo, Umwegfaktor Stadt, k und Lieferwagen-Kapazität gibt es für den LKW separat. Die Regler in der Sidebar betreffen nur die letzte Meile.
- Die Umschlagzeit und alle Umschlagkosten wirken nur auf die CST-Kette.
- Der Kurier bei der Warenweitergabe ist ein Strassendienst und rechnet mit den Strassenwerten. Ausnahme: Rückläufer gibt er am Distributionshub ab; dort zählen Umschlagzeit und -kosten des Hubs auch beim Kurier (nur wenn Warenweitergabe > 0 %).

Mit den Startwerten ergibt sich dasselbe Ergebnis wie in v1.2.1 (X = 95,88 CHF/EUP).

---

## 3. Alle Annahmen

Legende der Quellen (Handbuch Regel 6: Daten und Annahmen trennen):

| Symbol | Quelle | Bedeutung |
|---|---|---|
| 🟦 CST | CST-Datenpaket | Wert steht im Excel. In v1.1 **fix**, kein Regler. |
| 🟦 CST-Spanne | CST-Datenpaket | CST gibt eine Spanne; der Regler wählt die Position darin (0–100 %). |
| ⚖️ Regel | Handbuch / Schweizer Recht | z. B. Nachtfahrverbot, Arbeitszeit. |
| 🟩 Team | Teamentscheid | z. B. Ring 50 ± 5 km, Bündelung. |
| 🟨 Annahme | eigene Annahme | Begründung in der Tabelle; per Regler änderbar. |

### 3.1 Szenario und Nachfrage

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Teilnahme kleine Lebensmittelhändler | 60 % | 0–100 % | 🟨 | Anteil der kleinen Händler in Kreis 4 (OSM, ohne grosse Ketten), die beliefert werden. |
| Teilnahme Restaurants | 30 % | 0–100 % | 🟨 | Anteil der Restaurants in Kreis 4, die beliefert werden. |
| Paletten pro Stopp – Händler | 1,0 EUP/Tag | 0,1–4 | 🟨 | Tägliche Abgabemenge pro kleinem Händler. |
| Paletten pro Stopp – Restaurant | 0,4 EUP/Tag | 0,1–2 | 🟨 | Restaurants erhalten Rollcontainer: 2 Rollcontainer = 1 EUP (CST). |
| Gewicht pro EUP – Händler | 350 kg | 100–800 | 🟨 | Gemischte Lebensmittel. |
| Gewicht pro EUP – Restaurant | 250 kg | 100–600 | 🟨 | Frischware/Getränke in Rollcontainern. |
| Anteil Kühlware | 40 % | 0–100 % | 🟨 | Wirkt auf Umschlagsatz und Kühlflächen-Miete. |
| Bündelung im Hub | an | Schalter | 🟩 | Beide Versender auf denselben Touren ab Hub. Die Strasse fährt immer getrennt. |
| Überlappung Restaurants mit beiden Versendern | 30 % | 0–100 % | 🟨 | Diese Restaurants bekommen je die Hälfte ihres Volumens von A und B. |
| Betriebstage pro Jahr | CST | fix | 🟦 | Fahrzeugkostenmodell, Blatt 1_Road_Baseline!A10. |

**Annahmen ohne Regler (im Code):**

- **Kunden** sind echte OpenStreetMap-Punkte innerhalb der Kreis-4-Grenze: `amenity=restaurant` sowie `shop=convenience|greengrocer|butcher|deli|cheese|beverages|bakery|supermarket|farm|frozen_food|seafood` **ohne** grosse Ketten (Coop, Migros, Denner, Lidl, Aldi, Spar, Volg, Avec, Migrolino, K Kiosk, Manor, Globus, Jelmoli, Landi, Aperto, Primo).
- **Auswahl deterministisch:** Ob ein Kunde teilnimmt, entscheidet ein Hash seiner OSM-ID: $u = \text{SHA-256}(\text{id}) \in [0,1)$, Kunde nimmt teil, wenn $u < \text{Teilnahme}$. Erhöht man die Teilnahme, kommen nur Kunden **dazu**; niemand fällt heraus. Ergebnisse sind reproduzierbar.
- **Versender:** A = Lebensmittel-Grosshändler beliefert alle Händler und die Überlappungs-Restaurants (halbes Volumen). B = Gastro-Grosshändler beliefert alle Restaurants.
- **Fläche Kreis 4:** aus der OSM-Grenze berechnet (≈ 2,88 km²).

### 3.2 Zeitfenster

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Händler mit Frühfenster | 80 % | 0–100 % | 🟨 | Ware vor Ladenöffnung; Rest im Morgenfenster. |
| Restaurants mit Morgenfenster | 70 % | 0–100 % | 🟨 | Vor der Mittags-Mise-en-place; Rest im Tagfenster. |
| Ware bereit am KH (nur CST) | 02:30 | 00:00–08:00 | 🟨 | Start der CST-Kette. Wirkt nicht auf den LKW. |
| Ladebeginn am DH (nur CST, „Tourstart ab“) | 05:00 | 03:00–07:00 | 🟨 | Frühester Beginn der Beladung am Hub. |
| Frühfenster beginnt (Kunde) | 05:00 | 03:00–07:00 | 🟨 | Lärmschutz im Quartier. Gilt für beide Ketten. |
| Frühfenster endet | 07:00 | 06:00–08:00 | 🟨 | Früh = [Frühfenster beginnt, 07:00]. |
| Morgenfenster endet | 10:00 | 08:30–12:00 | 🟨 | Morgen = [07:00, 10:00]. |
| Tagfenster endet | 16:00 | 12:00–19:00 | 🟨 | Tag = [10:00, 16:00]. |
| Ende Nachtfahrverbot > 3,5 t | CST | fix | ⚖️ | Nachtfahrverbot 22–05 Uhr, Blatt 1_Road_Baseline!A31. |

Die Zuordnung Kunde → Fenster erfolgt ebenfalls per Hash (eigener „Salt“), also stabil.

### 3.3 Strasse (direkter LKW)

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Fahrzeug Strasse | LKW 18 t Diesel | Auswahl | 🟦 | Heutige Direktbelieferung. |
| Kapazität LKW 18 t | 15 EUP | 8–18 | 🟨 | Ladefläche 18-t-Koffer; Gewichtslimit aus CST-Nutzlast. |
| Anfahrt anteilig | an | Schalter | 🟨 | Der LKW bedient auf derselben Fahrt weitere Kunden ausserhalb Kreis 4; Kreis 4 zahlt nur seinen Anteil der Anfahrt (siehe 4.3). Aus = LKW fährt nur für Kreis 4. |
| Auslastung LKW | 80 % | 30–100 % | 🟨 | Durchschnittliche Auslastung eines Stückgut-LKW. |
| Umwegfaktor Strasse | 1,25 | 1,0–1,6 | 🟨 | Strecke/Luftlinie, typisch 1,2–1,3 auf Autobahnverbindungen. |
| Ø Geschwindigkeit Hauptstrecke | 60 km/h | 30–80 | 🟨 | Inkl. Zufahrt. |
| Stau-Faktor Zufahrt | 1,0 | 1,0–2,5 | 🟨 | Vollkosten: Stau verlängert die Fahrzeit (nicht als %-Zuschlag, sonst doppelt gezählt). |
| Abfahrt LKW am KH (heute) | 05:00 | 03:00–09:00 | 🟨 | Heutige Abfahrt; schwere LKW frühestens 05:00 (Nachtfahrverbot). Unabhängig von der CST-Kette. |
| Wartezeit bis Abfahrt | 2 h | 0–8 | 🟨 | Nur für die Durchlaufzeit: Bündelung vor der Abfahrt. |
| Beladen LKW am KH | 0,5 h/Tour | 0–1,5 | 🟨 | Fahrzeug- und Fahrerzeit beim Beladen. |
| Kapazität Ausweich-Lieferwagen | 3 EUP | 1–5 | 🟨 | Diesel-Lieferwagen, falls der LKW das Fenster nicht schafft. |
| Ø Geschwindigkeit LKW in der Stadt | 15 km/h | 6–30 | 🟨 | Zwischen den Kunden. |
| Umwegfaktor Stadt (LKW) | 1,3 | 1,0–1,8 | 🟨 | Strassennetz vs. Luftlinie. |
| Daganzo-Konstante k (LKW) | 0,75 | 0,5–1,1 | 🟨 | Literatur 0,7–0,9. |
| Fixe Zeit pro Stopp (LKW) | 10 min | 2–30 | 🟨 | Parkieren, Übergabe, Unterschrift mit dem heutigen Fahrzeug. |
| Treibstoffkorrektur Diesel | an | Schalter | 🟦 | ASTAG-Treibstofftabelle; Zuschlag auf Dieselfahrzeuge beider Ketten. |

### 3.4 Hauptlauf (Funicular) und Standorte

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Ring min. / max. Distanz zum KH | 45 / 55 km | 30–60 / 40–80 | 🟩 | CST-Referenz ≈ 50 km (Regel 3). |
| Ring-Bedingung erzwingen | an | Schalter | 🟩 | DH ausserhalb des Rings werden ausgeschlossen. |
| Streckenfaktor Funicular | 1,1 | 1,0–1,4 | 🟨 | Unterirdisch, fast gerade. Wirkt nur auf die Durchlaufzeit. |
| Fördergeschwindigkeit | CST | fix | 🟦 | Blatt 5_System!B13. |
| Hauptlauf-Preis für den Vergleich | 0 CHF/EUP | Eingabefeld | 🟨 | Nur für den Banner. Bei 0 ist der Hauptlauf **nicht** eingepreist. |

**Annahmen ohne Regler:**

- **Konsolidierungshubs** (fix, wählbar): Härkingen, Neuendorf, Rickenbach (SO) und Niederbipp (BE), die geplanten CST-Hub-Perimeter der ersten Teilstrecke Gäu–Zürich (Sachplan Verkehr; RRB SO 2024/1033). Koordinaten = ungefähre Zentren der Industriezonen.
- **10 DH-Kandidaten** um Kreis 4, je mit Lagetyp *Innenstadt* oder *Stadtrand*. Der Lagetyp bestimmt die CST-Mietspanne.
- **Annahme:** Jeder DH-Kandidat ist ans Funicular angeschlossen. Ein zusätzlicher Strassentransfer von einer CST-Station zum DH ist nicht modelliert.

### 3.5 Distributionshub und Umschlag

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Umschlag-Vollkosten: Position in der Spanne | 50 % | 0–100 % | 🟦 Spanne | 0 % = Untergrenze, 100 % = Obergrenze der CST-Kostenarten (Blatt 4, ohne Miete). |
| Zusätzliche Umschläge am DH | 2 | 1–4 | ⚖️ | Regel 5: Entladen CST-Behälter (1) + Bereitstellen/Laden letzte Meile (2). |
| Beladen CST-Behälter am KH als Umschlag zählen | aus | Schalter | 🟨 | Standard: hebt sich mit dem LKW-Beladen auf. Offene Mentorenfrage (siehe Kapitel 7). |
| Aufschlag gekühlter Umschlag | 20 % | 0–60 % | 🟨 | Referenz: Kühlfahrzeuge +20 % (Citytrans). |
| Umladezeit pro Umschlag | 1 min/EUP | 0,5–6 | 🟩 | Nur Durchlaufzeit. |
| Ø Pufferzeit im Hub | 0,5 h | 0–4 | 🟨 | Kommissionierung/Bereitstellung; nur Durchlaufzeit. |
| Flächenbedarf pro Palette Tagesdurchsatz | 2 m² | 0,5–6 | 🟨 | Bereitstellfläche inkl. Verkehrsfläche. |
| Fläche pro Fahrzeug | 30 m² | 5–80 | 🟨 | Abstellplatz inkl. Ladeinfrastruktur. |
| Miete: Position in der Spanne der Lage | 50 % | 0–100 % | 🟦 Spanne | Spanne je Lage aus Blatt 3. |
| Neubau statt Miete | aus | Schalter | 🟦 | Kapitalkosten des CST-Referenzhubs City (Annuität). |

### 3.6 Letzte Meile

| Variable | Standard | Bereich | Quelle | Begründung |
|---|---|---|---|---|
| Fahrzeug letzte Meile | E-Lieferwagen 3,5 t | Auswahl | 🟩 | ≤ 3,5 t: kein Nachtfahrverbot. |
| Kapazität Lieferwagen | 3 EUP | 1–5 | 🟨 | Laderaum ≈ 3 EUP bzw. 6 Rollcontainer; Gewicht durch CST-Nutzlast begrenzt. |
| Kapazität E-LKW 18 t | 15 EUP | 8–18 | 🟨 | Ladefläche 18-t-Koffer. |
| Kapazität / Nutzlast E-Cargo-Bike | 0,5 EUP / 200 kg | – | 🟨 | 1 Rollcontainer pro Fahrt; Schwerlastbike mit Anhänger. |
| Ø Geschwindigkeit Stadt | 15 km/h | 6–30 | 🟨 | Inkl. Ampeln; nur Fahrzeug ab Hub (LKW: eigener Wert, 3.3). |
| Ø Geschwindigkeit Cargo-Bike | 14 km/h | 8–25 | 🟨 | Velowege, keine Parkplatzsuche. |
| Umwegfaktor Stadt | 1,3 | 1,0–1,8 | 🟨 | Strassennetz vs. Luftlinie. |
| Fixe Zeit pro Stopp | 10 min | 2–30 | 🟨 | Parkieren, Übergabe, Unterschrift; nur letzte Meile (LKW: eigener Wert, 3.3). |
| Entladezeit pro Tonne | CST | fix | 🟦 | Swiss-Post-Cargo-Referenz, Blatt 4_Handling!A30. |
| Beladen pro Tour am Hub | 0,25 h | 0–1 | 🟨 | Ware steht bereit (Cross-Dock). |
| Daganzo-Konstante k | 0,75 | 0,5–1,1 | 🟨 | Literatur 0,7–0,9; mit OR-Tools kalibrierbar (siehe 4.9). |
| Max. Arbeitszeit je Schicht (ohne Pausen) | 9 h | 6–11 | 🟨 | Planungswert. ARV 1: Lenkzeit max. 9 h/Tag (Art. 5), Arbeitszeit Ø 48 h/Woche (Art. 6). |
| Gesetzliche Pausen einrechnen | an | Schalter | ⚖️ | Siehe 4.2b. Gilt für beide Ketten. |

### 3.7 Fahrzeugkosten, Personal, Emissionen

| Variable | Standard | Quelle | Begründung |
|---|---|---|---|
| CHF/km, CHF/h (inkl. Chauffeur), Nutzlast für Lieferwagen Diesel/E und LKW 18 t Diesel/E | CST, fix | 🟦 | ASTAG-Kostenmodell, Blatt 2_Vehicle_Costs, Zeilen 5–8 (Spalten B, G, H). Der Stundensatz enthält Lohn, Ablöser und Sozialleistungen. |
| E-Cargo-Bike variabel | 0,10 CHF/km | 🟨 | Unterhalt, Energie, Reifen. |
| E-Cargo-Bike fix inkl. Fahrer | 42 CHF/h | 🟨 | ≈ 31 CHF/h Lohn × 1,19 Sozialabgaben + Fahrzeug (≈ 15'000 CHF / 5 J. / 2'000 h). |
| Bruttojahreslohn Lager, Arbeitgeberbeiträge, bezahlte Stunden | CST, fix | 🟦 | Blatt 8_Staff_Emissions!B6–B8 (lohncheck.ch). Skaliert den Personalanteil im Umschlag. |
| Off-Hours-Zuschlag (vor 07:00 / nach 22:00) | CST, fix | 🟦 | Blatt 1_Road_Baseline!B28 (Citytrans). |
| Personalzeit pro Umschlag | 3 min/EUP | 🟨 | Nur für die FTE-Anzeige; Kosten stecken im Umschlagsatz. |
| Höchstzahl Fahrten je Fahrer | 500 | 🟨 | Teamvorgabe; Bezugsperiode pro Jahr (oder pro Tag). |
| Emissionsfaktor LKW 18 t Diesel | 0,95 kg CO₂e/km | 🟨 | **Platzhalter**, bis der mobitool-Wert eingetragen ist. |
| Emissionsfaktor Lieferwagen Diesel, Verbrauch E-LKW, Strom-Mix ewz | CST, fix | 🟦 | Blatt 8!B15, Blatt 1!A3, Blatt 8!B17. |
| Verbrauch E-Lieferwagen | 0,25 kWh/km | 🟨 | Herstellerangaben 0,2–0,3. |
| Cargo-Bike-Emissionen im Betrieb | 0 | 🟨 | Vernachlässigbar. |

### 3.8 Kostenbasis

| Variable | Standard | Quelle | Begründung |
|---|---|---|---|
| Kostenbasis | Vollkosten | ⚖️ Regel 6 | Eine Basis durchgehend. **Vollkosten** = CST-Kostensätze. **Marktpreise** = Preislisten inkl. Marge (Citytrans, Swiss Post Cargo): dann Stau- und Treibstoffzuschlag in % und ein Marktpreis pro Palettenbewegung statt Umschlag-Vollkosten. |

---

## 4. Mathematischer Hintergrund: was wird wie berechnet

### 4.1 Gruppen

Lieferungen werden in **Gruppen** zerlegt, und jede Gruppe wird für sich geplant:

- **Strasse:** Versender × Zeitfenster (jeder Versender hat seinen eigenen LKW).
- **Hub, gebündelt:** nur Zeitfenster. Lieferungen an dieselbe Adresse werden zu **einem Stopp** zusammengelegt (`merge_by_customer`) – das ist der Bündelungseffekt.
- **Hub, ungebündelt:** Versender × Zeitfenster.

### 4.2 Touren einer Gruppe (Continuum Approximation nach Daganzo)

Statt jede Route einzeln zu planen, schätzt das Modell Touren mit geschlossenen Formeln. Das ist schnell genug, dass die App bei jeder Reglerbewegung sofort reagiert.

Für eine Gruppe mit $n$ Stopps, $E$ EUP, $W$ kg im Fenster $[a,b]$, Gebietsfläche $A$, Distanz Depot→Gebiet $d$ und einem Fahrzeug mit Kapazität $Q_{EUP}, Q_{kg}$:

**(1) Lokale Tourlänge im Gebiet**

$$L = k \cdot \sqrt{n \cdot A} \cdot f_{Stadt}$$

*Warum $\sqrt{nA}$?* Bei $n$ zufällig verteilten Punkten auf der Fläche $A$ ist der Abstand zum nächsten Nachbarn etwa $\sqrt{A/n}$. Eine Rundtour über alle $n$ Punkte ist dann etwa $n \cdot \sqrt{A/n} = \sqrt{nA}$ lang. $k$ ist die Proportionalitätskonstante (Beardwood–Halton–Hammersley; in der Praxis 0,7–0,9), $f_{Stadt}$ rechnet Luftlinie in Strassenkilometer um. **Folge:** Doppelt so viele Stopps bedeuten nur $\sqrt{2} \approx 1{,}41$-mal so viele Kilometer. Das ist der Dichtevorteil.

**(2) Servicezeit**

$$S = n \cdot t_{Stopp} + \frac{W}{1000} \cdot t_{Entladen/t}$$

**(3) Abfahrt, Ankunft, nutzbare Zeit**

$$t_{früh} = \begin{cases}\max(t_{Start}, t_{Nachtverbot}) & \text{Fahrzeug} > 3{,}5\,t \\ t_{Start} & \text{sonst}\end{cases}$$
$$t_{ab} = \max\!\left(t_{früh},\ a - \tfrac{d}{v_{Linie}}\right),\qquad t_{an} = t_{ab} + \tfrac{d}{v_{Linie}},\qquad U = b - t_{an}$$

$U$ ist die Zeit, die im Fenster zum Ausliefern übrig bleibt. Ist $U \le 3$ min, ist das Fenster unerreichbar.

**(4) Anzahl Touren**

$$m_{cap} = \left\lceil \max\!\left(\tfrac{E}{Q_{EUP}},\ \tfrac{W}{Q_{kg}}\right)\right\rceil, \qquad m_{win} = \left\lceil \frac{L/v_{Stadt} + S}{U} \right\rceil, \qquad m = \max(m_{cap}, m_{win})$$

Es braucht so viele Touren, dass sowohl die **Ladung** (Volumen *und* Gewicht) als auch die **Arbeit im Zeitfenster** Platz hat.

**(5) Kilometer, Stunden, Kosten**

$$km = m_L \cdot 2d + L$$
$$h = m_L \cdot (t_{Laden} + 2d/v_{Linie}) + L/v_{Stadt} + S$$
$$C = km \cdot c_{km} + h \cdot c_h \cdot (1 + z_{off} \cdot \alpha_{off})$$

- $m_L$ = Anzahl **verrechneter** Anfahrten. Beim Hub ist $m_L = m$. Bei der Strasse siehe 4.3.
- $c_{km}, c_h$ = CST-Sätze des Fahrzeugs; $c_h$ enthält den Fahrer.
- $\alpha_{off}$ = Anteil der Fahrzeugstunden vor 07:00 oder nach 22:00. Dazu werden die Touren in Runden auf die Fahrzeuge verteilt und jede Runde mit ihrer Uhrzeit bewertet. $z_{off}$ = Off-Hours-Zuschlag (CST).

**(6) Fahrzeuge**

Ein Fahrzeug fährt mehrere Touren nacheinander, solange sie ins Fenster und in die Schicht passen:

$$h_{Tour} = t_{Laden} + \tfrac{2d}{v_{Linie}} + \tfrac{L/m}{v_{Stadt}} + \tfrac{S}{m}, \qquad
\text{pro Fahrzeug} = \min\!\left(\left\lfloor \tfrac{(b - t_{ab}) + d/v_{Linie} + t_{Laden}}{h_{Tour}} \right\rfloor,\ \left\lfloor \tfrac{h_{Schicht}}{h_{Tour}} \right\rfloor\right)$$
$$\#\text{Fahrzeuge} = \left\lceil m / \text{pro Fahrzeug} \right\rceil$$

### 4.2b Gesetzliche Pausen (feat/legal-breaks)

Pausen zählen nicht als Arbeitszeit, verlängern aber die Schicht. Je Fahrzeugschicht (alle Runden eines Fahrzeugs in einem Fenster) gilt:

| Fahrzeug | Rechtsgrundlage | Regel im Modell |
|---|---|---|
| LKW > 3,5 t | ARV 1 (SR 822.221) Art. 8 Abs. 1–3, Art. 5 | max. 6 h Arbeit am Stück; 30 min bei 6–9 h, 45 min bei > 9 h Arbeit; 45 min nach 4,5 h Lenkzeit; max. 9 h Lenkzeit |
| Lieferwagen, E-LKW ≤ 3,5 t, Cargo-Bike | ArG (SR 822.11) Art. 15, ArGV 1 Art. 18 | 15 min bei > 5,5 h, 30 min bei > 7 h, 1 h bei > 9 h; kein Teil länger als 5,5 h |

- Übersteigt Beladen + Anfahrt + Zeit im Gebiet einer Tour die 6 h (bzw. 5,5 h), fällt die Pause **ins Lieferfenster**: die nutzbare Zeit $U$ sinkt um die Pause, eventuell braucht es mehr Touren.
- Sonst liegt die Pause zwischen den Runden oder nach dem Gebiet. Ein Fahrzeug übernimmt nur so viele Runden, wie mit Pause in die Schicht passen.
- Pausenstunden werden zum Stundensatz des Fahrzeugs verrechnet (Fahrzeug und Fahrer sind gebunden), ohne Off-Hours-Zuschlag. Beim geteilten LKW nur anteilig.
- Wirkung mit Startwerten: Die Tagestour von Versender B dauert 7,4 h → 30 min Pause im Fenster, Ende 16:12 statt 15:42. Am Hub fährt ein Lieferwagen 4 Tagesrunden (5,7 h) → 15 min. Strasse 148,05 → 148,75, Hub 52,16 → 52,49, **X 95,88 → 96,26 CHF/EUP**.

Nachtarbeit (SECO/ASTRA-Merkblatt 2025): Nachtzeitraum nach ArG 23–06 Uhr, per Betriebsvereinbarung auf 22–05 Uhr verschiebbar (Art. 10 Abs. 2 ArG). Wer regelmässig (≥ 25 Nächte/Jahr) nachts arbeitet, hat 10 % Zeitzuschlag, sonst ≥ 25 % Lohnzuschlag (Art. 17b ArG); das gilt für alle Chauffeure. Der Off-Hours-Zuschlag von 50 % vor 07:00 deckt das grosszügig ab.

### 4.3 Strasse: Kosten pro Palette

- Anfahrt: $d = d_{Luftlinie}(KH, \text{Kundenschwerpunkt}) \cdot f_{Strasse}$, Geschwindigkeit $v = v_{Autobahn} / \text{Stau-Faktor}$.
- **Anteilige Anfahrt** (Schalter an): Ein Stückgut-LKW beliefert auf derselben Fahrt auch andere Kunden. Kreis 4 bezahlt nur den Anteil des LKW, den es belegt – entweder nach **Ladung** (bei Auslastung $\rho$) oder nach **Zeit im Fenster**, je nachdem, was grösser ist:

$$m_L = \min\!\left(m,\ \max\!\left(\frac{E}{Q_{EUP}\,\rho},\ \frac{W}{Q_{kg}\,\rho},\ \frac{L/v_{Stadt} + S}{U}\right)\right)$$

- **Nachtfahrverbot-Ausweichregel:** Kann ein schwerer LKW ein Fenster nicht erreichen, rechnet dieser Versender in diesem Fenster mit Diesel-Lieferwagen.
- Zuschläge: Vollkosten → Treibstoffkorrektur auf Diesel (Schalter). Marktpreise → Stau- und Treibstoffzuschlag in %.

$$c_{Strasse} = \frac{\sum_{Gruppen} C + \text{Zuschläge}}{E_{Tag}}$$

### 4.4 Hub-Kette ohne Hauptlauf: Kosten pro Palette

$$c_{Hub} = \frac{C_{letzte\ Meile} + C_{Umschlag} + C_{Off\text{-}Hours\ Personal} + C_{Fläche}}{E_{Tag}}$$

**Letzte Meile:** Touren nach 4.2 ab DH, $d$ = Distanz DH → Kundenschwerpunkt × Umwegfaktor Stadt, $m_L = m$.

**Umschlagsatz pro EUP und Schritt (Vollkosten).** CST gibt für jede Kostenart $i$ (Personal, Geräte, …) eine Spanne $[lo_i, hi_i]$ (Blatt 4). Die Miete wird weggelassen, weil die Fläche separat gerechnet wird (keine Doppelzählung):

$$u = \sum_{i \neq \text{Miete}} \big(lo_i + \lambda\,(hi_i - lo_i)\big) \cdot w_i, \qquad
w_{Personal} = \frac{\text{Lohn} \cdot (1 + \text{Sozial}) / \text{Stunden}}{\text{CST-Personalkosten pro h}},\quad w_{sonst} = 1$$

$\lambda$ = Regler „Position in der Spanne“. $w_{Personal}$ sorgt dafür, dass ein anderer Lohn den Personalanteil des Umschlags skaliert. Gekühlt: $u_{kühl} = u \cdot (1 + \text{Kühlaufschlag})$.

$$C_{Umschlag} = E \cdot s \cdot \big((1-\kappa)\,u + \kappa\,u_{kühl}\big)$$

mit $s$ = Anzahl Umschläge (2, +1 wenn der KH-Umschlag zählt) und $\kappa$ = Kühlanteil. Unter Marktpreisen ersetzt der CST-Marktpreis pro Palettenbewegung den Satz $u$.

**Off-Hours-Zuschlag für Hub-Personal** (nur Vollkosten): Die Paletten des Frühfensters werden nachts umgeschlagen:

$$C_{Off} = E_{früh} \cdot s \cdot u_{Personal} \cdot z_{off}$$

**Fläche:**

$$\text{m}^2 = E_{Tag} \cdot a_{EUP} + \#\text{Fahrzeuge} \cdot a_{Fz}, \qquad C_{Fläche} = \frac{\text{m}^2 \cdot p_{m^2}}{\text{Betriebstage}}$$

$p_{m^2}$ = Miete aus der CST-Spanne der Lage (Innenstadt/Stadtrand), bei Kühlware gewichtet mit mindestens der Kühlflächen-Miete. Alternativ Neubau: $p_{m^2} = \frac{I}{GF} \cdot \frac{i}{1 - (1+i)^{-n}}$ (Annuität, CST-Referenzhub City).

### 4.5 Durchlaufzeit pro Palette

Ab Bereitstellung der Ware, gewichtet mit den EUP jeder Gruppe. Für die Strasse: Bereitstellung = Abfahrt − Beladen − Wartezeit; für den Hub: „Ware bereit am KH“.

$$T_{Strasse} = t_{Warten} + t_{Beladen} + \frac{d}{v_{Linie}} + \bar t_{Gebiet}$$
$$T_{Hub} = \frac{L_{Haupt}}{v_{Funicular}} + s \cdot t_{Umladen} + t_{Puffer} + \frac{d_{DH}}{v_{Stadt}} + \bar t_{Gebiet}$$

mit $L_{Haupt} = d_{Luftlinie}(KH, DH) \cdot f_{Tunnel}$ und $\bar t_{Gebiet} = \tfrac{1}{2}\big(\tfrac{L/m}{v_{Stadt}} + \tfrac{S}{m}\big)$ (im Mittel wartet eine Palette eine halbe Tour).

### 4.6 CO₂e im Betrieb

$$CO_2 = km \cdot \begin{cases} EF_{Diesel} & \text{Diesel} \\ \text{kWh/km} \cdot EF_{Strom} & \text{elektrisch} \\ 0 & \text{Cargo-Bike} \end{cases}$$

Für die Strasse zählen nur die anteilig verrechneten Kilometer.

### 4.7 Wahl des Distributionshubs

Für jeden der 10 Kandidaten wird das ganze Modell gerechnet. Gewählt wird:

$$DH^* = \arg\min_{DH:\ 45 \le d(KH,DH) \le 55\ \text{km}} c_{Hub}(DH)$$

Innenstadt-Hubs haben höhere Miete, aber eine kürzere letzte Meile. Die Tabelle im Tab „Hub-Standort“ zeigt, welcher Effekt überwiegt (Jury-Frage „Hub-Lage“).

### 4.8 Sensitivität

- **Tornado:** Für 12 Treiber wird der Wert um ±20 % verändert (begrenzt auf den Reglerbereich) und $\text{Margin}$ neu gerechnet. Die Balken sind nach Spannweite sortiert.
- **Break-even-Heatmap:** $\text{Margin}$ über Paletten pro Restaurant-Stopp × Teilnahme der Restaurants. Grün = Kette gewinnt, rot = Kette verliert.
- **Bündelungseffekt:** $\text{Margin}$ für Überlappung 0/30/60/100 %, jeweils mit und ohne Bündelung.

### 4.9 Tourenoptimierung mit OR-Tools (Tab „Touren“)

Die Formeln aus 4.2 sind eine Schätzung. Der Tab „Touren“ plant echte Routen als **CVRPTW** (Vehicle Routing Problem mit Kapazitäten und Zeitfenstern):

- **Knoten:** Depot + jeder Stopp. Lieferungen, die in kein Fahrzeug passen, werden geteilt.
- **Distanzen:** Haversine-Luftlinie × Umwegfaktor (Stadt zwischen Stopps; Depotfahrten mit eigenem Faktor).
- **Zeitdimension:** Fahrzeit + Servicezeit; Servicebeginn muss im Fenster des Kunden liegen; Schichtende ≤ Start + Schichtdauer; Fahrzeuge > 3,5 t starten frühestens nach dem Nachtfahrverbot.
- **Kapazitätsdimensionen:** EUP **und** kg je Fahrzeugtyp.
- **Ziel:** Minimiere $\sum (km \cdot c_{km}) + \sum (h \cdot c_h)$ inkl. Beladezeit; jeder nicht bediente Stopp kostet eine Strafe, die grösser ist als jeder vollständige Plan – der Solver bedient also so viele Stopps wie möglich.
- **Suche:** Startlösung „Parallel Cheapest Insertion“, dann „Guided Local Search“ im Zeitbudget.
- **Fahrzeuge:** Nicht überlappende Touren desselben Typs werden greedy verkettet (`vehicles_needed`).
- **Kettenkosten aus Touren:** Tourkosten (mit Zuschlägen) + Umschlag + Off-Hours + Fläche aus dem analytischen Modell, geteilt durch die bedienten EUP.

**Kalibrierung von $k$:** Aus vollständigen Hub-Touren wird die Daganzo-Konstante zurückgerechnet:

$$k = \frac{L_{lokal,\ OR\text{-}Tools}}{f_{Stadt} \cdot \sum_{g} \sqrt{n_g \cdot A}}$$

Ein Button übernimmt diesen Wert in den Regler $k$. Dann stimmen analytisches Modell und echte Touren besser überein.

### 4.10 Fahrerbedarf (v1.1)

$$\text{Touren/Jahr} = \text{Touren/Tag} \cdot \text{Betriebstage}$$
$$\text{Fahrer} = \max\!\left(\left\lceil \frac{\text{Touren in der Bezugsperiode}}{\text{Fahrtenlimit}} \right\rceil,\ \text{gleichzeitig benötigte Fahrzeuge}\right)$$

Gleichzeitig benötigte Fahrzeuge = Summe der Fahrzeuge im stärksten Zeitfenster (analytisch) bzw. verkettete Fahrzeuge aus OR-Tools. Die App zeigt, welche Grenze bindet. Personalkosten = Fahrer × Jahreslohn × (1 + Arbeitgeberbeiträge). Sie werden **separat angezeigt** und nicht zu den Kettenkosten addiert, weil der CST-Stundensatz der Fahrzeuge den Fahrer schon enthält.

### 4.11 Vergleichsbanner (v1.1)

Für Strasse, Hub ohne Hauptlauf und Hub mit Hauptlauf-Preis $P$:

$$c_{Hub+P} = c_{Hub} + P, \qquad \Delta = c_{Kette} - c_{Strasse}, \qquad \Delta\% = \frac{\Delta}{c_{Strasse}}$$

jeweils pro EUP, pro Tag und pro Jahr (× Betriebstage), dazu Fahrer, Fahrzeuge, CO₂e und Durchlaufzeit. Break-even ist $P = \text{Margin}$.

### 4.12 Destinationen (v1.1)

Ausgewählte Kunden (OSM-IDs) filtern die Lieferungen. Ein Klick auf der Karte wird dem nächsten Kunden innerhalb von 40 m zugeordnet. Für die Auswahl plant OR-Tools wie in 4.9 ab dem gewählten DH. Mit dem Schalter „Nur ausgewählte Destinationen rechnen“ läuft das **ganze** Modell (Kosten, Hub-Wahl, $\text{Margin}$) nur mit der Auswahl.

---

## 5. Durchgerechnetes Beispiel

Standardwerte, KH Härkingen, DH Kreis 4 – Lagerstrasse (automatisch gewählt), 87 Kunden, 52,8 EUP/Tag.

**Strasse, Versender A, Frühfenster (21 Händler, 21 EUP):**

| Schritt | Rechnung | Ergebnis |
|---|---|---|
| Anfahrt | 53,7 km Luftlinie × 1,25 | $d$ = 67,1 km, 1,12 h |
| Abfahrt | Nachtfahrverbot bis 05:00 | ab 05:00, an 06:07 |
| Nutzbare Zeit | 07:00 − 06:07 | $U$ = 0,88 h |
| Tourlänge im Gebiet | $0{,}75 \cdot \sqrt{21 \cdot 2{,}88} \cdot 1{,}3$ | $L$ = 7,6 km (0,5 h) |
| Servicezeit | 21 × 10 min + Entladen 7,35 t | $S$ ≈ 4,1 h |
| Touren | $m_{cap}$ = ⌈21/15⌉ = 2, $m_{win}$ = ⌈(0,5 + 4,1)/0,88⌉ = 6 | **m = 6** – das Zeitfenster bindet, nicht die Ladung |
| Verrechnete Anfahrten | max(21/(15·0,8) = 1,75; Zeitanteil 5,24) | $m_L$ = 5,24 |
| Kosten | | 3'308 CHF/Tag → 158 CHF/EUP |

Hier sieht man den Kern des Cases: Wegen des Nachtfahrverbots kommt der LKW erst um 06:07 an und braucht sechs fast leere Fahrten.

**Hub, gebündelt, Frühfenster (21 Stopps, 21 EUP):** Der E-Lieferwagen startet um 05:00 direkt im Gebiet ($d$ = 0,3 km). Hier bindet das **Gewicht** (9 Touren statt 7 nach Volumen), 5 Fahrzeuge, 757 CHF/Tag.

**Gesamtergebnis:**

| Kette | Position | CHF/EUP |
|---|---|---|
| Strasse | Fahrzeug: Fahrt & Stunden | 131,52 |
| | Treibstoffkorrektur Diesel | 10,52 |
| | **Total** | **142,04** |
| Hub ohne Hauptlauf | Letzte Meile | 36,86 |
| | Umschlag am Hub (2 Schritte) | 11,39 |
| | Off-Hours-Zuschlag Hub-Personal | 0,80 |
| | Hubfläche | 6,06 |
| | **Total** | **55,10** |
| | **$\text{Margin}$ = 142,04 − 55,10** | **86,94** |

Lesart: Bis zu **CHF 86.94 pro Palette** darf der Funicular kosten, dann ist die Kette gleich teuer wie der LKW. Wie robust dieser Wert ist, zeigt Kapitel 7.

---

## 6. Wie die Regler der Web-App funktionieren

### 6.0 Sidebar: wenige Regler live, alles andere voreingestellt

Die Sidebar zeigt nur die wichtigsten Annahmen, mit kurzen Namen in vier Abschnitten:

| Abschnitt | Regler | Variable | Wirkung |
|---|---|---|---|
| 📦 Nachfrage | Paletten je Laden | `eup_grocer` | Paletten pro Tag und Lebensmittelladen |
| | Paletten je Restaurant | `eup_restaurant` | Paletten pro Tag und Restaurant |
| | Gemeinsam beliefern | `bundling` | beide Grosshändler auf denselben Touren ab Hub |
| 🚐 Letzte Meile | Fahrzeug | `lm_vehicle` | Fahrzeug ab Distributionshub |
| | Tourstart ab | `ops_start` | frühester Ladebeginn am Hub (nur CST); greift erst, wenn die Ware am Hub ist (Startwerte: ab 05:00) |
| | Zeit pro Stopp | `stop_time_min` | Parkieren, Übergabe, Unterschrift ab Hub (nur CST; LKW: `road_stop_time_min`) |
| | Umschlagzeit | `handling_min_per_eup` | Personalzeit pro Palette und Umschlag |
| 🚇 Hub & Hauptlauf | Hub-Abstand zum KH | `ring_min`, `ring_max` | ein Bereichsregler für den Ring, in dem der Hub gewählt wird |
| | Hauptlauf-Preis | `main_haul` | Preis des Funiculars für den Vergleichsbanner |
| 💰 Zahlungsbereitschaft | A · / B · Zeitfenster-Aufpreis | `wtp_A_window_price`, `wtp_B_window_price` | angenommener Anteil der Preisreferenz für ein 2-Stunden-Fenster |
| | A · / B · Zeitfenster-Akzeptanz | `wtp_A_window_acceptance`, `wtp_B_window_acceptance` | Anteil des Versandvolumens, für den der Versender den Aufpreis akzeptiert |

**Alle anderen Annahmen** haben ihren Startwert in [`config/variables.json`](config/variables.json) (nach Gruppen geordnet, mit Konsolidierungs- und Distributionshub unter `auswahl`). Beim Start prüft die App jeden Wert gegen `cst/params.py` (Bereich, Optionen); unbekannte Schlüssel und CST-Datenwerte werden abgelehnt, denn die kommen aus dem Excel. Änderbar sind sie live über den unauffälligen Schalter **„⚙️ Alle Annahmen“** ganz unten in der Sidebar. Dort liegen auch Hub-Auswahl, die festen CST-Werte und **„↺ Alles auf Startwerte“**. Werte, die dort geändert wurden, bleiben erhalten, wenn man das Menü wieder schliesst. Der Schalter „Ganzes Modell nur mit dieser Auswahl rechnen“ ist in den Tab 📍 Destinationen gewandert.

Startwerte dauerhaft ändern: Wert in `config/variables.json` anpassen und die App neu laden.

### 6.1 Woher die Regler kommen

Kein Regler ist von Hand in `app.py` gebaut. Jede Variable ist **einmal** in `cst/params.py` als `Param` registriert:

```python
Param("eup_restaurant", "Paletten pro Stopp – Restaurant", "Szenario & Nachfrage", 0.4,
      "EUP/Tag", 0.1, 2.0, 0.05, "Annahme",
      "Restaurants erhalten Rollcontainer: 2 Rollcontainer = 1 EUP-Äquivalent (CST).")
#      key       Beschriftung                     Gruppe                  Standard
#      Einheit   min  max  Schritt Quelle  Begründung (Tooltip)
```

Die Sidebar geht alle Gruppen durch und baut für jeden **einstellbaren** Parameter das passende Element:

| `kind` | Element | Beispiel |
|---|---|---|
| `slider` | Schieberegler (ganzzahlig, wenn min/max/Schritt/Standard ganz sind) | Teilnahme Restaurants |
| `toggle` | Schalter | Bündelung im Hub |
| `select` | Auswahlliste | Fahrzeug letzte Meile |
| `multiselect` | Mehrfachauswahl (im Tab „Touren“) | Fahrzeugtypen ab Hub |

Jedes Element zeigt im Tooltip (ⓘ) die **Quelle** (🟦/⚖️/🟩/🟨) und die **Begründung**. Weicht ein Wert vom Standard ab, steht darunter „↳ Standard: … (Quelle)“.

### 6.2 Feste CST-Werte

Werte, die direkt im CST-Excel stehen (Fahrzeugkostensätze, Lohn, Betriebstage, Off-Hours-Zuschlag, Emissionsfaktoren usw.), sind **keine Regler** (`cst/static_params.py`). Sie stehen schreibgeschützt in der Sidebar unter **„📌 Feste CST-Werte (Datenpaket)“** mit Blatt und Zelle. Gruppen, die nur feste Werte haben, verschwinden aus der Sidebar. Werte mit einer CST-*Spanne* (Umschlagkosten, Miete) bleiben Regler, aber nur innerhalb der Spanne (0–100 %).

### 6.3 Was bei einer Reglerbewegung passiert

Streamlit führt bei **jeder** Änderung das ganze Skript `app.py` von oben nach unten neu aus:

1. Jeder Regler speichert seinen Wert in `st.session_state["p_<key>"]`. Daraus und aus den festen CST-Werten entsteht das Dictionary `p`.
2. `build_shipments(p)` erzeugt die Lieferungen neu (ggf. gefiltert auf die Destinationen-Auswahl).
3. `evaluate_candidates` rechnet alle 10 DH-Kandidaten; der günstigste im Ring wird gewählt (oder der manuell gewählte).
4. `evaluate` rechnet Strasse und Hub-Kette → $\text{Margin}$, Kennzahlen, Vergleichsbanner.
5. Alle Tabs werden mit den neuen Zahlen gezeichnet, inklusive Tornado und Heatmap (die das Modell intern viele Male mit veränderten Werten rechnen).

Weil das analytische Modell nur aus Formeln besteht, dauert das Bruchteile einer Sekunde – die Jury sieht die Wirkung sofort (Handbuch: „Die Jury ändert eine Annahme und sieht die Wirkung“).

**Ausnahme OR-Tools:** Die echte Tourenplanung ist rechenintensiv. Sie startet erst mit dem Button **„▶ Touren optimieren“** (bzw. „▶ Route für Auswahl berechnen“) und wird danach bei Reglerbewegungen neu gerechnet. Ergebnisse werden **zwischengespeichert** (`st.cache_data`): Gleiche Eingaben liefern sofort das gespeicherte Ergebnis. Der Regler „Solver-Zeitbudget“ legt fest, wie lange der Solver suchen darf.

### 6.4 Bedienelemente ausserhalb der Gruppen

| Element | Ort | Wirkung |
|---|---|---|
| ↺ Alles auf Startwerte | ⚙️ Alle Annahmen | Setzt alle Regler auf die Werte aus `config/variables.json`. |
| Konsolidierungshub | ⚙️ Alle Annahmen | Startpunkt beider Ketten. |
| Distributionshub | ⚙️ Alle Annahmen | „automatisch“ = günstigster im Ring, sonst fester Kandidat. |
| Hauptlauf-Preis | Sidebar | Nur für den Banner: Preis des Funiculars pro EUP. |
| Ganzes Modell nur mit dieser Auswahl rechnen | Tab „📍 Destinationen“ | Ganzes Modell nur mit der Auswahl. |
| Fahrzeugtypen ab Hub, Solver-Zeitbudget | Tab „Touren“ | Erlaubte Fahrzeugtypen und Rechenzeit für OR-Tools. |
| k übernehmen | Tab „Touren“, Kalibrierung | Setzt den Regler $k$ auf den aus OR-Tools geschätzten Wert. |
| Karte, Alle/Keine, Liste | Tab „📍 Destinationen“ | Kunden an-/abwählen; leere Auswahl = alle Kunden. |

### 6.5 Welche Anzeige reagiert worauf

| Anzeige | reagiert auf |
|---|---|
| Kennzahlen oben, Vergleichsbanner | alle Regler, KH/DH, Hauptlauf-Preis, Destinationen-Schalter |
| Tab Kosten | alle Regler |
| Tab Hub-Standort & Karte | alle Regler (jeder Kandidat wird neu bewertet), Ring |
| Tab Touren | erst nach Button; danach alle Regler, Flotte, Zeitbudget |
| Tab Sensitivität | alle Regler (Tornado ±20 % um den aktuellen Wert) |
| Tab Betriebskonzept | alle Regler |
| Tab Annahmen | zeigt jeden Parameter mit aktuellem Wert, Standard, Quelle |
| Tab Destinationen | Auswahl; Route erst nach Button |

---

## 7. Bekannte Schwächen und offene Punkte

Ergebnis einer Prüfung der Rechnung im Standardszenario. ΔX = Änderung von $\text{Margin}$ (86,94), wenn man die Annahme anders setzt.

| # | Punkt | ΔX | Einordnung |
|---|---|---|---|
| 1 | **Anteilige Anfahrt der Strasse nach Zeit im Fenster.** Kreis 4 bezahlt im Frühfenster fast die ganze Autobahnfahrt (5,24 von 6 Fahrten), obwohl der LKW nur ≈ 3,5 von 15 EUP geladen hat. Nur nach Ladeanteil gerechnet sinkt die Strasse auf 88,84 CHF/EUP. Ganz ohne Teilung (Schalter aus) steigt sie auf 175,17. | −53 / +33 | Grösster Hebel des Modells; nicht im Tornado. Im Pitch als Bandbreite zeigen. |
| 2 | **Strassendistanz.** Modell 67 km; real über die A1 ≈ 60 km (Umwegfaktor ≈ 1,12); CST-Referenz 50 km. | −15 | Regel 3: Distanz begründen. |
| 3 | **Umschlag am KH.** Das Handbuch-Diagramm zeigt +1 Umschlag am KH und +1 am DH; Regel 5 macht das Entladen des CST-Behälters zu einem eigenen Schritt. Streng gelesen 3 Schritte statt 2. | −6 | Mentorenfrage (Stefan Burlet). Schalter existiert. |
| 4 | **Fahrer vs. Kosten.** Die Hub-Kette verrechnet 23,8 Fahrzeugstunden/Tag (≈ 2,6 Schichten), das Fahrtenlimit verlangt aber 11 Fahrer. Die Fahrerzahl fliesst nicht in die Kosten. 500 Fahrten/Jahr ≈ 2 Touren/Tag ist für Stadttouren von ≈ 1,1 h sehr restriktiv. Der Lohn ist der Lager-Median, kein Fahrerlohn. | nicht beziffert | Bedeutung des Limits klären; ggf. als Untergrenze in die Kosten. |
| 5 | **Kleinere Effekte:** Hub-Anfahrt zum Schwerpunkt (0,32 km) statt Ø Distanz zu den Kunden (0,68 km): −1,8. Fläche zählt Fahrzeuge über alle Fenster (10) statt gleichzeitig (5): +2,2. Strasse wählt nicht je Fenster das günstigere Fahrzeug: −1,6. | ≈ 0 | Heben sich ungefähr auf. |
| 6 | **Banner bei Hauptlauf-Preis 0:** zeigt „Hub ohne Hauptlauf … günstiger −61 %“. Das ist $\text{Margin}$, keine Ersparnis. | – | Darstellung; Preis einsetzen oder als Spielraum erklären. |
| 7 | **Funicular-Anbindung:** Jeder DH gilt als ans Funicular angeschlossen; ein Strassentransfer von einer CST-Station ist nicht modelliert. | – | Bei Stadtrand-Hubs prüfen. |
| 8 | **Emissionsfaktor LKW 18 t** ist ein Platzhalter. | – | mobitool-Wert eintragen. |

| 9 | **Pausen in OR-Tools:** Die Tourenoptimierung (Tab „Touren“) begrenzt nur die Schichtdauer, Pausen plant sie nicht ein. Die analytische Rechnung (X) enthält die Pausen. | klein | Bei Touren über 5,5 h die OR-Tools-Pläne manuell prüfen. |
| 10 | **Hub-Personal ab 02:30 am KH:** Nachtarbeit nach ArG: Bewilligungspflicht prüfen (Art. 17 ArG), 10 % Zeitzuschlag bei regelmässiger Nachtarbeit (Art. 17b ArG), medizinische Untersuchung nur bei belastender Tätigkeit (Art. 45 ArGV 1). Kosten über den Off-Hours-Zuschlag nur pauschal. | – | Im Betriebskonzept erwähnen. |

**Robuste Aussage für den Pitch:** $\text{Margin}$ liegt je nach Annahme zur Anfahrtsteilung etwa zwischen **35 CHF/EUP** (LKW gut geteilt, kurze Strecke) und **120 CHF/EUP** (LKW fährt nur für Kreis 4). Der Standardwert 87 liegt am oberen Ende.

---

## 8. Glossar

| Begriff | Bedeutung |
|---|---|
| **EUP** | Euro-Palette (1200 × 800 mm), Bezugseinheit aller Kosten (Regel 1). 2 Rollcontainer = 1 EUP. |
| **KH** | Konsolidierungshub: Startpunkt beider Ketten (z. B. Härkingen). |
| **DH** | Distributionshub in der Stadt, Startpunkt der letzten Meile. |
| **Hauptlauf** | Strecke KH → DH mit dem Freight Funicular. Kosten unbekannt = $X$. |
| **$\text{Margin}$** | Maximal zulässige Hauptlaufkosten pro EUP. |
| **Letzte Meile** | Touren vom DH zu den Kunden. |
| **Continuum Approximation** | Schätzung von Tourlängen mit Formeln statt einzelner Routen (Daganzo). |
| **CVRPTW** | Capacitated Vehicle Routing Problem with Time Windows, gelöst mit OR-Tools. |
| **Off-Hours** | Stunden vor 07:00 und nach 22:00 mit Zuschlag. |
| **Vollkosten / Marktpreise** | Kostenbasis: CST-Kostensätze vs. Preislisten inkl. Marge (Regel 6). |
| **Bündelung** | Beide Versender beliefern dieselbe Adresse auf einer Tour als ein Stopp. |
