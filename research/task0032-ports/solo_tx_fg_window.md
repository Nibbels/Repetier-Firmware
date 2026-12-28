# Solo X44 · Timer1-Abstand je Vordergrundadresse

**Von den [30 Paaren mit besonderer Timer1-Bedingung](solo_tx_return_window.md) bleiben 26.** Die [Pausenprüfung](solo_tx_fg_state.md) schließt 0xec26 und 0x28454 jeweils mit 0x1d58a und 0x1d58c aus. Die vier bisherigen Höchstwerte pro TX-Stelle bleiben wegen 0xe438 bestehen. An den anderen 22 Paaren genügt ein kürzerer Abstand.

## Erste zulässige Auswahl des neuen Timer1

Alle Werte zählen CPU-Takte ab Auswahl des verschachtelten TX. Die Tabelle gilt bei TX bis 84 und erster COMPA-Auswahl frühestens ab Takt 1.408. Bei [freiem Marker](solo_tx_marker.md) und TX bis 74 genügen für COMPA 1.398 Takte. Dann sind von jedem Tabellenwert zehn Takte abzuziehen. Ein Strich bedeutet, dass die bisherigen Eintrittsbedingungen ohne weitere Einschränkung genügen.

| Vordergrund | 0xe7f6 | 0xe802 | 0xec26 | 0x28454 |
|---|---:|---:|---:|---:|
| 0xe436 | 1.195 | 1.189 | 1.407 | 1.324 |
| 0xe438 | 1.196 | 1.190 | 1.408 | 1.325 |
| 0xf08a, 0x2b4f6 | 1.122 | – | 1.333 | 1.167 |
| 0xf08c, 0x2b4f8 | – | – | 1.321 | 1.155 |
| 0x1f412, 0x1f414, 0x32624, 0x32626 | – | – | 1.129 | – |
| 0x242ee | – | – | 1.302 | 1.135 |
| 0x242f0 | – | – | 1.302 | 1.136 |

Der [Prüfer](solo_tx_fg_window.py) beginnt bei 474 bzw. 424 Paaren der [fortgesetzten Fahrt](solo_tx_fg_terminal.md). Bei früher Rückkehr vor der ersten Auswahl bleibt RX bis zur ersten Empfangslücke vorrangig, solange der zusätzliche Timer1 nicht gewinnt. Der Tabellenwert liegt einen Takt über der letzten benötigten RX-Auswahl in dieser Rechnung. Bei 16 Paaren schließt die Abschätzung nach zwei, bei zehn nach drei RX-Diensten. Tatsächlich kann die Lücke schon früher auftreten.

Mit aktiven Assertions und denselben drei Eingaben nach der [ursprünglichen Abstandsprüfung](solo_tx_return_window.md) verwenden. Deren Timerbedingungen und die 10.196 gemeinsamen Phasen bleiben vorausgesetzt. Die Tabelle beschreibt hinreichende Schranken innerhalb der regulären Timer1-Eintrittsklasse. Abweichende Fehlerreaktionen bleiben offen. `releaseProof=False`.
