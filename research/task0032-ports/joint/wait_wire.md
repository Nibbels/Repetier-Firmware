# X44 · Welche Byteenden die fünf Abschaltfälle abdecken

**Bei der Bewegungsabschaltung reicht das Ende des dritten Bytes
ab Takt 1.325, bei der Druckgrenze ab 1.333** unter den folgenden
Bedingungen. Der Abstand einzelner Bytes darf weiter 640 Takte
betragen. Endet schon das erste Byte mindestens 45 bzw. 53 Takte
nach TX-Auswahl, ist die jeweilige Vorgabe für das dritte Byte bei
ununterbrochener Übertragung erfüllt. Bei den anderen drei Paaren
reicht die Lage des ersten Byteendes innerhalb des TX allein nicht.

Der [Prüfer](wait_wire.py) behandelt genau die fünf
[restlichen Fehlerübergänge](wait_window.md) bei echtem Warten.
Er verwendet die bisherige RX-Folge einschließlich leerem Empfänger
bei Auswahl von TX, erstes Byteende während TX, warmem Timerbetrieb
und den 10.196 gemeinsamen Phasen auf Arduino #2995. Alle Zeitangaben
sind CPU-Takte ab TX-Auswahl. Eine Zeile beschreibt **eine Kombination
aus Ankunftsgrenze und Timerbedingung**. Ein späterer Timer1 kann
eine frühere Byteankunft nicht automatisch ausgleichen.

| Vordergrund | Drittes Byte ab | Über 1.280 | Nächster Timer1 ab | TCNT1 bei TX bis | Offene Phasen einen Takt unter der Bytegrenze |
|---|---:|---:|---:|---:|---:|
| Einstellungen `0x1168a` | 1.448 | 168 | 2.409 | 587 | 10.196 |
| Bewegung `0x246d0` | 1.325 | 45 | 1.463 | 1.533 | 10.196 |
| IN vor Abschalten `0x27810` | 1.715 | 435 | 2.493 | 503 | 98 |
| Abschalten `0x27812` | 1.719 | 439 | 2.494 | 502 | 49 |
| Druckgrenze `0x33072` | 1.333 | 53 | 1.466 | 1.530 | 10.196 |

Die Tabelle gilt für TX bis 84. Mit dem getrennten Markernachweis
für TX bis 74 sinken die Zeitgrenzen für Byte drei und Timer1 um je
zehn Takte. Für alle Zeilen gilt COMPA ab 1.179, der alte gesperrte
Timer1-Rückweg ab `0xec26` bis 618 und die
[Z-Frist](wait_deadline.md) mit freien Abschlusstests. Die
TCNT1-Spalte setzt eine gespeicherte Zeitbasis bis 3.002 oder die
entsprechende Grenze der Summe mit dem Zählerstand voraus.
Der jeweilige Mindestabstand muss **auch bei einem Fehler** bis zur
letzten erforderlichen Auswahl gelten. Ein vorgezogener Folgeeintritt
in einen anderen Terminalpfad ist durch diese Rechnung nicht abgedeckt.
Bei unveränderter Uhr und unverändertem TOP lässt sich dafür die
Zählergrenze verwenden. Ob sie im jeweiligen Vorlauf möglich ist,
bleibt gesondert nachzuweisen.

## Alternative mit kürzerer Timer1-Frist für alle fünf Paare

| Zweites Byte ab | Drittes Byte ab | Timer1 ab | TCNT1 bis | Frühester COMPB und Timer0-Überlauf | Phasen |
|---:|---:|---:|---:|---:|---:|
| 1.580 | 2.220 | 1.498 | 1.498 | 1.498 | 10.196 |
| 640 | 1.663 | 1.581 | 1.415 | 1.581 | 10.000 |
| 640 | 1.531 | 1.664 | 1.332 | 1.664 | 9.668 |

Zum Beispiel kosten TX, alter Timer1, die längste Sperre und RX
höchstens `84 + 618 + 795 + 82 = 1.579`. Am vorangehenden IN gewinnt
RX sogar schon vor der Sperre. In der zweiten Zeile reicht der
Abstand bis zur zweiten Rückkehr, in der dritten bis zur dritten.
Keine Zeile verlangt das Senden zusätzlicher Bytes. Endet das Paket
früher, zählt der Abstand zur tatsächlichen Fortsetzung.

## Zeitmodell

Die Sperren mit und ohne [E-Abschaltung](../solo_tx_fg_terminal.md)
bleiben getrennt. Ohne Abschaltung reichen selbst für den zweiten RX
weniger als 1.280 Takte. Nach Abschaltung ist OCIE0A gelöscht, ohne
erneute Freigabe. Beim IN vor CLI gewinnt zuerst RX. Bis zur siebten
Auswahl gelten die [COMPB-Zeiten nach dem Heizwiderruf](../solo_tx_heat_off.md)
mit wacher CPU. Der [Vektoreintritt](timer.md) ist genau einmal pro
Dienst berücksichtigt. Die vier Preise sind 654, 740, 723 und 723.
Innerhalb der geprüften Folge können höchstens ein COMPB und ein
Überlauf von Timer0 gewinnen.

Für einen Aufschub D von Byte drei liegt dessen frühestes Ende bei
1.280 + D. Das zweite Byte bleibt ab 640 erlaubt. Für den r-ten RX
muss der Lesezugriff strikt vor `(r + 1) × 640 + D` liegen.
Die erste Lücke ist bei einer Rückkehr vor 640 erreicht, für r ab
zwei bei Rückkehr vor `r × 640 + D`. Die Präfixsuche und eine
unabhängige Aufzählung aller 42 Reihenfolgen mit fünf RX vergleichen
die Phasenmasken und die spätesten Auswahlen. Die Zeit bis zu **jeder**
solchen Auswahl ist Teil der Timer1-Bedingung. Auch konkurrierende
Auswahlen sind enthalten, weil RX an jeder Öffnung ebenfalls als
nächster Dienst durchgerechnet wird. Per binärer Suche wird D
bestimmt und der Grenznachbar als Gegenprobe wiederholt.

Mit `python3 -B -m unittest joint.wait_wire_test` die
[Gegenproben](wait_wire_test.py) ausführen. Die Rechnung ändert
weder den Sender noch die Baudrate. Die Ankunftszeiten und die
reale Druckhistorie sind offen. `releaseProof=False`.
