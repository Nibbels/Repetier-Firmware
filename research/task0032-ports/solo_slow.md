# Solo · Langsamer Nachschub am Anfang einer Folge

**Simulation des Hostmodells auf #2995.** Ziel ist eine monotone Zeitvorgabe für kurze XY-Bewegungen mit zwei bis 64 Primärschritten. Die Zeitregel entspricht [warm](solo_recovery.md). Für q = 0 oder 1 gilt vor der Schrittquantisierung P = max(t, (3T − 2.048 N)/(q+1)) mit T = 250.000 Takten und N Primärschritten. Bei festem q und N kann ein kleineres t die Dauer nicht erhöhen. Die kleinste Reserve ist bei N = 64 und q = 1 noch 309.464 Takte. Das ist eine Aussage bei gleichem Zustand. Andere Abstände zwischen Befehlen ändern den Zustand des Filters.

## Variationen

- `slow` übernimmt eine kleinere positive, bereits zulässige Messung vollständig, wenn die mittlere Dauer eines Intervalls mindestens 2T beträgt und weniger als 14 Plätze belegt sind. Die Schwelle beträgt genau 31,25 ms. Der Vergleich benutzt die ganzzahligen Millisekunden des gesamten Fensters.
- `urgent` ergänzt die Auswertung bei q ≤ 1 oder einem echten Warmstart ab derselben Dauer, auch bei einer vorhandenen Schätzung. Das Verwerfen eines schnellen Anfangsintervalls bei q = 2 entfällt.
- `direct` übernimmt bei vollständigem Fenster und 4 bis 13 belegten Plätzen zusätzlich die Hälfte eines positiven Ratenunterschieds. Die Begrenzung nahe der vollen Schlange bleibt erhalten.

## Ergebnisse

Für Referenz und die drei Tabellenzeilen bleiben die 936 [Rasterfälle und 204 Startphasen](solo_reserve.md), drei Solo-Mischprofile sowie neun Zweitool-Kontrollen erhalten. Vergleich jeweils mit #2995. Die Startspalte zählt mehr Leerläufe, mehr innere Nullraten und mehr E-Rückpulse in dieser Reihenfolge.

| Regel | Mehr / weniger Leerläufe im Raster | Mehr innere Nullraten | Mehr E-Rückpulse | Startphasen | Größtes Zeitplus |
|---|---:|---:|---:|---:|---:|
| warm | 15 / 236 | 69 | 131 | 0 / 17 / 34 | 30,95 % |
| slow | 7 / 329 | 55 | 96 | 0 / 17 / 34 | 37,26 % |
| urgent | 4 / 388 | 37 | 64 | 0 / 0 / 17 | 81,84 % |

**Keine Übernahme.** Bei `urgent` verbleiben vier Fälle mit zusätzlichen Leerläufen, alle bei acht X-Schritten je Linie. Die Kombination F600, 1,1 ms Abstand und 150 ms Zusatzpause nach 16 Zeilen führt zu drei statt zwei Leerläufen. In drei weiteren Fällen entsteht je ein neuer Leerlauf. Gleichzeitig dauern 744 von 936 Fahrten länger. Bei 31 Schritten, F3600, 12 ms Abstand und 150 ms Zusatzpause nach 16 Zeilen steigt die Zeit von 33.364.171 auf 60.667.773 Takte. Das erklärt den Zielkonflikt zwischen weniger Leerläufen und einer zu langen Nachwirkung langsamer Messungen.

Die schnellere Erholung `direct` scheidet schon in der Zweitool-Kontrolle aus. Das Profil `alternating` hat 32 E-Rückpulse bei einer Grenze von 29. Im Profil `short` steigt die größte Lücke auf 1.744.338 Takte bei einer Grenze von 1.571.000. Die übrigen drei Versuche bestehen alle Mischgrenzen der Zweitool-Kontrolle. Die X- und Netto-E-Bilanzen bleiben beim Vergleich der Tabellenzeilen mit #2995 erhalten.

## Wiederholen

[Prüfer](solo_slow.py) mit denselben Eingaben wie die [vorherige Untersuchung](solo_recovery.md) ausführen. Die Änderungen werden ausschließlich in temporären Kopien verwendet. Das Hostmodell misst keine Laufzeiten des AVR.

```sh
python3 -B solo_slow.py /pfad/zum/checkout-1b16d032 /pfad/zu/2995.zip
```
