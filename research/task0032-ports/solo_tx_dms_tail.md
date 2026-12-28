# Solo X44 · Timer1 vor der DMS-Fortsetzung

**Im breiten Modell bleiben 721 der [743 bisherigen Paare](solo_tx_dms_null.md) offen, davon 75 bei der Kraftmessung.** Zwei genauere Rückkehrzeiten im alten Timer1 schließen weitere 22 Paare. Die Wiederholungen für Z und E bleiben zugelassen. An den Grenzen der [ersten COMPA-Auswahl](solo_tx_dms_limit.md) für alle DMS-Stellen ändert sich nichts. Die maßgebliche Stelle 0xe7f6 liegt außerhalb der beiden neuen Fälle.

## Rückgabe vor der nächsten Auswahl

Der [Prüfer](solo_tx_dms_tail.py) bindet beide Wege an die Aufrufkontexte der [Queue-Prüfung](solo_tx_slots.md). Die Zeiten beginnen beim unterbrochenen Befehl und schließen RETI ein. Die eigenen Takte des verschachtelten TX und anderer Dienste kommen hinzu.

- **Warten auf Z-Korrektur ab 0xec26.** Auf diesem Weg schreiben die Befehle ab 0xecda den Wert 3.000 nach r12 bis r15. Der Aufruf bei 0xe804 sichert die vier Register und stellt sie wieder her. Der Vergleich mit 0xff00 bei 0xe816 führt zwingend nach 0xe822. Die vier zusätzlichen Takte für eine Aufteilung entfallen. Es bleiben höchstens 635 statt 639 Takte. Für die andere Möglichkeit über den Queue-Test bei 0xebf0 gelten weiterhin höchstens 522 Takte.
- **Rückgabe eines Aufwärmeintrags ab 0x28454.** Im Aufruf mit Rückkehr zu 0x31468 löschen 0x28472 und 0x28476 den aktiven Zeiger. Bis zum Test bei 0x30f26 bleibt der Zeiger null. Wird der Test erreicht, führt er nach 0x30f4a. Der Weg über den Achsentest entfällt. Es bleiben 552 statt 562 Takte. Für die anderen drei Aufrufkontexte gelten gemeinsam höchstens 281 Takte.

Beim vorangehenden NOP an 0xec24 kommt ein Takt hinzu, beim CALL an 0x31464 sind es fünf. Beide bieten vor RETI eine Auswahl zusätzlich. Die Grenzen gelten für die Rückkehrfälle. Bleibt der alte Timer1 aktiv, greift die bisherige Rechnung.

## Offene Paare bis zur ersten Empfangslücke

| Vordergrund | TX bis | Ohne Zusatz | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 721 | 95 | 87 |
| Breit | 74 | 671 | 90 | 84 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 511 | 24 | 17 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 460 | 19 | 12 |

Der Prüfer übernimmt die drei Eingaben und Voraussetzungen der [Nullzeigerprüfung](solo_tx_dms_null.md) mit aktiven Assertions. Jede verbleibende Phasenmenge ist eine Teilmenge der vorherigen. In den 6.200 Phasen ohne frühes COMPB und ohne frühen Überlauf bleiben in der breitesten Zeile 528 Paare offen, davon 58 aus der Kraftmessung. Die übrigen Zeilen setzen wie bisher zusätzliche Betriebsbedingungen voraus. Die Rechnung liefert keine Hardwarefreigabe. `releaseProof=False`.
