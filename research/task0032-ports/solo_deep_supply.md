# RF2000 Solo · Reserve vor einer Lieferpause

**Zwei Übergänge lassen sich bei 275 ms verbinden, wenn der Drucker früher etwas langsamer fährt.** In den übrigen Profilen gibt es dafür Nachteile. Keine der drei Änderungen am Zuschlag ersetzt die Referenz #2995.

## Was geändert wurde

Bei einer aktiven Schätzung und mindestens 32 von 40 belegten Plätzen erlaubt die Referenz auf kurzen XY-Bewegungen einen Zuschlag von 1/8 auf den geschätzten Nachschub. Die Grenzen der Bewegung gelten weiterhin. Die [lokalen Bilder](solo_reserve_build.py) ändern nur die Behandlung der tiefen Queue.

- `half` halbiert den Zuschlag auf 1/16.
- `flat` streicht ihn. Sobald Schätzung und vorbereitete Obergrenze gleich sind, verwirft `recordSupply` im tiefen Puffer das Messfenster. Im untersuchten V2-Strom erreicht N48 bereits eine inaktive Schätzung. Ab da kann die reine Vorschubvorgabe wieder greifen.
- `hold` streicht den Zuschlag und behält bei Gleichheit das Messfenster. Das vermeidet den Abbruch bei N48. Es kann aber bei gesättigter Queue immer wieder die eigene alte Begrenzung bestätigen. Bei 16 Schritten je Zeile, 1.000 Schritten/s und acht Intervallen von 16 ms ergibt sich wieder 128 × 1.000 / 128 = 1.000. Das Zeitfenster beginnt alle 128 ms neu.

## Gleicher Auftrag in der AVR-Simulation

Jedes Bild durchläuft nach demselben Kaltstart mit X44 Auto, Vulcano, synthetischer Temperatur und gültigem Mesh vier Verläufe. Der V2-Sender darf fünf Pakete offen halten und pausiert vor N238. F5880 ist der angeforderte Vorschub. Das X-Tempo bezieht sich auf 7.709 Abstände zwischen den X-Flanken von N17 bis N269. Die Streuung ist der Variationskoeffizient des Tempos über je acht Zeilen. E rückwärts zählt die gesamte Folge. Die letzte Spalte bezieht sich ebenfalls auf die Pause von 275 ms. Die E-Wartezeit zählt ab der Forderung bis zur ausgeführten E-Flanke. Die erste Forderung und zurückgenommene Forderungen sind ausgenommen. Bei 275 ms vergehen bis zur Rücknahme höchstens 25.260 Takte in der Referenz, 24.406 bei half, 44.332 bei flat und 24.482 bei hold.

| Bild | X ohne Pause in mm/s | X bei 275 ms in mm/s | Streuung bei 275 ms | E rückwärts bei 275 ms | Längste spätere E-Wartezeit in Takten |
|---|---:|---:|---:|---:|---:|
| Referenz | 30,468 | 28,811 | 16,94 % | 20 | 39.293 |
| half | 29,517 | 28,479 | 15,02 % | 8 | 41.630 |
| flat | 24,173 | 24,662 | 42,98 % | 19 | 132.955 |
| hold | 29,725 | 28,778 | 13,43 % | 8 | 41.929 |

| Bei 275 ms | Beide Prüfungen vor N238 | Vor N239 | X-Abstand vor N238 | Vor N239 |
|---|---|---|---:|---:|
| Referenz | 2, verworfen | 2, verworfen | 49.214 | 49.214 |
| half | 5 → 5 | 6 → 5 | 4.979 | 5.164 |
| flat | 3 → 3 | 3 → 3 | 7.218 | 7.267 |
| hold | 5 → 5 | 6 → 5 | 4.975 | 4.933 |

Bei 0, 200 und 275 ms Pause war die Warteschlange bis zum regulären Ende durchgehend belegt. Bei 500 ms lief sie in allen vier Fällen nach N237 leer. Die [Aufzeichnung](solo_reserve_run.py) und der [Prüfer](solo_reserve_check.py) binden HEX, Textsektion und die vier vollständigen Spuren je Versuch. Pro Lauf stimmen 5.734 Bytes, 9.174 X-Anstiege, die Z-Endposition 254, der E-Saldo von 896 und die Positionsmeldung nach M400. Im E-Vergleich werden je zehn Verfälschungen erkannt. Die für den Vergleich eingesetzten Dienstannahmen der Referenz sind keine erneute Freigabe der Kandidaten. Der reguläre bedingte IRQ-Prüfer akzeptiert jeweils 38.254 Timer1-Zustände. Flash einschließlich initialisierter Daten beträgt 247.996 Byte für Referenz und half, 247.964 für flat und hold. Alle belegen statisch 5.594 Byte SRAM.

## Gegenproben mit gemischtem Nachschub

Der [Hostvergleich](solo_deep_boost.py) umfasst je 936 Standardfälle, 204 Startphasen und drei Mischprofile auf Solo. Die [Erweiterung](solo_reserve_host.py) prüft 1.300 weitere Fahrten und drei Mischprofile bei je 52 Vorschüben. Die 1.300 ändern sich in keinem erfassten Wert. Das Blockprofil liefert hingegen ein Gegenbeispiel zur Beurteilung anhand einer einzigen Pause.

| Blockprofil bei F5880 | E rückwärts | Leerläufe | Innere Halte | Größte X-Lücke in Takten |
|---|---:|---:|---:|---:|
| Referenz | 30 | 1 | 5 | 385.527 |
| half | 31 | 1 | 5 | 280.527 |
| flat | 24 | 2 | 3 | 1.879.338 |
| hold | 31 | 0 | 7 | 107.313 |

Trotz wegfallendem Leerlauf steigt mit hold die Zahl innerer Halte bei F5880 von fünf auf sieben und bei F6780 von fünf auf sechs. Bei flat steigt in allen 52 Blockprofilen die Zahl der Leerläufe. Bei half steigt in vier Blockprofilen die Zahl der E-Rückpulse. Auch die Zweitool-Kontrollen überschreiten bei jeder Variante mindestens eine bestehende Grenze. Die Solo-Bewertung bleibt getrennt.

## Wiederholung

Die [lokale Referenz](solo_rate.md#wiederholung), die [Vorhaltspuren](solo_gain.md#wiederholung), den Buchungsbericht und das unveränderte Quellverzeichnis von `1b16d032` verwenden. Die Build- und Laufordner müssen neu sein. Die Steuerdateien legen ausschließlich temporäre Varianten an. `releaseProof=False`.

```sh
set -eu
python3 -B "$R/solo_deep_boost.py" "$CURRENT" "$ARDUINO" --full --control
python3 -B "$R/solo_reserve_host.py" "$CURRENT" "$ARDUINO"
python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$g/reference" "$g/gain" "$out/booking.json"
for mode in half flat hold
do
    b="$g/$mode"
    python3 -B "$R/solo_reserve_build.py" "$CURRENT" "$CLI" "$b" "$mode"
    python3 -B "$R/solo_reserve_check.py" --inventory "$CURRENT" "$b"
    pypy3 -B "$R/solo_reserve_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
    python3 -B "$R/solo_reserve_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
done
```
