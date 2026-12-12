# Worker A – M3904 in zwei getrennten Commits ausbauen und dokumentieren

Übernimm den Folgeauftrag für **Nibbels/Repetier-Firmware**. Der Owner hat am 12.12.2026 die vollständige Ausgabe des Bett-Messrasters als entbehrliche Debugfunktion freigegeben. Die Entscheidung gilt auch dann, wenn die Flash-Lücke dadurch nur teilweise geschlossen wird. Deine erste Vergleichsrunde ist beendet. Jetzt ist die Umsetzung auf einem isolierten Arbeitszweig beauftragt.

Lies AGENTS.md, coordination/TASKS.md und die aktuellen Einstiege von Task0044 und Task0032. Prüfe den Live-Stand, offene PRs und Überschneidungen mit 0032 und 0043. Verwende einen eigenen temporären Zweig, vorgeschlagen `task/Task0044-m3904-retirement`, vom aktuellen `ai-firmware-review`. Falls die Arbeit bereits begonnen hat, setze sie am verifizierten Stand fort. Nur 0032/0039 integriert Main. Lasse die aktiven 0043- und 0044-Zweige unangetastet. Keine Hardwareversuche.

**Abnahmekriterium.** Genau ein rücknehmbarer Commit enthält die komplette Produktivänderung und die zugehörigen Tests. Sein unmittelbarer Nachfolger dokumentiert den Ausbau und verlinkt den tatsächlich gesicherten Entfernungscommit. Die Drucker behalten ihre Mesh-Funktionen. Miss den Nettoeffekt auf allen vier Boards.

## 1. Ein Entfernungscommit

Vorgeschlagener Titel ist *Remove M3904 full bed mesh diagnostics*. Sammle die vollständige Änderung in diesem einen Commit. Halte die beiden früheren UI-Optimierungen, den M360-Versuch, CU057, Digit-CMP und die Planeränderungen aus diesem Diff heraus. Für die Kombinationstests kannst du sie in einer separaten Diagnosekopie verwenden.

- Entferne den Dispatch und die Deklaration von `Calibration::reportBedMesh` in GCodeCommands.cpp und GCodeCommands.h, den Handler in BedMeshCommands.h sowie die M3904-Sonderbehandlung in GCodeInput.cpp. M3904 einschließlich bisheriger S/P-Varianten soll den vorhandenen Vertrag für unbekannte M-Codes einhalten. Keine neue Ersatzfunktion, kein M3013-Alias, kein stillgelegter Schalter.
- Entferne `WorkingBedMesh::reportSlot`, `printGrid`, `ReportGrid`, die Deklarationen in BedMeshState.h und das nur dazu verwendete Fragment BedMeshDiagnostics.h samt Include in BedMesh.cpp. Prüfe anschließend exklusiv genutzte Formattexte und Helfer einschließlich `Com::tSemiColon`. Lösche nur nachgewiesen verwaiste Bestandteile.
- Erhalte M3009 einschließlich Status, Slotwahl und Off, M3900/M3901, M3902, Bett- und Z-Scan, Messraster, Interpolation, Kompensation, SenseOffset, EEPROM-Format, CRC, Profilvalidierung, Speicher- und Ladefunktionen sowie Fehlermeldungen. `reportBedMeshField` in BedMeshGrid.h gehört zur Validierung. Die gemeinsam genutzten Heizungs-, Bedienfeld- und Bewegungsdienste bleiben intakt.
- **Kein Min/Max-Ersatz in diesem Auftrag.** Auch keine neue Anzeige, Kurzantwort, versteckte Druckfunktion oder EEPROM-Änderung. Die 40 Bewegungsplätze im 0044-Vergleich bleiben erhalten.

### Prüfungen im selben Commit

Passe die echten Testerwartungen und gegebenenfalls betroffene Quellbindungen an. Bewahre historische Nachweise. Prüfe insbesondere folgende Fälle.

1. In [bed-mesh.py](../tests/bed-mesh.py) und [bed-mesh.cpp](../tests/bed-mesh.cpp) die entfallene Ausgabe samt Test-Include ablösen. Bestehende Prüfungen von Profilwechsel, beschädigten Daten, Speicherfehlern, Heizungsdienst und Abbruch auf den verbleibenden Pfaden erhalten.
2. In [cu034-dispatch-contract.cpp](../tests/cu034-dispatch-contract.cpp) und [serial-protocol.cpp](../tests/serial-protocol.cpp) für ASCII und Binary V2 nachweisen, dass gültig gerahmte alte M3904-Anfragen nur die reguläre Protokollquittung erhalten. Keine Rasterausgabe, kein Zugriff auf fremde Slots, keine Bewegungssynchronisation und kein Zurücksetzen der Inaktivitätszeitgeber. Prüfsummen, Zeilennummern, Resend und die Feldprüfung der verbleibenden Befehle unverändert lassen.
3. Den Fall `prior-m3904` in [serial-emergency-priority.inc](../tests/serial-emergency-priority.inc) und [serial-protocol.py](../tests/serial-protocol.py) explizit neu bewerten. Der alte Test verwendet ein Z-Feld vor M112. Nach Wegfall des M3904-Sonderparsers gelten die Regeln eines unbekannten Befehls. Den nachfolgenden Notstopp und die bisherigen Ablehnungsfälle der weiterhin streng geprüften Kommandos nachweisen. Keine pauschale Lockerung oder ersatzlose Löschung des Tests.
4. Führe die betroffenen Hostreplays und die vier regulären nativen AVR-Builds mit unveränderten Recovery-Prüfungen durch. Vergleiche den direkten Elternstand mit dem Entfernungscommit. Prüfe verbleibende Referenzen, gelinkte Symbole und exklusive Ausgabetexte. Halte den Entfernungscommit auf dem eigenen Zweig fest und prüfe seine Remote-SHA vor dem nächsten Commit.

## 2. Unmittelbar folgender Dokumentationscommit

Vorgeschlagener Titel ist *Document M3904 removal and restoration*. Ändere ausschließlich Dokumentation. Verlinke in [Scans und Persistenz](z-offset/scans-and-persistence.md) einen eigenen Abschnitt oder eine neue Datei unter docs/z-offset für die ehemalige Mesh-Ausgabe. Bereinige aktive Befehlslisten und aktuelle Verweise. Historische Berichte bleiben als solche erkennbar.

- Nenne die **vollständige tatsächliche SHA des ersten Commits**, den klickbaren GitHub-Commitlink und die Eltern-SHA als letzten Stand vor dem Ausbau. Keine Platzhalter, lokale Zwischen-SHA oder Hashes aus einem späteren Kombinationsversuch. Die unveränderte Historie des Entfernungscommits muss bei der Übergabe an 0032 erhalten bleiben. Falls die Integrationsmethode die SHA ändert, muss 0032 den dauerhaft erreichbaren integrierten Commit nachtragen.
- Beschreibe den früheren Funktionsumfang anhand des Elternstands. M3904 ohne S verwendete den aktiven Slot, S1 bis S9 wählte einen gemessenen Slot nur zum Lesen. P0 bzw. kein P lieferte Schritte, P1 Millimeter. Dokumentiere Achsen und Reihenfolge, Versionsfeld, Vorzeichen und Höhenrekonstruktion, Referenz, manuellen Z-Offset, Verzug, Indizes und Slot. Erkläre das Lesen fremder Profile ohne Wechsel des aktiven Rasters, die Prüfung des gespeicherten Profils, das Abwarten der Bewegung einschließlich E, Scan-Sperren, Bedienfeldausschluss, Heizungsdienst und Abbruch bei Fehlern.
- Dokumentiere die Rückkehr über die Umkehr **nur des ersten Commits** auf einem Prüfzweig. Bei späteren Konflikten die frühere Funktion aus dessen Elternstand übernehmen und an die dann aktuellen Profil-, Parser- und Schutzverträge anpassen. Prüfe die Rücknahme einmal in einer temporären Kopie. Die betroffenen Produktions- und Testdateien müssen wieder dem Elternstand entsprechen. Erneute Verhaltens-, Speicher- und Timingprüfung vor Übernahme.
- Vermerke die [zurückgestellte LCD-Idee zur Bettneigung](z-offset/bedmesh-tilt-display-idea.md) in der Ausbau-Doku. Nur falls die Neigung später beurteilt werden soll und Speicher frei wird, könnte eine Karte mit vier Zeilen, vier oder sechs Spalten und Min/Max genügen. In diesem Auftrag bleiben Anzeige und Ersatzabfrage vollständig außen vor.

## Größenvergleich und Rückgabe

Die frühere Symbolgröße von 1.968 Byte auf X44 ist kein Löschgewinn. Miss auf identischem Ausgangsstand jeweils mit und ohne M3904. Berichte je Board Text plus Daten vor Padding, finales Flash, beide Recovery-Reserven und statisches SRAM. Zeige fehlgeschlagene Größenproben ausdrücklich. Halte den isolierten Gewinn und das Ergebnis der kombinierten Firmware getrennt.

Die letzte gemeinsame Größenprobe enthielt [0044 mit 40 Plätzen](https://github.com/Nibbels/Repetier-Firmware/commit/893791ee1d4b99622e19d8dc450e57f21da04267), [0043 ohne Digit-CMP](https://github.com/Nibbels/Repetier-Firmware/commit/3341f5094cac3f12da45df8dc6141ac8006f23da), [CU057](https://github.com/Nibbels/Repetier-Firmware/commit/08ff517a07988bf64e8bf43f8aa715bfc77298ff) und deine beiden UI-Patches mit Tests aus Task0044-Worker-A.zip. Ohne den M360-Versuch fehlten dort mindestens 1.720 Byte auf RF2000 und 1.680 Byte auf RF2000v2. Reproduziere den Vergleich mit M3904-Ausbau und prüfe die echte Partitionierung. Bei verändertem Main bereits enthaltene Änderungen nur einmal zählen.

Gib 0044 und 0032 die beiden Commitlinks in Reihenfolge, den Branch, den Link zur Wiederherstellungsdoku, das Ergebnis der Rücknahmeprobe, die Messwerte und die offenen Prüfungen. Halte dich für PR und CI an den aktuellen Repositoryvertrag. Keine weiteren Funktionsstreichungen, falls die Einsparung nicht ausreicht.
