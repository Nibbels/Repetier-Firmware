# Task0032/0039 · Verwendungen auf dem Solo-Prüferstand

**Die 3.669 lokalen Zuordnungen und 191 historischen Ganzzahleingaben sind auf #2996 und #1432 bestätigt.** Die ältere Zahl von 253 Python-Einstiegen gehört zu #2994. Seit #2995 sind es mit dem M400-Test 254. Die [bereits belegten Verwendungen](host-edges.md) bleiben erhalten.

| Stand | Arduino | Native |
|---|---|---|
| [1b16d032](https://github.com/Nibbels/Repetier-Firmware/tree/1b16d0320fe91624862b47eaf07987b5c74c0f00) | [#2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279/job/161161702338) | [#1431](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778256/job/161161702517) |
| [7af9fd81](https://github.com/Nibbels/Repetier-Firmware/tree/7af9fd81da621cba46dacd7ffc976d1c8c4eca83) | [#2996](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52125011431/job/161178424699) | [#1432](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52125011494/job/161178425511) |

Der [Paarvergleich](solo_consumer_pair.py) verifiziert die vier vollständigen ZIP-Prüfsummen und die beiden Git-Stände. Die sieben Änderungen liegen in Prüfern von Task0034, außerhalb der 852 bisher gebundenen Dateien. Auf beiden Arduino-Ständen stimmen die 200 erzeugten Sketch-Quellen nach Abzug der bekannten Zusätze mit den Projektdateien überein.

## Übersetzung und Testabhängigkeiten

Die **512 Abhängigkeitsdateien je Paar** verteilen sich auf 308 Arduino- und 204 native Dateien der vier Boards. Zu jeder Datei existiert genau ein passendes Objektziel. Innerhalb jedes Bauwegs stimmen die Abhängigkeitsdateien abgesehen vom temporären Buildverzeichnis vollständig überein, einschließlich externer Pfade und Reihenfolge. Das sagt nichts über die Bytegleichheit der Zwischenobjekte aus.

Für RF2000-X44 stimmen zwischen beiden Bauwegen auch die geordneten projektlokalen Listen aller 51 gemeinsamen C++-Einheiten überein. Die 3.669 Einträge enthalten die jeweilige Quelle und ihre lokalen Abhängigkeiten. Sie betreffen 196 verschiedene Dateien. Die zusätzliche Arduino-Einheit enthält lokal nur den generierten Wrapper.

- `Motion.cpp` ist der einzige Solo-Verwender von `Repetier/FastRoot98.h` in dieser Auswertung. Der ältere Wurzelvergleich unter `research/task0039` bleibt Eingabe des Hosttests.
- Von den drei nicht in diesen Solo-Listen enthaltenen Headern erscheint `RF1000.h` bei RF1000 je 49-mal pro Bauweg. `PreparedStepCadence.h` und `RampArithmetic.h` erscheinen in keiner der 512 Dateien. Der [Übersetzungsnachweis für die Hosttests](consumer_scope.md) belegt ihren weiteren Gebrauch.

## Vollständiger Vergleich des Arduino-Hostordners

Je Stand liegen 259 protokollierte Aufrufe vor. Neben den 254 Python-Einstiegen gibt es die Compilerabfrage und je zwei C++-Übersetzungen und Programmstarts. Von 262 Dateien stimmen 252 bytegenau überein, darunter beide Programme. Der Prüfer erklärt jede der zehn übrigen Differenzen und verlangt danach wieder Bytegleichheit.

| Unterschied | Dateien |
|---|---:|
| Erwartete Git-Kennung in zwei Inventuren und der Arduino-Quellliste | 3 |
| Temporärer Verzeichnisname in AVR-Proben | 5 |
| Gemessene Laufzeit von `task0032-foreground` | 1 |
| Verweis aus `ui-action-encoding` auf die gleiche Anweisung in `linked_structure.py`, Zeile 107 bzw. 106 | 1 |

Fünf der 254 Python-Protokolle sind leer. Für die beiden darunterfallenden Task0039-Tests protokollierte ein lokaler Nachlauf mit dem [bestehenden Compiler-Wrapper](solo_replay_headers.py) alle 34 Übersetzungen. Die Uhrprobe verwendet `AvrClock.cpp` und `AvrClock.h`, die 32 GPIO-Varianten jeweils `ExtruderEnablePins.h` und `FastIO.h`. Das Startprogramm übersetzt den Ausschnitt aus `FirmwareMain.cpp` ab `initializeAvrPeripherals()` mit umbenanntem Einstieg. Alle Programmstarts bestanden. Die drei übrigen leeren Protokolle gehören zu `gcode-acceleration`, `scan_settings_variant` und `twi-transfer`.

## Historische Zahlenwerte auf beiden Bauwegen

Das Dezimalreplay lädt weiterhin `task0039-ascii-candidates.py` und darüber `task0039-math-candidates.py`. Der Prüfer bindet die Eingabefolgen per SHA-256. Er führt die verknüpfte Ganzzahlfunktion auf #2996 und #1432 ab Adresse `0x33834` mit jeweils 3.437 verschiedenen Eingaben aus. Alle Ergebnisse entsprechen der Referenz. Für jede Eingabe stimmen Taktzahl und Stapelbedarf beider Programme überein. Alle 191 historischen Einzelzeiten entsprechen auch den beiden Arduino-Berichten. Die größte beobachtete Laufzeit beträgt 984 CPU-Takte, der größte Stapelbedarf einschließlich Rücksprungadresse 13 Byte.

Die Einzelaufrufe umfassen keine Interrupts. Der Test belegt weder eine allgemeine Laufzeitgrenze noch die Auswahl des historischen Fließkommaparsers. Der vollständige Logvergleich ersetzt keine dynamische Prüfung aller Zweige und optionalen Jobs. Aus fehlenden Abhängigkeiten in den AVR-Listen folgt keine Löschfreigabe. Gemeinsame Zeitgrenzen, Endprüfung und physische Freigabe bleiben getrennt.

## Wiederholung

`SOURCE` enthält beide Git-Objekte und die unveränderten 852 Eingaben. Die vier ZIPs sind die Originale in Tabellenreihenfolge. Der Nachlauf verwendete Linux, CPython 3.12 mit aktiven Assertions und GCC 14.2. Er benötigt vertrauenswürdige Quellen und einen temporären Pfad ohne Leerzeichen.

```sh
python3 -B "$R/solo_consumer_pair.py" "$SOURCE" "$A2995" "$N1431" "$A2996" "$N1432"
```
