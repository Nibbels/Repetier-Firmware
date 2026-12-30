# X44 · Timer0 am Temperaturtermin B28152 und im folgenden Intervall

**In N66 kostet der schwerste einzelne COMPB 339 Takte. Für beide
Dienste des Paars O7667 und B28152 genügen zusammen 365 Takte.**
Der Überlauf beginnt auf dem [vorigen Raster](wait_rxbrakegrid.md)
und bleibt am Start des neuen Abschnitts als mögliche Vorlast
erhalten. Die Angaben sind CPU-Takte relativ zu C = 120.474.342
auf Arduino #2995. Sie gelten für die Flagtermine, die Auswahl
darf später erfolgen.

| Dienst | Flag ab C | Relativ zum ersten Byteende N66 | Eigene Takte bis RETI |
|---|---:|---:|---:|
| O7667 | +5.178.010 | −323 | 85 |
| B28152 | +5.178.074 | −259 | 280 |
| B28153 | +5.182.170 | +3.837 | 270 |
| B28154 | +5.186.266 | +7.933 | 339 |
| B28155 | +5.190.362 | +12.029 | 339 |

B28152 setzt die beiden periodischen Bits. Die erste folgende
ADC-Veröffentlichung steht erst bei B28160 an. Das letzte Byte
von N66 endet bei +5.191.773. Selbst die Reserve von 1.919 Takten
endet vor O7668 bei +5.194.394. Die Kosten einer bereits begonnenen
oder neu fälligen Temperaturverwaltung im Vordergrund müssen
zusätzlich angesetzt werden.

## Paketfenster

Der [Prüfer](wait_rxpostgrid.py) kontrolliert alle 242 Byteenden
in den vier Referenzfahrten. Bei der Leserechnung mit höchstens
1.919 Takten ab dem ersten Ende einer Folge und 33 Takten von
der RX-Auswahl bis UDR0 beträgt die Spanne bis zur letzten Auswahl
1.886 Takte. Für die letzte mögliche Auswahl eines Pakets reichen
1.246 Takte ab dessen letztem Byteende. Eine Folgelesung setzt
ein weiteres Byteende im Abstand von mindestens 640 Takten voraus.

Unter den Antwortgrenzen 1.917 für COMPB und 2.109 für den Überlauf
umfasst jede einzelne Auswahlfolge damit höchstens 3.995 Takte
zwischen den betrachteten Flagzeiten. Das ist weniger als
4.096 − 64. Es können somit höchstens je ein COMPB und ein Überlauf
stören. Im gemeinsamen Fall liegen genau 64 Takte zwischen ihren
Flags. Die angegebenen Antwortgrenzen sind Voraussetzungen für
die folgende Tabelle. Für jeden Eintrag sind sie beim Anschluss
an Timer1 und COMPA zu prüfen.

| Paket | Erster Abschluss ab C | Maximaler Einzelpreis | COMPB des Paars | Paarpreis |
|---|---:|---:|---:|---:|
| N66 | +5.178.333 | 339 | B28152 | 365 |
| N67 | +5.333.686 | 495 | B28192 | 575 |
| N68 | +5.489.333 | 339 | B28228 | 350 |
| N69 | +5.612.255 | 339 | B28260 | 350 |
| N70 | +5.727.510 | 493 | B28288 | 573 |
| N71 | +5.883.644 | 339 | B28324 | 350 |
| N72 | +6.013.700 | 339 | B28356 | 350 |
| N73 | +6.226.451 | 339 | B28408 | 350 |
| N74 | +6.393.978 | 339 | B28452 | 350 |
| N75 | +6.510.866 | 495 | B28480 | 575 |
| N76 | +6.625.364 | 339 | B28508 | 350 |

## Unabhängig von der Paketlage

Der Kalender beginnt mit O7666 bei +5.161.626 und endet einen Takt
vor B28543 bei +6.779.609. Die Überlappung mit dem vorigen Kalender
ist deckungsgleich. Neu sind 391 COMPB und 97 Überläufe mit
höchstens 122.524 bzw. 7.770 eigenen Takten. Die [Heizfristen](wait_rxpostlease.md)
decken das Intervall einschließlich der 2.528 Takte für den möglichen
Nachlauf von COMPB. Es gelten weiterhin das [ruhige Profil](wait_rxpoll.md),
die warme ADC-Probe und das ungestörte Timer0-Raster.

* Für COMPB gelten höchstens 498 Takte, ohne ADC-Veröffentlichung
  höchstens 407. Der Feature-Tick B28348 bei +5.980.890 kostet 267.
* O7667, O7709 und O7750 kosten jeweils 85 Takte, alle übrigen 80.
  Das schwerste Paar liegt zwischen N70 und N71. B28320 und O7709
  kosten zusammen 498 + 85 = 583 Takte.
* Der [verknüpfte Graph](wait_rxcruisegrid.md) prüft 19 verschiedene
  Einschränkungen über 17.013 Zustände. In allen vier Fahrten blieben
  die eigenen Dienstzeiten innerhalb dieser Grenzen. Vom Flag bis RETI
  betrugen die beobachteten Höchstwerte 591 für COMPB und 792 für
  den Überlauf. Diese Beobachtungen liefern keine allgemeine
  Antwortgrenze.

## Wiederholung

Der Prüfer erwartet mit aktiven Assertions die Quellen der
Graphwerkzeuge, das #2995-Archiv, den Ordner der vier Referenzspuren
und die beiden Ergebniszeilen `BRAKEGRID` und `POSTLEASE` mit LF
in einzelnen Dateien. Die [Gegenproben](wait_rxpostgrid_test.py)
prüfen unter anderem die Ränder des gemeinsamen Fensters,
die Überlappung mit dem Vorgänger und die drei längeren Überläufe.
SHA-256 von `WAIT_RXPOSTGRID` mit LF
`f7a6932e0deacc41832f39aada24e258a51877511be82e01dcc7089a0602f98e`.
Keine Hardwarefreigabe.
