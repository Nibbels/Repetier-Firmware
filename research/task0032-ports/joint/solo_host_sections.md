# X44 · Nachschub am siebten Eckpunkt

Der [Abschnittsvergleich](solo_host_sections.py) zerlegt die
[Kontur auf dem geneigten BedMesh](solo_layers.md) in 64 ganze
XY-Seiten und die 15 Z-Fahrten dazwischen. Die Grenzen sind jeweils
die Freigaben der zugehörigen Bewegungsplätze ab abgeschlossener
Anfahrt. Alle Zeiten beziehen sich auf dieselbe Geometrie im
Programm aus #2995. Die ungestörte V2-Fahrt `mesh` ist der Bezug.

| Versuch | Größte Verlängerung eines Abschnitts | Ganze Kontur länger um |
|---|---:|---:|
| V1 mit Ping-Pong | 0,282 ms | 1,745 ms |
| V1 gepuffert | 0,315 ms | 1,494 ms |
| V1 mit Wiederholung | 0,341 ms | 1,243 ms |
| V2 mit 500 ms Pause ab N119 | 0,189 ms | ca. 0 ms |
| V2 mit 1.000 ms Pause ab N39 | 29,211 ms | 34,051 ms |
| V2 mit 852 ms Pause ab N30 | 63,018 ms | 65,996 ms |
| V2 mit 1.000 ms Pause ab N30 | 179,015 ms | 181,208 ms |

In den drei [Serverfolgen](solo_host_check.md) ist an keiner Seite
und keinem Schichtwechsel eine vergleichbare Verzögerung zu erkennen.
Die Wiederholung nach der beschädigten N48 war 335,590 ms vor der
ersten E-Flanke beendet, noch auf der Anfahrt. Der Fehler ereignete
sich beim Empfang einer späteren Druckbewegung. Der Vergleich misst
keine Mindestgeschwindigkeit innerhalb einer Seite und belegt kein
beliebiges Wiederholungsfenster während laufender Extrusion.

## Warum der Druck trotz eines verbleibenden Eintrags abbremst

Bei der Sekunde Sendepause vor N39 der V2-Fahrt `mesh-drain`
fährt der Drucker in der zweiten Schicht mit N36 bis N38 in
negativer X-Richtung auf Ecke sieben zu. N39 soll dort nach
negativem Y abbiegen. Die [Planung](../../../Repetier/MotionPlanner.cpp)
legt den Auslauf zunächst auf null. Für einen fließenden Übergang
müssen bei beiden Prüfungen noch mindestens drei Einträge vorliegen.
Die ersten zwei sind vor Änderungen geschützt.

| Ereignis | Takt ab Reset |
|---|---:|
| Zwei Einträge übrig, N38 damit geschützt | 137.067.332 |
| Nur noch N38 übrig | 137.312.554 |
| Sendebeginn N39 | 137.614.002 |
| N39 vollständig übertragen | 137.628.082 |
| N39 in Ausführung im Hauptprogramm | 137.635.101 |
| Freigabe am Ende von N38, inzwischen drei Folgeeinträge | 137.797.628 |

Schon das erste Bit kam **34,167 ms nach dem Schutz von N38**.
Bei der letzten Planungsmöglichkeit lag also noch kein Byte von N39 im UART-Puffer.
Vor der Ecke kostet die Abbremsung im Vergleich 4,294 ms, die
abgehende Seite dauert 29,211 ms länger. Das sind zusammen 33,505
der 34,051 ms Mehrzeit. Eine nie ganz leere Queue reicht als
Kriterium für durchgehende Bewegung nicht aus. Die Messung belegt
das Verhalten des aktuellen Planers. Sie sagt nichts darüber aus,
welche Übergänge eine geänderte Planung erlauben könnte.

Die Auswertung benötigt die [V2-Aufzeichnungen](solo_contour.md)
und die [drei V1-Aufzeichnungen](solo_host_check.md). Ab
`research/task0032-ports` beide Ordner in dieser Reihenfolge übergeben.

```sh
python3 -B -m joint.solo_host_sections "$v2" "$v1"
```
