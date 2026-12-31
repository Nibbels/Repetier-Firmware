# Solo X44 · Verbraucher auf Arduino #3000 und Native #1436

Der [Prüfer](solo_pair_consumers_3000.py) bestätigt den [früheren Befund](solo_build_consumers.md) auf `c48c392c`. Der zusätzliche Hosttest `recovery-scan-boundary` meldet vier erfolgreiche Fälle. In #3000 hat jeder der 255 Python-Einstiege aus `tests/` genau einen Aufruf und eine Protokolldatei. Alle fünf Task0039-Einstiege sind erfasst. Für die zwei ohne Ausgabe hat der Prüfer die Übersetzungen für Uhr (1), GPIO (32) und Start (1) lokal wiederholt. Die 200 Quellprüfsummen des Arduino-Inventars stimmen mit dem Arbeitsverzeichnis überein.

Aus 512 Compilerlisten ergeben sich für die 51 gemeinsamen X44-Einheiten dieselben 3.669 lokalen Einträge in gleicher Reihenfolge. Die 196 verschiedenen Dateien stimmen per SHA-256 mit dem nativen Eingabeprotokoll überein. Allein `Motion.cpp` nutzt dort `Repetier/FastRoot98.h`. Die [Verwendungen im Hosttest](consumer_scope.md) der historischen Wurzelreferenz, von `PreparedStepCadence.h` und `RampArithmetic.h` bleiben relevant.

Für beide X44-Bilder wurde das Bibliotheksinventar aus Linkkarte, Symbolen und Disassemblierung neu ermittelt. Es stimmt vollständig mit beiden Berichten in #1436 überein. Vier Bibliotheken liefern 75 Mitglieder mit 4.123 Flashbytes und zwei statischen SRAM-Bytes. Der [Workflow](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/.github/workflows/task0039-native.yml) erfasst intern die Prüfsumme seines temporären Native-ZIP vor Aufnahme der Berichte. Der Prüfer kontrolliert zusätzlich die Prüfsumme des vollständigen Archivs #1436. Von 24 externen Headern wichen beim früheren Quellenvergleich sieben ab. Ihre Herkunft sowie die des Startobjekts und der Bibliotheksmitglieder bleibt [vor einer Verteilung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/coordination/tasks/Task0039-distribution.md#vor-einer-verteilung) zu klären.

Ausgeführt mit CPython 3.12.16, aktiven Assertions und GNU C++ 14.2.0 ab `research/task0032-ports` mit einem sauberen Git-Arbeitsverzeichnis und den [Originalarchiven](https://github.com/Nibbels/Repetier-Firmware/blob/e69dfc13c2354570f3b2fe022f62970307a5a7b0/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich).

```sh
python3 -B solo_pair_consumers_3000.py /pfad/c48c392c /pfad/3000.zip /pfad/1436.zip
```

Vertauschte Archive wurden abgewiesen. Hinter der Archivprüfung fielen auch ein doppelter Hostaufruf anstelle des Starttests, eine geänderte Wurzeldatei und derselbe falsche Flashwert in beiden Berichten auf. Die Gegenproben liefen mit Kopien im Arbeitsspeicher.
