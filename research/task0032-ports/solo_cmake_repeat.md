# X44 · Unabhängiger Neubau mit CMake und dem nativen Skript

## Native #1436 am 31.12.2026

Der [Prüfer](solo_cmake_repeat.py) hat auf dem sauberen Git-Stand
[`c48c392c`](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c)
zwei neue RF2000-X44-Builds ausgeführt. Als Referenz diente
[Native #1436, Artefakt 18094805850](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/artifacts/18094805850).
Für das ZIP mit 31.460.900 Byte gilt SHA-256
`3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc`.
Wie im Workflow ist SOURCE_DATE_EPOCH der Zeitstempel dieses Commits,
1798495572. Der Prüfer wählt über die Archivprüfsumme den zusammengehörigen
Quellstand, Zeitstempel und die erwarteten Bildprüfsummen aus.

| RF2000-X44 | Ergebnis für den direkten Aufruf und CMake 3.31.6 |
|---|---|
| Anwendungs-HEX einschließlich CMake-Ausgabe | Bytegleich mit CI, SHA-256 `4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e` |
| ELF ohne Debugdaten | Bytegleich mit CI, SHA-256 `94dbba8dc585d45a53adedc64a5d416da301ae631ce7392832883418a533f84f` |
| ELF mit Debugdaten | Beide lokalen ELF identisch. Die ELF des CI-Laufs unterscheidet sich. |
| Symbole, Recovery-Text, Verifikation | Bytegleich mit CI |
| Flash und statisches SRAM | 247.996 und 5.594 Byte |
| Zweiter Aufruf des CMake-Buildziels | HEX und Bericht in Inhalt und Änderungszeit unverändert |

Alle 51 Übersetzungsbefehle und 74 Linkeingänge stimmen nach der
unten beschriebenen Pfadbereinigung überein. Sämtliche 220 Abhängigkeiten
und fünf Bibliotheks- und Startdateien wurden einzeln abgeglichen.
Die vier falschen CMake-Konfigurationen wurden verworfen. Der Prüfer
wies auch ein fremdes Archiv und das richtige ZIP mit dem falschen
Quellstand `1b16d032` ab. Der direkte Aufruf und CMake nutzen beide
das native Buildskript. Der Vergleich prüft die beiden Einstiege und
die erzeugten Dateien mit derselben Werkzeugkette.

## Früherer Vergleich mit Native #1433

**Beide lokalen Wege liefern bytegenau das Programm aus Native #1433.** Der [Prüfer](solo_cmake_repeat.py) führt auf dem sauberen Stand `22defc3618ba3445c4eafe324529fe8e9aa73f17` zwei neue Builds aus. Die [frühere Prüfung](solo_coreless.md) glich den gesicherten CMake-Bericht mit dem regulären Build ab. Hier werden die Konfiguration, das Buildziel und der anschließende Lauf ohne Änderungen tatsächlich ausgeführt.

| Vergleich | Ergebnis |
|---|---|
| CMake-Ausgabe, HEX im CMake-Bauverzeichnis, direktes HEX, CI-HEX | Identisch, SHA-256 `1f3b835b15290be18ddb04e9163bf8bb9f54fb282b7752df3dd169fcee4a194b` |
| Lokale ELF mit Debugdaten | Untereinander identisch |
| ELF nach avr-objcopy --strip-debug | Alle drei identisch, SHA-256 `2d8ca9d5ccdebc282d0c66e573864777efae35c99fc3705178a53a0587d69ce3` |
| Symbole, Recovery-Text und Verifikationsdatei | Jeweils bytegleich |
| Speicherplatz | 247.996 Byte Flash, 5.594 Byte statisches SRAM |
| Zweiter CMake-Aufruf ohne Änderungen | Ausgabe-HEX und Bericht unverändert einschließlich Zeitstempel |

Die vollständige ELF aus CI hat andere Debugdaten. Im Abschnittsverzeichnis unterscheiden sich die Größen von .debug_line und .debug_str. Jeder Build muss die eigenen Prüfsummen von ELF, Map, Objektdateien und Eingangsbericht erfüllen. Eine Übereinstimmung der gerätespezifischen Dateien wird separat geprüft. Der CI-Bericht für den CMake-Lauf muss außerdem dieselbe ELF-Prüfsumme wie der native CI-Lauf ausweisen.

Die Verzeichnisse von Checkout, Werkzeugen und temporärem Build sowie der einmalige Dateistamm für die LTO-Partitionen werden für den Pfadvergleich vereinheitlicht. Alle 51 Übersetzungsbefehle stimmen einschließlich der Reihenfolge überein. Das gilt auch für die 74 Linkeingänge. Der Prüfer liest die 220 Abhängigkeiten und fünf Bibliotheks- und Startdateien am lokalen Pfad und vergleicht jeden Inhalt mit den gespeicherten Prüfsummen. Kein Arduino-Core-Eingang. Die 51 Objektnamen werden zwischen den Läufen verglichen und die einzelnen Objektprüfsummen jeweils im eigenen Build geprüft.

CMake verwirft alle vier Gegenproben mit der erwarteten Meldung. Getestet wurden keine Boardwahl, X44 und RF2000 gleichzeitig, fehlendes AVR-Binärverzeichnis und fehlende Bootloader-Datei. Der Bootloader dient als Prüfeingabe. Es findet kein Flashen statt.

## Wiederholung

Mit aktiven Python-Assertions, CMake 3.31.6, GNU Make, dem separaten AVR-GCC 7.3.0 aus Arduino7, den Projektabhängigkeiten und dem STK500v2 aus AVR 1.8.6. Für #1433 gilt weiterhin SOURCE_DATE_EPOCH 1798372800 für den 27. Dezember 2026. Beide Varianten verwenden neue temporäre Verzeichnisse. Der Nachweis bezieht sich ausschließlich auf RF2000-X44. Keine allgemeine Garantie für andere Quellstände oder Werkzeugversionen. `releaseProof=False`.

```sh
python3 -B "$R/solo_cmake_repeat.py" "$SOURCE_C48C392C" 1436.zip "$AVR_BIN" "$BOOT" "$CMAKE"
```
