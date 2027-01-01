# Reines E ohne ECMP · Richtungswechsel und Zulassung

**Für eine beliebig lange Folge reiner E-Zeilen ab ausgeglichenem
Start gilt unter den folgenden Bedingungen |p| = |q| ≤ 4.** Die
Folge darf die Richtung beliebig oft wechseln. Ein bereits gehaltenes
Ende kann mit der Gegenrichtung verrechnet werden. Der Satz begrenzt
den Nettosaldo. Er garantiert keine getrennte Ausführung jedes
Rückzugs und keinen Bewegungsabschluss ohne weiteren Vergleich.

**Nur Diagnose.** Die [gebundenen Archive](revised.py) enthalten
RF2000-X44 `28e1858993da11ef2d3a5470f8c3ee63fc26de21` aus Arduino
#3001 und Native #1437. Beide Workflows sind fehlgeschlagen,
bei Arduino die Hostprüfung `refill-arrival`, bei Native der Vergleich.
Die Einzelprüfung ersetzt keinen der beiden Läufe.

Advance aktiv, 280 E-Schritte/mm, I = 36,
16 MHz. Der [geänderte Pfad](https://github.com/Nibbels/Repetier-Firmware/blob/28e1858993da11ef2d3a5470f8c3ee63fc26de21/Repetier/StepExecutor.cpp#L1011-L1024)
lässt bei reiner E-Bewegung den ECMP-Rest unangetastet, auch bei
positivem Saldo und maximalem Faktor. Der Vorhalt ist null.

Es gelten die [Betriebsbedingungen](capacity.md) für intakte
Uhren, Besitzer und Objekte. Jedes nächste produktive Timer1-Ereignis
muss die neue Periode ab dem vorigen Anker vollständig wahren,
einschließlich Zwischenterminen und Linienwechseln, mit höchstens
vier CPU-Takten Unsicherheit. Bei Neuaktivierung genügt auch die
volle Periode ab einem späteren Start. Die Selbstsperre von Timer1
und die Zulassung des fälligen COMPA an der ersten Pflichtöffnung
sind Voraussetzungen. Das Flag bleibt sichtbar. Keine weiteren
E-Aufträge anderer Art, keine Pause, Rücksetzung oder Störung.

## Untergrenze der geplanten Periode

Für E als einzige Achse und N ganzzahlige Primärschritte nimmt
der Planer als E-Weg N mal die gespeicherte Schrittweite. Die
Achsengrenze liegt höchstens bei dem auf binary32 gerundeten Wert
250.000 / (36 × 280). Der [Prüfer](revised_capacity.py) liest beide
Werte aus dem eingerichteten Programm. `prepareCheckedMove` kann die
Achsenteilung bei ganzzahligem Intervall unter 2.303 nicht auslassen.
Für alle 3.969 oberen Halbwörter von float(N) zwischen 1 und 2³¹
liegt die linke Seite der Übersprungbedingung selbst beim kleinsten
Weg der jeweiligen Klasse mindestens 76 Einheiten zu hoch.

Die positive bzw. negative ganzzahlige Schrittzahl wird betragsgleich
in binary32 umgerechnet. Damit kürzt sich float(N) im Produkt des
Wegs mit 16.000.000 / float(N). Selbst mit vier Abrundungsfaktoren
1 − 2⁻²³ für Weg, Quotient, Produkt und Achsenteilung bleiben über
2.303 Takte. Folglich gilt vMax ≤ ⌊16.000.000 / 2.303⌋ = 6.947
und die Periode ist mindestens **2.304 CPU-Takte**. Die weitere
Rechnung genügt auch bei direkt nachgewiesener Periodenuntergrenze.

## Bis zur nächsten Buchung

Wir betrachten den Saldo am Beginn des Dekrements bei `0x2d8e4`
nach einer E-Buchung. Bis zum Timer1-Anker bei `0x2d90c`
vergehen 32 eigene Takte, ab dem
nächsten produktiven Timer1-Ereignis bis zur ersten Pflichtöffnung
[mindestens 118](revised_credit.py). Das ergibt

* ab Dekrement bis zur nächsten Öffnung mindestens
  32 + 2.304 − 4 + 118 = **2.450** Takte,
* von einer Öffnung zur nächsten weitere mindestens 206 Takte
  für den Weg von `0x2d1f8` bis zur Grundbuchung bei `0x2d450`,
* nach der Zählerprobe eines Wartedienstes oder einer Richtungswahl
  bis zur Rückkehr aus COMPA mindestens 46 Takte.

Nach einer E-Flanke braucht das nächste Flag höchstens
38 × 64 + 4 = 2.436 Takte ab der zugehörigen Probe. Solange mindestens
zwei Schritte derselben Richtung offen bleiben, genügt daher nach
einem ersten Puls schon **jeder einzelne Buchungsabstand** für
mindestens einen weiteren Puls. Bei Neuanforderung können zunächst
Wartewert oder DIR fehlen.

1. Ab zwei offenen Schritten ist COMPA aktiv. Steht ein positiver
   Wartewert noch im Speicher, ist der beibehaltene Vergleich
   unmittelbar fällig. Bis zur nächsten Öffnung ist der Wartedienst
   beendet. Bei bereits abgezogenem Wartewert darf ein altes Ziel
   bis zu 42 × 64 + 4 = 2.692 Takte benötigen. Zwei Buchungsabstände
   reichen dann bis zur Auswahl ohne Wartewert.
2. Nach einem Wartedienst spätestens an einer Öffnung reicht bis
   zur folgenden Öffnung schon 46 + 206 + 2.450 = **2.702**.
   Spätestens an der zweiten Öffnung erfolgt somit auch im Fall
   eines Wartedienstes die Richtungswahl oder ein Puls. Nach DIR
   genügt mit derselben Rechnung eine weitere Öffnung bis zum Puls.
3. Sobald der Betrag von höchstens eins auf zwei wächst, sind
   folglich höchstens zwei zusätzliche Buchungen vor dem ersten
   Puls möglich. Danach kommt bei fortbestehendem Bedarf mindestens
   ein Puls je weiterer Buchung. Eine kleinere Zwischenbilanz
   beginnt den Fall neu. Die Gegenrichtung kann den Betrag ab
   zwei nur verringern.

Die [Zustandsprüfung](revised_capacity.py) zählt alle 13 Paare
aus Saldo und verbleibenden Buchungsabständen im vereinfachten
Modell. Sie lässt zusätzliche Bedienung bis auf null zu. Die
Paare sind eine Obermenge. Bei übernommener Schuld x **nach**
der ersten reinen E-Buchung genügt stattdessen der Bereich
min(−4, x−2) bis max(4, x+2), sofern dieser innerhalb der
Aufnahmegrenzen liegt. Die Probe erfasst x von −58 bis +54.
Das deckt zum Beispiel eine Übergabe mit q von −57 bis +53
vor der ersten Buchung und h = 0 ab. Die Ausführbarkeit der
Übergabe ist separat zu belegen.

## Grenzprobe und Zeitachse

Die Zulassung reserviert weiterhin zwei Schritte. Die vorbereitete
[Grenzprobe](capacity.md) übernimmt zunächst +16.384 bzw. −32.767.
Dort werden zwei Pulse benötigt, bis wieder eine Buchung gelingt.
Danach führt der erste neue Schritt auf +16.383 bzw. −32.766.
Ein weiterer Puls genügt dann zur erneuten Zulassung, weil reine
E-Schritte auch mit übertragsbereitem ECMP-Rest nur einfach buchen.
Die 112 bzw. 114 Takte vom Sperren bis zur Rückkehr, die 27 Takte
ab Eintritt bis zum Sperren und die 118 bis zur ersten Öffnung
ergeben wieder höchstens 44 aufeinanderfolgende Ablehnungen.
Mit passender DIR und gespeichertem Rest null sind es höchstens
22, nach vorigem Puls 20. Die Zustände am Rand sind künstlich.
Die reine Folge ab ausgeglichenem Start erreicht sie nicht.

## Diagnose mit beiden laufenden Timern

Der Prüfer plant `G1 E10 F1500` und `G1 E-10 F1500` je aus
logischem E null und mit zunächst entgegengesetztem DIR. Die
Achsrate 6.947 und Beschleunigung 1.680.000 ergeben die
[Nennzeit](capacity.md) **6.517.382** für 2.800 Grundschritte.
Nach der ersten Buchung fallen je weiterer Buchung mindestens
32 + 118 + 206 − 4 = 352 zusätzliche Takte an. Allein daraus
folgen mindestens **7.502.630** bis zur letzten Buchung. Die
Untergrenze der E-Uhr für 2.800 Pulse beträgt **7.165.377**,
denn zwischen zwei Pulsproben liegen bei I = 36 mindestens 40
Timer0-Zählerstände. Der zeitliche Überhang gegenüber der Nennzeit
widerspricht dem kleinen E-Saldo nicht.

Für die Zeitprobe laufen [Timer1 und COMPA](revised_mix.py)
gemeinsam mit Verschachtelung an den geöffneten Stellen. Zeitnull
ist der erste Timer1-Termin zur Aktivierung der vorbereiteten Queue.
Phase null, Timer0 mit Vorteiler 64. Keine weiteren Interruptquellen,
keine serielle Eingabe oder sonstige Vordergrundarbeit. Der
ECMP-Faktor ist 419.431 / 2²³. Vorwärts liegt der Rest eine Einheit
unter dem Übertrag, rückwärts bei null. Beide bleiben unverändert.

| Ziel E in mm | Letzte Buchung | Letzter Puls | Größter Betrag des Saldos |
|---|---:|---:|---:|
| +10 | 8.737.528 | 8.737.853 | 2 |
| −10 | 8.715.161 | 8.715.507 | 2 |

Beide Bilder ergeben dieselben Zeiten. Pro Fahrt stehen 2.800
Buchungen genau 2.800 gleichgerichteten Pulsen gegenüber, ohne
Kapazitätsaufschub. Saldo und Vorhalt enden bei null. Diese Zeiten
belegen die Abläufe im Zweiuhrmodell. Sie sind keine Höchstzeiten
für den Druck.

## Nachprüfung

Ab `research/task0032-ports`, Python 3.12 mit aktiven Assertions,
Quellbaum `28e18589` und die beiden gebundenen Diagnosearchive.

```sh
python3 -B -m parallel.b.revised_capacity "$W/source" "$W/3001.zip" "$W/1437.zip"
```

Der [separate Graphprüfer](revised_credit.py) liefert den
118-Takte-Nachweis. Die vorbereiteten Prüfungen der Richtungswahl
und Aufnahmegrenzen setzen die Dienste einzeln ein. Nur die beiden
Zeitproben simulieren auch den Lauf der Uhren zwischen den Diensten.
