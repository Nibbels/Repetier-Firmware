# RF2000 Solo · Wenn die Nachschubschätzung nach einer Sekunde verfällt

**Die Altersgrenze kann bei fast vollem Puffer die zulässige Rate von einer Zeile zur nächsten ändern.** Der Zeitpunkt hängt auch davon ab, wann der Drucker selbst einen Platz freigibt. Die beiden engeren Varianten gegen die [feststehende Schätzung](solo_rise.md) bleiben Versuche.

## Ein Unterschied von einer Mikrosekunde

Die [Kontrolle am unveränderten Hostmodell](solo_low_host.py) verwendet 3.500 G1 mit jeweils vier X-Schritten bei F5880 ohne Extrusion. Die ersten acht Abstände betragen je 123.648 µs, danach jeweils 101.394 µs bis G1 949. Ab G1 950 beträgt das Angebot 1.000 µs nach der letzten Annahme. Nur der Abstand vor G1 953 ändert sich. Alle 952 bisherigen Protokolleinträge stimmen überein.

| Abstand vor G1 953 | Alter bei G1 953 | Belegung | Schätzung vor G1 953 | vMax für G1 953 | Schätzung vor G1 954 | Gesamttakte |
|---:|---:|---:|---:|---:|---:|---:|
| 212.544 µs | 1.000 ms | 39 | 32 | 36 | 32 | 1.845.743.792 |
| 212.545 µs | 1.001 ms | 39 | 32 | 14.939 | 0 | 1.817.885.787 |

Bei genau 1.000 ms begrenzt die Schätzung die Bewegung noch. Einen Millisekundentakt später verwirft die Firmware das alte Fenster. Die höhere Obergrenze entspricht der Vorschubvorgabe. Über die tatsächlich erreichte Geschwindigkeit entscheiden zusätzlich Beschleunigung, Bremsung und Übergänge. Das geringfügig spätere Angebot verkürzt die gesamte Fahrt im Modell um 27.858.005 Takte oder 1,741 s. Beide Fahrten enden bei 14.000 X-Schritten, neun Leerläufen und 13 inneren Halten. Die Zeit bezieht sich auf das Hostmodell ohne Rechenaufwand für Parser, Planung oder Interrupts.

## Erholung bei niedrigen Raten

- [low](solo_rise_build.py) hebt den positiven, auf null abgerundeten Anstieg bei 39 belegten Plätzen nur unter 64 Schritten/s auf eins an. Unter 64 bleibt der Zuschlag von einem Achtel selbst kleiner als der Divisor acht des Filters.
- [plateau](solo_plateau.py) wartet auf fünf aufeinanderfolgende passende Messfenster mit je acht Intervallen. Am Ende jedes Fensters müssen 39 Plätze belegt sein, die vorherige Schätzung unter 64 liegen und trotz positiver Differenz unverändert bleiben. Die Obergrenze muss der Schätzung samt Zuschlag entsprechen und die Messzeit bis auf eine Millisekunde dazu passen. 40 Intervalle entsprechen der nominellen Anzahl an Plätzen. Zusammengefasste Bewegungen können mehr als eine Zeile pro Platz enthalten. Selbst die wiederholte Übereinstimmung belegt keine dauerhafte Lieferfähigkeit.

Das [Raster](solo_low_host.py) umfasst je 3.500 Bewegungen ohne E. Als feststehend zählen die Fälle, in denen bei den letzten 301 Aufnahmen immer 39 Plätze belegt sind und die Schätzung gleich bleibt. Die Beobachtung gilt nur für diese Strecke.

| X-Schritte je G1 | Fahrten | Referenz fest | low fest | plateau fest | Mehr Leerläufe bei low | Mehr Leerläufe bei plateau |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 287 | 217 | 0 | 0 | 8 | 5 |
| 3 | 231 | 166 | 0 | 0 | 0 | 1 |
| 4 | 175 | 114 | 0 | 0 | 0 | 1 |
| Gesamt | 693 | 497 | 0 | 0 | 8 | 7 |

In jeder Fahrt mit zusätzlichen Leerläufen steigt auch die Anzahl innerer Halte. Beim Vorlauf aus der Kontrolle oben, diesmal mit durchgehend 1.000 µs ab G1 950, verfällt das Fenster der Referenz bei G1 961 nach 1.110 ms. Bei low bleibt es aktuell und die Schätzung erreicht zuletzt 164 statt 4.000 Schritte/s. Die Laufzeit steigt von 114,48 auf 211,82 s, also um 85,0 %. Bei plateau verfällt das Fenster schon bei G1 401 nach 1.010 ms. Die Leerläufe steigen von neun auf 18, die inneren Halte von 13 auf 29.

## Vergleich mit Extrusion

Bei den [176 bisherigen Zusatzfahrten](solo_rise_stress.py) erzeugt low in zwölf Fällen zusätzliche Leerläufe. Bei plateau steigt in dieser Stichprobe keine der fünf erfassten Größen. Die [Erweiterung mit 26 Extrusionsverhältnissen](solo_low_xe.py) prüft 28 Vorläufe mit zwei späteren Unterbrechungen. Nach Abzug von vier bereits geprüften Verläufen bleiben 1.452 weitere Paare. Davon ändern sich 312. Bei 304 sinkt die Laufzeit. 159 haben mehr E-Rückpulse, acht dauern länger, zwei haben mehr Leerläufe und Halte. Diese drei Gruppen sind disjunkt. Alle X- und Netto-E-Endstände stimmen überein.

Bei E = X/9, Advance 20, acht Abständen von 123.648 µs und danach 104.031 µs bis G1 949 erreichen beide Versionen jeweils 20.000 X-Schritte und netto 4.083 E-Schritte. Die späteren Pausen ersetzen jeweils einen 1-ms-Abstand.

| Abstand | Leerläufe Referenz → plateau | Innere Halte Referenz → plateau |
|---|---:|---:|
| Durchgehend 1 ms ab G1 950 | 9 → 18 | 11 → 25 |
| 50 ms vor G1 4.000 | 9 → 18 | 11 → 27 |
| 150 ms vor G1 3.200 | 9 → 19 | 13 → 26 |

Die erste Zeile isoliert den langsamen Vorlauf. Die zusätzlichen Halte treten bereits ohne spätere Pause auf. Ein künftiger Vergleich muss das Alter des Messfensters, die Wartezeit des Senders auf freie Plätze und die verbleibende Bewegungszeit getrennt erfassen.

## Isolierter Filter und vier AVR-Fahrten

Nur low hat ein zusätzliches lokales AVR-Bild. Im [Vergleich des positiven Filterzweigs](solo_rise_linked.py) stimmen 29.322 Registerpaare mit der Rechnung überein. 1.323 ändern das Ergebnis um eins. Der Unterschied beträgt vier bis 17 eigene Takte. Das Bild belegt 248.004 Byte Flash und 5.594 Byte statisches SRAM. Die bedingte IRQ-Prüfung akzeptiert 38.254 Timer1-Zustände.

Die [vier vollständigen V2-Simulationen](solo_reserve_run.py) liefern dieselben [Vergleichswerte](solo_reserve_check.py) wie rise. Je Fahrt kommen 5.734 Bytes und netto 896 E-Schritte an. Bei 275 ms fallen die Übergänge vor N238 und N239 mit X-Abständen von 49.225 und 49.145 Takten aus. Nur bei 500 ms läuft die Queue vorzeitig leer. Die kurzen 256-G1-Fahrten ersetzen keinen AVR-Langtest. Es gibt keine Übernahme oder Druckerfreigabe.

## Wiederholung

Die [Eingaben der vorherigen Untersuchung](solo_rise.md#wiederholung) verwenden. Aktive Assertions, ein neues Buildverzeichnis und für die Hostfälle die unveränderten Quellen von 1b16d032 voraussetzen.

```sh
set -eu
for test in age 2 3 4 pauses
do
    python3 -B "$R/solo_low_host.py" "$CURRENT" "$ARDUINO" "$test"
done
python3 -B "$R/solo_low_xe.py" "$CURRENT" "$ARDUINO"
b="$g/low"
python3 -B "$R/solo_rise_build.py" "$CURRENT" "$CLI" "$b" low
pypy3 -B "$R/solo_rise_linked.py" "$CURRENT" "$g/reference" "$b"
python3 -B "$R/solo_reserve_check.py" --inventory "$CURRENT" "$b"
pypy3 -B "$R/solo_reserve_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
```
