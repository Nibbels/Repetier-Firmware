# Solo X44 · Timer1 prüft zweimal dasselbe Flag

**Im breiten Fall bleiben 576 der [594 offenen Paare](solo_tx_fg_wrap.md).** Bei fortgesetzter Fahrt mit den bisherigen Zusatzbedingungen sinkt die Zahl von 474 auf 451. Die Prüfung umfasst die 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke.

## Rückkehr aus dem alten Timer1

[Der Prüfer](solo_tx_timer_state.py) berechnet die eigenen CPU-Takte zwischen der Rückkehr aus TX und dem Ende von RETI. Eine Auswahl vor RETI gehört weiterhin zum alten Timer1. Für einen bis zur siebten Auswahl laufenden alten Timer1 bleibt die bisherige Schranke bestehen.

- Beim langen Schreiben des Vergleichswerts lesen 0xe858 und 0xe862 das Flag OCF1A. Ein gesetztes Flag bleibt bis zur zweiten Probe gesetzt. Dazwischen werden bei gesperrten Interrupts lediglich eine Eins geladen und das Skip-Byte gesetzt. Ein neu eintretender Vergleich zwischen den Proben bleibt möglich. Auf den langen Wegen entfallen zwei Takte.
- Auf dem [Warteweg der Z-Korrektur](solo_tx_dms_tail.md) prüfen 0xec3c und 0x30fc4 jeweils Bit 2 aus 0x0673. Alle verbindenden Wege bleiben gesperrt und ändern dieses Byte nicht. Der längere Weg über die Referenzprüfung bei schlafendem Motor kann daher nicht in die lange Fristberechnung für einen wachen Motor münden. Das spart drei weitere Takte.
- Für die [Wiederholung des Schritts](solo_tx_retry.md) bleiben alle Ausgänge offen. Bei Restzeit null, positiver Restzeit ohne neue Skip-Markierung und positiver Restzeit mit neuer Markierung ergeben sich ab 0x2d216 höchstens 386, 386 und 381 Takte. Für alle drei Fälle verwendet der Prüfer 386 und lässt alle bisherigen Eintritte des folgenden Timer1 zu. Er verlangt keinen zusätzlichen Mindestabstand und kein erhaltenes Skip-Byte. Ab 0xe7a8 liegen vor der Rückkehr entweder eine oder zwei Auswahlen mit insgesamt höchstens 175 bzw. 177 eigenen Takten bis zum Schritt.

| Rückkehr aus TX | Auswahlen vor RETI | Bisherige Takte | Neue Obergrenze |
|---|---:|---:|---:|
| 0xec26 | 0 | 635 | 630 |
| 0xec24 | 1 | 636 | 631 |
| 0x28454 | 0 | 552 | 550 |
| 0x31464 | 1 | 557 | 555 |
| 0xe7f6 | 0 | 507 | 505 |
| 0xe7f4 | 1 | 508 | 506 |
| 0xe802 | 0 | 501 | 499 |
| 0xe8f6 | 1 | 503 | 501 |
| 0xe8f4 | 1 oder 2 | 109 oder 504 | 109 oder 502 |
| 0x2d216 | 0 | 393 | 386 |
| 0xe7a8 | 1 oder 2 | 568 oder 570 | 561 oder 563 |

## Noch offene Adresspaare

| Vordergrund | TX bis | Ohne zusätzliche COMPA-Grenze | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 576 | 47 | 36 |
| Breit | 74 | 537 | 44 | 31 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 451 | 19 | 11 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 418 | 16 | 10 |

Jede Restmaske enthält nur die zuvor und jetzt offenen Phasen desselben Paars. In der ersten Zeile ohne zusätzliche COMPA-Grenze verbleiben 4.137.612 Kombinationen aus Paar und Phase. 74 Paare betreffen die Kraftmessung. In den 6.200 Phasen ohne frühes COMPB und ohne frühen Überlauf sind 397 Paare offen, davon 58 in der Kraftmessung. Die übrigen Spalten und Zeilen behalten die jeweiligen Zusatzbedingungen. Ein offenes Paar ist kein beobachteter Byteverlust. Eine allgemeine Freigabe bleibt offen. `releaseProof=False`.

Zur Wiederholung aus diesem Verzeichnis mit aktiven Assertions denselben sauberen Quellstand, Beobachter und das Archiv wie beim Vorgänger verwenden.

```sh
python3 -B solo_tx_timer_state.py /pfad/zum/quellstand /pfad/zum/beobachter /pfad/zu/2995.zip
```
