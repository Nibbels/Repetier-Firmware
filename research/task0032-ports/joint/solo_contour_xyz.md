# RF2000-X44 · Maßhaltigkeit über 16 Schichten

Auf #2995 stimmen die vier Ecken jeder Schicht in `steady`, `pause`,
`mesh` und `mesh-pause` mit der absoluten Sollposition überein.
Das sind 256 Vergleiche. Auch die 500-ms-Pause vor N119 ändert die
Eckkoordinaten nicht. Für die Z-Korrektur gilt an den Ecken folgendes
Ergebnis in Schritten.

| Schicht | Soll-Z | Korrektur ab X9,40 | Korrektur ab X33,17 | Motor-Z ab X33,17 |
|---|---:|---:|---:|---:|
| 1 | 256 | 0 | −7 | 249 |
| 2 | 410 | 0 | −4 | 406 |
| 3 | 563 | 0 | −2 | 561 |
| 4 | 717 | 0 | 0 | 717 |
| 16 | 2.560 | 0 | 0 | 2.560 |

## Wie die Eckpunkte erkannt werden

Die [Auswertung](solo_contour_xyz.py) beginnt am bekannten
[V2-Eintritt](solo_contour.md). Sie summiert die steigenden
Schrittflanken mit der jeweils aktiven Richtung. Die XY-Anfahrt
führt zu (1.432, 194) oder (5.054, 194). Es folgen 64 Strecken
mit Richtungswechseln. Zu jeder Strecke gehört die erste Freigabe
eines Queue-Platzes nach dem letzten XY-Schritt und vor der
nächsten Strecke. Die Zahl der Freigaben pro Seite wird nicht
vorausgesetzt. [Zwei gleiche Teilstücke können sich einen Platz
teilen](../../../Repetier/MoveQueue.cpp).

Die unabhängige Rechnung rundet die absoluten Maße aus dem
[Profil](solo_contour_job.md) mit 152,38 Schritten/mm für X und Y
und 1.280 Schritten/mm für Z. Die [synthetische Karte](wait_job.py)
liefert am jeweiligen Ort die Korrektur mit höhenabhängiger
Abschwächung. An der Ecke müssen Sollhöhe ohne Korrektur,
Korrekturziel und tatsächlich angewendete Korrektur einzeln passen.
Ein korrekter Motorwert kann eine fehlerhafte Zuordnung verdecken.
Alle Z-Flanken zählen mit, auch während einer leeren Queue.

Die [fünf Tests](solo_contour_xyz_test.py) enthalten unter anderem
eine lokal verschobene Seite mit richtigem Endpunkt und eine
falsche Schichthöhe bei richtigem Motorwert. Der Vergleich gilt
für die geprüften Ecken der simulierten Bahn. Er misst weder
mechanische Schrittverluste noch die Oberflächengüte eines Drucks.
