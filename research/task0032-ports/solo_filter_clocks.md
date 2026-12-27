# RF2000 Solo · Zwei Uhrwerte pro Bewegung

Die [fünf langen Hostfahrten](solo_filter_linked.md) setzen für Planung und Eintrag dieselbe Uhrzeit und Belegung an. Der [zusätzliche Beobachter](solo_filter_run.py) prüft diese Vereinfachung auf den [vier vollständigen V2-Simulationen](solo_wait_admission.md) mit dem Programmstand von #2995.

Die frühere Uhrabfrage steht in der Geschwindigkeitsplanung bei `0x21840`, die spätere in der Nachschubmessung bei `0x232b4`. Der Beobachter liest jeweils den Rückgabewert unmittelbar nach dem Aufruf aus den Registern. Belegung und Uhr können inzwischen schon weitergelaufen sein. Die Planung verwendet die übergebene Tiefe, der Eintrag liest den Stand der Queue erneut.

## Vergleich der beiden Zeitpunkte

Mit den tatsächlichen Uhrwerten und Belegungen reproduziert der [isolierte AVR-Test](solo_filter_linked.py) bei allen 1.024 G1 die Nachschubgrenze und alle zehn Zustandsbytes aus den vollständigen Läufen mit Interrupts. Je Fahrt lesen 247 der 256 G1 beide Uhrwerte. **Bei 987 von 988 Paaren unterscheiden sie sich.** Die einzige Ausnahme ist N245 bei 500 ms Pause. Am häufigsten beträgt der Unterschied 2 ms, maximal 8 ms. Die vier Fahrten haben einen gemeinsamen Anfang.

| Sendepause in ms | Uhren um 2 ms versetzt | G1 mit verschiedener Belegung | Anderer Schätzwert bei Übernahme der frühen Uhr |
|---:|---:|---:|---:|
| 0 | 165 | 36 | 16 |
| 200 | 160 | 45 | 21 |
| 275 | 150 | 44 | 21 |
| 500 | 149 | 39 | 20 |

## Gegenrechnung

Für jede betroffene Zeile setzt der [Prüfer](solo_filter_check.py) den ursprünglichen Schätzerzustand wieder ein und ändert einzeln den zweiten Zeitwert oder die zweite Belegung auf den ersten Wert. Das Ergebnis dient ausschließlich dem Vergleich dieser einen Entscheidung. Die nächste Zeile startet wieder mit dem tatsächlich beobachteten Zustand. Damit ist die Auswirkung einer durchgehenden Firmwareänderung offen.

Bei N30 beginnt das Fenster bei 7.555 ms. Der Planer liest 7.584 ms und begrenzt auf 10.142 Schritte/s. Die anschließende Messung liest 7.585 ms. Bei 214 Schritten über 30 ms liefert der Filter 9.390 Schritte/s. Mit dem früheren Wert wären es 29 ms und 9.452 Schritte/s.

Über alle Fahrten hätte die frühe Uhr bei 140 G1 den neuen Fensterzustand und davon bei 78 G1 die nächste Rate verändert. Die Belegung allein ändert bei den 164 abweichenden Werten in diesen Fahrten kein Zustandsbyte. Für andere Belegungen oder eine andere Eingabefolge folgt daraus keine Gleichwertigkeit.

## Wiederholung

Für den ersten Schritt gelten die [Eingaben der V2-Fahrten](solo_wait_admission.md#wiederholung). Für den zweiten Schritt werden zusätzlich [der geprüfte Quellstand und das Arduino-Archiv](solo_filter_linked.md#wiederholung) benötigt. Alle vier ursprünglichen Spuren einschließlich der Beobachtungen zu den Wartezeiten müssen unverändert bleiben. Die Gegenproben verändern je Fahrt zehn Felder einzeln.

```sh
set -eu
pypy3 -B "$R/solo_filter_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/reference" "$g/filter"
python3 -B "$R/solo_filter_check.py" "$CURRENT" "$ARDUINO" "$g/filter"
```
