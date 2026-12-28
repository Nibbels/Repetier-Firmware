# Solo X44 · Zweites Byte bei gemeinsamer Prüfung des Fehlerübergangs

**Mit den gemeinsamen Zuständen reichen im breiten Fall 2.372 zusätzliche Takte statt [2.777](solo_tx_second_byte.md).** Das entspricht 148,25 µs bei 16 MHz. Für die fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf bleiben 1.841 Takte ausreichend. Beide Ergebnisse sind hinreichende Bedingungen an die Ankunft des zweiten Bytes. Bei durchgehend 640 Takten pro Byte bleibt die allgemeine Prüfung offen.

## Welcher Ablauf zählt

Der [Prüfer](solo_tx_joint_gap.py) übernimmt die [Kürzung ohne E-Neufreigabe](solo_tx_fg_start.md) und trennt die [Fehlerübergänge](solo_tx_fg_terminal.md). Bei fortgesetzter regulärer Ausführung darf die Sperre keinen neuen Terminalwert schreiben. Bei einer solchen Veröffentlichung kann der nächste reguläre Timer1 nur vor der Sperre gewinnen. Die möglichen früheren Einstiege einschließlich positiver Restzeit bleiben erhalten. Die lange Sperre kann daher nicht beliebig mit einem nachfolgenden regulären Timer1 kombiniert werden. Abweichende Fehlereintritte gehören weiterhin nicht zu dieser Aussage.

Das erste Byte endet während TX ohne vorigen Rückstand und steht bei TX-RETI zur Verfügung. Zeit null ist die Auswahl von TX. Das zweite Byte endet ab Takt 640 + s, die weiteren folgen im Abstand von mindestens 640 Takten. Die [Zeitrechnung](solo_tx_second_byte.py) verlangt die erste Empfangslücke vor Takt 4.096 und verwirft alle Folgen, die noch eine achte Auswahl benötigen. Bei I = 36 gilt der volle autonome Abstand auch beim zweiten Dienst. Ein verkürzter alter Rest oder eine frühere Neuaktivierung bleiben ausgeschlossen. Für den zweiten COMPA verwendet die Rechnung die feste Untergrenze 2.531 auch dann, wenn der erste COMPA tatsächlich später kam. Das lässt zusätzliche Konkurrenz zu. Die übrigen Bedingungen an Heizungen, ADC, Queue und Timer gelten bis zur Lücke.

| s in Takten | Breit | Breit mit freiem Marker | Fortgesetzte Fahrt | Fahrt mit freiem Marker |
|---:|---:|---:|---:|---:|
| 0 | 548 | 509 | 423 | 390 |
| 64 | 383 | 354 | 276 | 249 |
| 320 | 161 | 145 | 97 | 76 |
| 640 | 97 | 91 | 44 | 40 |
| 1.280 | 36 | 20 | 16 | 13 |
| 1.920 | 3 | 1 | 0 | 0 |
| Kleinste vollständig bestandene Zusatzzeit im Prüfer | 2.372 | 2.362 | 1.841 | 1.831 |

Bei einem Takt weniger bleibt im breiten Fall 0xe7f6 mit 0xe438 in 13 bzw. drei Phasen offen. Bei fortgesetzter Fahrt bleibt 0xe7a8 mit 0xe438 in 39 bzw. 29 Phasen offen. Die Auswertung vergleicht jeweils die Ereignisfolgen und die unabhängige Zustandsrechnung mit allen 10.196 gemeinsamen Phasen. Der Bereich der noch ungeklärten Kombinationen aus Paar und Phase umfasst beim breiten Fall mit TX bis 84 und s gleich null 3.970.404 Kombinationen.

## Erste COMPA-Auswahl als andere Bedingung

Bei fortgesetzter Fahrt, s gleich null und COMPA frühestens bei 1.403 Takten bleiben von 423 Paaren dieselben [26 Paare mit zusätzlichen Timer1-Grenzen](solo_tx_timer_window.md). Bei [freiem Marker](solo_tx_marker.md) bleiben ab 1.393 Takten ebenfalls diese 26 von 390. Die eingrenzenden Timerbedingungen bleiben [nach Restzeit getrennt](solo_tx_timer_compare.md).

Die Prüfung beginnt bei den drei Eingaben von [solo_tx_fg_start.py](solo_tx_fg_start.py) mit aktiven Assertions. Eine Pause vor einem Paket hat eine andere Wirkung als eine Pause innerhalb des Pakets. Die [feste Vorgeschichte vor N238](solo_tx_packet_gap.md) ist gesondert geprüft. `releaseProof=False`.
