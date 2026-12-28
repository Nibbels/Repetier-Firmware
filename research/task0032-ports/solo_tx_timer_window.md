# Solo X44 · Timer1-Abstände mit gemeinsamen Registerzuständen

**Ab 1.403 Takten bis zum ersten COMPA genügen bei fortgesetzter Fahrt für 425 der [451 offenen Paare](solo_tx_timer_state.md) die bisherigen Timer1-Bedingungen.** Bei freiem TX-Marker reichen ab 1.393 Takten die bisherigen Bedingungen für 392 von 418 Paaren. Für dieselben 26 Paare wie [vorher](solo_tx_fg_window.md) bleiben zusätzliche Zeitgrenzen am neuen Timer1 nötig.

## Hinreichender Beginn des neuen Timer1

Die Werte gelten in CPU-Takten ab TX-Auswahl für TX bis 84. Mit freiem Marker und TX bis 74 können jeweils zehn Takte abgezogen werden. Ein Strich bedeutet, dass die bisherigen Eintrittsbedingungen genügen.

| Vordergrund | 0xe7f6 | 0xe802 | 0xec26 | 0x28454 |
|---|---:|---:|---:|---:|
| 0xe436 | 1.193 | 1.187 | 1.402 | 1.322 |
| 0xe438 | 1.194 | 1.188 | 1.403 | 1.323 |
| 0xf08a, 0x2b4f6 | 1.120 | – | 1.328 | 1.165 |
| 0xf08c, 0x2b4f8 | – | – | 1.316 | 1.153 |
| 0x1f412, 0x1f414, 0x32624, 0x32626 | – | – | 1.124 | – |
| 0x242ee | – | – | 1.297 | 1.133 |
| 0x242f0 | – | – | 1.297 | 1.134 |

Der [Prüfer](solo_tx_timer_window.py) überprüft alle 10.196 gemeinsamen Phasen mit den [kürzeren Rückkehrzeiten](solo_tx_timer_state.md). Für die frühe Rückkehr des alten Timer1 vor der ersten Auswahl bleibt unter diesen Bedingungen bis zur ersten Empfangslücke nur RX möglich. Für 16 Paare genügen zwei, für zehn höchstens drei RX-Dienste. Der jeweils letzte benötigte Auswahlpunkt liegt einen Takt vor der angegebenen Schranke.

Für den [erhaltenen E-Vergleich](solo_tx_dispatch_arm.md) genügen nach wie vor 22 Timer-Ticks und ein freies OCF0A. Nach einem Puls darf das Ende von RETI bei I = 36 bis zu 918 Takte, nach einer Richtungswahl 1.174 Takte vor TX liegen. Mit freiem Marker verlängern sich beide Grenzen um zehn Takte. Das setzt den vollständigen autonomen Folgeabstand und die übrigen bisherigen Bedingungen voraus. Die drei Eingaben und aktiven Assertions entsprechen dem Vorgänger. `releaseProof=False`.
