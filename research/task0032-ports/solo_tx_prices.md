# Solo X44 · Zeit der RX-Auswahl nach verschachteltem TX

**Für die 10.196 gemeinsamen Phasen bleiben unter den bisherigen Eintrittsbedingungen 1.566 Paare offen.** Ohne aktiven Resync-Marker bei der TX-Prüfung sind es 1.425. Die [Voraussetzungen für einen erkannten alten Vergleich](solo_tx_spacing.md#wenn-der-vorherige-vergleich-bereits-erkannt-wurde) gelten weiter, einschließlich belegter Queue beim geschützten Test und ohne E-Neufreigabe im Vordergrund. Die Prüfung umfasst die 56 TX-Stellen mit möglicher Rückkehr aus dem alten Timer1. Die 2.605 anderen behalten ihre bisherigen Schranken. Keine der 56 kann in den ersten sieben Auswahlen die E-Ausgabe neu aktivieren.

## Letzte Auswahl und Ende des Dienstes

Ein zweiter autonomer COMPA kann bei I = 36 [frühestens 2.531 Takte nach TX-Auswahl](solo_tx_rearm.md) beginnen. Der RX-Vektor lässt bis einschließlich RETI keinen anderen Interrupt zu. Deshalb genügt es, dass die **Auswahl** des abschließenden RX vor Takt 2.531 liegt. Das Ende muss weiter strikt vor dem nächsten möglichen Byteabschluss liegen. Bei höchstens vier Bytes sind das spätestens 2.559 Takte ab TX-Auswahl. Selbst die späteste dazu zugelassene Auswahl in der Rechnung mit 82 Takten für RX ist 2.559 − 82 = 2.477. Würde der zweite COMPA bei einer späteren Auswahl zum Zuge kommen, hätte die Rechnung das Zeitfenster schon vorher verworfen. Ein während RX gesetztes Flag darf in einem Folgefenster nicht vergessen werden.

Die Lesung des n-ten Bytes muss weiterhin strikt vor (n + 1) × 640 liegen. Für B und Überlauf genügen auch im erweiterten Fenster die bisherigen Ereigniszahlen. Bei einem Mindestabstand beider Flags von 2.531 Takten kann keines davon vor einer bestandenen RX-Auswahl liegen.

## Verknüpfte Laufzeiten

- Der [Transportprüfer](solo_m400_timing.py) zählt ab der IRQ-Auswahl fünf Takte für den Eintritt und drei für den Vektorsprung. Auf allen vier RX-Pfaden endet die UDR-Lesung nach 33 Takten und RETI spätestens nach 82. Für TX gelten weiterhin bis zu 84 Takte.
- [COMPA](solo_pair.py) kostet auf dem längsten Pulsweg ohne Heizfehler 236 Takte. Für die drei zusätzlichen Takte müsste das gelesene Schrittintervall mindestens 255 sein. Bei festem I = 36 genügen 233. Der [Fehlerpfad](solo_tx_phase.md) lässt keinen Puls zu und bleibt mit bis zu 202 Takten eingeschlossen.
- Ist Bit 7 von `UsbSerial::lossFlags_` bei 0x29f48 frei, führt der Test bei 0x29f4c über den direkten Rücksprung zum Epilog. Nach der UDR-Ausgabe bei Takt 42 folgen neun Takte bis zum Epilog und 23 bis einschließlich RETI. Ein leerer TX benötigt 61. Die längeren Verläufe mit 78 und 84 Takten setzen Bit 7 voraus. Eine bloße Beobachtung von fehlerfreiem Empfang genügt für den Ausschluss eines Resync-Markers nicht.

## Noch offene Adresspaare

| Angesetzte Zeiten | 10.196 Phasen | Davon DMS | 6.200 Phasen | Davon DMS |
|---|---:|---:|---:|---:|
| [Bisherige Rechnung](solo_tx_spacing.md) | 1.626 | 197 | 830 | 98 |
| RX-Ende vor 2.560 | 1.626 | 197 | 746 | 94 |
| Dazu RX mit 82 Takten | 1.578 | 194 | 716 | 94 |
| Dazu COMPA mit 233 Takten | 1.566 | 191 | 707 | 93 |
| Zusätzlich TX ohne Resync-Marker | 1.425 | 177 | 668 | 92 |
| Getrennt, TX bis 84 und COMPA frühestens bei 2.531 | 121 | 9 | 71 | 6 |

Die letzte Zeile gilt etwa bei bereits gesperrtem OCIE0A zur TX-Auswahl und ohne neue Freigabe. Ein leerer E-Saldo allein genügt dafür nicht, weil auch der letzte Puls eine Wartezeit besitzt. Die Zeile sagt nichts über die Häufigkeit entsprechender Ankünfte.

[solo_tx_prices.py](solo_tx_prices.py) übernimmt die drei Eingaben von [solo_tx_spacing.py](solo_tx_spacing.py). Der Prüfer rechnet die 319 Vordergrundadressen erneut und wiederholt für jedes bisher offene Paar die Auswahlrechnung und die unabhängige Prüfung aller 210 Reihenfolgen. Kürzere Vektoren, spätere Freigaben und ein späteres Ende erhalten die bereits bestandenen Phasen. Ringbelegung, spätere Eingangsfolgen, vorherige Rückstände und andere Betriebszustände sind dabei nicht nachgewiesen. `releaseProof=False`.
