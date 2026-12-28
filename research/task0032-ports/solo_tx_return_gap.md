# Solo X44 · Zweiter autonomer COMPA nach der Rückkehr

**Bei einmalig verzögertem zweitem Byte genügen im breiten Fall 1.958 zusätzliche Takte, bei fortgesetzter Fahrt 1.647.** Bei 16 MHz sind das 122,375 und 102,9375 µs zusätzlich. Die Aussage gilt bis zur ersten Empfangslücke unter den folgenden Bedingungen. Der Sender garantiert eine solche Pause innerhalb eines Pakets bisher nicht.

## Gemeinsame Zeit bis zur ersten möglichen Auswahl

Der [Prüfer](solo_tx_return_gap.py) beginnt mit den verbleibenden Paaren der [Stoppprüfung](solo_tx_fg_stop.md). Ohne die folgende Verfeinerung reproduziert er die [bisherigen Grenzen](solo_tx_joint_gap.md) von 2.372 und 1.841 Takten sowie 2.362 und 1.831 bei freiem TX-Marker. Er trennt weiterhin reguläre Fortsetzung und möglichen Timer1-Eintritt vor der Veröffentlichung eines Fehlers.

Zeit null ist die Auswahl von TX im alten Timer1. Bis zum Ende von TX vergehen mindestens 61 Takte. Sei L die tatsächliche Arbeit des alten Timer1 zwischen TX-RETI und der ersten möglichen weiteren Auswahl. Der erste autonome COMPA kann frühestens bei 61 + L ausgewählt werden, der zweite bei 2.531 + L, wenn zwischen beiden mindestens 2.470 Takte liegen.

Ist dieselbe Obergrenze P für L in jedem Zeitwert der betrachteten Folge enthalten, ist t − P eine Obergrenze für die Zeit ohne diesen Abschnitt. Ein zweiter COMPA kommt in der [Zustandsrechnung und Ereignisaufzählung](solo_tx_second_byte.py) daher erst bei t − P ≥ 2.531 in Betracht. Das setzt keine tatsächliche Mindestdauer P voraus. Für UDR0, RX-RETI, COMPB und Überlauf zählt weiter die volle Zeit t.

- An den [direkten Rückwegen](solo_tx_fg_terminal.md) mit CLI ohne weitere Auswahl bis RETI steckt der gesamte [Rückkehrwert](solo_tx_timer_state.md) in allen folgenden Zeitwerten. Bei 0xe7f6 sind das 505 Takte.
- Ab [0xe7a8](solo_tx_retry.md) mit genau einer Öffnung bei 0x2d216 ist P = 175. Unter den 104 Zwischenzuständen ohne weitere Auswahl ist das I-Bit nur beim NOP bei 0x2d214 nach SEI bei 0x2d212 gesetzt. Dort ist noch kein Dienst möglich. Der erste Zeitwert enthält 175 Takte, alle weiteren enthalten 561 = 175 + 386.
- Bei einer zusätzlichen Öffnung bei 0xe7ba bleibt die Rechnung mit 563 Takten unverändert. Auch solange der alte Timer1 selbst weiterläuft, gilt die unverschobene Rechnung.

## Geltungsbereich und Gegenprobe

Es gelten die [Bedingungen für das zweite Byte](solo_tx_second_byte.md) einschließlich laufender Queue, regulärer Timer1-Eintritte, beider Heizkanäle, ADC und E mit I = 36. Der volle autonome Abstand bleibt auch für den zweiten Dienst erhalten. Eine erneute Freigabe und ein verkürzter alter Rest sind ausgeschlossen. Die 10.196 gemeinsamen Phasen erlauben erste Flags für COMPB und Überlauf frühestens bei Takt 1.532. Die fortgesetzte Fahrt setzt regulären ADC-Vorlauf und zweiten Widerruf voraus.

Ohne älteren Rückstand endet das erste Byte während TX. Das zweite endet ab Takt 640 + s, alle weiteren frühestens jeweils 640 Takte später. Nach n gelesenen Bytes muss t + 33 strikt kleiner als (n + 2) × 640 + s sein. Sobald t + 82 strikt unter (n + 1) × 640 + s liegt, ist die erste Empfangslücke erreicht. Die Folge muss vor Takt 4.096 und innerhalb von sieben Auswahlen enden. Bei s = 0 bleiben deshalb unter diesen zusätzlichen Betriebsbedingungen andere Zahlen offen als bei der Prüfung bis Takt 2.560.

| s in Takten | Breit | Breit mit freiem Marker | Fortgesetzte Fahrt | Fahrt mit freiem Marker |
|---:|---:|---:|---:|---:|
| 0 | 468 | 433 | 344 | 317 |
| 320 | 135 | 119 | 64 | 59 |
| 640 | 73 | 66 | 29 | 27 |
| 1.280 | 23 | 17 | 9 | 9 |
| 1.600 | 7 | 3 | 1 | 1 |
| 1.920 | 2 | 1 | 0 | 0 |
| Kleinste vollständig bestandene Zusatzzeit im Prüfer | 1.958 | 1.948 | 1.647 | 1.637 |

Bei jeweils einem Takt weniger bleibt im breiten Fall 0xe7f6 mit 0xe438 in 13 bzw. drei Phasen offen. Bei fortgesetzter Fahrt bleibt 0xec24 mit 0xe438 in 104 bzw. 94 Phasen offen. Der Prüfer wertet beide Seiten jeder Grenze noch einmal für die gesamte Ausgangsmenge aus. Offene Phasen bezeichnen unentschiedene Zeitgrenzen. Daraus folgt kein beobachteter Byteverlust. Spätere Empfangsfolgen, Ringbelegung und weitere Fehlereintritte bleiben offen. `releaseProof=False`.

Mit aktiven Assertions und denselben Eingaben wie die Stoppprüfung ausführen.

```sh
python3 -B solo_tx_return_gap.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```
