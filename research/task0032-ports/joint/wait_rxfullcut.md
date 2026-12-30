# X44 · Eintrittszustände für N176 bis N187

**Der erste Z-Puls in einem dieser Paketfenster liegt in N185.**
Der [Prüfer](wait_rxfullcut.py) bindet seine Lage an alle vier
Pausenspuren. Die Angaben zählen CPU-Takte ab C = 120.474.342
auf #2995.

| Schnitt | Zeit | Z | Gelesene Paketbytes | FIFO |
|---|---:|---:|---:|---:|
| X5200 | 17.615.258 | 253 | 0 | 0 |
| X5201 | 17.619.435 | 253 | 6 | 0 |
| X5202 | 17.623.682 | 253 | 13 | 0 |
| X5203 | 17.628.506 | 252 | 20 | 1 |
| X5204 | 17.631.932 | 252 | 22 | 0 |

Timer1 wird bei 17.626.011 fällig und bei 17.626.153 ausgewählt.
Die beiden Z-Flanken liegen bei 17.627.674 und 17.627.758. Nach
der Rückkehr bei 17.628.504 stimmen Ist- und Sollkorrektur bei
−4 überein. Das letzte Byteende plus 1.919 liegt bei 17.630.961.
X5204 belegt deshalb nur den Folgeablauf. Für X5201 bis X5204
prüft die zusätzliche Liste `extra` auch den 32-Bit-Wert bei
0x0208. Diese Beobachtungen lassen andere Lagen des Pulses offen.
Die [Bewegungsrechnung](wait_rxfullx.md) muss die Alternativen
berücksichtigen.

## Ring und Timer

Die zwölf Haupteintritte liegen an freien Grenzen nach Timer1-RETI.
Die 15 vollständigen Referenzeinträge N129 bis N143 stammen aus
dem [Speicher X4896](wait_rxnexttailcut.md). Die Prüfung nimmt
den abgearbeiteten Anteil von N129 für den Tabellenvergleich
zurück und vergleicht jeden aktiven Eintrag mit beiden Nachfolgern.

Alle zwölf Fenster haben einen Füllstand von 40. Zwischen den
Fenstern fällt er auf mindestens 39. Von X4896 bis einschließlich
des N187-Fensters sind zwölf Entnahmen und zwölf Veröffentlichungen
in jeder der vier Pausenspuren belegt. Bei N180 ist der COMPA
zum Eintritt noch aktiv.

Der gemeinsame Prüfer `Block` verbindet die Folgeabschnitte über
die vollständige Ergebniszeile des Vorgängers, das letzte
Speicherabbild und das jeweilige Zeitraster. Die
[Tests](wait_rxfullcut_test.py) prüfen alle Schritte, eine fehlende
Z-Flanke und die Ablehnung eines vertauschten Speicherabbilds.
Die Schnittlagen belegen die konkreten Eingänge. Gemeinsame
RX-Fristen und eine Freigabe am Gerät bleiben gesonderte Aufgaben.

## Wiederholung

`joint.wait_rxfullcut` erhält die Ergebniszeilen POSTFG,
MORECUT, MORESPAN und TURNGRID, das Verzeichnis der vier
Pausenspuren, die Ergebniszeilen SHIFTGRID, TAILGRID,
NEXTTAILGRID und FULLGRID und die sechs Simulationseingaben
in der Reihenfolge von [TURNCUT](wait_rxturncut.md). Die
Ergebniszeilen enthalten LF. Für Folgeabschnitte kommt die
jeweils nächste Kalenderzeile direkt vor den sechs Eingaben hinzu.

SHA-256 von `WAIT_RXFULLCUT` samt LF
`139a7d8cba34dc09d898de5d910cff6b3c0847f49601c5bd8c7c9dac992b5605`.
