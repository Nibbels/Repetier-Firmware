# RF2000 Solo · Wann der Sender auf Platz wartet

Im [Hosttest mit der Warteschleife aus Motion.cpp](solo_space_host.py) erreicht das Angebot die Firmware nach der vorgegebenen Zeit seit Annahme der vorigen Zeile. Erst in der Aufnahmeroutine wird auf Platz gewartet. Die sonst im Test vor dem Aufruf ausgeführte Timerarbeit läuft dafür während der Wartezeit. Die Schleifenbedingung und die Abfrage der Queue stammen aus dem Quelltext. Statt des gesamten periodischen Dienstes führt das Modell jeweils einen idealen Timerschritt einschließlich der bis dahin fälligen E-Arbeit aus. Bei Gleichstand gewinnt weiterhin Timer1.

Alle 50.500 Aufnahmen aus elf Fahrten stimmen mit dem bisherigen Modell überein. Verglichen werden acht Werte unmittelbar vor der Aktualisierung der Schätzung sowie die sieben Endwerte je Fahrt. Sieben Gegenproben verändern Zeiten, Belegung oder Freigabeinformationen. Die Tests betreffen die Zeit im Hostmodell. Sie enthalten keine AVR-Kosten für Parsing, periodische Dienste oder verschachtelte Interrupts.

## Volle Queue mit vier Schritten pro Zeile

Im [73-ms-Fall ohne Extrusion](solo_rise.md) enden alle vollständigen Messfenster von G1 961 bis 4993 bei Schätzung 48. Pro acht Zeilen werden vier Plätze mit je zwei Bewegungen freigegeben. Vier der acht Aufrufe warten auf einen freien Platz, vier finden sofort einen. Die Belegung unmittelbar vor Veröffentlichung ist jedes Mal 39. In dem Fenster bis G1 961 entfallen 9.353.504 Takte auf Warten und 128.000 auf das eigentliche Angebot, also 584,594 und 8 ms. Die Ganzzahlzeit zeigt 592 ms über beide Anteile.

## Wo das Fenster über eine Sekunde wächst

Im [langsameren Vorlauf ohne weitere Sendepause](solo_low.md#erholung-bei-niedrigen-raten) bis G1 949 endet das erste betrachtete Fenster mit G1 953 bei 789 ms. G1 953 eröffnet einen neuen Platz mit 36 Schritten/s. Die Schätzung steigt von 32 auf 33 und G1 954 erhält damit 37 Schritte/s. Die beiden Zeilen bleiben in getrennten Plätzen. Die Paarbildung verlangt gleiche Obergrenzen.

| Letzte Zeile | Freigegebene Paare | Neue Zusammenfassungen | Aufrufe mit Warten | Takte im Warten | Übrige Takte | Alter in ms |
|---:|---:|---:|---:|---:|---:|---:|
| 953 | 4 | 4 | 4 | 6.062.720 | 6.553.216 | 789 |
| 961 | 5 | 3 | 5 | 17.633.800 | 128.000 | 1.110 |

Im zweiten Fenster treffen die acht Zeilen jeweils 1 ms nach der letzten Annahme ein. Die Wartezeit alleine übersteigt die Lebensdauer der Schätzung. Vor der letzten Bewegung fällt daher die Begrenzung weg. Für die beiden zusätzlichen Vergleichsfälle mit 212.544 und 212.545 µs vor G1 953 bleiben die Wartezeiten bis einschließlich dieser Zeile identisch. Nur das Angebot unterscheidet sich um 16 Takte und überschreitet dabei die [Altersgrenze](solo_low.md#ein-unterschied-von-einer-mikrosekunde).

## Wiederholung

Die [Eingaben](solo_rise.md#wiederholung) für das unveränderte Quellverzeichnis von 1b16d032 und das Arduino-Archiv von #2995 verwenden. Der Prüfer baut in temporären Verzeichnissen und benötigt aktive Assertions.

```sh
python3 -B "$R/solo_space_host.py" "$CURRENT" "$ARDUINO"
```
