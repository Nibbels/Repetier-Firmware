# X44 · Unabhängiger Neubau mit CMake und dem nativen Skript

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

Mit aktiven Python-Assertions, CMake 3.31.6, GNU Make, dem separaten AVR-GCC 7.3.0 aus Arduino7, den Projektabhängigkeiten und dem STK500v2 aus AVR 1.8.6. Das Skript setzt SOURCE_DATE_EPOCH auf 1798372800 für den 27. Dezember 2026 und verwendet neue temporäre Verzeichnisse. Der Nachweis bezieht sich ausschließlich auf RF2000-X44. Keine allgemeine Garantie für andere Quellstände oder Werkzeugversionen. `releaseProof=False`.

```sh
python3 -B "$R/solo_cmake_repeat.py" "$CURRENT" 1433.zip "$AVR_BIN" "$BOOT" "$CMAKE"
```
