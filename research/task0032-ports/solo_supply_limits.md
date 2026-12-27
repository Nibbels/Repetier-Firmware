# RF2000 Solo · Bis wann lässt sich G1 5800 noch verbinden?

**Der letzte mögliche Anschluss liegt in der Referenz vor dem Leerstand, aber lange nach dem Verfall der Nachschubschätzung. In beiden Versuchen ist die Queue schon leer, wenn die Schätzung verfällt.** Die drei Fristen lassen sich folglich auch bei identischem Restweg nicht durch eine gemeinsame Altersgrenze ersetzen.

## Drei Fristen ab der Aufnahme von G1 5799

Der [Test](solo_supply_limits.py) wiederholt die [Fahrt mit 6.000 G1](solo_burst.md) ohne E und mit vier X-Schritten je Zeile bei F5880. Die ersten acht Abstände betragen je 83 ms, dann 73 ms bis einschließlich G1 949 und ab G1 950 je 1 ms. Nur der Abstand vor G1 5800 wird ersetzt. Bei Beginn dieses Abstands bleiben in allen drei Fällen 39 Doppelplätze mit 312 X-Schritten. Alle Zeiten laufen ab der Aufnahme der vorherigen Bewegung. Im idealen Hostmodell gewinnt der Timer bei Gleichstand.

| Regel | Erste Zeit mit Alter > 1.000 ms in Takten | Erste Zeit mit nur zwei Plätzen in Takten | Erste Zeit ohne Bewegung in der Queue in Takten | Größter ganzer Abstand mit positiver Eintrittsrate |
|---|---:|---:|---:|---:|
| Unverändert | 8.894.591 | 87.703.912 | 92.740.960 | 5.481.494 µs |
| [Kurze Abstände](solo_burst.md) | 15.395.673 | 7.281.653 | 7.687.034 | 455.103 µs |
| [Wechselnde Abstände](solo_phase.md) | 15.585.563 | 5.113.412 | 5.414.926 | 319.588 µs |

- **Schätzung.** G1 5800 schließt das siebte Intervall seit Fensterbeginn. Ab einem Alter von 1.001 ms verwirft der Filter das Fenster. Ein Takt davor und genau an dieser Grenze hat die Referenz 36 Plätze und eine Eintrittsrate von 54 Schritten/s. Die neue Obergrenze steigt von 54 auf 14.939. In beiden Versuchen ist die Queue zu diesem Zeitpunkt bereits leer. Die vier Plätze beim Messen stammen aus dem erneuten Anlauf.
- **Anschluss.** Einen Takt vor dem Absinken von drei auf zwei Plätze ist die Eintrittsrate 54, 339 bzw. 339 Schritte/s. Genau mit dem Absinken ist sie null. Die inneren Halte steigen von 13 auf 14, die Leerläufe bleiben bei neun. Dann sind 23.180 X-Schritte ausgeführt und 16 offen.
- **Leerstand.** Einen Takt davor und genau zum Leerstand sind es 16 innere Halte. Nur der zweite Fall erhöht die Leerläufe auf zehn. Dabei endet die gesamte Fahrt in allen drei Versuchen früher als bei durchgehend 1 ms Abstand. Die Gesamtzeit allein würde den zusätzlichen Halt und den Leerlauf übersehen.

## Gültigkeit für die Zwischenzeiten

Der Test lässt zunächst das jeweilige Präfix ohne Nachlieferung auslaufen. Jede Freigabe beginnt ein neues Zeitintervall. Die Altersgrenze teilt zusätzlich eines der Intervalle in der Referenz. Für die positive Eintrittsrate von G1 5800 gilt in dieser Folge die strikte Grenze `Abstand in Takten < Zeitpunkt des Absinkens auf zwei Plätze`.

Die Eingaben der Planung bleiben innerhalb jedes nicht leeren Intervalls gleich. Es gibt keine Extrusion, keinen Richtungswechsel und keinen Neuaufbau aus leerer Queue. Bis zur Aufnahme läuft ausschließlich die vorbereitete Bewegung. Die Belegung ist konstant. Die Zeit beeinflusst das neue Profil in `prepareCheckedMove` nur über die Gültigkeit der bestehenden Schätzung. Ab drei Plätzen bleibt der hinterste Eintrag unverändert und ist bereits doppelt belegt. `updateLookahead` kann ihn mit dem neuen Eintrag verbinden. Bei einem oder zwei Plätzen schließt die erste Prüfung den Zugriff aus. Die Messung in `recordSupply` erfolgt erst danach.

Der Test spielt den ersten und letzten Takt aller 40, 39 und 39 Intervalle bis zum Leerstand erneut ab. Er vergleicht die Eintrittsrate und die Obergrenze an beiden Enden. Für die sechs Takte unmittelbar vor und an den drei Grenzen sowie die normale Fahrt prüft er je Regel zusätzlich alle 5.799 vorangegangenen Angebote und Aufnahmen auf Gleichheit. Die Aussage betrifft die geplante Eintrittsrate an genau diesem Übergang. Spätere Änderungen, Interruptkosten und Leitungslaufzeiten sind damit nicht abgedeckt.

## Konsequenz für die Zeitreserve

Zum Absinken auf zwei Plätze müssen hier 37 Doppelplätze mit 296 Schritten abgearbeitet sein. Soll bei einer Pause von 500 ms dieser Anschluss noch möglich sein, müssen diese 296 Schritte länger als 500 ms dauern. Bei 152,38 Schritten/mm entspricht das einer mittleren Geschwindigkeit unter rund 3,885 mm/s in diesem Abschnitt. Bei 2 s wären es unter rund 0,971 mm/s. Das sind Bedingungen für die jeweilige Pause bei festem Restweg. Sie sind weder ein allgemeines Geschwindigkeitslimit noch eine Vorgabe, jede beliebige Pause zu überbrücken. Eine Regel, die während der Pause den verbleibenden Weg neu einteilt, braucht einen eigenen Nachweis.

## Wiederholung

Mit den [Ausgangsdaten des Platztests](solo_space_host.md) und aktiven Assertions ausführen.

```sh
python3 -B "$R/solo_supply_limits.py" "$CURRENT" "$ARDUINO"
```

Der Test verwendet nur die drei Hostmodelle. Die Takte bezeichnen die simulierte Zeit des idealen Timers bei 16 MHz.
