# Solo X44 · Nachschub bei langen Folgen ähnlich großer Segmente

**Auch die engste Regel erzeugt bei F5880 zusätzliche Leerläufe.** In einem 96er-Wechsel mit einer Sendepause von 275 ms wächst die größte X-Lücke von 48.338 auf 679.338 Takte. Das entspricht 3,02 bzw. 42,46 ms bei 16 MHz. Die ersten Vergleichsfahrten mit gleichbleibender Nachlieferung hatten diesen Fall verfehlt.

## Drei lokale Varianten

Der [Hostprüfer](solo_tiers_host.py) ändert nur den Zuschlag zur Schätzung und dessen Eingangsgrößen im temporären MotionPlanner. Die beiden geschützten Prüfungen des Vorgängers bleiben erhalten. Ab 32 belegten Plätzen erhöht die Referenz #2995 die Grenze um ein Achtel. Folgende Bedingungen halbieren den Zuschlag auf ein Sechzehntel.

- **tiers** greift bei 32 bis 37 belegten Plätzen. Bei 38 und 39 gilt wieder der volle Zuschlag.
- **stable** verlangt mindestens 40 zuvor erfasste kurze Bewegungen derselben Primärachse mit höchstens einem Schritt Längendifferenz je Nachbarpaar. Die Basisgrenze muss mindestens 128 Schritte/s betragen, damit das Sechzehntel mindestens acht beträgt. Zwei zusätzliche Bytes speichern die letzte Länge und einen bei 40 gesättigten Zähler. Die Länge der neuen Bewegung wird erst nach ihrer Planung in den Zähler aufgenommen.
- **cadence** verlangt zusätzlich, dass die Basisgrenze höchstens 200-mal der aktuellen Schrittzahl entspricht. Damit dauert dieses Segment bei der Basisgrenze rechnerisch mindestens 5 ms. Die tatsächliche Angebotszeit kann davon abweichen.

Die [Fensterprüfung](solo_tiers_window.py) kompiliert die geänderten Originalfunktionen mit UBSan. Sie prüft Serien von 1 bis 41 Aufnahmen bei jeweils 2 bis 64 Primärschritten, alle 162.729 Übergänge auf die nächste Länge und 9.112.824 Grenzberechnungen. Achswechsel, abgelaufene Fenster, ungültige Aufnahmen und der Überlauf der Millisekundenuhr sind enthalten.

## Gegenproben

Im [bisherigen Raster](solo_margin.md) mit 2.596 Fällen je Fassung verbessert tiers beim 32er-Block mit F5880 die Zahl der E-Rückpulse von 30 auf 29 und der inneren Halte von fünf auf vier. Bei F6060 und F6120 kommt je ein Rückpuls hinzu. stable bleibt auf allen 52 Blockfahrten gleich und spart in 52 Folgen kurzer Segmente je einen Rückpuls. cadence ändert nur zwei der 2.596 Ergebnisse. Beide Fahrten brauchen etwas länger und sparen je einen Rückpuls.

Der [Blockvergleich](solo_tiers_blocks.py) verwendet bei F5880 nach der 10-mm-Anfahrt noch 255 G1 mit abwechselnden Blöcken von 0,20 und 0,05 mm. Der Sender bietet zunächst alle 4 ms und ab G1 18 alle 2,5 ms an. Er wartet jeweils ab der vorigen Annahme. Zu 17 Blockbreiten kommen je acht Lagen der 150- und 275-ms-Pause im Abstand von 64 G1 sowie die ununterbrochene Folge. Die 289 verschiedenen Eingaben ergeben folgende Anzahlen von Fahrten mit Verschlechterungen gegenüber der Referenz.

| Regel | Mehr E-Rückpulse | Mehr Leerläufe | Mehr innere Halte | Größere maximale X-Lücke |
|---|---:|---:|---:|---:|
| tiers | 21 | 1 | 8 | 31 |
| stable | 24 | 0 | 1 | 19 |
| cadence | 0 | 0 | 0 | 0 |

Schon eine Vorverlegung der 150-ms-Pause von G1 34 auf G1 33 im 32er-Block führt bei tiers zu 31 statt 25 Rückpulsen und sechs statt vier Halten. Bei stable und 56er-Blöcken mit Pausen vor G1 65, 129 und 193 entstehen 34 statt 31 Rückpulse und acht statt vier Halte.

Im [Raster aller 64 Pausenlagen](solo_tiers_phases.py) für Breiten 1 bis 40 sowie 41, 42, 48, 56, 64, 80, 96, 128 und 255 greift cadence bei 237 von 6.272 Fahrten. Davon ändern sich 197 Ergebnisse. Bei Breiten unter 40 greift die Regel nie. Im 80er-Block mit 150 ms Zusatzpause vor G1 50, 114, 178 und 242 gibt es einen einzigen Eingriff bei 32 belegten Plätzen, 31 Schritten und einer Schätzung von 3.581 Schritten/s. Die Rückpulse steigen von 38 auf 39. In den 3.136 Vergleichen mit wiederholter Pause von 275 ms bleiben Rückpulse, Leerläufe und Halte gleich, während 54 maximale Lücken kleiner werden.

Im [Test mit nur einer Zusatzpause](solo_tiers_gap.py) vor G1 224 variieren auch die Angebotsabstände. Sieben Breiten, sechs Startabstände, zehn Folgeabstände und zwei Pausendauern ergeben 840 Vergleiche. cadence greift in 344 Fällen ein und verändert 342 Ergebnisse. Die Rückpulse steigen in 66 Fällen und sinken in 63. Bei den Leerläufen sind es zwei und vier, bei inneren Halten sechs und 21. Beim eingangs genannten 96er-Block beträgt der Abstand erst 5,5 und dann 5 ms. Der erste Eingriff erfolgt bei 38 belegten Plätzen, 30 Schritten und 5.667 Schritten/s. Es bleiben 7.101 X- und 815 Netto-E-Schritte. Die Rückpulse sinken von 25 auf 23, die inneren Halte von drei auf zwei, die Queue läuft dafür einmal vorzeitig leer.

Das Hostmodell enthält die Bewegungs- und E-Arbeit. Parsing, UART, Planungsaufwand und konkurrierende IRQ-Laufzeiten eines AVR sind hier ausgeklammert. Die G1-Nummern zählen ab der Anfahrt. Die Zusatzpause vor G1 224 ist keine Nachbildung der vollständigen seriellen N238-Fahrt. Keine Hardwareprüfung. `releaseProof=False`.

## Wiederholung

Wie bei der [lokalen Referenz](solo_margin.md) mit Python ab 3.11, C++11, UBSan und aktiven Assertions. CURRENT ist der unveränderte Checkout `1b16d032`, R das Verzeichnis dieser Prüfer.

```sh
set -eu
for test in host window blocks phases gap
do
    python3 -B "$R/solo_tiers_$test.py" "$CURRENT" 2995.zip
done
```
