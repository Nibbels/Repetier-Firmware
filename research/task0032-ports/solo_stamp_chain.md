# RF2000 Solo · Wenn die frühere Uhrzeit weiterwirkt

Die [einzelne Gegenrechnung](solo_filter_clocks.md) ersetzt nur die spätere Uhrabfrage eines G1. Der [Folgetest](solo_stamp_chain.py) lässt jede neue Schätzung auch auf den nächsten Befehl wirken. Damit ändern sich in vier Fahrten 140 von 144 Raten an vollständigen Fensterenden, obwohl die Dauer von 63 dieser Fenster gleich bleibt. Die Schätzung hängt auch vom vorherigen Wert ab.

## Welche Eingaben gleich bleiben

Geprüft werden die beiden Abschnitte des unveränderten AVR-Programms #2995. Zeitpunkte, Belegungen, X-Längen und Bewegungsart stammen aus den vier vollständigen V2-Simulationen. Die Nachschubgrenze wird mit dem jeweils letzten eigenen Filterzustand bestimmt. Die übrigen Grenzen und die daraus gewählte maximale Schrittrate werden für diese X-Strecke mit der [rationalen Vergleichsrechnung](solo_rate_check.py) neu bestimmt. Wenn die neue Rate einen anderen Bewegungsablauf auslösen würde, bleibt diese Rückwirkung auf Zeit und Belegung hier ausdrücklich aus.

- **Referenz** verwendet beide tatsächlichen Uhrabfragen. Der Prüfer fordert bei jedem G1 die ursprüngliche Grenze, die gewählte Rate und den vollständigen Schätzerzustand.
- **Nur Paare** übernimmt den frühen Uhrwert, sobald beide Abfragen vorliegen. N16 bis N23 verwenden weiterhin die späte Messung. Die erste abweichende Schätzung bei N30 beträgt 9.452 statt 9.390 Schritten/s.
- **Durchgehend früh** benutzt für N16 bis N23 die Millisekunden beim Eintritt in die Begrenzung, weil die Firmware dort noch keine Uhr abfragt. Ab N24 verwendet die Rechnung dieselbe frühe Rückgabe wie bei den Paaren. Die erste Abweichung tritt erst bei N37 auf, mit 8.609 statt 8.522 Schritten/s.

## Ergebnis

Alle 36 vollständigen Fenster pro Fahrt enden nach je sieben Intervallen und enthalten 213 oder 214 X-Schritte. In der zweiten Variante ändern sich 35 Schätzungen pro Fahrt, in der dritten 34. Die Tabelle zählt die abweichenden geplanten Obergrenzen unter 256 G1. Die Differenzen beziehen sich auf die Referenz und sind Schritte pro Sekunde.

| Pause | Nur Paare | Kleinste bis größte Differenz | Durchgehend früh | Kleinste bis größte Differenz |
|---|---:|---:|---:|---:|
| 0 ms | 240 | −9 bis +133 | 233 | −14 bis +94 |
| 200 ms | 240 | −9 bis +133 | 233 | −14 bis +94 |
| 275 ms | 235 | −37 bis +133 | 228 | −38 bis +94 |
| 500 ms | 236 | −9 bis +133 | 229 | −14 bis +94 |

Bei N237 vor der Pause beträgt die ursprüngliche Schätzung 5.405, die geplante Grenze 6.080 Schritte/s. Mit der ersten Ersetzung sind es 5.421 und 6.098, mit der zweiten 5.419 und 6.096. Das sind keine gemessenen Geschwindigkeiten.

## Zeitüberlauf und Wiederholung

Der Prüfer wiederholt die vier Fahrten in allen drei Varianten mit verschobenem Uhrursprung. Bei N30 liest die Referenz zuerst 4.294.967.295 und dann null. Nach Rückverschiebung der Fensteranfänge stimmen alle 3.072 weiteren Aufnahmen mit der jeweiligen unverschobenen Folge überein. Das prüft die Zeitdifferenzen der beiden AVR-Abschnitte, keine Langzeitfahrt des ganzen Druckers.

Die [vier Zeitspuren](solo_filter_clocks.md#wiederholung) samt unverändertem Quellstand und Arduino-Archiv verwenden. Die 40 Gegenproben der Einzelrechnung werden ebenfalls erneut ausgeführt.

```sh
python3 -B "$R/solo_stamp_chain.py" "$CURRENT" "$ARDUINO" "$g/filter"
```
