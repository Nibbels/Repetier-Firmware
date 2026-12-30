# X44 · Die beiden Advance-Impulse beim Übergang N15 auf N16

**Vor dem ersten X-Flag von N16 ist COMPA wieder gesperrt.**
Vom Anker in X1402 bis zum letzten RETI von COMPA reichen 14.276
Takte. Das nächste Flag folgt frühestens nach 14.655 Takten.
Die Differenz beträgt 379 Takte. Das ist eine relative Schranke
für den [geprüften Übergang](wait_rxjoin.md) auf Arduino #2995.

## Bedingungen und Timer1

Der [Prüfer](wait_rxjoinservice.py) setzt den
[Vorlauf bis N57](wait_rxbrakeend.md), die dortigen
Schreiberbedingungen und N16 und N17 in der beschriebenen Form
voraus. Der Ring bleibt belegt, die E-Sperre frei, die Richtung
des Extruders positiv und die Skala neutral. Die Z-Korrektur ist
ausgeglichen. Der Übergang samt den betrachteten Diensten muss im
[Timer0-Kalender](wait_rxbrakegrid.md) liegen. Die Rechnung endet
beim nächsten Bewegungsvergleich und behandelt keine spätere
Reaktivierung.

Mit dem breiten [Vordergrund](wait_rxmotionfg.md) und den neuen
Timer1-Pfaden bleiben die Antwortgrenzen 1.599 Takte bis zur
COMPA-Auswahl, 1.917 bis zum Abschluss von COMPB und 2.109 bis
zum Ende des Überlaufs. In 14.700 Takten nach Timer1-Auswahl
reichen einschließlich der einmaligen Freigabe und 4.212 eigenen
Takten höchstens 13.721 Takte bis RETI. Der endgültige TOP bleibt
selbst mit der Auswahlverzögerung 1.220 und der neuen Periode
14.659 unter 32.768. Vom letzten Zählerlesen bis RETI sind es
höchstens 115 Takte.

## Vom Anker bis zur Freigabe

Der Anker steht unter Interruptsperre. Die vorherige E-Folge
ist beendet. Bis zur TCNT0-Probe läuft kein COMPA. In 4.300
Takten können höchstens zwei COMPB und ein Überlauf stören,
auch mit Rückgriff auf noch offene Flags. Nur einer der beiden
aufeinanderfolgenden COMPB kann eine ADC-Veröffentlichung enthalten.

Der späteste TCNT0-Zeitpunkt ab Auswahl minus frühestem Anker
ergibt 1.880 − 575 = 1.305 eigene Takte. Wie in der
[Dienstzählung](wait_rxsettle.md) sind zehn RX und zehn TX
zulässig. Der Vordergrund kann währenddessen kein Byte hinzufügen.
Insgesamt reichen 1.305 + 10 × 166 + 563 + 407 + 85 = 4.020
Takte. Die Rechnung schließt sich innerhalb der angesetzten 4.300.

## Nach der TCNT0-Probe

N16 beginnt mit Vorhalt zwei und ohne Richtungswartezeit.
Mit den verknüpften [COMPA-Zeitpunkten](wait_rxfirste.md) und
jeweils voller Auswahlverzögerung ergeben sich über alle 64
Ticklagen folgende späteste Zeitpunkte ab Ende der Probe.

| OCR0A-Abstand | Erster Impuls | Zweiter Impuls | Sperrdienst beendet |
|---|---:|---:|---:|
| 0 | 1.778 | 5.938 | 10.128 |
| 1 | 1.842 | 6.002 | 10.192 |
| 2 | 1.906 | 6.066 | 10.256 |

Selbst 4.020 + 10.256 bleibt vor der Periode abzüglich vier
Takten. Damit gibt es vor dem Ende der Folge keine weitere
Buchung aus N16. Die [Tests](wait_rxjoinservice_test.py)
umfassen auch die strikten Zeitgrenzen. Sechs Ergebniszeilen
gemäß `PINS` ergeben für `WAIT_RXJOINSERVICE` samt LF SHA-256
`3de5cb6375cc439b5b38d45ae6a83122c16f301b1581b5ec149c653f410d47ec`.
