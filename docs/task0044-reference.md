# Task0044 – Vergleich der Bremswege und Hauptachsenwechsel

## Abnahmefrage

Wie viel Geschwindigkeit verschenkt die Vorschau bei vollständig bekanntem Weg, wenn alle Verfahren dieselben Grenzwerte bekommen? Der [Hosttest](../tests/task0044-grid.cpp) ruft den tatsächlichen Planer, die Queue und die skalare Ausführung auf. Er vergleicht jeden Schritt mit einer unabhängig berechneten Grenze. Er führt keine fremde Firmware aus und misst keine Interruptzeiten.

Die Referenzen sind [Marlin 2.1.2.5](https://github.com/MarlinFirmware/Marlin/blob/e5a167aaa0a671ea6d9b9d98dc0518c88d5caed7/Marlin/src/module/planner.cpp#L991-L1122), [Repetier](https://github.com/repetier/RepetierFirmware/blob/7cb3741323ba45537eceb4d54e99b1cbdedf2739/src/ArduinoAVR/Repetier/motion.cpp#L1058-L1152) und [RFx000 vor dem Umbau](https://github.com/Nibbels/Repetier-Firmware/blob/49a60a97eefb5dbd5b5eeea4344f090979c2d070/Repetier/motion.cpp#L707-L780). Marlin propagiert die quadrierte Geschwindigkeit, die beiden älteren Planer nehmen die Wurzel. Die mathematische Rückwärts- und Vorwärtsgrenze ist bei identischen Randwerten dieselbe. Die freien Vorschauabschnitte, langsamen Endgeschwindigkeiten, Eckmodelle und die Reaktion auf knappe Queue unterscheiden sich in den vollständigen Systemen. Der Vergleich isoliert die Wegrechnung.

## Gemeinsames Modell

37 vorgelegte, einzeln gespeicherte Segmente. Zwei Platzhalter schützen das vordere Ende beim Aufbau und werden vor dem ersten Schritt entnommen. Kein weiterer Nachschub, Start und Ende in Ruhe, keine Extrusion. 160 Schritte/mm, Beschleunigung 152.380 Primärschritte/s² und maximal 9.600 Primärschritte/s. Das sind 60 mm/s auf X und rund 79,73 mm/s auf der Diagonalen 8 × 7. Die beiden Richtungen eines Achswechsels haben jeweils dieselbe Länge. Der zulässige XY-Sprung beträgt 10 mm/s abzüglich der vorhandenen Rundungsreserve von sechs Schritten/s für beide Achsen zusammen. Ein Profilvergleich mit anderen Grenzwerten wäre nicht aussagekräftig.

An jeder Position p ist die Obergrenze für das Geschwindigkeitsquadrat das Minimum über alle Grenzen j von `v[j]² + 304760 × |p − p[j]|` und der örtlichen Sollgrenze. Positionen zählen Primärschritte. Für den Bremsweg allein werden nur die Punkte ab p ausgewertet. Das ist eine direkte Suche über alle Grenzen ohne Übernahme des Warteschlangenalgorithmus. Die ideale Schrittzeit ist zweimal der Kehrwert der Summe beider Endgeschwindigkeiten. Die tatsächlich angeforderten Perioden werden separat gegen ganzzahlige Wurzeln und Aufrundung auf 16-MHz-Takte geprüft.

## Ergebnis am 40er-Ring

| Folge | Ausgänge unter der Grenze von 37 | Modell in ms | Angefordert in ms |
|---|---:|---:|---:|
| 8 Schritte gerade | 0 | 88,148 | 88,181 |
| 8 und 7 abwechselnd | 0 | 85,426 | 85,459 |
| 8, jedes 13. Segment 40 | 0 | 97,211 | 97,245 |
| 8, Segment 10 und 28 auf 3.200 Schritte/s begrenzt | 0 | 99,335 | 99,362 |
| 2 Schritte | 0 | 44,074 | 44,091 |
| 4 Schritte | 0 | 62,330 | 62,354 |
| X nach Y nach dem 18. Segment | 8 | 115,063 | 115,950 |
| X und Y abwechselnd | 0 | 281,501 | 281,654 |
| 8 × 7 nach 7 × 8 nach dem 18. Segment | 18 | 88,202 | 110,436 |
| 8 × 7 und 7 × 8 abwechselnd | 36 | 88,237 | 181,793 |
| Durchgehend 8 × 7 | 0 | 88,148 | 88,181 |

Keine Überschreitung der Geschwindigkeits- oder Beschleunigungsgrenze. Bei allen 222 geraden Segmentenden stimmt das Quadrat der erreichten Geschwindigkeit exakt. Ein separater Rechenvergleich für diese sechs Folgen mit gerundeten binary32-Zwischenergebnissen in Primärschritten ergab gegenüber der direkten Suche null Abweichung für die quadratische Rekursion und weniger als 0,000007 mm/s für die Wurzelrekursion.

**Verbleibende Grenze.** Ein flacher Wechsel der Hauptachse beendet in [sameGrid](../Repetier/MoveQueue.cpp) die erweiterte Vorschau. Die Paargrenze erzwingt im Einzelwechsel rund 12,96 mm/s anstelle der rechnerisch erreichbaren 52,95 mm/s. Bei der 90°-Ecke passen 4,98 mm/s zu beiden Verfahren. Eine pauschale Erhöhung von Jerk oder Beschleunigung würde die Ursache verfehlen. Ein späterer Übergang über die Achsgrenze muss die Änderung beider XY-Komponenten, die E-Projektion, die erreichbare Ausstiegsrate und den Abbruch mit bereits reserviertem Nachfolger absichern. Die ideale Zeit ist keine Vorhersage für einen echten Druck.

## Abgrenzung zur Nachschubänderung

Die Änderung bei 32 belegten Plätzen berührt eine andere Frage. In 126 gemischten Hostpaaren gegenüber [B2](https://github.com/Nibbels/Repetier-Firmware/commit/3607421a749d1f18471d694dd61636c3f0544f2e) sanken die E-Rückpulse in 19 Fällen, in drei stiegen sie, in 104 blieben sie gleich. Größter Anstieg von 25 auf 33 bei abwechselnd 0,05 und 0,25 mm und 6,25 ms Abstand. Längste relative Mehrzeit knapp 4 % bei jedem 13. Segment mit 0,20 mm und 2,60 ms Abstand.

Ergänzende lokale Stichprobe mit dem [XY/E-Replay](../research/task0044-lookahead/trace_replay.py) und idealer Timerbedienung. Aus 15 privaten Eingaben je das nominell kürzeste durchgehende Zeitfenster mit 64 bzw. 256 positiven G1, soweit vorhanden, und die längste Folge mit mindestens 40 G1 unter je 0,20 mm. Das ergibt 27 Ausschnitte. Pro Ausschnitt 20 vorgelegte Befehle, danach 1,10 / 2,60 / 3,80 / 6,25 ms Abstand und L0 / L20 / L32 / L40, E-Rest null. Der Versuchsraum entsprach 230 × 245 mm bei 152,38 Schritten/mm, damit die alte 27.200-Schritt-Grenze der Testumgebung keine X-Ziele abschneidet. Die Firmware blieb unverändert. Alle 432 Paare lieferten dieselben Prüfsummen der Timer1-Perioden, X/Y-Schrittzahlen, E-Bilanzen, Rückpulszahlen und Laufzeiten. In 41 Läufen wurde bei mindestens 32 Plätzen ein Nachschubwert verwendet. Diese Stichprobe vergleicht zwei Stände mit derselben Hauptachsengrenze. Sie prüft weder den Gewinn einer geänderten Eckregel noch das vollständige Druckprogramm.
