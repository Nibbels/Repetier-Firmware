# Task0032 · Indirekte Testabhängigkeiten im M400-Stand

**Entscheidung für H4.** Die nachgewiesenen Verbraucher behalten ihre bisherigen Eingaben. Insbesondere bleiben `linked_timer1.py`, der frühere FastRoot98-Vergleich, das Rampenfragment und die drei historischen Kostendateien an ihren bisherigen Orten. Dafür genügt der bestehende Git-Stand. Es wurden keine Dateien verschoben, gelöscht oder zusätzlich archiviert.

## Python-Aufrufe

[Der Laufzeitabgleich](solo_host_edges.py) ergänzt die [statische Auswahl](consumer_scope.md). Er startet die 35 direkten Task0032-Tests sowie `task0027-timer-wait`, `task0039-arduino-inventory`, `task0039-input-gate`, `task0044-grid-publication` und `communication-format`. Bei der Ausführung einer Python-Datei wird die nächste aufrufende Datei im Quellbaum ermittelt. Ein weiterer Programmeinstieg ohne solchen Aufrufer wird getrennt gezählt. Mehrfachimporte aus dem Cache erzeugen dabei keinen neuen Eintrag.

| Ausgeführte Einstiegstests | Python-Dateien aus tools und research | Verschiedene Paare mit Aufrufer im Projekt | Weitere Programmeinstiege über alle Tests |
| --- | ---: | ---: | ---: |
| 35 Task0032-Tests | 48 | 133 | 3 |
| Alle 40 ausgewählten Tests | 53 | 140 | 4 |

Alle 31 bisher über Importsyntax gefundenen Module liefen. Die 17 weiteren Werkzeug- und Forschungsdateien der 35 Tests sind im Ergebnis einzeln ausgewiesen. Für 39 Tests stimmen die Ausgaben bytegenau mit den Hostprotokollen von #2995 überein. Beim Foreground-Test ist genau ein numerisches Feld `elapsedSeconds` für die lokale Ausführungszeit ausgenommen. Zehn Gegenproben mit je einer entfernten Verbindung wurden abgewiesen.

- `task0032-foreground.py` lädt `research/task0032-step-output/linked_timer1.py` direkt. `task0032-parallel-replays.py` erreicht dieselbe Datei über `advance-debt-linked.py`, `current-direct-energy-linked.py` und `current-stop-tail-linked.py`. Auch der kleine Prozesstest benötigt diese Kette.
- Der Mehrschritt-Timertest lädt den Timer-Commit-Test. Dieser konstruiert die Namen der beiden Tests für Energy- und Queue-Witness erst beim Aufruf. Die Mesh-Kalibrierung lädt `bed-mesh.py`. Der Timer-Wait-Test aus Task0027 startet den Long-Wait-Test in einem weiteren Prozess.
- `grid_publication.py` wird sowohl durch `g1_queue_witness.py` als auch direkt von Task0044 geladen. Das native Eingabegate aus Task0039 lädt über seinen Buildprüfer die Baseline aus Task0003 und die Task0034-Werkzeuge `recovery-link.py`, `renew-bound.py` und `verified-build.py`.
- `communication-format.py` bestätigt wie im CI-Protokoll einen Treffer in `parser-avr-bench.py` und je zwei in `resend-stream-preflight.py` und `small-cleanup-preflight.py`. Das sind geprüfte Git-Dateiinhalte. Keines dieser drei Programme wurde dabei ausgeführt.

## Erzeugte C++-Testdateien

[Der Compilerabgleich](solo_overlay_headers.py) prüft zwölf Übersetzungen in vier Hostläufen. Achtmal enthält das tatsächlich eingebundene, generierte Fragment beide durch die übliche Hostanpassung umgeschriebenen Header aus `Repetier/FastRoot98.h` und `research/task0039/FastRoot98.h`. Das betrifft je einen Lauf von Startlinie und Prime-Outcome, beide Motortreiberfälle aus Task0032 und die vier Pausentests mit 24, 32, 40 und 48 Plätzen aus Task0044. Für dieselben vier Kapazitäten weist die Compilerliste des Grid-Tests außerdem jedes Mal auf `tests/task0032-ramp.inc`. Die vier Ausgaben stimmen mit #2995 überein. Der Motortreibertest ist auch in der obigen Gruppe von 40 Tests enthalten. Insgesamt sind es 43 verschiedene Einstiegstests.

Die Generatoren für First-Model und Motion-Context behalten ebenfalls die Referenz beziehungsweise den Startlinien-Runner. Hier wurden nur die erzeugten Quellen geprüft. Die Übersetzung der Header allein belegt keine Ausführung aller enthaltenen Szenarien.

## Historische Vergleichseingaben

[Der Modellabgleich](solo_model_inputs.py) führt die beiden Modell-Selbsttests und die 1.440 Kostenfälle in einem temporären Verzeichnis mit sechs CommonJS-Modulen und drei historischen Eingaben aus. In fünf Gegenproben fehlt jeweils ein importiertes Modul. Alle fünf Läufe scheitern beim Laden des erwarteten Moduls. Eine zusätzliche Leerzeile in je einer temporären Kopie der drei Kosteneingaben führt zum erwarteten Prüfsummenfehler. Alle acht Gegenproben greifen. Die Kosten bleiben historische Referenzen.

Das unveränderte Phasenreplay liefert mit seinem bisherigen Header sowie mit dem Produktionsheader unter demselben lokalen Include-Namen für je 3.200.000 Operationen dasselbe Protokoll mit 76.836 zugelassenen Flanken. Die zusätzliche Methode `edgeDeadline()` der Produktion wird dort nicht aufgerufen. Ihr gesonderter Test bleibt erforderlich.

## Reproduktion und Grenzen

Eingaben sind ein sauberer Git-Checkout von `1b16d0320fe91624862b47eaf07987b5c74c0f00` und für die ersten beiden Prüfer zusätzlich das vollständige Arduino-Archiv #2995. Die Skripte prüfen 852 festgelegte Dateien einschließlich der 694 aus dem statischen Abgleich. Der lokale Nachlauf verwendete Linux, CPython 3.12, GCC 14.2.0 und Node 24.24.0. Der Workflow nennt Node 22.23.0. Die lokale Modellprobe ersetzt keinen CI-Lauf.

Die 852 festgelegten Dateien stimmen bytegenau mit `7af9fd81da621cba46dacd7ffc976d1c8c4eca83` überein. Alle sieben Änderungen dieses Folgestands liegen außerhalb der Auswahl. Die Läufe selbst beziehen sich auf #2995. Tests mit Git-Stand im Ergebnis benötigen einen eigenen Abgleich für den Folgestand.

Erfasst sind ausgeführte Python-Dateien im Quellbaum und ausgewählte Compilerabhängigkeiten. Die Aussage umfasst keine vollständige Auflösung aller übrigen Hosttests, dynamisch erzeugter Programme außerhalb des Baums, bedingter Workflowaufträge oder externer Verwendungen. Aus fehlenden Treffern folgt keine Erlaubnis zur Entfernung.
