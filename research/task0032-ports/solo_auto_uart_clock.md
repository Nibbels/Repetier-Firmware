# Solo X44 · E-Intervall nach dem direkten Rücksprung

**Das Paar 0xec26 und 0xa95a ist in allen 10.196 noch offenen Phasen abgedeckt.** Das gilt für das breite Modell und die fortgesetzte Fahrt mit TX bis 84 oder 74. Auch unter der zusätzlichen Z-Bedingung entfällt dieses Paar. Bei COMPA frühestens ab Takt 1.450 oder 2.531 war es schon abgedeckt.

Der [Prüfer](solo_auto_uart_clock.py) betrachtet die [Rückkehr ab 0xec26](solo_tx_cmp_wait.md) mit der unveränderten Grenze von 625 Takten. Bis zum RETI gibt es keine weitere Auswahl. Der erste fortgesetzte Befehl im Vordergrund ist CLI bei 0xa95a. Damit kann COMPA vor dieser Sperre nicht mehr eintreten.

- **Intervall unverändert.** Bei 0xa974 springt `Extruder::applyCurrentSettings()` unmittelbar zur Wiederherstellung von SREG bei 0xa99c. Einschließlich der ersten Anweisung nach OUT genügen 17 Takte. Nach dem folgenden CPC sind es 18. Die übrigen fünf Auswahlen behalten ihre alten Obergrenzen. COMPA bleibt ab dem ersten Takt zugelassen.
- **Intervall geändert.** Der gesperrte Weg ruft bei 0xa986 zwingend `resetClock()` auf. Dessen Verzweigungen laufen spätestens bei 0x1ec68 zusammen. Die Schreibstelle 0x1ec6e löscht Bit 1 von TIMSK0. Ein bereits gesetztes Vergleichsflag kann den Dienst danach ebenfalls nicht auslösen. Wie bei der [Abschaltung des E-Dienstes](solo_tx_fg_disarm.md) gelten die bisherige Bedingung ohne [erneute Freigabe durch den Vordergrund](solo_tx_fg_start.md) und die Grenze für den folgenden regulären Timer1. Die Rechnung behält die bisherigen 158 und 159 Takte und setzt COMPA frühestens bei 2.531 an.

Beide Wege bestehen unabhängig voneinander. Bei 0xec24 vor CLI im alten Timer1 und bei 0xa958 vor CLI im Vordergrund gibt es eine frühere Gelegenheit für COMPA. Diese Paare bleiben hier offen. Die Geltung endet wie bisher mit der ersten RX-Folge. Es gilt `releaseProof=False`.

```sh
python3 -B solo_auto_uart_clock.py 2995.zip
```

Der kurze Lauf prüft die kritischen Befehle aus ELF und HEX und verwirft sechs Änderungen. Für die Masken folgt nach `prepare(archive)` der Aufruf `refine(proof,case)` je Modell des [gespeicherten Zwischenstands](solo_auto_audit.py).
