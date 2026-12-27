# RF2000 Solo · Wenn der Drucker seine eigene Begrenzung misst

**Die unveränderte Schätzung kann nach langsamem Start bei 48 Schritten/s stehen bleiben.** Das lässt sich mit echten Bewegungsbefehlen im Hostmodell erreichen. Eine Änderung am letzten freien Platz behebt den konkreten Stillstand der Schätzung. Bei einer erneuten Sendepause treten jedoch zusätzliche Halte auf. Die Änderung bleibt im Versuch.

## Wie der feste Wert entsteht

Die [Hostfahrt](solo_rise_host.py) beginnt bei leerer Queue und verwendet 5.000 Bewegungen mit je vier X-Schritten bei F5880. Nach der ersten Zeile kommen acht Bewegungen im Abstand von 83 ms. Dann folgen bis Zeile 949 Abstände von 73 ms und anschließend Angebote alle 1 ms. Die Abstände beginnen nach der letzten Annahme. Der Sender kann warten, sobald alle 40 Plätze belegt sind. Die Zeitmessung des Hostmodells bildet die Motorarbeit ab, ohne Kosten für Parser, Planung oder UART.

1. Die ersten 32 Schritte in 664 ms liefern durch Abrundung eine Schätzung von 48 Schritten/s.
2. Kurz vor dem Einreihen stehen ab Zeile 950 durchgehend 39 Einträge im Puffer. Die Obergrenze ist 48 + 48/8 = 54 Schritte/s. Der Drucker bestimmt nun selbst, wann der nächste Platz frei wird.
3. In 205 der 506 vollständigen Fenster brauchen 32 Schritte 592 ms, in den übrigen 301 sind es 593 ms. Die neue Messung ergibt 54 bzw. 53 Schritte/s. Sowohl 6/8 als auch 5/8 ergeben bei der ganzzahligen Filterung null. Jedes Fenster erneuert den Zeitstempel.

Der [Versuch rise](solo_rise_build.py) hebt bei 39 belegten Plätzen einen auf null abgerundeten positiven Anstieg auf eins an. Die bestehenden Grenzen für den Anstieg, die Bewegung und die einzelnen Achsen gelten weiterhin. Die Bedingung greift für jede positive Differenz von eins bis sieben, auch bei hohen Raten. Die Regel kann keine Erholung erzwingen, falls der gemessene Wert die Schätzung nicht übersteigt.

## Vergleich der vollständigen Folgen

| Vorlauf | Extrusion | Erste Abweichung ohne E | Zeit Referenz | Zeit rise | Letzte Schätzung Referenz → rise |
|---|---|---:|---:|---:|---:|
| 73,0 ms | aus | 794 | 375,18 s | 137,60 s | 48 → 1.698 |
| 73,3 ms | aus | 962 | 359,50 s | 145,63 s | 51 → 1.569 |
| 73,0 ms | mit Advance 20 | – | 144,90 s | 113,16 s | 3.993 → 3.993 |
| 73,3 ms | mit Advance 20 | – | 145,17 s | 113,97 s | 3.993 → 3.993 |

Bei 73,3 ms ohne E stimmen alle protokollierten Aufnahmen bis einschließlich Zeile 961 überein, also über den Wechsel der Nachlieferung hinaus. Mit Extrusion kommen jeweils netto 2.297 E-Schritte bei 20.000 X-Schritten an. Im durchgehenden Versuch mit Extrusion bleiben fünf Rückpulse, neun Leerläufe und zwölf innere Halte gleich. Der dauerhafte Wert 48 gehört nur zum Fall ohne Extrusion.

## Warum es eine zweite Pause braucht

Alle [2.596 Vergleichsfälle](solo_rise_control.py) liefern dieselben erfassten Werte für Start, Endpositionen, Rückpulse, Leerläufe, Halte, größte Lücke und Zeit. Darin enthalten sind 936 Standardfälle, 204 versetzte Starts, 1.300 weitere Angebote und 156 Mischprofile. Das Raster erfasst die hier entscheidende lange Vorgeschichte nicht.

Die [zusätzliche Serie](solo_rise_stress.py) verwendet dieselben langsamen Vorläufe mit und ohne Extrusion. Von den 80 kürzeren Fahrten über 2.000 G1 sind acht Kontrollen ohne erneute Pause. Die übrigen setzen den Abstand vor Zeile 1.000, 1.200 oder 1.800 auf 200 bis 3.000 ms. Bei den 96 längeren Fahrten über 5.000 G1 erhält jeweils Zeile 2.400, 3.200, 4.000 oder 4.800 einen anderen Abstand.

| Abstand in der langen Folge | Fahrten | Mehr E-Rückpulse | Mehr Leerläufe | Mehr innere Halte | Größere maximale X-Lücke |
|---|---:|---:|---:|---:|---:|
| 50 ms | 16 | 2 | 0 | 2 | 0 |
| 100 ms | 16 | 2 | 0 | 0 | 0 |
| 150 ms | 16 | 4 | 2 | 2 | 2 |
| 200 ms | 16 | 4 | 2 | 3 | 2 |
| 275 ms | 16 | 4 | 2 | 2 | 4 |
| 500 ms | 16 | 4 | 6 | 6 | 10 |

Alle 176 Fahrten erreichen dieselben X- und E-Endstände in kürzerer Zeit. In der kurzen Serie haben neun Fahrten einen zusätzlichen Leerlauf, in der langen zwölf. Die Spalten können dieselben Fahrten enthalten. Die beiden Kontrollpaare mit Extrusion zeigen, warum eine einfache Erholungsregel ausscheidet.

- Vor Zeile 4.000 führen 50 ms bei beiden Vorläufen zu 15 statt 12 inneren Halten und zehn statt fünf Rückpulsen. Die Zahl der Leerläufe und die größte X-Lücke bleiben gleich.
- Vor Zeile 3.200 führen 150 ms bei beiden Vorläufen zu zehn statt neun Leerläufen, 13 statt zwölf Halten und sieben statt fünf Rückpulsen.

Der [Abgleich mit dem jeweiligen ununterbrochenen Verlauf](solo_rise_gap.py) bestätigt für jedes Paar eine identische Vorgeschichte bis unmittelbar vor der zweiten Pause. Bei 50 ms stehen für Zeile 4.000 in der Referenz noch 18 Einträge im Puffer. Im Versuch sind es vor den nächsten fünf Veröffentlichungen 1, 2, 2, 3 und 4. Die jeweilige Höchstrate fällt von 4.127 auf 171 und steigt anschließend auf 256, 256, 339 und 421 Schritte/s. Bei 150 ms sieht die Referenz vor Zeile 3.200 noch 17 oder 18 Einträge, der Versuch nach dem Leerlauf vier Anlaufeinträge.

Diese Werte sind einzelne Vergleichspunkte. Aus ihnen folgt keine allgemeine zulässige Pausendauer.

## Gebundene AVR-Prüfungen

Der [Vergleich des positiven Filterzweigs](solo_rise_linked.py) setzt die Eingangsregister an der Vergleichsinstruktion im jeweiligen Solo-Programm und verfolgt die tatsächlich ausgeführten Befehle bis zum Schreiben der Rate ins SRAM. 29.322 Paare stimmen mit der unabhängigen Rechnung überein. 2.859 unterscheiden sich um genau eins. Der neue Abschnitt braucht vier bis 14 eigene Takte mehr. Das sind isolierte Messungen ohne Unterbrechungen.

Auf dem [vollständigen V2-Pfad](solo_reserve_check.py) mit 256 G1 bleiben die beiden Ablehnungen bei 275 ms bestehen. Der Abstand vor N238 beträgt 49.225 Takte, vor N239 49.145. Bei 0, 200 und 275 ms gibt es keinen vorzeitigen Leerlauf, bei 500 ms einen nach N237. Jeweils 5.734 Bytes und 896 Netto-E-Schritte sind abgeglichen. Der Flashbedarf wächst um zwei Byte auf 247.998, statisch bleiben 5.594 Byte SRAM. Der reguläre bedingte IRQ-Prüfer akzeptiert 38.254 Timer1-Zustände. Die 5.000-Zeilen-Folgen sind Hosttests. Dafür liegt kein durchgehender AVR-Lauf vor.

## Wiederholung

Die [Eingaben der Reserveversuche](solo_deep_supply.md#wiederholung) einschließlich der lokalen Referenz verwenden. Die Skripte erwarten aktive Assertions und einen neuen Ausgabeordner. `releaseProof=False`.

```sh
set -eu
for test in host control stress gap
do
    python3 -B "$R/solo_rise_$test.py" "$CURRENT" "$ARDUINO"
done
b="$g/rise"
python3 -B "$R/solo_rise_build.py" "$CURRENT" "$CLI" "$b"
pypy3 -B "$R/solo_rise_linked.py" "$CURRENT" "$g/reference" "$b"
python3 -B "$R/solo_reserve_check.py" --inventory "$CURRENT" "$b"
pypy3 -B "$R/solo_reserve_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
```
