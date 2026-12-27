# Reichweite des Abgleichs für Test- und CI-Abhängigkeiten

Stand für RF2000-X44 ist `92c853c816a87ebafe1fb12def40e025cdf3eb31`. Das [Zusatzskript](solo_consumer_scope.py) liegt neben `solo_consumers.py`. Es liest 693 festgelegte Dateien einschließlich der drei Workflows und die beiden unveränderten Archive. Der Aufruf setzt das Quellverzeichnis dieses Stands voraus.

```sh
python3 -B solo_consumer_scope.py "$ROOT" "$ARDUINO_2994" "$NATIVE_1430"
```

Der Abgleich erfasst alle 253 direkt aufgerufenen Python-Hosttests aus `host/commands.txt`. Bei den 212 bisher nicht erfassten Tests findet die Suche nach exakten Werkzeugdateinamen in Zeichenketten und nach direkten Modulimporten vier Treffergruppen.

- `physical-e-clock.py` übersetzt das frühere E-Replay gegen `Repetier/PhysicalEClock.h`. Die Produktion nutzt diese Uhr in Extruder und HAL.
- `energy-period-exact.py` verwendet für alle 65.536 Fälle das aktuelle `PreparedDirectProfile.h` aus dem Firmwareverzeichnis. Der gleichnamige frühere Entwurf unterscheidet sich.
- `task0039-input-gate.py` lädt den nativen Buildprüfer für positive und negative Eingabeprüfungen.
- `communication-format.py` verifiziert drei historische Bench- und Preflight-Dateien bei vorhandenen Treffern mit den exakten Blob-IDs und 1, 2 und 2 Trefferzeilen. Ein ganz entfallener Treffer überspringt diese Kontrolle. Die drei Programme sind daneben weiterhin in bedingten Simulationsaufträgen genannt.

Die Suche erfasst indirekte Abhängigkeiten nur an ausgewählten Stellen. Beispielsweise startet `task0044-depth.py` die Tests für Grid und Pause mit 24, 32, 40 und 48 Plätzen. Damit wird auch `tests/task0032-ramp.inc` über `task0044-grid.cpp` weiter benutzt.

Die drei Workflowtexte nennen bei einem qualifizierenden Push direkt 36 Task0032/39-Pfade. Davon entfallen 28 auf Arduino, vier auf Native und vier auf zwei der 48 Simulationsjobs. 37 Simulationsjobs verlangen den historischen Zweig, manuelle Auslösung und das Eingabeflag. Neun weitere sind anderweitig bedingt. Diese 46 Jobs nennen zusammen 86 relative Pfade, darunter neun bereits im regulären Satz. 85 sind Werkzeugpfade und einer ist ein Test in einem separaten Quellbaum. Die Zählung beschreibt die Auswahl im Workflow. Sie belegt keine Ausführung der bedingten Jobs und keine identischen Dateiinhalte in abweichenden Quellbäumen.

- `archived-linked-costs` benötigt sechs CommonJS-Module und drei ältere, anhand der Blob-ID bestätigte Dateien für Schritt-, Planer- und Transportdaten. Die Daten bleiben historische Vergleichswerte.
- `current-compare-phase-clock` übersetzt das Replay mit der älteren lokalen Kopfdatei. Die Produktionsfassung ergänzt genau die Methode `edgeDeadline()`. Der Aufruf in `ZMotion.cpp` ist durch diesen Einzeltest nicht abgedeckt. Der [gesonderte Test des Produktionsprogramms](solo-reach.md#direkter-vergleich-mit-der-z-uhr-der-firmware) prüft die zusätzliche Funktion.

Für eine Ablösung müssen die zugehörigen Gegenproben auf die vorgesehene Quelle übertragen und die betroffenen Prüfungen mit vergleichbaren Ergebnissen erneut durchgeführt werden. Der statische Abgleich gibt keine Datei zur Löschung frei. Er umfasst keine vollständige Auflösung dynamischer Pfade, aller C++-Testhelfer oder externer Nutzer.
