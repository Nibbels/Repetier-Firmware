# N58 nach M105 · Restzahl und erste Phase gemeinsam

**A kann bei g ≥ 67 mit bis zu 18 Enden am Reglereintritt
weiterrechnen.** 6.697 eigene Reglertakte und ein früherer
abgeschlossener Queue-X-Aufruf ab 680 reichen bis zur TX-Auswahl
im produktiven X-Weg für höchstens zwei verbleibende Enden.
Beim Prüfwert F = 6.704 bleiben sieben Takte Reserve. Die frühere
Forderung nach höchstens 16 Enden bei beliebiger Phase bis 640
ist dafür entbehrlich.

Das ist eine bedingte Rechnung auf [RF2000-X44 Solo #3006 und
#1442](x_pair.md#abschluss-auf-f37aed6b) bei 16 MHz.
Die [Pilotmessung von A](x_prior.md#eingänge-und-abgrenzung)
mit vier Enden und F = 6.704 stammt aus einer anderen Lage.
Die [sechs Konturen von A](https://github.com/Nibbels/Repetier-Firmware/blob/9c8d6ca408d46b053f197be6ea998badfef38fbd/research/task0032-ports/parallel/a/reloc_arms.md)
enthalten unter 6.180 E-Freigaben 24 mit offenem Z. Bei vier
davon war RX oder TX beteiligt. Keine der 60 TX-Auswahlen im
jeweils selben Timer1 nach E-Freigabe lag vor 0x2c07a.
Eine Fahrt mit dem hier berechneten Grenzeintritt bleibt offen.

## Gleiches Fenster, zwei Zeitnullen

Es gelten [Cs gesunde N58-Folge](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/credit_bound.md)
und [Kreditregel](https://github.com/Nibbels/Repetier-Firmware/blob/6572c9a95fcb93bba5cb89c29f26a87e9952becd/research/task0032-ports/parallel/c/credit_reg.md).
V1, fünf offene Pakete, 640 CPU-Takte je Zeichen. Freiwillige
Pause vor N58 erlaubt, danach keine zusätzlichen Hostpausen oder
Wiederholungen. Platz für die erste ACK-Veröffentlichung, alle
relevanten RX erfolgreich und vollständig bedient wie dort verlangt.

1. Ab letztem Ende N58 bezeichnet t die erste TX-Auswahl für ok 58.
   Die erneute Prüfung von C auf beiden Archiven ergibt 1.900 Takte
   bis zur Kopfveröffentlichung. Das letzte RX von N58 ist darin
   enthalten. Auf der durchgehenden Folge gilt
   `t ≥ 1900 + d + 82 × floor((t−1)/640)`. d bezeichnet zusätzliche
   belegte CPU-Takte vor t. Ohne d folgt t ≥ 2.146.
2. R ist der Reglereintritt. g bezeichnet sicher abgelaufene
   Zeichenzeiten hinter dem vollständigen LF58 bis R. Bei 84
   veröffentlichten Folgebytes und höchstens 15 im Ring sowie
   zwei in der Hardware reichen g = 67. Die tatsächliche Länge
   und Restbelegung muss C für denselben Zeitpunkt liefern.
   Sei w eine zusätzlich gesicherte Drahtverzögerung nach Schreiben
   des ersten ACK-Bytes bis R. Ein parallel zur Übertragung
   arbeitender Timer1 belegt für sich keine solche Verzögerung.
3. Ab R ist L die Obergrenze für das letzte Ende N63. Auf der
   lückenlosen Folge ergibt sich aus 95 Zeichen N59 bis N63,
   42 Takten bis zum UDR-Schreiben und sieben ACK-Zeichen
   `L = (88−g) × 640 − t − 42 − w`. Bei später bindendem
   Kredit reicht stattdessen `(68−g) × 640` nach C. Das Maximum
   beider und null berücksichtigt beide Fälle.
4. s ist die TX-Auswahl vor 0x2c07a im produktiven X-Schritt,
   der nach R die erste Heiz-CLI unterbricht. Es gelten
   [alle Schnittbedingungen](x_required.md), insbesondere leere
   Empfangshardware und vollständig geleistete B- und RX-Arbeit.
   F zählt die reine Arbeit des Reglers bis zur CLI. W enthält
   ausschließlich zusätzliche, bereits beendete Arbeit zwischen
   R und s. Der aktuelle Timer1, RX und die B-Grundkosten werden
   separat bezahlt. Kein Takt darf in d, w oder W doppelt zählen.

## Weshalb 18 mit 640 zu pessimistisch wäre

Bei g = 67 und d = w = 0 liegt L bei 11.252. Alle Kredite bis N63
sind vor R verfügbar. Bei n positiven Restenden ab R ist die erste
Phase daher höchstens `min(640, L − (n−1) × 640)`. Für n = 18
bleiben genau 372 als Obergrenze. 18 mit 640 läge 268 Takte zu spät.

Der [Prüfer](credit_x.py) bildet für jede mögliche Restzahl die
[umgekehrte B-Rasterrechnung](x_required.md) mit diesem eigenen
Phasenmaximum. Die ungünstigste X-Aktivierung über Vorhalt kostet
mindestens 901. Für n = 18 müssen vor s mindestens 16 der Enden
bezahlt sein, damit höchstens zwei übrig bleiben. Das engste
Glied mit erst 15 beendeten RX ergibt

`F + W + 901 + 15 × 82 + 2 × 232 ≥ 372 + 15 × 640 = 9972`.

Die übrigen RX-Zahlen und Rastergrenzen sind mitgeprüft.
Für n = 17 und Phase 640 reichen 7.087, bei 16 reichen 6.529.
Daraus folgt das gemeinsame Maximum F + W ≥ **7.377**.
Hat ein früherer Timer1 die [Queue-X-Flanke](x_prior.md)
vollständig durchlaufen, gilt W ≥ 680. Für F = 6.704 erzwingt
P0 ≤ 5.693 unter den dortigen CTC-Bedingungen die erste frühere
Auswahl. Für F = 6.697 genügt P0 ≤ 5.686. Der Typ des Aufrufs
braucht jeweils einen eigenen Nachweis.

| g mindestens | L ab R | Höchstens n | F + W für höchstens zwei nach s | Für höchstens eins | Für keines |
|---:|---:|---:|---:|---:|---:|
| 65 | 12.532 | 20 | 8.493 | 9.051 | 9.377 |
| 66 | 11.892 | 19 | 7.935 | 8.493 | 9.051 |
| 67 | 11.252 | 18 | 7.377 | 7.935 | 8.493 |
| 68 | 10.612 | 17 | 6.819 | 7.377 | 7.935 |
| 69 | 9.972 | 16 | 6.261 | 6.819 | 7.377 |
| 70 | 9.332 | 15 | 5.935 | 6.261 | 6.819 |

Bei g = 67, F = 6.704 und fehlendem früherem X sind alternativ
folgende Untergrenzen für höchstens zwei Enden hinreichend.
Die letzte und vorletzte Spalte werden getrennt geprüft.

| Sonstige Arbeit W ab R | d vor ACK-Auswahl bei w = 0 | w ab UDR-Schreiben bei d = 0 |
|---|---:|---:|
| Keine angesetzt | 673 | 755 |
| Ein regulärer Timer1 ab 285 | 415 | 470 |
| Dazu ein früheres A ab 121 | 267 | 267 |
| Zwei reguläre Timer1 ab zusammen 570 | 103 | 103 |
| Ein Queue-X ab 680 | 0 | 0 |

## Anwendung und Gegenprobe

Es fehlt noch die Lage der Freigabe für N64. Ist ihr benötigtes
LF59 am Ende des gewählten TX nicht geschrieben, genügt der
[Vorrang von RX](next_ack.md) bis zur ersten Lücke. Andernfalls
muss der früheste nächste Abschluss berücksichtigt werden.
Der zweite oder dritte Rahmen nach einer Lücke benötigt eigene
Fristen. Die obige Tabelle belegt weder die Länge der Statusausgabe
in einer konkreten Fahrt noch lückenlosen Dauerempfang.

Die [Tests](credit_x_test.py) prüfen alle Tabellenübergänge
in Vorwärtsrichtung. Ein Abzug von acht Takten beim Beispiel
F = 6.704 und W = 680 lässt die Ungleichung mit drei Enden
offen. Die Reserve von sieben aus der Gleichung ist keine
pauschale Toleranz für zusätzliche Drahtpausen.

## Wiederholung

C_DIR ist research/task0032-ports auf
`6572c9a95fcb93bba5cb89c29f26a87e9952becd`.
Archive mit den gezeigten Dateinamen und OUT mit absoluten Pfaden.
Ausgangspunkt für D sind [Paarlauf](x_pair.md#abschluss-auf-f37aed6b)
und [Vorgeschichte](x_prior.md#frühere-timer1-aufrufe-auf-f37aed6b).

```sh
set -e
(cd "$C_DIR" && python3 -B -m parallel.c.credit_bound "$ZIP/3006.zip" "$ZIP/1442.zip") > "$OUT/credit_bound.txt"
python3 -B -m parallel.d.x_prior 3006 "$SOURCE" "$OUT/3006.json" "$ZIP/3006.zip" "$ZIP/1442.zip" > "$OUT/prior.json"
python3 -B -m parallel.d.credit_x "$OUT/credit_bound.txt" "$OUT/3006.json" "$OUT/prior.json"
python3 -B -m unittest parallel.d.credit_x_test
```

D hat Cs Prüfer auf beiden Bauarchiven ausgeführt.
SHA-256 der sortierten Ergebniszeile mit LF
`791f269d5693204eb49de99a77a977d39c1f588263c94ff4fb0114a7abb0f987`.
