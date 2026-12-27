# RF2000 Solo · Zwei Entscheidungen für denselben G1

Für [vier X-Fahrten und den Wechsel zu X mit E](solo_transitions.md) stimmen alle 25.000 Nachschubgrenzen und alle Zustände des Schätzers im Hostmodell und im [AVR-Nachspiel](solo_filter_linked.py) überein. Verglichen werden die fünf Felder des zehn Byte großen Zustands unmittelbar vor und nach jedem Eintrag. Der AVR-Zustand bleibt über alle 5.000 Zeilen jeder Fahrt erhalten. Jede Fahrt nutzt alle 40 Plätze.

## Wo die Begrenzung entfällt

Das X44-Abbild aus dem Arduino-Archiv von #2995 wertet bei der Planung zuerst das Alter aus. Bei G1 1209 und null, einem oder zwei geänderten Zielen liefert es 54 Schritte/s. Nach der Aufnahme bleiben 48 Schritte/s als Schätzung stehen. Bei drei Änderungen ist das Fenster vor der Planung schon 1.037 ms alt. Die Nachschubgrenze beträgt dann null, was die Begrenzung aufhebt. Die vom Hostplaner gewählten 14.939 Schritte/s gehen erst in die anschließende Aktualisierung ein. Diese setzt die Schätzung auf null. Mit Extrusionsbeginn tritt derselbe Übergang bei G1 1208 ein.

Der Prüfer führt im verlinkten Programm zwei Abschnitte ab ihren jeweiligen Eingaben bis vor die nächste Entscheidung aus. Die Byte-Adressen gelten für RF2000-X44 aus #2995.

| Abschnitt | Einstieg | Ende exklusiv | Ergebnis |
|---|---|---|---|
| `prepareCheckedMove` für normale Hostbewegungen | `0x21018` | `0x21030` | Nachschubgrenze in Y+1 und Y+2 |
| `recordSupply` in `prepareQueueMove` | `0x2308e` | `0x23108` | Schätzer in SRAM `0x04c0` bis `0x04c9` |

Sprünge außerhalb der angegebenen Adressen, die Uhrabfragen, die Multiplikationen und die Divisionen laufen über den AVR-Interpreter. Die Eingaben aus dem [Hostmodell](solo_space_host.md) liefern unter anderem die Uhrzeit, die Belegung, die Platznummer, die Bewegungsdaten und die vom Planer gewählte Geschwindigkeit. Der Test berechnet weder diese Geschwindigkeit noch die Dauer der Gesamtfahrt auf dem AVR. Im Hostmodell bleiben Uhrzeit und Belegung zwischen den beiden Stellen gleich.

## Gegenproben an der Sekundengrenze

Drei Einzelproben verwenden denselben Ausgangszustand wie G1 1209 ohne geänderte Ziele. Die nächste Grenze hängt vom ersten Uhrwert ab, das Verwerfen der Schätzung vom zweiten.

| Alter bei Planung | Alter bei Aufnahme | Nachschubgrenze in Schritten/s | Neue Schätzung in Schritten/s |
|---:|---:|---:|---:|
| 1.000 ms | 1.000 ms | 54 | 48 |
| 1.000 ms | 1.001 ms | 54 | 0 |
| 1.001 ms | 1.001 ms | 0 | 0 |

Sechs weitere Proben ändern jeweils Belegung, gewählte Geschwindigkeit, Hostkennzeichen, Länge, Primärachse oder Z-Beteiligung. Das Löschen des Fensterzählers lässt den alten Ratenwert im Speicher stehen. Der Test unterscheidet dieses Ergebnis vom Neubeginn mit Zähler eins und Rate null.

## Wiederholung

Die [Eingaben der Hostfahrten](solo_transitions.md#wiederholung) mit aktiven Assertions verwenden. Das Skript liest auch das verlinkte Programm direkt aus dem geprüften Archiv. Für die Laufzeit des Druckers und für verschachtelte Interrupts liefert dieser Teiltest keinen Nachweis.

```sh
python3 -B "$R/solo_filter_linked.py" "$CURRENT" "$ARDUINO"
```
