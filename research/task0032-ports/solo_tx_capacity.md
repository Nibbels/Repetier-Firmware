# Solo X44 · Aufschub eines Schritts bei laufender Queue

**Darf der alte Timer1 wegen fehlender E-Kapazität warten, genügt in der geprüften Klasse ein erster Timer0-COMPA frühestens bei Takt 1.145 ab TX-Auswahl.** Das deckt alle 10.196 betrachteten Timerphasen ab. Bei einer zusätzlichen Z-Wiederholung genügt diese Schranke nicht.

Der [Prüfer](solo_tx_capacity.py) wiederholt [solo_tx_handoff.py](solo_tx_handoff.md) und beginnt seine eigene Rechnung bei den 659 Paaren der [warmen Vordergrundrechnung](solo_tx_print.md). Die drei Eingaben und die aktiven Assertions bleiben gleich. Es gelten weiterhin nominell 640 Takte je Byte, kein älterer Empfangsrückstand, die erste Folge bis zur Empfangslücke, die geprüften Schrittbedingungen, I = 36, keine E-Neufreigabe im Vordergrund sowie die ersten Flags von COMPB und Überlauf frühestens bei Takt 1.532.

Hinzu kommen die Bedingungen der [warmen Heizfreigabe](solo_tx_heater.md), die normale freie Queue-Übernahme ohne Warten auf CMP nach dem Aufwärmen, eine erfolgreiche Motorfreigabe und eine weiter belegte Queue bei der Rückgabe. An den sechs [untersuchten Timerenden](solo_tx_slots.md) ist die Z-Korrektur beim betreffenden Vergleich ausgeglichen. Der Prüfer übernimmt weder den kurzen TOP noch die Voraussetzung zweier freier Vergleichstests oder den Abstand von 521 Takten. Die feinere Kopplung der Rückgabe mit der nächsten Aktivierung bleibt in dieser Rechnung ebenfalls ungenutzt.

## Wenn der erste Extruderdienst sofort möglich ist

| Im alten Timer1 zugelassen | Offen bei 10.196 Phasen | Davon DMS | Offen bei 6.200 Phasen | Davon DMS |
|---|---:|---:|---:|---:|
| Z-Wiederholung und Aufschub wegen E | 97 | 20 | 45 | 7 |
| Nur Aufschub wegen E | 45 | 4 | 30 | 4 |
| Beides ausgeschlossen | 10 | 0 | 7 | 0 |

Die 35 zusätzlichen Paare durch den Aufschub wegen E verteilen sich auf 0xe7a6, 0xe7a8 und 0x2d216. Diese Zählung verwendet den TX-Höchstwert von 84 Takten.

## Wann die erste A-Auswahl genügt

Die Zeitangabe ist jeweils eine untere Grenze für die **Auswahl** des Extruderdienstes, bezogen auf die Auswahl des verschachtelten TX. Ein schon wartendes A ist darin nicht enthalten. Die verkürzte TX-Zeit setzt den [freien Resync-Marker](solo_tx_marker.md) voraus.

| Erlaubter Aufschub | TX höchstens | Erste A-Auswahl frühestens | Offene Paare | Offene Phasen |
|---|---:|---:|---:|---:|
| E | 84 | 1.145 | 0 | 0 |
| E | 84 | 1.144 | 1 | 520 |
| E | 74 | 1.135 | 0 | 0 |
| E | 74 | 1.134 | 1 | 480 |
| Z und E | 84 | 2.531 | 1 | 10 |
| Z und E | 74 | 2.467 | 0 | 0 |
| Z und E | 74 | 2.466 | 1 | 1 |

Bei den beiden E-Gegenproben ist das offene Paar 0x2d216 mit 0xe438. Bei Z und E ist es 0xe7a8 mit 0xe438. Beide betreffen die Fortsetzung der Heizfreigabe. Die zehn offenen Phasen mit 84 Takten für TX bestehen auch ohne einen konkurrierenden A-Dienst vor der letzten erlaubten RX-Auswahl.

Die Tabellen zeigen hinreichende Bedingungen und die Fälle, in denen diese Abschätzung nicht ausreicht. Ob der Extruderdienst bei einem realen Aufschub so lange ausbleibt, muss aus der tatsächlichen Lage des vorausgegangenen COMPA und der nächsten Freigabe folgen. Eine allgemeine Empfangsgarantie, ein beobachteter Byteverlust oder eine Freigabe des Druckers folgt daraus nicht. `releaseProof=False`.
