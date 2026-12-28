# Solo X44 · Welche ADC-Kanäle eine Heizprobe reservieren

[Der Prüfer](solo_auto_sample.py) verbindet die
[Reglerzuordnung](solo_auto_thermal.md) mit der
[Zeitrechnung für die Heizfreigabe](solo_tx_heat_clock.md). Für
`0xec26 × 0xe438` ergibt sich bei TX bis 84 und
[Z-Schwelle ab 15](solo_auto_zlimit.md) auf dem direkten Weg
zum ersten RX-Lesen die Grenze **84 + 618 + 544 + 33 = 1.279 Takte**.
Der frühere Ansatz mit 546 für die Heizfreigabe ergab 1.281. Die
strikte Grenze liegt bei 1.280. Für die gesamte erste RX-Folge
reichen in diesem Paar beispielsweise A und T ab jeweils 1.415
Takten. Bei sofort zugelassenen Diensten bleibt das Paar offen.

## Bit 3 des dritten Zustandsbytes

Der Startcode löscht den BSS-Bereich mit den drei Zustandsbytes
`0x088c…0x088e`. Die vollständige Aufrufermenge der Regelproben bei
`0x1f166` besteht aus `0x2b84e`, `0x38f84`, `0x3921a` und `0x39714`.
Der Prüfer wiederholt die Reglerauswahl, die Aufrufargumente und
die Prüfung der direkten Schreibzugriffe auf die Reglerkennungen.
Der Hotend-Regler hat die Kennung 0 und die Bettregelung die Kennung 1.

Der Zugriff bei `0x1f3f2` übernimmt diese Kennung nach r11, später
nach r15:r14. Der Nulltest des Probenzeigers geht dem Reservieren
voraus. Der ab `0x1f472` aufgebaute Z-Zeiger behält seinen Wert bis
zum Setzen von Bit 3 durch ODER mit 0x1c. Der Schreibbefehl
`0x1f546` erreicht also nur `0x088c` und `0x088d`.

Die Veröffentlichung durch den ADC erhält Bit 3 oder löscht es.
Die OR-Masken 0x03 und 0x23 enthalten das Bit nicht. Freigabe,
Verbrauch und Ablauf setzen es ebenfalls nicht. Bei einer
Synchronisierung des dritten Kanals können die Masken des
kontinuierlichen und des unterbrochenen Uhrverlaufs das Bit nicht
erzeugen. Die einzigen direkten Schreibbefehle nach `0x088e` stehen
bei `0xd1e4` und `0xd248`. Die bisherigen Voraussetzungen zur
Unverändertheit der Kennungen, zulässigen Speicherzielen, ISR und
Registererhaltung bleiben wesentlich. Fremde Schreibzugriffe auf
eines dieser Objekte sind durch diesen Einzelnachweis nicht abgedeckt.

## Zwei Takte im gesperrten Abschnitt

Der Befehl SBRS bei `0xd226` prüft das freie Bit 3 und erreicht daher
`0xd228`. Der Weg über ORI und den langen Rücksprung entfällt.
Der Prüfer schränkt nur diesen Übergang ein. Er lässt die beiden
Synchronisierungen ohne gültige Uhr und die Fehlerausgänge mit ihren
alten Obergrenzen im Modell. Die Berechnung verwendet weiterhin die
größte Dauer über alle zugelassenen Alternativen und anschließend
die kleinere der gleichzeitig geltenden Obergrenzen.

| Erste Öffnung ab | Bisher breit | Neu breit |
|---|---:|---:|
| Heizanforderung `0xe438` | 546 | 544 |
| Übernahme der Messung `0x1f414` | 322 | 320 |

Der getrennte Lauf `python3 -B solo_auto_sample.py source 2995.zip`
prüft acht veränderte Befehle, die beiden Regler und den Zeitansatz.
Beim [gemeinsamen Lauf](solo_auto.md) wird die Reglerzuordnung jedes
Mal geprüft. Ein vollständiger Neuaufbau vergleicht alle Zeitreihen
der beiden Klassen mit den im Prüfer festgehaltenen Werten.
`releaseProof=False`.
