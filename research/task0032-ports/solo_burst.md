# RF2000 Solo · Kurze Aufnahmeabstände am vollen Puffer

Bei vier gleichen X-Schritten je G1 und einer Schätzung von 48 Schritten/s folgen im [ersten Langtest](solo_rise.md) zeitweise Aufnahmeabstände von 1 und 147 oder 148 ms abwechselnd aufeinander. Die Steuerung kann zwei gleiche Bewegungen in einem Platz zusammenfassen. Dadurch kann eine Aufnahme kurz auf die vorherige folgen, auch wenn der Drucker das Tempo der anderen Aufnahme bestimmt. Die Häufung kurzer Abstände ist ein Indiz für mehr Nachschub. Den tatsächlichen Zeitpunkt, an dem der Sender oder der Parser bereit war, kennt die Regel nicht.

## Versuch

Der [Generator](solo_burst.py) zählt in einem vollständigen Fenster von acht Intervallen die Abstände bis einschließlich 4 ms. Bei mindestens vier solchen Abständen muss am Fensterende genau ein Queueplatz frei sein. Die Schätzung muss unter 64 Schritten/s liegen und trotz höherer Messung durch Abrundung unverändert bleiben. Die Regel erhöht die Schätzung erst nach fünf solchen Fenstern um eins. Bei geringerer Belegung wird der Zähler auch innerhalb des Fensters zurückgesetzt. Die Zeitgrenze von einer Sekunde und alle Bewegungsgrenzen bleiben erhalten.

Die bisherige Schrittsumme für das noch offene Fenster beträgt höchstens 192 und passt in acht Bit. Bei der Aufnahme der letzten Bewegung bleibt die Addition 16 Bit breit. Das vorige Alter im selben Fenster liegt zwischen null und 1.000 ms. Der zusätzliche Zustand gehört nur der Planung im Vordergrund. Der Versuch wurde im Hostmodell untersucht.

## Vergleich der bisherigen Fälle

Die [693 Fahrten ohne E](solo_low.md) enthalten in der Referenz 497 zuletzt unveränderte Schätzungen bei konstant 39 belegten Plätzen. Diese 497 Fahrten werden schneller, bei keiner bleibt die Schätzung auf den letzten 301 Aufnahmen unter dieser Bedingung konstant. Die erfassten Endstände, Leerläufe, inneren Halte und größten X-Lücken bleiben gleich. Von 176 zusätzlichen Fahrten mit und ohne Extrusion und vier weiteren Gegenproben werden 86 schneller. In dieser Gruppe ändern sich weder die übrigen Größen noch die Zahl der E-Rückpulse. Die 1.456 XE-Fälle einschließlich der vier Überschneidungen haben dieselben sieben Ergebniswerte wie die Referenz.

## Wie lange ist ein Anschluss noch möglich?

Der [Prüfer](solo_burst_check.py) führt für jeden Vorlauf einen weiteren Versuch durch, der direkt vor dem zu verzögernden Befehl endet. Der bereits gefüllte Puffer läuft ohne weiteren Nachschub aus. Gemessen wird ab Annahme der vorigen Bewegung. Der erste Zeitpunkt bezeichnet das Absinken der Belegung von drei auf zwei, der zweite den vollständigen Leerstand. Bei Gleichstand erhält der Timer Vorrang. Vor der ersten Grenze reicht die Belegung für einen möglichen Anschluss. Über die Verbindung entscheiden zusätzlich Bewegungsprofil und Geometrie.

Im X-Vergleich folgen auf acht Abstände von 83 ms zunächst 73 ms bis einschließlich G1 949. Danach betragen die Abstände 0,5, 1, 4, 5, 10 oder 60 ms. Vor G1 3.200, 4.000 oder 5.800 einer Folge von 6.000 Bewegungen tritt einmalig eine Pause von 50, 150, 275, 500, 1.000 oder 2.000 ms an die Stelle des regelmäßigen Abstands. Jede Bewegung hat zwei, drei oder vier X-Schritte.

| Ankunft in der Variante | Fälle | Zusätzlicher innerer Halt | Zusätzlicher Leerlauf |
|---|---:|---:|---:|
| Vor dem Absinken auf zwei Plätze | 291 | 0 | 0 |
| Zwei oder weniger Plätze, noch Bewegung | 3 | 3 | 0 |
| Puffer bereits leer | 30 | 30 | 30 |

In allen 162 Fahrten mit 0,5, 1 oder 4 ms sinkt die Laufzeit. Bei 5, 10 und 60 ms bleiben die Messwerte unverändert. Damit kann eine langsame Schätzung schon bei 5 ms Nachlieferung weiter bestehen. Vor G1 5.800 bei vier Schritten und einem Abstand von 1 ms sind in beiden Programmen noch 312 X-Schritte in 39 Plätzen vorhanden. Die Referenz benötigt 87.703.912 Takte bis zur ersten Grenze und 92.740.960 bis zum Leerstand. In der Variante sind es 7.281.653 und 7.687.034 Takte. Bei unverändertem Abarbeiten der vorbereiteten Bewegung überschreitet eine Pause von 500 ms die dort verfügbare Zeit von 480,44 ms.

## Gegenprobe mit Extrusion

Die Erweiterung prüft 248 Fälle mit 5.000 Bewegungen und Advance 20. Dabei werden 0,05 bis zwei E-Schritte je Zeile angefordert. Die Bewegung kann bei gleicher Länge und gleichem E-Wunsch auch dann gepaart werden, wenn beide Zeilen tatsächlich extrudieren. In 30 Fahrten verschlechtert sich mindestens eine Größe. In 23 gibt es mehr E-Rückpulse, in vier mehr Halte, in zwei größere X-Lücken und in acht steigt die Gesamtzeit. Die Mengen überschneiden sich. Zusätzliche Leerläufe treten hier nicht auf.

Bei vier X-Schritten und einem E-Schritt je Zeile, 1 ms Nachlieferung und 1.000 ms vor G1 4.800 liegen die Grenzen bei 15.663.151 und 16.534.961 Takten. Die Ankunft liegt dazwischen und führt zum 14. statt 13. Halt. Die Zahl der Leerläufe bleibt neun. Bei drei X-Schritten und im Mittel 1,5 E-Schritten vor G1 4.000 sind bei 50 ms Pause und 1 ms Nachlieferung noch mehr als zwei Plätze belegt. Trotzdem steigen die E-Rückpulse von 22 auf 24 und der Zeitbedarf von 2.211.751.340 auf 2.223.298.233 Takte. Die Zeitreserve erklärt somit die zusätzlichen Halte dieser Probe, aber nicht alle Nachteile. Keine Übernahme in die Firmware.

## Wiederholung

Die [Eingaben der vorherigen Untersuchung](solo_low.md#wiederholung) für das Hostmodell mit aktiven Assertions verwenden.

```sh
set -eu
for test in 2 3 4 pauses ratios x xe
do
    python3 -B "$R/solo_burst_check.py" "$CURRENT" "$ARDUINO" "$test"
done
```
