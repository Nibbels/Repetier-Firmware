# X44 · Empfang vor der Rückkehr zur Heizfreigabe

**Bei der direkten Übernahme eines Queue-Eintrags endet RX an
`0xec26 × 0xe438` auf allen 10.196 gemeinsamen Phasen innerhalb
von 568 Takten.** Es bleiben 72 Takte bis zum frühesten weiteren
Byteende. Das gilt bei TX bis 84 am [Z-Test mit begrenzter
Differenz](zqueue_entry.md). Für die allgemeine direkte Übernahme
einschließlich der Prüfung des Endschalters sind es 629 Takte.
Das Ergebnis gilt auch für `0xec24` und für jeden anderen bisher
betrachteten Vordergrund an diesen beiden Timer1-Stellen.

Der [Prüfer](zqueue_rx.py) verwendet die [gemeinsamen Bedingungen](progress.md)
auf Arduino #2995, insbesondere den leeren RX-Eingang bei TX-Auswahl,
das erste Byteende während TX, mindestens 640 Takte zwischen den
Byteenden und die autonome E-Uhr. Die zusätzliche Vorgeschichte der
[Rechnung am Schritt](step_any.md) wird hier nicht benötigt.
Am erreichten Test gilt QueueTaskId null, die Queue ist belegt und
[Bit 7 frei](faultflags.md). Der alte Timer1 gibt an sieben Stellen
Interrupts frei, bevor er überhaupt zum Vordergrund zurückkehren
kann. Damit gilt die Rechnung unabhängig von der Dauer der dortigen
Heizfreigabe, auch beim späteren TX. Bei tatsächlichem Warten über
`0xecda` bleibt die bisherige Rechnung erforderlich.

## Gemeinsame Phasen

In diesen Phasen können COMPB (B) und Überlauf (O) erst ab 1.532
gewinnen. Vor RX darf daher nur COMPA (A) laufen. Die zweite Öffnung
liegt nach höchstens 171 eigenen Takten. Mit den [Kosten einschließlich
Eintritt](timer.md) sind es `84 + 171 + 231 + 82 = 568` bis zum Ende
von RX. Beim allgemeineren [Übernahmeweg](../solo_tx_slots.md) steht
hier 232 statt 171.

## Alle 16.384 Timer0-Phasen

Die beiden Suchverfahren prüfen jede Phase über die [vier PWM-Lagen](../solo_tx_grid.md)
und alle 210 Reihenfolgen gegen die Präfixsuche. Die Tabelle gilt bei
TX bis 84. Die vorletzte Spalte verwendet die vollen warmen
[B-Kosten](pwmprice.md). Die letzte Spalte nennt die früheste
hinreichende A-Auswahl ab TX für alle Phasen mit diesen Kosten.

| Übernahme | TX-Stelle | Ende RX1 in gemeinsamen Phasen | Lesung RX1 ohne Synchronisierung in B | Phasen bei voller B-Dauer | Alle ab A |
|---|---|---:|---:|---:|---:|
| Übernahme auch nach Endschaltertest | `0xec24` | 628 | 1.272 | 14.136 | 1.153 |
| Übernahme auch nach Endschaltertest | `0xec26` | 629 | 1.273 | 14.132 | 1.154 |
| Begrenzte Differenz oder direkter Zieltest | `0xec24` | 567 | 1.211 | 14.444 | 1.092 |
| Begrenzte Differenz oder direkter Zieltest | `0xec26` | 568 | 1.212 | 14.440 | 1.093 |

**Ohne Timer3-Synchronisierung im B vor RX1 sind alle 16.384 Phasen
auch bei beliebig frühem A abgedeckt.** Dafür reicht beispielsweise
bei TX-Auswahl ein freies TOV3 und TCNT3 höchstens 65.529 bei normal
laufendem Timer3 mit Teiler 256 und ohne fremde Eingriffe.

* Unter den sieben Öffnungen passen drei RX und je ein A, B und O.
  Selbst mit allen Einzelmaxima bleibt das Ende unter 1.920. Kein
  zweites A oder B kann bis dahin folgen. O und B können in dieser
  Zeit nur in der ersten PWM-Lage gemeinsam eintreffen.
* Vor der ersten RX-Auswahl ist B spätestens bei
  `84 + 234 + 231 + max(728 + 85, 837) = 1.386` beendet, selbst
  mit voller Synchronisierung. Unter der genannten Timer3-Bedingung
  kommt der nächste Überlauf frühestens bei `1 + 6 × 256 = 1.537`.
* Mit den kürzeren B-Zeiten ist RX1 spätestens bei
  `84 + 231 + max(236 + 582 + 85, 234 + 691) + 33 = 1.273`
  gelesen. Das liegt unter der strikten Grenze 1.280. Für die
  engeren Pfade sind es 61 Takte weniger. Bis zum Ende von RX3
  genügen sogar mit voller B-Zeit
  `84 + 243 + 231 + max(728 + 85, 837) + 3 × 82 = 1.641`.
  Damit sind auch die zweite Lesefrist und die erste Lücke gesichert.

Die [Gegenproben](zqueue_rx_test.py) prüfen die A-Grenzen, ein früheres
RETI, den Überlauf, beide TX-Preise und die strikte Grenze 1.280.
Nur die beiden Timer1-Stellen werden auf alle Phasen erweitert.
Eine vollständige reale Empfangsfolge bleibt offen. `releaseProof=False`.
