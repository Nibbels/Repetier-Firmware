# Erste E-Freigabe und Folgeaufruf auf 1f6acee1

**Die ECMP-Zusatzbuchung kann den ersten COMPA auslösen.** Sie kann
zwischen den beiden Buchungen keinen eigenen Puls einschieben. Bei
Restwartezeit null muss der erste Dienst im betrachteten inneren
X-Schritt bereits vor der Auswahl von TX an `0xe802` beendet sein.
Für einen zweiten Dienst zählt die Zeit seit der ersten Auswahl.

Der [Prüfer](arm_current.py) benutzt den Arduino-Sketch und die
verknüpften Interruptpfade von RF2000-X44. Er vergleicht die
Befehlsbytes der Vektorgraphen einschließlich der sieben Sprünge
mit dem nativen ELF. Der spätere Linked-Schritt von Arduino #3002
ist fehlgeschlagen. Die Archive dienen hier ausschließlich
zur Diagnose. Das wache Modell rechnet ab Auswahl mit [acht
Takten für Eintritt und Sprung](../../joint/timer.md). Alle Werte
sind CPU-Takte. Die folgenden Grenzen gelten bis zur ersten Lücke
im anstehenden Empfang, bei intakten Uhren, Zeigern, Registern und
Stack. Timer1 sperrt sich selbst. Alle anderen Interrupts laufen
ohne Verschachtelung bis RETI. Ausgeschlossen sind Störungen, fremde
E-Aufträge, Rücksetzung, Pause, Bremsung und Direktfahrt.

## Was die zweite Buchung bewirkt

Zwischen der ersten Saldobuchung bei `0x2d450` und dem möglichen
zweiten Aufruf von `startTimer` bei `0x2d500` bleibt I auf allen
Graphwegen gelöscht. Der zweite Aufruf verlangt positive Extrusion,
X oder Y und eine fällige Zusatzbuchung. Bei erfolgreicher erster
Freigabe schreibt `0x2ee0c` das gesetzte Bit. Der zweite Test liest
TIMSK0 bei `0x2d4f8` neu. `0x2d4fc` lässt dann keinen erneuten Aufruf zu.

Aus Saldo null bei aktivem Advance, zunächst gesperrtem A und ohne
Entleerung kann die Richtung noch unpassend sein. Die Grundbuchung
auf +1 bleibt dann gehalten. Bei `0x2ed9a` bis `0x2ed9e` berechnet
die Routine Saldo + 1 und prüft auf mindestens drei. Bei +1 fragt
sie noch den Entleerungszustand ab und kehrt bei null zurück. Erst die
Zusatzbuchung auf +2 ermöglicht die Freigabe. Dann ist zunächst die Richtung
zu wechseln, sofern bis A nichts anderes gebucht wird. Ohne Zusatz
kann ein späterer Vorhalt die Freigabe auslösen. Für Rückzug und
stehendes Vorfördern entfällt der ECMP-Aufruf.

## Neue Messstellen und Grenzen

Für den [inneren X-Schritt](first_e_arm.md) gelten weiterhin der
produktive Pfad mit X-Flanke, laufender Linie und Folgeauftrag
D ≥ 3.000. Die X-Flanke liegt bei `0x2d5f8`. Gemessen werden die
kürzesten Eigenzeiten im konservativen Graphen mit 38.223 Zuständen,
ab Vektorziel ohne Eintritt. Die letzte Spalte beginnt beim IN.
Vergleichswerte auf c48c392c liefert die frühere Tabelle.

| Freigabe | Bis IN bei `0x2edac` | Bis Ende STS bei `0x2ee0c` | IN bis TX mindestens |
|---|---:|---:|---:|
| Grundbuchung | 449 | 458 | 337 |
| ECMP | 527 | 536 | 335 |
| Vorhalt | 520 | 529 | 235 |

Bis zum Ende der Freigabe kosten die Pfade ab IN 9, 27, 47 oder
50 Takte. Das lässt auch bei einem neuen Ziel von nur zwei Ticks
genug Zeit für Schreiben und Löschen des Flags. Alte Abstände null
und eins bleiben erhalten. Bei Rest null liegt das sichtbare Flag
spätestens 1 + 3 × 64 = 193 Takte nach Beginn des IN vor.
Auch die beiden Vorgängeröffnungen liegen mindestens 235 − 3 > 193
entfernt. Ein noch freigegebener A gewinnt vor TX.

Bei I = 36 ergibt die Neuberechnung der Dienste ab Auswahl bis RETI
höchstens 145 bei leerem A, 231 beim Puls, 85 beim Überlauf, 84
bei TX und 82 bei RX. UDR0 ist nach 33 gelesen. Bis zur nächsten
A-Auswahl genügen als **Mindestabstand** nach Warten, Schritt bzw.
Richtungswechsel 2.470, 2.544 und 2.744. Der Prüfer zählt die acht
Pulsschleifen und berechnet die Eigenzeiten bis zur TCNT0-Probe
erneut. Die nächste Auswahl setzt eine ungestörte autonome Folge
voraus. Bei einer erneuten Aktivierung wird die letzte Aktivierung
zugrunde gelegt.

## Empfang am aktiven Schritt

Zeitnull ist die TX-Auswahl an `0xe802`. C bezeichnet TCNT1 zu
diesem Zeitpunkt, Z die vorzeichenbehaftete Z-Zeitbasis. Für die
[CTC- und Korrekturbedingungen](../../joint/wait_activereturn.md)
mit vier Takten Unsicherheit gilt nach einem Schritt A ≥ 2.544 +
458 − 4 − C. Bei vorherigem Rest 36 oder 40 gibt es zwei Fälle.
Das alte Nahziel führt zum Wartedienst vor TX mit Abstand ab 2.470.
Beim ersetzten Ziel kommt das erste Flag frühestens 449 + 2 +
64 × (Rest + 1) − C − 4 nach TX.

Die alten Timer1-Rückwege ergeben im neuen Graphen ab CLI 501
Takte, bei freien Endtests 499 und mit künftiger Z-Frist 487.
Für die ersten drei Zeilen reicht die Timer1-Frist einen Takt
nach der letzten RX-Auswahl. Dafür genügen die jeweiligen Grenzen
für C und Z + C. Die letzte Zeile lässt einen sofortigen regulären
Folge-Timer1 bei weiterhin aktiver Linie zu. Bis zu seinen drei
ersten Öffnungen ergeben sich mit acht Eintrittstakten neu
202, 203 und 204. Den Unterschied zu 204, 205 und 206 in
[wait_activepath](../../joint/wait_activepath.py) erklären allein
die dort berechneten zehn Eintrittstakte. Der nächste Timer1 darf auch erst nach RX1
oder RX2 eintreten.

| G bis | Früher COMPB bis | C bis bei Rest 0 / 36 / 40 | Z + C bis | RX1 gelesen bis | Letzte RX-Auswahl / RETI | Streng ab x |
|---|---:|---|---:|---:|---|---:|
| 537 | keiner | 1.803 / 1.622 / 1.731 | 4.805 | 1.141 | 1.192 / 1.274 | 1 |
| 392 | 333 | 1.529 / 1.348 / 1.457 | 4.531 | 1.331 | 1.466 / 1.548 | 52 |
| 392 | 282 | 1.580 / 1.399 / 1.508 | 4.582 | 1.280 | 1.415 / 1.497 | 1 |
| 392 | keiner | 1.650 / 1.467 / 1.576 | frei | 1.212 | 1.347 / 1.429 | 1 |

Das erste Byte endet bei x ≥ 1 während TX ohne älteren Rückstand,
weitere frühestens im Abstand 640. Die erste Lesung muss vor
x + 1.280 erfolgen. Die erste Zeile braucht zwei RX-Dienste, alle
anderen bis zu drei. Ein früher COMPB kostet zusätzlich seinen
Preis und zwei Takte für den fortgesetzten Befehl. Überlauf und
alle weiteren COMPB bleiben bis einschließlich der letzten
Auswahl fern. G umfasst den gesperrten Heizweg ab `0xe438` bis
zur ersten sicheren Auswahl. Die weiteren benötigten Öffnungen
liegen jeweils höchstens zwei eigene Takte auseinander. **G und
die COMPB-Preise sind Voraussetzungen**. Ein Scheitern der
strengen Rechnung für x < 52 belegt keinen Verlust.

## Direkte Übernahme vor dem produktiven Schritt

Beim [stehenden Austritt](first_e.md) mit Saldo, Vorhalt und Rest
null setzt die Aktivierung weiterhin bei Eintritt null an. Das
Aufwärmen bucht kein E. An `0xec26` muss der reguläre Eintrag
bereits vorliegen. Bei Task null, freiem Sperrbit und aktivierter
Korrektur mit Z-Ziel null oder Rest innerhalb der Schwelle gelten die
[genauen Z-Bedingungen](../../joint/zqueue_entry.md). Erstmals
öffnet der Übernahmeweg bei `0x313f0`. Die sieben Zugänge kosten
169, 171, 173, 175, 178, 180 und 182 eigene Takte. Nach zusätzlichem
Endschaltertest und tatsächlicher Übernahme sind es 230, 232, 234,
236, 239, 241 und 243. Die neue Bewegung kann bis dahin keine
E-Freigabe einschieben.

Unter der zusätzlichen Annahme eines pünktlichen PWM-Rasters,
des [warmen Betriebs](../../joint/pwmprice.md) und COMPB bis
837 bzw. bis 728 bei gleichzeitig möglichem Überlauf reichen
für den direkten Weg alle 16.384 Phasen. Dann gilt mit höchstens
leerem A RX1 bis 1.272 und RX3-RETI bis 1.490. Die Heizsperre
folgt erst später. Die Preisannahmen sowie der gemeinsame
Druckverlauf mit diesen Zählern, E-Zuständen und Hostzeiten
sind gesondert nachzuweisen. Keine Hardwarefreigabe.

## Wiederholung

Ab `research/task0032-ports`, Python ≥ 3.11 mit aktiven Assertions,
NetworkX 3.4.2 und den [gebundenen Originalarchiven](current.py).

```sh
python3 -B -m parallel.d.arm_current "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.arm_current_test
```

SHA-256 der sortierten JSON-Zeile mit LF für Arduino #3002 und Native #1438
`34e1646e7c0c0ab68e8a344f13cb0485d4ef92b49da2e8865e7b0760ef18cab0`.
