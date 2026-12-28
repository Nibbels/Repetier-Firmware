# Solo X44 · Welche Arbeit liegt wirklich vor der Timer1-Rückkehr?

**Bei möglichen Wiederholungen für Z und E genügt jetzt eine erste Extruderauswahl ab Takt 1.369.** Das gilt für die 10.196 Phasen und die sonstigen Voraussetzungen der [Kapazitätsrechnung](solo_tx_capacity.md). Die dort offenen zehn Phasen selbst bei ausbleibendem COMPA sind geklärt.

[solo_tx_prefix.py](solo_tx_prefix.py) wiederholt die vorherige Rechnung mit denselben drei Eingaben und aktiven Assertions. Für einen Rückweg mit genau j Auswahlen vor RETI liegen alle j noch im alten Timer1. [Die Rechnung für den aktiven Eintrag](solo_tx_slots.md) hat dafür bereits eigene Obergrenzen. Ab 0xe7a8 liegt die erste solche Auswahl spätestens nach 201 eigenen Takten. Die bisher genutzte Gesamtreihe erlaubte hier bis zu 619, weil sie weitere Verläufe zusammenfasst.

Der [Prüfer](solo_tx_chain.py) nimmt für jede der ersten j Auswahlen das Minimum beider Grenzen und der eigenen Rückkehrzeit abzüglich der fünf RETI-Takte. Er kontrolliert die Reihenfolge und behält ab RETI den bisherigen Vordergrund samt neuer Timer1-Aufrufe. Für Pfade ohne frühe Rückkehr bleibt die ursprüngliche Reihe in Kraft. Jeder Fall wird mit Zustandsrechnung und 210 Reihenfolgen geprüft. Alle verbleibenden Phasen müssen bereits vorher offen gewesen sein.

| Voraussetzungen wie bisher | Paare vorher | Jetzt | Davon DMS | Jetzt bei 6.200 Phasen |
|---|---:|---:|---:|---:|
| [Breite Rechnung](solo_tx_print.md) | 868 | 845 | 114 | 572 |
| Fortgesetzte Vordergrundarbeit | 659 | 641 | 114 | 409 |
| [Kapazitätsrechnung](solo_tx_capacity.md) mit Z und E | 97 | 80 | 16 | 45 |
| Nur E-Aufschub | 45 | 40 | 4 | 30 |
| Kein Aufschub | 10 | 10 | 0 | 7 |

## Früheste zugelassene Auswahl von Timer0-COMPA

Bezugszeit ist die TX-Auswahl. In den letzten drei Zeilen der ersten Tabelle genügt je eine der folgenden Grenzen. TX mit 74 Takten setzt den [freien Marker](solo_tx_marker.md) voraus. Die Gegenprobe verschiebt die Grenze um genau einen Takt nach vorn.

| Aufschub | TX bis 84 | Gegenprobe, offene Phasen | TX bis 74 | Gegenprobe, offene Phasen |
|---|---:|---:|---:|---:|
| Z und E | 1.369 | 284 | 1.359 | 244 |
| Nur E | 1.145 | 520 | 1.135 | 480 |
| Keiner | 1.090 | 300 | 1.080 | 260 |

In den ersten zwei Gegenproben bleibt jeweils 0x2d216 mit 0xe438 offen, in der letzten 0xe7f6 mit 0xe438. Das sind Grenzen der Abschätzung. Die tatsächliche erste Auswahl muss gesondert begründet werden. Die anderen 6.188 Timerphasen, frühere Rückstände und spätere Empfangsfolgen bleiben außerhalb dieses Ergebnisses. `releaseProof=False`.
