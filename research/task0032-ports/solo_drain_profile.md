# Solo X44 · Nachschubreserve beim Aktivieren kurzer Abschnitte

**Keine Übernahme.** Drei der vier lokalen Bilder verbinden bei 275 ms beide Übergänge. Das vierte besteht die bedingte Timer1-Prüfung und hält bei 275 ms zweimal an. Für die engste Regel liefert jeder positive Byte-Faktor mindestens eine Fahrt mit zusätzlichen E-Rückpulsen.

## Was sich ändert

Der [temporäre Bau](solo_drain_build.py) ändert nur den Executor von #2995. Bei höchstens zehn belegten Plätzen kann er beim Aktivieren das unskalierte Ziel senken. Die vorbereitete Höchstrate V, beide geschützten Belegungsprüfungen, Bremsgrenzen, Advance und Sender bleiben bestehen. Die Regel verlangt eine primäre X- oder Y-Bewegung mit `FLAG_JOIN_GRID`, höchstens 64 Restschritten N und V ≥ 2.048 Schritten/s. Eine aktive Intervallskalierung überschreibt das vorbelegte Ziel.

- `drain` zieht ⌊V/8⌋ ab.
- `window` verfolgt zusätzlich eine Entleerung ab mindestens 32 Plätzen. Bei einer Wiederholung erwartet es dieselbe Belegung, sonst einen Platz weniger. Es verlangt V ≤ 256 N und zieht 32 ⌊V/256⌋ ab.
- `flow` und `latch` verlangen außerdem eine positive Eingangsrate. Bei zehn oder mehr Plätzen müssen beim Abstieg die Eingangsrate und das bisherige Ziel mit V übereinstimmen. Unter zehn muss das bisherige Ziel auf dem reduzierten Wert liegen. Die erwartete Belegung steht im Zustandsbyte der Bewegung. Der Wert 2 bleibt für den Stillstand bei Suspendierung reserviert. [Pause und Wiederaufnahme](solo_drain_owner.py) bestehen die vorhandene Kontrolle mit zwei Werkzeugen.

## 58 vollständige AVR-Fahrten

Der [Lauf](solo_drain_run.py) setzt die Zusatzpause vor N238 relativ zur jeweils ersten Sendemöglichkeit. Der [Prüfer](solo_drain_check.py) bindet Bild und Protokolle, prüft die veröffentlichten Raten, die tatsächlichen Eingänge bei Advance, beide Übergänge, X und E bis M400 und M114. Die Tabelle zeigt 275 ms. Die beiden X-Abstände und die längste spätere Wartezeit einer bedienten E-Forderung stehen in CPU-Takten.

| Bild | Eingang N228 → N229 in Schritten/s | Belegung N238 und N239 | X vor N238 | X vor N239 | E rückwärts | E-Wartezeit |
|---|---:|---|---:|---:|---:|---:|
| [Referenz](solo_margin.md) | – | 2 und 2 | 49.214 | 49.214 | 20 | 39.293 |
| drain | 6.089 → 5.328 | 3 → 3 und 3 → 3 | 6.011 | 6.942 | 9 | 57.321 |
| window | 6.089 → 5.353 | 3 → 3 und 3 → 3 | 7.566 | 6.959 | 9 | 59.431 |
| flow | 6.085 → 5.349 | 3 → 3 und 3 → 3 | 5.943 | 7.267 | 8 | 51.163 |
| latch | 6.152 → 5.384 | 2 und 3 → 2 | 49.228 | 49.145 | 19 | 39.161 |

Die Formel für `flow` und `latch` ist identisch. Bei `latch` ersetzt eine Aufteilung in zwei Bytes die Schieberschleife. Bereits die erste Sendemöglichkeit vor N238 liegt bei 143.591.322 statt 143.641.883 Takten. Die geschützte Entscheidung fällt bei `latch` um 1.982 bzw. 3.655 Takte außerhalb von Interrupts zu spät. Bei `flow` bleiben 27.328 bzw. 17.429 Takte übrig.

Alle vier Bilder erreichen ohne Pause sowie bei 200 ms das Ziel ohne inneren Leerlauf. Bei 500 ms läuft die Queue leer. Von den vier Bildern durchlaufen `window`, `flow` und `latch` zusätzlich die [sieben Startpaare](solo_clock_feed.md). In allen 42 Fahrten gelingen beide Übergänge. Die kleinste Reserve außerhalb von Interrupts beträgt 34.317, 29.102 bzw. 841 Takte. Das sagt wenig über die benachbarte Pause von 275 ms aus.

Die vier Bilder brauchen in Tabellenreihenfolge 248.090, 248.194, 248.194 und 248.210 Byte Flash bei je 5.594 Byte statischem SRAM. Die unmodifizierte bedingte Timer1-Analyse schließt bei `latch` mit 39.037 Zuständen und 13.057 Takten für den eigenen Rumpf. Bei `drain` und `flow` bleibt jeweils eine Schieberschleife offen. Bei `window` passt der Quellenvertrag für das veränderte Rampenbyte nicht mehr. Die Einzelmessungen ergeben keine Freigabe.

## Warum ein anderer Faktor allein nicht reicht

Im [Hostraster](solo_drain_host.py) mit 2.596 Fahrten verursacht `drain` in sechs Fällen mehr Leerläufe. Bei `window` steigen in 14 Fahrten die E-Rückpulse und in sieben die inneren Halte. Bei `latch` dauern 14 Fahrten länger. Alle übrigen Messwerte stimmen überein. Auch bei den [6.272 verschobenen Blockfahrten](solo_drain_phases.py) stimmen für `latch` alle Zusammenfassungen überein.

Die [gezielte Gegenprobe](solo_drain_profile.py) verwendet F5880, Advance 20, einen Vorlauf von 10 mm und danach 255 Abschnitte von je 0,2 mm. Die ersten 16 Abstände betragen 4,5, 5 oder 5,5 ms, die folgenden jeweils 0,5 ms mehr. Die einzige Zusatzpause beginnt nach 64 bis 127 Befehlen. In 1.536 Fahrten erzeugt `latch` 92 Fälle mit mehr E-Rückpulsen und 22 mit mehr inneren Halten. Bei 4,5 und 5 ms sowie 200 ms Pause nach 66 Befehlen sinkt der größte X-Abstand von 715.338 auf 255.338 Takte. Gleichzeitig steigen die E-Rückpulse von 20 auf 23 und die inneren Halte von zwei auf vier.

Der [Faktorvergleich](solo_drain_amount.py) prüft für dieselbe Aktivierungsbedingung V − k ⌊V/256⌋. Sechs Fahrten mit 4,5 und 5 ms reichen aus. Jede Zeile enthält exakt die ganzzahligen k mit mehr E-Rückpulsen als in der Referenz. Sämtliche 256 Werte sind je Zeile einzeln ausgeführt. k = 0 und 32 stimmen mit den gesonderten Läufen der Referenz bzw. von `latch` überein.

| Pause in ms | Nach Befehlen | E rückwärts in der Referenz | k mit zusätzlichen E-Rückpulsen |
|---:|---:|---:|---|
| 125 | 108 | 14 | 26–64 und 211–255 |
| 150 | 88 | 23 | 1–41 |
| 200 | 66 | 20 | 31–153 |
| 215 | 66 | 20 | 107–174 |
| 250 | 66 | 20 | 175–201 |
| 275 | 66 | 20 | 196–219 |

Die Vereinigung deckt 1 bis 255 ab. Ein weiterer Versuch mit dieser Formel muss daher die Aktivierungsbedingung oder die Wahl des Faktors je Verlauf verändern. Der Ausschluss betrifft diese Hostfamilie. Die 1.536 Faktorvergleiche sind keine AVR-Fahrten.

## Wiederholung

[Eingaben und Umgebung](solo_margin.md#wiederholung) übernehmen. Alle Bäume und Protokolle unter `g` neu anlegen. Keine Hardware. `releaseProof=False`.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
python3 -B "$R/solo_booking.py" "$CURRENT" 2995.zip >"$g/booking.json"
for t in host phases profile amount owner
do
    python3 -B "$R/solo_drain_$t.py" "$CURRENT" 2995.zip
done
for v in drain window flow latch
do
    python3 -B "$R/solo_drain_build.py" "$CURRENT" "$CLI" "$g/$v" "$v"
    pypy3 -B "$R/solo_drain_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$v" "$g/$v-run"
    python3 -B "$R/solo_drain_check.py" "$OBJDUMP" "$g/$v" "$g/$v-run" "$g/booking.json"
done
python3 -B "$R/solo_drain_check.py" --inventory "$CURRENT" "$g/latch"
```
