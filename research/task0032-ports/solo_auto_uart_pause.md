# Solo X44 · Timer1 nach Pausenanforderung und Druckstopp

**Im breiten Modell mit TX bis 84 entfallen neun weitere Adresspaare.** Aus den 374 offenen Paaren nach [Reset](solo_auto_uart.md) und [erneutem Timer1](solo_auto_reentry.py) bleiben 365. Bei zwei weiteren Paaren sinken die offenen Phasen von jeweils 10.196 auf 128 und 104. Die Firmware aus Arduino #2995 bleibt unverändert.

Der [Prüfer](solo_auto_uart_pause.py) trennt einen kurzen Rückweg von einem längeren Weg, auf dem die Firmware einen Status setzt oder einen bereits gesetzten Status bestätigt. Dieser Status verhindert einen neuen **regulären** Timer1 bei den ersten drei Auswahlgelegenheiten nach der gesperrten Folge. Für Unterbrechungen vor CLI und ab der vierten Gelegenheit gelten weiterhin die bisherigen Möglichkeiten.

## Geprüfte Wege

- **Pausenanforderung ab 0x1a0fc.** Wird sie abgelehnt, überspringt der Sprung bei 0x1a104 die Rücknahme der Beobachtung und die Statusänderung. Der Weg bis vor OUT kostet höchstens 68 Takte. Bei Annahme schreibt 0x1a112 den Wert 1 oder 2 nach 0x0a6a. Bis zum Ende von POP, POP, RET bleibt dieser Zustand erhalten. [Beide regulären Timer1-Wege](solo_tx_cmp_repeat.py) benötigen Pause 0. Das gilt auch, wenn der Test erst nach verschachtelten Diensten erfolgt.
- **Druckstopp ab 0x277a0.** Vor dem frühen OUT bei 0x277bc vergehen höchstens 14 Takte. Nach POP und RET kostet der erste Befehl aller drei Vordergrundaufrufer höchstens zwei Takte. Beim späteren OUT bei 0x277e2 kostet der Weg mit direktem Bewegungsstatus 0 höchstens 196 Takte. CPSE überspringt dann den Aufruf von `stopDirectMove()`. Bei einem anderen Status bleibt das Byte 0x0856 unverändert oder erhält einen der Werte 3, 8, 9 oder 10. Nach OUT folgen CALL, PUSH und IN. Bis dahin kann auch kein anderer Interrupt den Wert auf 0 setzen. [Beide regulären Timer1-Wege](solo_tx_scan_arm.py) verlangen jedoch 0.
- **Thermischer Abzweig ab 0x27796.** Der Sprung zum Druckstopp kostet zwei Takte und führt über IN zu CLI. Für den anderen Weg prüft das Programm die getrennte Folge aus Branch, POP, JMP, PUSH, PUSH, IN. Die ersten sechs Auswahlzeiten sind dort 1, 3, 6, 8, 10 und 11. Die siebte behält den bisherigen Höchstwert von 537 Takten. Hier bleiben alle regulären Timer1 zulässig.

Die folgenden Zeiten gelten ab der jeweiligen CLI einschließlich OUT und dem ersten nachfolgenden Befehl mit verzögerter Freigabe. Die Spalten erfassen die ersten drei Auswahlzeiten. Für die restlichen vier bleibt die alte Obergrenze bestehen.

| CLI | Bisher in Takten | Kurzer Weg in Takten |
|---|---|---|
| 0x1a0fc | 108, 110, 115 | 71, 73, 78 |
| 0x277a0 | 230, 232, 233 | 202, 204, 205 |

## Reichweite und Ergebnisse

Das vorangestellte IN kann einen weiteren Timer1 vor CLI erlauben. Für den Einstieg bei 0x27796 sind sogar zwei Gelegenheiten möglich. Bei zwei Gelegenheiten bearbeitet der Prüfer nur die bereits nachgewiesene Klasse mit [leerem aktiven Zeiger](solo_tx_dms_null.md). Für spätere Eintritte reicht die bisherige Mindestzahl von vier Auswahlen vor einer Rückkehr. Erst nach den drei gesperrten Gelegenheiten ist der nächste reguläre Aufruf möglich. Eine erneute Rückkehr vor der siebten Auswahl ist damit ausgeschlossen.

Die Rechnung behält die ursprünglichen RETI-Zeiten einschließlich 625 und 626 Takten. Sie vereinigt die auf den verschiedenen Wegen offenen Phasen und schneidet dieses Ergebnis mit der jeweiligen bisherigen Maske. Auch im bedingten Zweig mit Z-Schwelle ab 15 wird hier keine weitere Taktverkürzung eingesetzt.

| Vordergrund | TX bis | Paare vorher | Paare danach | Kombinationen aus Paar und Phase danach |
|---|---:|---:|---:|---:|
| Breit | 84 | 374 | 365 | 2.791.208 |
| Breit | 74 | 346 | 342 | 2.622.976 |
| Fortgesetzte Fahrt | 84 | 289 | 280 | 2.210.674 |
| Fortgesetzte Fahrt | 74 | 267 | 263 | 2.085.272 |

Die Tabelle setzt sofort mögliches COMPA voraus. Bei COMPA frühestens ab Takt 1.450 oder 2.531 ändern sich die Masken nicht. Im breiten Modell mit TX bis 84 und zusätzlicher Z-Bedingung verbleiben 360 Paare und 2.739.772 Kombinationen.

Die Bedingungen des [RX-Modells](solo_tx_dms_zstage.py) bleiben bestehen, insbesondere reguläre Aufrufe, gültige Objekte, Registererhalt und die erste RX-Folge. Ein tatsächlicher Wechsel in eine andere Timer1-Betriebsart während der Pause oder des Stopps ist weiterhin offen. Es gilt `releaseProof=False`.

## Wiederholen

```sh
python3 -B solo_auto_uart_pause_test.py
python3 -B solo_auto_uart_pause.py 2995.zip
```

Der Kurztest vergleicht die Ereignisfolgen mit [der bisherigen Rechnung](solo_tx_chain.py). Die Archivprüfung liest die Befehle aus dem mit ELF und HEX abgeglichenen Abbild und verwirft acht Änderungen an Sprüngen, Bedingungen und Speicherzielen. Die Maskenprüfung verwendet `prepare(archive)` und anschließend `refine(proof, case)` je Modell des [gespeicherten Zwischenstands](solo_auto_audit.py).
