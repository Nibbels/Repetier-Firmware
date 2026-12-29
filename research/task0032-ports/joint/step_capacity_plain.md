# X44 · E-Kapazität ohne Advance

**Sieben Primärschritte je E-Grundbuchung reichen bei passender
Richtung und Rest null auch für einen ECMP-Doppelschritt**, wenn
jeder produktive Slot eine der [Achsenstellen](step_capacity_flow.md)
enthält. Dann ist der vorherige Auftrag vor der nächsten E-Prüfung
und vor der Schuldprüfung am Linienende abgearbeitet. Das schließt
den [E-Aufschub](step_capacity.md) auch bei gleichzeitig fälligem
Z-Schritt aus. Die Z-Prüfung selbst bleibt erforderlich.

## Zwei konkrete Folgen

Der [Prüfer](step_capacity_plain.py) übernimmt aus den beiden
[G1-Geometrien](../solo_e_reserve.md) nur die quantisierten Schritte,
hier mit ausgeschaltetem Advance. Anfangs sind offener Saldo und
Vorhalt null. Die erste E-Buchung ist positiv und erzeugt keinen
ECMP-Übertrag, etwa bei Rest null und Verhältnis kleiner eins. Die
Anfangsrichtung ist beliebig, die Restwartezeit beträgt höchstens
40 Timer0-Ticks. Jede spätere positive Buchung darf einen Zusatz
enthalten. Die Tabelle gibt die kleinsten Differenzen zwischen der
geleisteten Timer1-Arbeit und der benötigten Arbeit an.

| Folge | Grundbuchungen | Linien mit E | Vor nächster E-Stelle | Am Linienende |
|---|---:|---:|---:|---:|
| mixed | 734 | 240 | 425 | 547 |
| short | 896 | 256 | 952 | 1.504 |

Die erste Buchung der gemischten Folge hat acht Slots bis zur zweiten.
Mit X als einziger nomineller Raumachse liefert das 577 + 7 × 957 +
120 = 7.396 Takte. Der erste Puls braucht selbst nach einem
Richtungswechsel höchstens 6.971 Takte in dieser Rechnung. Mit einem
Zusatz schon an dieser ersten Buchung wären es 10.102. Dafür reicht
die erste Differenz nicht. Nach einem Puls stimmen die Richtung und
der Restwert null für die nächste gleichgerichtete Buchung, solange
der Besitzer die Uhr nicht zurücksetzt. Eine E-freie Zwischenlinie
ändert daran nichts.

Die Rechnung gilt für den ununterbrochenen aktiven Queue-Pfad in
Arduino #2995 bei I = 36, mit den [Timer0-Bedingungen](../solo_auto_cooldown.md),
den geprüften Interruptquellen, gültigen Objekten, erhaltener
Registerbelegung und intakter Bilanz. Es gibt keine Sperre, Störung,
Überfahrt, Sonderfahrt, Pause, Stoppbremsung, Direktübernahme oder
weitere Buchungsquelle. Alle erfolgreichen Slots einer E-Linie
behalten ihre aktive E-Achse und die [Bresenham-Reihenfolge](../solo_e_reserve.md).
Jede betrachtete Linie beginnt mit leerem Saldo. Für die beiden Folgen
ergibt sich das jeweils schon vor dem Ende der Vorgängerlinie. Die
X-Zeile verwendet zusätzlich den [geprüften X-Pfad](../solo_e_density.md)
ohne nominelles Y oder Z. Korrekturen dürfen Zeit verbrauchen.

## Wie viel Arbeit spätestens zum nächsten Puls führt

Wir zählen nur Befehle von Timer1 in den produktiven Aufrufen, ab
dem Beginn des Speicherns bei `0x2d450`. Für die nächste versuchte
Buchung zählt der Anfang des betreffenden Aufrufs ebenfalls. Ein
vollständiger Aufruf enthält RETI mit fünf Takten. Vektoreintritt,
Vordergrund, andere Interrupts und zusätzliche Timer1-Aufrufe ohne
Slotfortschritt zählen zunächst null. Die echte Uhr kann während
dieser Arbeit beliebig weiterlaufen. Die Ergebnisse sind daher
**keine Fristen für die verstrichene Zeit**.

Ohne Advance muss der Saldo vor jeder zugelassenen E-Buchung null
sein. Danach stehen ein oder zwei Schritte derselben Richtung aus.
Der erste aktiviert nötigenfalls COMPA (A). Die zweite Addition bei
`0x2d4f0` liegt noch unter derselben Sperre, sodass der Timer bereits
aktiv ist. A darf auch bei nur einem Schritt die Richtung wechseln.
Solange dieser Auftrag offen ist, hat ein anstehender A an jeder
Pflichtöffnung im Timer1 Vorrang. Timer1 sperrt seinen eigenen
Wiedereintritt. Eine vor der Unterbrechung genutzte Öffnung zählt
nur einmal. Das anschließende Intervall beginnt mit dem nach RETI
wiederaufgenommenen Befehl.

| Timer1-Pfad | Bis zur ersten Öffnung ab Speicherung höchstens J | Spätere Abstände höchstens G | Rest des Buchungsslots mindestens, einfach / doppelt | Innere Slots mindestens | Letzter Slot bis `0x2d99e` mindestens |
|---|---:|---:|---:|---:|---:|
| X | 278 | 695 | 577 / 657 | 957 | 672 |
| Achsenstelle | 985 | 812 | 521 / 601 | 901 | 616 |
| Nur Dekrement | 985 | 812 | 387 / 467 | 767 | 482 |

Der Graph verbindet RETI mit dem Beginn des nächsten betrachteten
Aufrufs. Im Teilgraphen der gesperrten Zustände gibt es keinen Zyklus.
Die längsten Wege liefern J und G. Nach der ersten Öffnung darf bis
zum Prüfziel keine weitere E-Grundbuchung vorkommen. Für die kürzesten
Wege zum Slotende zählt ein Zusatz erst ab dem zweiten Speichern,
plus mindestens 69 Takte vom ersten bis zum zweiten Speichern.

Die Rechnung verwendet die [verknüpften Vergleichswege](../solo_booking.md).
Das Flag erscheint spätestens einen Timer0-Tick nach der Gleichheit.
Zu jeder Flagfrist kommen vier Takte Unsicherheit. Ist A nach dem
vorigen Puls noch aktiv, ist das nächste Flag spätestens nach
P = 38 × 64 + 4 = 2.436 fällig. Beim Einschalten sind es bis zur
Probe höchstens 56 Takte, bei Rest null bis zum Flag zusätzlich
höchstens 3 × 64 + 9 + 4. Die neun Takte decken das Freigeben eines
beibehaltenen Ziels. P deckt beide Fälle.

Bei altem Rest bis 40 benötigt ein neu gesetztes Ziel ab der Probe
höchstens D = 42 × 64 + 4 = 2.692 Takte. Ein altes Ziel mit Abstand
null oder eins kann dagegen erhalten bleiben. Bis zur Bedienung
dieses ersten Vergleichs genügen höchstens
`max(J, 56 + 2 × 64 + 9 + 4 + G)` Takte. A zieht dann den gesamten
Rest ab und setzt den Vergleich erneut. Bis zum nächsten Flag kommen
höchstens D hinzu. Für einen Richtungswechsel wird die bisherige
Flagfrist F durch `max(J, F + G) + D` ersetzt. Für einen zweiten Puls
gilt derselbe Ausdruck mit P. Der A-Körper kostet auf dieser Uhr null.

## Abstände innerhalb einer Linie

Die Buchungen liegen bei `floor(jN/e)` für N Primärschritte und e
absolute E-Grundbuchungen, beginnend bei j = 0. Bei n Slots Abstand
zählen der Rest des Buchungsslots, n − 1 innere Slots und mindestens
120 Takte bis zur dritten Pflichtöffnung bei `0xe7a8`. Liegt die Summe
streng über der letzten Flagfrist, ist der letzte A spätestens dort
bedient, bevor der E-Test bei `0x2d216` beginnt. Für die letzte Buchung
zählen bis zum Linienende n Slots einschließlich des Buchungsslots.
Bei n ≥ 2 zählen sein Rest, n − 2 innere Slots und der letzte Slot bis
zur Pflichtöffnung bei `0x2d99e`, noch vor `0x2dc0c`.

Für einen [ersten wartenden TX](ready_age.md) genau bei `0x2d216` ohne
vorherigen A im selben Timer1 gilt eine weitere Spalte. Bis dorthin
zählen mindestens 261 eigene Takte und drei konkurrierende Dienste
mit je mindestens 66. Alle A vor dem letzten Puls müssen dabei schon
vor den drei Konkurrenten gelaufen sein. Denn der Zuschlag von 198 ist
kleiner als die letzte angesetzte Flagwartezeit von mindestens 2.436.
Wird die Grenze mit Zuschlag überschritten, erzwingt bereits die eigene
Arbeit die vorherigen A-Auswahlen. Für das letzte Flag zählt nun auch
die Dauer der drei Dienste. Ein wartender A hätte vor TX gewonnen.

| Vor der Buchung an einer Achsenstelle | Gebuchte Pulse | Letzte Flagfrist | Slots bis nächster E-Stelle | Beim ersten TX | Bis Linienende |
|---|---:|---:|---:|---:|---:|
| Passende Richtung, Rest null | 1 | 2.436 | 3 | 3 | 4 |
| Passende Richtung, Rest null | 2 | 5.684 | 7 | 7 | 7 |
| Wechsel, Rest null | 1 | 5.940 | 7 | 7 | 8 |
| Wechsel, Rest null | 2 | 9.188 | 11 | 11 | 11 |
| Passende Richtung, Rest bis 40 | 1 | 3.701 | 5 | 5 | 5 |
| Passende Richtung, Rest bis 40 | 2 | 6.949 | 8 | 8 | 9 |
| Beliebige Richtung, Rest bis 40 | 1 | 7.205 | 9 | 8 | 9 |
| Beliebige Richtung, Rest bis 40 | 2 | 10.453 | 12 | 12 | 13 |

Beispielsweise verbleiben bei einer Doppelbuchung und sieben Slots
bis zum Ende mindestens 601 + 5 × 901 + 616 = 5.722 Takte. Damit
bleiben bei passender Richtung und Rest null noch 38 Takte eigener
Arbeit. Ohne Achsenstelle braucht dieselbe Rechnung acht Slots bis
zur nächsten Buchung und neun bis zum Linienende.

Die [Gegenproben](step_capacity_plain_test.py) prüfen alle 64
Teilerphasen, beide Vorzeichen, Ein- und Doppelschritte, Wartewerte
0, 36 und 40, alte und neue Ziele, die Schwellen samt Vorgänger und
die Buchungsfolge bis 128 Slots. Der Bildlauf verändert außerdem acht
Operanden einzeln. Im Verzeichnis `research/task0032-ports` mit den
[Referenzeingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B joint/step_capacity_plain.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_capacity_plain_test
```

Dieser Teilbefund ersetzt weder die UART-Prüfung der übrigen Wege noch
die reale Abnahme der Maschine. `releaseProof=False`.
