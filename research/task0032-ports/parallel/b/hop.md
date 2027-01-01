# Ausblendende · Geplanter Wiedervorschub im Z-Hub

**Eine geplante weitere XY-Drucklinie ist für den Unterschied
nicht erforderlich.** Wird beim Z-Hub bereits ein reiner
Wiedervorschub oberhalb der bisherigen Schicht geplant, bestätigt
er eine neue Lage. Die spätere Rückkehr auf die alte Höhe bleibt
zunächst als offener Kandidat stehen. Das beeinflusst die
Kompensationsberechnung schon an der noch laufenden Druckbahn.

[Prüfer](hop.py) auf Arduino #3000 und Native #1436 mit demselben
Start wie bei der [periodischen Probe](contour_period.md).
X65 Y40 Z2,25, E0, bestätigtes Schichtpaar 2.560 und 2.880,
Ausblendende 2.880, ECMP 419.430 Einheiten von 2⁻²³, Rest null.
Fünf dekodierte G1, Ziele absolut in mm.

| G1 | Ziel | Zweck |
|---|---|---|
| 100 | X65,25 E0,125 F150 | Drucklinie |
| 101 | E0 F300 | Rückzug |
| 102 | Z2,50 F300 | Anheben |
| 103 | E0,125 F300 | Wiedervorschub |
| 104 | Z2,25 F300 | Rückkehr zur Druckhöhe |

In allen Fällen liegen die ersten drei Bewegungen vor Ausführung
in der Queue. Früh sind auch die beiden letzten bereits geplant.
Spät werden sie erst nach Abschluss von G1 100 geplant. Die dritte
Variante vertauscht die letzten zwei Ziele und plant wie bei früh
alle fünf vorab. Der aktive Eintrag bleibt bytegleich.

Zeitnull ist das Ende der ersten X-Ausführung mit einer
Grundbuchung. Der Prüfer setzt den fälligen Kompensationsmerker
und ruft die verknüpfte periodische Funktion auf. Bis zu diesem
Zeitpunkt sind Z, ECMP und der erste übertragene Anteil gleich.

| Planung | Z bestätigt bei Neuberechnung | ECMP danach | Netto E für G1 100 | Q23-Rest |
|---|---:|---:|---:|---:|
| Wiedervorschub oben, früh | 3.200 | 0 | 35 | 419.430 |
| Wiedervorschub oben, spät | 2.880 | 419.430 | 36 | 6.291.442 |
| Wiedervorschub unten, früh | 2.880 | 419.430 | 36 | 6.291.442 |

Am Ende des Vergleichs sind alle vier Folgebefehle noch in der
Queue. Die erste Linie hat 38 X-Flanken ausgeführt, E-Saldo und
Vorhalt sind null. **Noch kein Rückzugs-, Z- oder Wiedervorschubpuls
wurde gebucht.** Entscheidend ist hier der positive ganzzahlige
E-Weg bei der [Schichtbestätigung im Planer](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Motion.cpp#L216-L220).
Eine Änderung allein an der ECMP-Buchung während des Rückzugs
würde diese zeitliche Abhängigkeit nicht beseitigen.

Die Probe ist funktional, ohne Zeitbehauptung zum konkreten
Nachschub. Ausführung als Modul `parallel.b.hop` mit denselben
drei Eingaben wie [restart](restart.md). Die Reihenfolge mit
Wiedervorschub oben ist ein Grenzfall. Ein beim Absenken bereits
abgeschlossener Z-Hub bestätigt hier keine neue Lage.
