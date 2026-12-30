# X44 · Vordergrund für N123 bis N138

**In N123 darf die Temperaturverwaltung anlaufen.** Der
[Timer0-Kalender](wait_rxshiftgrid.md) enthält den Überlauf O8058
357 Takte und B29716 421 Takte nach dem ersten Byteende.
Der [Prüfer](wait_rxslowfg.py) setzt für das gesamte Fenster
ab dem [Schnitt X3657](wait_rxslowcut.md) die breitere Kurve
bei Bettanforderung null an. Alle Zeiten zählen CPU-Takte ab
C = 120.474.342 auf #2995.

| Öffnungen ab RETI | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| N123, Temperaturverwaltung möglich | 368 | 370 | 372 | 374 | 376 | 378 | 380 |
| N124 bis N138 | 170 | 171 | 173 | 175 | 177 | 179 | 203 |

Für einen beliebigen Anschnitt kommen sechs Takte hinzu.
Interruptkosten werden separat gerechnet. Für die erste Zeile gelten
die [Bedingungen zum Bett](wait_rxpostfg.md) und die bereits
geprüften Schreiber. Eine positive Heizfreigabe für E0 bleibt
zugelassen.

## Rückkehr nach B29716

Der [vorige Schleifenkopf](wait_rxturnfg.md) bei 10.845.612 hatte
den Druckzähler null und keine ausstehende Meldung. Bis B30107
sind höchstens zwei Meldungen möglich, bei B29716 und B29912.
Die dritte Probe bleibt selbst bei zwei erfolgreichen Messungen
außer Reichweite.

Bei 11.676.019 steht der PC erneut auf 0x36304 und der SP auf
8687. Alle 2.466 Bytes sind gelesen. Der Tick-Speicher ist leer.
Die Isttemperatur von E0 liegt bei 190 °C, der Sollwert bei 210 °C.
Damit ist der [erste Kontexttest](wait_rxfirstrevoke.md)
unter den bisherigen G1- und Schreiberbedingungen erneut
ausgeschlossen. Am zweiten Schleifenkopf bei 12.439.961 nach
B29912 sind 2.642 Bytes gelesen. Der Druckzähler beträgt eins.
Das enge Intervall endet vor B30107 bei 13.185.753 einschließlich.

## Timer3 und Timer5

Die bisherigen Fristen reichen über den Nachlauf bei 13.188.281.
Sie setzen keine sofortige Erneuerung bei B29716 voraus. Die
neuen Ziele stehen an beiden Schleifenköpfen und in N124 bis
N138 fest. Der nächste Timer3-Umlauf liegt bei 24.074.778.

| Timer | Bisherige Grenze | Neues Ziel | Neue Grenze | Rest bei 13.188.281 |
|---|---:|---:|---:|---:|
| Timer3 | 13.216.026 | 29.537 | 14.858.010 | 6.527 |
| Timer5 | 13.225.754 | 29.546 | 14.867.994 | 6.566 |

Die Prüfung ordnet die Vordergrundkosten zu. Bewegungswege,
gemeinsame Lesefristen und eine Freigabe am Gerät bleiben
gesonderte Aufgaben.

## Wiederholung

`joint.wait_rxslowfg` liest TURNFG, TURNCUT, SHIFTGRID und
SLOWCUT in dieser Reihenfolge jeweils mit LF. Die
[Tests](wait_rxslowfg_test.py) prüfen den Kurvenwechsel,
eine abweichende Bettanforderung und die dritte Druckprobe.

SHA-256 von `WAIT_RXSLOWFG` samt LF
`0e16c5da53f295233c80df53009ce74d43d5df6004a4f167cf72394b21e88c0a`.
