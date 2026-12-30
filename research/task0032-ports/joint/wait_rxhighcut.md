# X44 · Bewegungszustände vor N84 bis N97

Die [neue Prüfung](wait_rxhighcut.py) setzt die Referenzfahrt von
[NEXTCUT](wait_rxnextcut.md) fort. Alle Zeiten zählen ab
C = 120.474.342. Der Index „Slot“ bezeichnet den tatsächlich
aktiven Eintrag. Der Index RX nennt das nächste empfangene Paket.

## Veröffentlichtes Bewegungsraster

Die früher in [N16](wait_rxrasterz.md) erfasste Tabelle reicht
nur bis einschließlich N47 als feste Grundlage. Bei N48 bis N51
hat sich die Energie am Segmentende inzwischen erhöht. Daher
vergleicht der Prüfer die 17 vollständigen Einträge N48 bis N64
bei 7.590.407 nach X2340 und am Schleifenkopf bei 7.706.678
nach X2378. Die beiden 1.105 Byte langen Abschnitte ab 0x0fb0
sind identisch. Für jeden weiteren Schnitt vergleicht der Prüfer
den aktiven Eintrag und die beiden direkten Nachfolger samt allen
65 Bytes mit dieser Grundlage.

Der Eintrag N56 trägt zunächst im zweiten Flagbyte den Wert
0x20 und beim zweiten Durchlauf den Wert 0x60. Zwei aufeinanderfolgende Wege zu je 30 X-Schritten
benutzen denselben Slot. Die zugehörigen X-Bereiche sind
2623 bis 2652 und 2653 bis 2682. Der Vorgänger N55 enthält
für diesen Nachfolger den Zuwachs 60 × 457.140. Der Prüfer
gleicht alle Abschnittsgrenzen mit den X-Koordinaten des Auftrags
ab. Er berücksichtigt die Wiederholung auch beim E-Zähler.

## Schnitte vor N84 bis N90

| RX | Slot | X | Schnitt | Byteende | Timer1 | B | Overflow |
|---|---:|---:|---:|---:|---:|---:|---:|
| 84 | 48 | 2385 | 7724816 | 7725448 | 7726270 | 7725786 | 7733914 |
| 85 | 49 | 2418 | 7819210 | 7820328 | 7820664 | 7819994 | 7832218 |
| 86 | 50 | 2455 | 7924553 | 7925529 | 7926007 | 7926490 | 7930522 |
| 87 | 51 | 2487 | 8015893 | 8017137 | 8017285 | 8016602 | 8028826 |
| 88 | 52 | 2523 | 8118741 | 8118905 | 8120195 | 8119002 | 8127130 |
| 89 | 53 | 2557 | 8215921 | 8216666 | 8217375 | 8217306 | 8225434 |
| 90 | 54 | 2590 | 8310467 | 8314090 | 8311847 | 8311514 | 8323738 |

Alle Schnitte liegen direkt nach Timer1 und dem ersten
Vordergrundbefehl. Die drei Timertermine liegen noch voraus.
Der E-Saldo ist null und die letzte COMPA-Abschaltung ist
beendet. Der Prüfwert `entryRate` stammt aus 0x0796,
`primary` aus 0x0798. Die geprüfte Rate ist 7.673 Schritte
pro Sekunde bei 2.086 Takten Sollperiode. Es gelten jeweils
17 Schritte Vorlauf, Energie und Austrittsreserve 7.673².
Die Speicherung der aktiven Linie in `descriptorNow` enthält
den aktuellen Restweg.

## Weiterführende Zustände

Der zusätzliche Schleifenkopf bei 8.421.651 liegt nach dem
Temperaturtermin B28934 bei 8.381.146. Im Ergebnis stehen die
folgenden sieben Schnitte unter `extra`.

| RX | Slot | X | Schnitt | Byteende | Timer1 | B | Overflow |
|---|---:|---:|---:|---:|---:|---:|---:|
| 91 | 56 | 2635 | 8437624 | 8438956 | 8439017 | 8438490 | 8438426 |
| 92 | 56 | 2673 | 8546500 | 8547393 | 8547832 | 8549082 | 8553114 |
| 93 | 57 | 2705 | 8638488 | 8639758 | 8639881 | 8639194 | 8651418 |
| 94 | 58 | 2742 | 8742801 | 8743833 | 8744134 | 8745690 | 8749722 |
| 95 | 60 | 2774 | 8836323 | 8836638 | 8836392 | 8839898 | 8848026 |
| 96 | 61 | 2811 | 8940072 | 8943233 | 8941451 | 8942298 | 8946330 |
| 97 | 62 | 2844 | 9034625 | 9035390 | 9036075 | 9036506 | 9044634 |

Diese Eingänge gelten im beobachteten Lauf. Der Vergleich
schließt weder alle Vorgeschichten noch die Zeitnachweise
für die Paketfolgen ein. Nach B28934 sind die Temperatur- und
Vordergrundbedingungen erneut zu belegen. Keine Hardwarefreigabe.

## Wiederholung

Auf die Ergebniszeile `WAIT_RXPOSTFG` samt LF folgen die sechs
[Simulationseingaben](wait_rxphase.md). Der Prüfer rekonstruiert
NEXTCUT und bindet seinen SHA-256-Wert. Der [Gegencheck](wait_rxhighcut_test.py)
erwartet das Verzeichnis mit allen vier Pausenläufen und die
Ergebnisdatei. Er vergleicht die X-Flanken, E-Pulse, Vektorzeiten
und Empfangsgrenzen und prüft Änderungen einzelner Felder.
Alle Prüfungen setzen aktive Assertions voraus.

SHA-256 von `WAIT_RXHIGHCUT` samt LF
`9d46e5db448d8dce71c334e4bf624fb49e789bfa43b0cdb2cfe92c824d6b81f8`.
