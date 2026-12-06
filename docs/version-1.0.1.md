# CST Letzte Meile · Kostenmodell v1.0.1

Interne Auswertung für START Hack Zürich 2026. Nachfrage, Standorte und übrige Kostensätze folgen der [Theorie zu Version 1.0.0](version-1.0.0.md). Die Arbeitsmappe wird zur Laufzeit geladen.

## Lieferfähigkeit und Preisdeckel

Für einen Tourblock mit Lieferfenster $[a,b]$ gilt $t_{an}=t_{ab}+d/v_{Linie}$ und $U=b-t_{an}$. Die lokale Distanz $L=k\sqrt{nA}\,f_{Stadt}$ wird anteilig auf die Stopps verteilt. Damit muss auch der Stopp mit der längsten Servicezeit in das Fenster passen:

$$
t_{min}=\frac{L}{n\,v_{Stadt}}+t_{Stopp}+
         \frac{\max_i W_i}{1000}\,t_{Entladen/t}.
$$

Ist $U<t_{min}$ oder das Fenster bei Ankunft bereits geschlossen, plant und bepreist der Rechner für diesen Block keine Touren. Bei schweren Direktfahrzeugen wird derselbe Block mit Diesel-Lieferwagen geprüft. Für lieferfähige Blöcke bleibt die Tourenzahl das Maximum aus Kapazitäts- und Zeitminimum:

$$
m=\max\left(\left\lceil \max\left(E/Q_{EUP},W/Q_{kg}\right)\right\rceil,
             \left\lceil(L/v_{Stadt}+S)/U\right\rceil\right).
$$

$\text{Margin}=c_{Strasse}-c_{Hub}$ wird bei zwei lieferfähigen Ketten ausgewiesen. Fehlt ein lieferfähiger Block, erscheint im Vergleich «nicht lieferfähig». In der Sensitivität fehlen Werte für unbedienbare Varianten. Die untere Stauprobe im Tornado nutzt den abgesenkten Faktor bis zur Untergrenze 1,0.

## Gemeinsame Zeitachse

Die gesamte modellierte Tagesmenge steht für beide Ketten zum selben Zeitpunkt $t_{KH}$ am Konsolidierungshub bereit. Standard ist **02:30 Uhr** als verstellbare, konservative Annahme für den Frühbetrieb: Mit Bündelungswartezeit und Beladen fährt der LKW genau zum Ende des Nachtfahrverbots um 05:00 Uhr ab. Die Strasse wartet vor dem Beladen auf Bündelung, im Standard **2 h**. Der LKW wird pro Tour **30 min** beladen:

$$
t_{ab,Strasse}=\max(t_{KH}+t_{Warten,Strasse}+t_{Laden,Strasse},\ a-d/v_{Linie},\ t_{Nachtende}).
$$

Die Nachtfahrgrenze gilt für schwere Fahrzeuge. Wartezeit wirkt über die tatsächliche Abfahrt auf Fensterrestzeit, Tourenzahl und Off-Hours-Anteile. Im Standard begrenzt das Nachtfahrverbot die Abfahrt; kürzere Wartezeiten ändern dort nichts, längere verschieben Abfahrt und Kosten (2,5 h: Abfahrt 05:30, 13 statt 6 frühe Touren, Margin 160,81). Eine Wartegebühr am KH ist im Modell nicht angesetzt.

Für CST dauert das Beladen am KH modelliert **1 min je EUP**. Bis zur Förderung vergeht im Mittel ein halber Funicular-Takt aus der Arbeitsmappe, im Standard **1 s**. Die Hauptlaufzeit bleibt Strecke geteilt durch Fördergeschwindigkeit. Am DH folgen zwei Schritte zu je **1 min je EUP** für Entladen und Bereitstellen, **30 min** Puffer und **15 min** Beladen des Fahrzeugs. Beladen ist frühestens ab Betriebsbeginn am DH (**05:00 Uhr**) und nach Freigabe der Ware möglich:

$$
\begin{aligned}
t_{an,Funicular}&=t_{KH}+t_{Laden,KH}+\tfrac12 t_{Takt}+L_{Hauptlauf}/v_{Funicular},\\
t_{bereit,DH}&=t_{an,Funicular}+s\,t_{Umschlag}+t_{Puffer},\\
t_{ab,LM}&=\max\big(\max(t_{bereit,DH},t_{Betriebsbeginn})+t_{Laden,LM},
                       \ a-d/v_{Linie},\ t_{Nachtende}\big).
\end{aligned}
$$

Bereitstellung am KH und Margin (Härkingen → Lagerstrasse, sonst Standard, CHF/EUP):

| $t_{KH}$ | Abfahrt frühe Strassengruppe | Margin |
|---|---:|---:|
| 02:30 (Standard) | 05:00 | 89,88 |
| 02:45 | 05:15 | 111,21 |
| 03:00 | 05:30 | 160,81 |

Die Annahme verschiebt Margin stark. Sie ist deshalb im Tornado enthalten (±20 %: 02:00 bis 03:00).

Die Durchlaufzeit misst in beiden Ketten von der Bereitstellung am KH bis zur modellierten Zustellung. Pro Block wird die mittlere Zustellzeit aus der tatsächlichen Gebietsankunft, dem durchschnittlichen Versatz bei mehreren Umläufen und der Hälfte der lokalen Fahrt- und Servicezeit pro Tour geschätzt. Die Blöcke werden nach EUP gewichtet. Im Standard ergeben sich **5,616 h Strasse** und **5,567 h CST**. Das Modell setzt einen auch nachts verfügbaren Hauptlauf und eine gleichmässige Lastverteilung im Tourblock voraus.

## Getrennte DH-Umschläge

| Vorgang | Einheit | Standard im Vollkostenfall |
|---|---|---:|
| CST-Behälter entladen | CHF/Behälter | 2,55 |
| Kommissionieren und letzte Meile beladen | CHF/EUP | 5,275 |

Der Behältersatz ist eine **Annahme** zu Blatt 4 B28. Er deckt Personal und Umschlaggerät ab. Die Mittelpunkte der beiden Spannen in Blatt 4 ergeben je EUP zusammen 2,55 CHF. Der Rechner multipliziert mit der Kapazität je Behälter aus Blatt 5 und rundet den Standardsatz auf Rappen. Das ergibt bei der Kapazität von 1 EUP je Behälter den oben gezeigten Satz. Der einstellbare Wert gilt auch in der Marktsicht, solange ein spezifisches Marktangebot für die Behälterentladung fehlt.

Für Kommissionierung und Beladung gilt die bisherige interpolierte Kostenspanne je EUP ohne Miete, mit der bisherigen Lohnskalierung. In der Marktsicht gilt der Palettenbewegungssatz aus Blatt 4 B24. Bei $E$ EUP pro Tag, $Q_{CST}$ EUP je Behälter und $s\ge 2$ DH-Schritten gilt:

$$
C_{Umschlag,DH}=\left(\frac{E}{Q_{CST}}\,u_{Behälter}
                       +E\,(s-1)\,u_{Palette}\right)(1+\kappa z_{kühl}).
$$

Dabei ist $\kappa$ der Kühlanteil und $z_{kühl}$ der Kühlaufschlag. Der Rechner verwendet Vollbehälter-Äquivalente $E/Q_{CST}$. Zwei DH-Schritte bleiben auch bei einem gespeicherten alten Wert von eins Pflicht. Weitere DH-Schritte nutzen den Palettensatz. Der Off-Hours-Zuschlag berücksichtigt weiterhin die Frühmenge und den Personalanteil jedes Satzes. Beim Entladen stammt der Personalanteil aus dem Verhältnis von Personal- zu Personal- plus Gerätekosten der Standardherleitung. Das optionale Beladen am KH hat eine eigene Kostenzeile. Die KH-Ladezeit geht unabhängig von dieser Option in die Zeitachse ein.

## Vergleich der Auditfälle

Härkingen → Lagerstrasse, Kreis 4. In jeder Zeile gilt der Standard der jeweiligen Version mit der aufgeführten Einzeländerung. Beträge in CHF/EUP.

| Szenario | Margin v1.0.0 | Margin v1.0.1 |
|---|---:|---:|
| Standard | 86,94 | 89,88 |
| Nur Morgen und Tag | 49,19 | 52,13 |
| Frühfenster bis 07:30 | 72,25 | 75,68 |
| Strassenwartezeit 0 h | 86,94 | 89,88 |
| Strassenwartezeit 2,5 h | 86,94 | 160,81 |
| DH-Puffer 4 h | 86,94 | Hub nicht lieferfähig |
| Staufaktor 1,65 | 459,50 | Strasse nicht lieferfähig |
| Frühfenster endet 06:00, Betriebsbeginn 06:15 | 76,58 | Beide Ketten nicht lieferfähig |
| Ohne Dieselkorrektur | 76,41 | 79,36 |
| Ohne Off-Hours-Zuschlag | 74,49 | 77,44 |
| Marktbasis | 90,90 | 95,70 |
| KH-Beladung zu Kosten der CST-Kette addieren | 80,84 | 83,78 |
| E-18-t direkt | 80,42 | 83,36 |
| E-18-t direkt, Staufaktor 2 mit Diesel-Fallback-Prüfung | 142,72 | Strasse nicht lieferfähig |
| Dedizierte Strassenfahrten | 120,07 | 123,01 |
| Ohne Hub-Bündelung | 81,05 | 83,99 |
| Gepoolte Direkt-Baseline mit gleichem Volumen | 73,26 | 76,20 |
| Ein DH-Schritt eingegeben | 93,03 | 89,88 (zwei Pflichtschritte) |

Im Standard bleiben die Strassenkosten bei **142,04 CHF/EUP**. Die frühe Strassengruppe fährt wie in v1.0.0 um 05:00 Uhr ab und braucht sechs Touren. Die Hub-Kosten sinken mit dem eigenen Behältersatz von **55,10** auf **52,16 CHF/EUP**. Bei Staufaktor 1,65 fahren LKW und Ersatz-Van im Standard um 05:00 Uhr ab und erreichen das Quartier gegen 06:51 Uhr. Bis 07:00 bleiben 9,2 min, ein Stopp braucht 13,2 min. Ohne Bündelungswartezeit kann der Van schon um 03:09 Uhr abfahren und das Fenster bedienen (Margin 134,00).
