# RF2000 Solo · Abwechselnd kurze und lange Abstände

**Die Variante bleibt verworfen.** Im Hostmodell verbessert sie die gleichmäßige Leerfahrt. Schon drei verschobene X-Ziele machen die Fahrt dagegen 77,7 % langsamer. Auch wenn der Filter selbst nur bei Leerfahrt eingreift, wirkt seine Vorgeschichte beim Übergang zur Extrusion weiter.

## Was der Filter misst

Wenn zwei gleiche Bewegungen in einen Platz passen, kann eine sofort folgen und die andere lange warten. Der [Versuch](solo_phase_build.py) verfolgt die Summe jedes zweiten Abstands in einem Fenster von acht Intervallen. Bei jedem neuen Messpunkt wird die bisherige Summe vom aktuellen Gesamtalter abgezogen. So wechselt die erfasste Hälfte mit jedem Schritt. Die beiden Hälften ergeben zusammen das quantisierte Gesamtalter.

Die Zeitstempel sind die durch vier abgerundeten Millisekunden seit Fensterbeginn. Vor dem Verfall sind es höchstens 250 Einheiten. Die Differenz zweier solcher Zeitstempel weicht um weniger als eine Einheit vom ungerundeten Abstand ab. Für vier Intervalle werden vier Einheiten zugeschlagen. Der Nachweis betrifft die Millisekundenuhr des Filters. Für den Vergleich mit realen CPU-Takten kommen weitere Abweichungen hinzu.

Alle acht Aufnahmen müssen bei Belegung 39 und ohne Extrusions- oder Rückzugsabsicht stattfinden. Andernfalls markiert 255 das Fenster als ungeeignet. Liegt die kürzere Summe einschließlich Zuschlag bei höchstens einem Achtel der Gesamtdauer, darf die Schätzung um eins steigen. Das setzt voraus, dass die alte Rate unter 64 liegt, die Messung höher ist und der normale Filter auf die alte Rate abrundet. Der neue Zustand verwendet das obere Byte der bisherigen Schrittsumme. Beim Speichern eines offenen Fensters sind es höchstens 192 Schritte, bei der abschließenden Addition bis zu 256 in 16 Bit.

## Direkter Vergleich

Die [fünf Gegenproben](solo_transitions.md) halten die Anzahl der G1, den X-Weg und das Angebot fest. Die Altersangaben der ersten vier Zeilen gelten bei G1 1209, die der letzten Zeile bei G1 1208. Der [Prüfer](solo_phase_check.py) gleicht außerdem die Endpositionen und den genauen Verfallszeitpunkt ab.

| Fahrt | Alter Referenz | Alter Versuch | Referenz in s | Versuch in s |
|---|---:|---:|---:|---:|
| Unverändert | 593 ms | 478 ms | 375,18 | 209,09 |
| Ein Ziel verschoben | 741 ms | 597 ms | 360,68 | 199,47 |
| Zwei Ziele verschoben | 889 ms | 717 ms | 343,56 | 177,95 |
| Drei Ziele verschoben | 1.037 ms | 836 ms | 98,03 | 174,24 |
| Extrusion ab G1 1200 | 1.037 ms | 836 ms | 104,33 | 141,52 |

Bei den letzten beiden Fahrten verkürzt das anfänglich höhere Tempo die spätere Wartezeit so weit, dass die Messung gültig bleibt. Damit gilt bei G1 1209 noch die Grenze von 72 statt 14.939 Schritten/s. Die Geschwindigkeit des Motors folgt daraus erst nach weiteren Planungsschritten. Mit E steigt außerdem die Zahl der Rückpulse von drei auf fünf.

## Weitere Hostfälle

Die Zahlen gelten je Gruppe, Gruppen können sich überschneiden. Eine Fahrt kann sich in mehreren Spalten verschlechtern. Die Zahl der Netto-X- und Netto-E-Schritte bleibt in jedem Paar gleich.

| Eingabe | Fahrten | Schneller | Langsamer | Mehr E-Rückpulse | Mehr Leerläufe | Mehr innere Halte |
|---|---:|---:|---:|---:|---:|---:|
| Gleichmäßige Leerfahrt aus dem [Altersvergleich](solo_low.md) | 693 | 497 | 0 | 0 | 0 | 0 |
| Pausen und vier zusätzliche Kontrollen | 180 | 86 | 0 | 0 | 0 | 0 |
| Konstantes Verhältnis von E zu X | 1.456 | 0 | 0 | 0 | 0 | 0 |
| Feste E-Schritte je Zeile | 248 | 0 | 0 | 0 | 0 | 0 |
| Extrusion nach Leerfahrt | 264 | 244 | 20 | 86 | 0 | 1 |
| Wechsel von X-Länge oder E-Anteil einschließlich Kontrollfällen | 216 | 186 | 30 | 12 | 0 | 0 |
| Leerfahrt mit unterschiedlichen Angebotsabständen | 48 | 21 | 0 | 0 | 0 | 0 |
| Leerfahrt mit zweiter Unterbrechung | 324 | 270 | 0 | 0 | 45 | 52 |

Auch die Fahrt mit E = X/9 ohne spätere Pause bleibt unverändert. Von den 324 unterbrochenen Fahrten haben 45 eine größere maximale X-Lücke. Die schnellere Gesamtzeit allein reicht für die Bewertung nicht aus.

## Lokales AVR-Programm

Das lokale Bild benötigt 248.230 Byte Flash und 5.594 Byte statisches SRAM. Das sind 234 Byte mehr Flash als beim Vergleichsbild. Die bedingte IRQ-Inventur erfasst 38.254 Timer1-Zustände. Die [vier vollständigen V2-Simulationen](solo_reserve_run.py) bei 0, 200, 275 und 500 ms Pause verwenden je 256 G1 mit 5.734 empfangenen Bytes und netto 896 E-Schritten. Der [Prüfer](solo_reserve_check.py) bindet das Bild, die Stellen der Belegungsprüfung und die Ergebnisdateien. Bei 275 ms fallen die Übergänge vor N238 und N239 weiterhin aus. Die X-Lücken betragen je 48.963 Takte. Erst bei 500 ms läuft die Queue vorzeitig leer. Die Langtests messen andere Eingaben im ideal getakteten Hostmodell. Keine Übernahme oder Druckerfreigabe.

## Wiederholung

Die [Eingaben des ersten Langtests](solo_rise.md#wiederholung) mit aktiven Assertions und neuen Ausgabeverzeichnissen verwenden.

```sh
set -eu
for test in witness 2 3 4 pauses ratios mixed
do
    python3 -B "$R/solo_phase_check.py" "$CURRENT" "$ARDUINO" "$test"
done
b="$g/phase"
python3 -B "$R/solo_phase_build.py" "$CURRENT" "$CLI" "$b"
python3 -B "$R/solo_reserve_check.py" --inventory "$CURRENT" "$b"
pypy3 -B "$R/solo_reserve_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
```
