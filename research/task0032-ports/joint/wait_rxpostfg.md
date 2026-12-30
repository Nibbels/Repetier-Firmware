# X44 · Vordergrund ab Temperaturtick B28152

**Bei der geprüften Bettanforderung null reichen für die erste
Öffnung nach RETI 368 eigene Takte.** Die Temperaturverwaltung
einschließlich der positiven Heizfreigabe für E0 darf vollständig
offen sein. Diese obere Grenze gilt auf Arduino #2995 vom ersten
möglichen Temperaturdienst bei C + 5.178.074 bis einschließlich
C + 6.779.609. C ist 120.474.342.

| Öffnungen ab RETI | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Offene Temperaturverwaltung | 392 | 394 | 396 | 398 | 400 | 402 | 404 |
| Dazu Bettanforderung null | 368 | 370 | 372 | 374 | 376 | 378 | 380 |
| Vor B28152 ab geprüftem Schleifenkopf | 170 | 171 | 173 | 175 | 177 | 179 | 203 |

Die Spalte j+1 gilt bei j verdrängten Öffnungen. Für einen
beliebigen Anschnitt kommen sechs Takte hinzu. Alle Interruptkosten
werden separat gerechnet. Für die spätere Rückkehr zur engen
Zeile muss das Ende der Temperaturverwaltung gesondert belegt sein.

## Warum das Bett hier aus bleibt

Der [Prüfer](wait_rxpostfg.py) bindet das Speicher- und Registerpaar
am [Schleifenkopf in N16](wait_rxjoincut.md) bei C + 4.398.221. Das
[Objekt für das Bett](wait_ack.py) hat bei `0x0358` die Kanalnummer
eins. Der [Sollwert](../solo_qual_report.py) bei `0x0362` ist null,
die Anforderung bei `0x07ed` ebenfalls. Die Anforderung des Hotends
bei `0x07ec` darf positiv sein.

Für das [geprüfte G1-Profil](wait_activedirect.md) mit den M-Befehlen
104, 105, 110, 114 und 400 sind die zugelassenen Bettsetzer auf
null beschränkt. Der direkte M104-Aufruf betrifft das Hotend.
Der [positive PID-Weg](heatwait_duty.md) verlangt einen aktiven
Sollwert. Ohne Eingriff, Scan oder Selbstkalibrierung bleibt so
die zweite Zeile gültig. Die Prüfung der Schreiber ist eine
Voraussetzung für die Verwendung dieser Zeile nach dem Schnitt.

## Druck und E-Sperre

Am Schleifenkopf steht kein Feature aus. Der Druckzähler ist
null, das Schichtminimum negativ und `unused_` null. Bis zum
nächsten Temperaturtermin B28543 ist mit regulärem Timer0-Raster
nur bei B28152 und B28348 eine Feature-Meldung möglich. B28348 ist
bei C + 5.980.890 fällig. Die [Aufrufprüfung](wait_rxnextfg.md)
lässt höchstens eine Erhöhung je Meldung zu. Damit bleibt die
Entscheidung über einen Druckstopp unerreichbar. Die
[E-Sperrmaske](wait_rxbrakefg.md) bleibt auch beim Wechsel der
aktiven Einträge null. Die drei [späteren Stellen](wait_rxrastercut.md)
vor B28152 bestätigen denselben Ausgangswert.

Es gelten die Schreiberbedingungen der [Temperaturkurven](wait_rxcruisefg.md),
freie Heiz- und Fortschrittsfristen, eine belegte Queue, keine
zusätzliche COMPA-Freigabe im Vordergrund und der gesunde Betrieb
ohne Abbruch, Heiz- oder Bewegungsfehler. Der nächste
Timer3-Umlauf liegt nach dem betrachteten Abschnitt. Die
Zeitrechnung allein belegt weder die Gültigkeit der Heizfristen
noch alle RX-Termine oder eine Hardwarefreigabe.

## Wiederholung

Der Prüfer benötigt die Ergebniszeilen `WAIT_ACTIVEDIRECT`,
`WAIT_RXBRAKEFG`, `WAIT_RXJOINCUT`, `WAIT_RXRASTERCUT` und
`WAIT_RXRASTERSPAN` mit LF. Danach folgen das Speicher- und
Registerpaar aus N16 oder die sechs Simulationseingaben in der
[Reihenfolge der Referenzfahrt](wait_rxphase.md). Aktive
Assertions sind erforderlich. Die [Tests](wait_rxpostfg_test.py)
verwerfen auch alte Feature-Meldungen und abweichende Bettwerte.

SHA-256 von `WAIT_RXPOSTFG` samt LF
`302a3482380e69a14145796c0b02e624c1946208e7dbb09d50e51041cea547cc`.
