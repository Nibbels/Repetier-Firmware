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

## Drei statt vier Abfragen am Ende

**Die Variante `compact3` spart 14 Bytes Flash gegenüber `double`. In keiner
der vier Fahrten ist sie schneller.** Die beiden frühen Öffnungen bleiben.
Mit drei späten Abfragen erhält die Simulation mittlere X-Geschwindigkeiten
von 30,221 / 29,390 / 28,732 / 25,658 mm/s. Bei 275 ms bleibt der Abstand
von 49.246 Takten bei N238. Bei 500 ms läuft die Queue wieder leer.
Die größte beobachtete erste RX-Latenz beträgt 871 Takte. Das Bild belegt
248.112 Bytes Flash und 5.594 Bytes statisches SRAM. Die unveränderte
IRQ-Inventur erfasst 38.333 Timer1-Zustände. Die [vollständige Prüfung
der TX-Startstellen](solo_split_direct.md) gilt nur für `double`.

Die kürzere Variante bringt die zehn Einträge der ZOffsetScan-Sprungtabelle
an eine andere Adresse. Die letzte Wortadresse 0x9350 wird in der linearen
Ausgabe mit dem unmittelbar folgenden Befehl zu einem vermeintlichen STS
verbunden. Tatsächlich beginnt an der durch den ersten Eintrag bestimmten
Grenze 0x118d2 die Befehlsfolge zum Laden der beiden Argumente für
`Commands::waitForMotion`. Der erste [Prüflauf mit 1b16d032](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/tools/task0034/recovery-link.py)
bricht dort ab. Die [Korrektur](https://github.com/Nibbels/Repetier-Firmware/commit/cc2cc05c1254338e354d04c6acbadc1e49d5108d)
prüft zusätzlich den Einstieg in die Funktion, die kodierte Aufrufadresse,
die Argumente und den Ergebnistest. Der nächste Befehl bei 0x118d4 bleibt
einzeln sichtbar. Die beiden bisherigen Bauwege mit je vier Boards liefern
dieselben Prüfergebnisse wie zuvor. Der erneute Versuch verwendet den
korrigierten Prüfer ohne Ausnahmen für konkrete Programmadressen.

COMPACT bezeichnet einen sauberen Checkout von cc2cc05c. Die anderen
Eingaben einschließlich booking.json bleiben wie oben.

```sh
python3 -B "$R/solo_split_build.py" "$COMPACT" "$CLI" "$g/compact3" compact3
pypy3 -B "$R/solo_split_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/compact3" "$g/compact3-run"
python3 -B "$R/solo_split_check.py" "$OBJDUMP" "$g/compact3" "$g/compact3-run" "$g/booking.json"
```
