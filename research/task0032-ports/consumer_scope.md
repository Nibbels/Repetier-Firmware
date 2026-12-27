# Reichweite des Abgleichs für Test- und CI-Abhängigkeiten

Stand für RF2000-X44 ist `1b16d0320fe91624862b47eaf07987b5c74c0f00`. Das [Zusatzskript](solo_consumer_scope.py) liegt neben `solo_consumers.py`. Es liest 694 festgelegte Dateien einschließlich der drei Workflows und die beiden unveränderten Archive. Der Aufruf setzt das Quellverzeichnis dieses Stands voraus. Der [frühere Vergleich für #2994 und #1430](https://github.com/Nibbels/Repetier-Firmware/tree/5ac9411551bdf2d5cff6a5d26aa47484992548c8/research/task0032-ports) bleibt auf seinem eigenen Stand wiederholbar.

Die Eingaben für alle drei Skripte sind der Quellbaum von 1b16d032, das Arduino-Archiv #2995 und das Native-Archiv #1431 in dieser Reihenfolge. Python ab 3.11 mit aktiven Assertions ist erforderlich.

Der Abgleich erfasst alle 254 direkt aufgerufenen Python-Hosttests aus `host/commands.txt`. Der neue M400-Test gehört zur engeren Auswahl von 42 Python-Tests. Der Prüfer gleicht den Befehlsaufruf und das Ergebnis bis zu den beiden Stopps mit den ausgewählten Quellen ab. Die elf [Gegenproben](consumer_controls.py) verwerfen unter anderem ein fehlendes M400-Kommando und ein verändertes Stoppergebnis. Bei den 212 bisher nicht erfassten Tests findet die Suche nach exakten Werkzeugdateinamen in Zeichenketten und nach direkten Modulimporten vier Treffergruppen.

- `physical-e-clock.py` übersetzt das frühere E-Replay gegen `Repetier/PhysicalEClock.h`. Die Produktion nutzt diese Uhr in Extruder und HAL.
- `energy-period-exact.py` verwendet für alle 65.536 Fälle das aktuelle `PreparedDirectProfile.h` aus dem Firmwareverzeichnis. Der gleichnamige frühere Entwurf unterscheidet sich.
- `task0039-input-gate.py` lädt den nativen Buildprüfer für positive und negative Eingabeprüfungen.
- `communication-format.py` verifiziert drei historische Bench- und Preflight-Dateien bei vorhandenen Treffern mit den exakten Blob-IDs und 1, 2 und 2 Trefferzeilen. Ein ganz entfallener Treffer überspringt diese Kontrolle. Die drei Programme sind daneben weiterhin in bedingten Simulationsaufträgen genannt.

Die Suche erfasst indirekte Abhängigkeiten nur an ausgewählten Stellen. Beispielsweise startet `task0044-depth.py` die Tests für Grid und Pause mit 24, 32, 40 und 48 Plätzen. Damit wird auch `tests/task0032-ramp.inc` über `task0044-grid.cpp` weiter benutzt.

## Tatsächlich eingebundene Header

[Der lokale Nachlauf](solo_replay_headers.py) benötigt nur den unveränderten Quellbaum als Argument. Unter Linux mit GCC 14.2.0 bestanden sechs Hosttests und drei eigenständige C++-Replays. Der Wrapper ergänzt die Compileraufrufe um `-MMD` und `-MF`. Er erfasst Pfad und SHA-256 während des Builds, bevor die Tests ihre temporären Dateien entfernen. Alle 14 Übersetzungen nutzten die erwarteten Dateien.

| Test oder Replay | Aufrufe | Nachgewiesene Header |
| --- | ---: | --- |
| energy-period-exact | 1 | PreparedDirectProfile.h, ExactQueuedPeriod.h |
| m400-compensation | 1 | ZMotion.h, BedMeshProfileGrid.h |
| physical-e-clock | 1 | PhysicalEClock.h |
| task0032-queue-junction | 4 | junction-reference.h |
| task0044-grid | 1 | task0032-ramp.inc |
| pause-sense-offset | 3 | PreparedStepCadence.h, RampArithmetic.h |
| motion-domain-replay | 1 | junction-reference.h |
| physical-schedule-replay | 1 | PreparedStepCadence.h |
| ramp-arithmetic-replay | 1 | RampArithmetic.h |

Beim Pausentest greifen zwei Übersetzungen direkt auf die Produktionsheader zu. Die Einstellungsvariante verwendet zwei bytegleiche Kopien. Das Grid-Fragment stammt aus `tests` und die Junction-Referenz aus `tools/task0032`. Alle übrigen aufgeführten Header stammen aus `Repetier`. Diese Messung beschreibt den lokalen Nachlauf. Die CI-Protokolle enthalten keine identische Compilerinstrumentierung.

## Workflows

Die drei Workflowtexte nennen bei einem qualifizierenden Push direkt 36 Task0032/39-Pfade. Davon entfallen 28 auf Arduino, vier auf Native und vier auf zwei der 48 Simulationsjobs. 37 Simulationsjobs verlangen den historischen Zweig, manuelle Auslösung und das Eingabeflag. Neun weitere sind anderweitig bedingt. Diese 46 Jobs nennen zusammen 86 relative Pfade, darunter neun bereits im regulären Satz. 85 sind Werkzeugpfade und einer ist ein Test in einem separaten Quellbaum. Die Zählung beschreibt die Auswahl im Workflow. Sie belegt keine Ausführung der bedingten Jobs und keine identischen Dateiinhalte in abweichenden Quellbäumen.

- `archived-linked-costs` benötigt sechs CommonJS-Module und drei ältere, anhand der Blob-ID bestätigte Dateien für Schritt-, Planer- und Transportdaten. Die Daten bleiben historische Vergleichswerte.
- `current-compare-phase-clock` übersetzt das Replay mit der älteren lokalen Kopfdatei. Die Produktionsfassung ergänzt genau die Methode `edgeDeadline()`. Der Aufruf in `ZMotion.cpp` ist durch diesen Einzeltest nicht abgedeckt. Der [gesonderte Test des Produktionsprogramms](solo-reach.md#direkter-vergleich-mit-der-z-uhr-der-firmware) prüft die zusätzliche Funktion.

Für eine Ablösung müssen die zugehörigen Gegenproben auf die vorgesehene Quelle übertragen und die betroffenen Prüfungen mit vergleichbaren Ergebnissen erneut durchgeführt werden. Der statische Abgleich gibt keine Datei zur Löschung frei. Er umfasst keine vollständige Auflösung dynamischer Pfade, aller C++-Testhelfer oder externer Nutzer.
