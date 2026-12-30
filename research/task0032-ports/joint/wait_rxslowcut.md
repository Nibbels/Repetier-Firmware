# X44 · Eintrittszustände für N123 bis N138

Der [Prüfer](wait_rxslowcut.py) deckt sechzehn Paketanfänge und
zwei Schleifenköpfe auf #2995 ab. Alle Zeiten zählen CPU-Takte
ab C = 120.474.342. Für [N123](wait_rxslowfg.md) ist B29716
bereits 421 Takte nach dem ersten Byteende möglich.

## Eintritt und Ring

Der [Schnitt X3633](wait_rxturncut.md) bei 11.497.708 liefert
die 18 vollständigen Einträge N88 bis N105. Bei N88 sind
sechs von 31 Schritten bereits ausgeführt. Vor dem Vergleich mit
[dem Bewegungsmodell](wait_rxslowx.md) setzt der Prüfer nur diesen
Restzähler auf die ursprüngliche Länge zurück. An jedem Eingang
werden der abgearbeitete Anteil, der aktive Eintrag und beide
Nachfolger erneut über alle 65 Bytes verglichen.

Die 16 Hauptschnitte liegen jeweils ein bis fünf Takte nach
Timer1-RETI. Der RX-Puffer ist leer und alle bisherigen Bytes
sind gelesen. Zum Zeitpunkt der Aufnahme steht kein freigegebener
Timer0-Interrupt aus. Für drei spätere Schnitte führt die
Ergebniszeile getrennte Beobachtungen in `extra`.

| Paket | Hauptschnitt nach X | Späterer Schnitt nach X | Besonderheit des späteren Schnitts |
|---|---:|---:|---|
| N128 | 3795 | 3796 | Nur ein Takt bis COMPB |
| N129 | 3817 | 3818 | COMPA noch für 12.161.498 vorgesehen |
| N134 | 3958 | 3959 | COMPB seit 12.677.850 fällig |

Von X3633 bis zum Ende des letzten Fensters zeigen die vier
geprüften Pausenspuren 14 Entnahmen und 16 Veröffentlichungen.
Der Füllstand fällt nicht unter 28. Am Ende sind 30 Einträge
belegt.

## Z-Korrektur zwischen den Paketen

Das N137-Fenster endet bei 13.026.066. Alle vier Spuren
enthalten danach genau ein negatives Z-Schrittpaar. Timer1 wird
bei 13.083.174 fällig, bei 13.083.202 ausgewählt und kehrt bei
13.085.209 zurück. Zwischen den beiden Z-Flanken bei 13.084.461
und 13.084.545 liegen 84 Takte. Das nächste Fenster beginnt
erst bei 13.103.529 nach X4073.

Die Z-Position beträgt dort 255 bei nominell 256. Ist- und
Sollkorrektur stehen beide auf −1. Damit bleibt am beobachteten
Eingang kein Z-Schritt offen. Die [Tests](wait_rxslowcut_test.py)
verwerfen verkehrte Richtung, fehlende oder doppelte Flanken und
einen fehlenden Timer1-Dienst. Diese Prüfung bindet die Eingänge
an die beobachteten Fahrten. Die Zeitgrenzen unter veränderter
Unterbrechungsfolge benötigen eine gesonderte Rechnung.

## Wiederholung

`joint.wait_rxslowcut` erhält die Ergebniszeilen POSTFG, MORECUT,
MORESPAN und TURNGRID, das Verzeichnis der vier Pausenspuren,
die Ergebniszeile SHIFTGRID und die sechs Simulationseingaben
in der Reihenfolge von [TURNCUT](wait_rxturncut.md). Die
Ergebniszeilen enthalten jeweils das abschließende LF.

SHA-256 von `WAIT_RXSLOWCUT` samt LF
`0a4a649c80237395736fc7b3bb7b3dbdfb04e80093c9406ddba47543df6aa992`.
