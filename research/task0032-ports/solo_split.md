# Solo X44 · Zweite Empfangsprüfung vor der E-Buchung

**Beide Versuche lassen bei 275 ms noch einen Zwischenhalt bei N238.** Die
[Referenz und der frühere Viererversuch](solo_guard.md) haben hier jeweils zwei.
Bei 500 ms läuft die Warteschlange in allen Varianten nach N237 leer.
Die mittlere X-Geschwindigkeit ohne Pause sinkt gegenüber der Referenz um
0,81 bzw. 0,61 Prozent. Aus dem entfallenen zweiten Halt folgt deshalb
noch keine generelle Verbesserung des Nachschubs.

Der [Generator](solo_split_build.py) belässt die vier bedingten Öffnungen
vor dem Timervergleich. Er ergänzt in StepExecutor nach der E-Rechnung und
vor der erneuten Prüfung von Sperren und Fehlern eine weitere Gelegenheit
für ein bereits wartendes Byte. Nur bei RXC0 folgt SEI, NOP, CLI.
Bei `double` prüft die CPU nach dieser Öffnung nochmals RXC0 und wiederholt
die Öffnung bei Bedarf genau einmal. Eine höher priorisierte COMPA kann die
erste Gelegenheit belegen. Die Prüfung aller Sperren vor dem Buchen von E
bleibt hinter beiden Öffnungen. Beide Bilder entstehen separat aus 1b16d032.

| Lokales Bild | Flash in Bytes | Statisches SRAM | X ohne Pause in mm/s | X bei 200 ms | X bei 275 ms | X bei 500 ms |
|---|---:|---:|---:|---:|---:|---:|
| split | 248.098 | 5.594 | 30,221 | 29,390 | 28,732 | 25,655 |
| double | 248.126 | 5.594 | 30,281 | 29,438 | 28,744 | 25,691 |

| Bild | Größte erste RX-Latenz in Takten | Kleinste Belegung ohne Pause / 200 ms / 275 ms | X-Abstand N238 bei 275 ms | E rückwärts bei 275 ms |
|---|---:|---|---:|---:|
| split | 871 | 39 / 14 / 2 | 49.246 | 15 |
| double | 856 | 39 / 14 / 2 | 48.902 | 15 |

Der [Drucklauf](solo_split_run.py) verwendet dieselben 5.734 Bytes bis M400
und M114. Die [Kontrolle](solo_split_check.py) bindet Bild, Befehlsadressen
und alle vier Verläufe je Variante und prüft Bewegung und Empfang einschließlich
der Gegenproben. Bei jeder der acht Fahrten bleiben 9.174 X-Anstiege,
Z-Endposition 254 und E-Saldo 896 erhalten. Die Differenz zwischen physischem
E und Basis liegt dabei zwischen −2 und +22 Schritten.

Die Messwerte gelten für die simulierten Fahrten. Andere Phasen, die
gemeinsame Zeitrechnung mit Bewegung und Nebenaufgaben sowie die
unabhängige Qualifikation eines geänderten Zielbilds bleiben offen.
Keine Änderung an der Produktionsfirmware. `releaseProof=False`.

## Wiederholung

Die [Eingaben der lokalen Referenz](solo_margin.md#wiederholung) verwenden.
OBJDUMP ist ein absoluter Pfad. Für beide Varianten neue Zielordner wählen.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
export OBJDUMP
python3 -B "$R/solo_booking.py" "$CURRENT" 2995.zip >"$g/booking.json"
for v in split double
do
    python3 -B "$R/solo_split_build.py" "$CURRENT" "$CLI" "$g/$v" "$v"
    pypy3 -B "$R/solo_split_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$v" "$g/$v-run"
    python3 -B "$R/solo_split_check.py" "$OBJDUMP" "$g/$v" "$g/$v-run" "$g/booking.json"
done
```
