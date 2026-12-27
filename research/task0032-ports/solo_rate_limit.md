# 0032 H1/F · Begrenzte Absenkung nach einer Nachschubpause

**Ergebnis im Hostmodell von #2995** — Die beiden Änderungen halbieren die Zahl der Rasterfälle mit zusätzlichen Leerläufen von vier auf zwei. Das größte Zeitplus sinkt von 81,84 % auf 35,21 %. Die zwei verbleibenden Leerläufe und weitere Rückschritte sprechen gegen eine Übernahme in die Firmware.

## Zwei getrennte Änderungen

Die [Zeitvorgabe von `urgent`](solo_slow.md) bleibt für q = 0 oder 1 bei `max(t, (3T − 2048 N)/(q+1))`. T entspricht 250.000 Takten. N zählt die Primärschritte einer kurzen XY-Bewegung.

1. `tolerant` behandelt ein einzelnes Messintervall bei q = 1 großzügiger. Eine Schätzung, die nach Abzug der Achtelreserve bereits die aktuelle Maximalrate erreicht, wird erst bei `13 × Messwert ≥ 16 × Maximalrate` verworfen. Bei acht Schritten in 20 ms beträgt der Messwert 400 Schritte/s. Nach der Achtelreserve bleiben 350, knapp über der Maximalrate von 348. Die neue Regel behält die 400 für Folgebefehle. Die Zahlen 13 und 16 sind Versuchsparameter.
2. `limited` begrenzt zusätzlich die Wirkung einer einzelnen Pause. Dauert ein Messintervall im Fenstermittel mindestens 31,25 ms, wird ein positiver fallender Messwert vor der weiteren Filterung auf mindestens die abgerundete Hälfte der alten Schätzung gesetzt. Eine ungültige Messung mit Wert null bleibt null.

## Vergleich mit #2995

Die Angaben zählen Fahrten aus dem [Raster](solo_reserve.md), jeweils gegenüber der unveränderten Referenz. Die erste Zeile stammt aus dem [vorigen Versuch](solo_slow.md).

| Versuch | Mehr / weniger Leerläufe | Mehr innere Nullraten | Mehr E-Rückpulse | Längere Fahrten | Größtes Zeitplus |
|---|---:|---:|---:|---:|---:|
| urgent | 4 / 388 | 37 | 64 | 744 | 81,84 % |
| tolerant | 2 / 395 | 37 | 64 | 743 | 81,84 % |
| limited | 2 / 384 | 40 | 69 | 732 | 35,21 % |

Über alle 936 Rasterfahrten summiert sich die Referenz auf 51.633.238.566 Takte. `tolerant` erhöht diese Summe um 10,91 %, `limited` um 7,08 %. Diese Gewichtung hängt von der Zusammenstellung des Rasters ab.

Bei 31 Schritten, F3600, 12 ms Abstand und 150 ms Zusatzpause nach 16 Zeilen sinkt die Laufzeit von 60.667.773 auf 41.505.978 Takte. Gegenüber den 33.364.171 Takten von #2995 bleiben 24,40 % Zeitplus. Die größte relative Verzögerung von `limited` tritt nun bei 38 Schritten im selben Zeitmuster auf. Die Laufzeit steigt dort von 33.392.569 auf 45.151.304 Takte.

Die zwei zusätzlichen Leerläufe betreffen acht Schritte bei 1,1 ms Abstand. Mit F600 und 150 ms Zusatzpause nach 16 Zeilen steigt die Zahl von zwei auf drei. Mit F3600 und 80 ms zusätzlich nach vier Zeilen steigt sie von null auf eins. Auch ein verschwundener Leerlauf kann Kosten haben. Bei acht Schritten, F600, 20 ms Abstand und 64 ms zusätzlich nach acht Zeilen bleiben mit beiden neuen Versuchen null Leerläufe wie in #2995. Die Zahl der inneren Nullraten steigt dabei von 14 auf 25.

Für beide neuen Regeln zeigen die 204 Startphasen keine zusätzlichen Leerläufe oder inneren Nullraten. Neun Phasen haben mehr E-Rückpulse. Die X- und Netto-E-Bilanzen bleiben über 936 Rasterfahrten, 204 Startphasen, drei Solo-Mischprofile und neun Zweitool-Kontrollen erhalten. Die drei Zweitool-Mischprofile halten alle bisherigen Grenzen ein.

## Wiederholen

[Prüfer](solo_rate_limit.py) neben `solo_slow.py` mit einem unveränderten Quellstand und dem Archiv von #2995 ausführen. Die Änderungen betreffen nur temporäre Kopien. Die Zeitwerte stammen aus der Simulation. Der Versuch enthält keine AVR-Laufzeitmessung.

```sh
python3 -B solo_rate_limit.py /pfad/zum/checkout-1b16d032 /pfad/zu/2995.zip
```
