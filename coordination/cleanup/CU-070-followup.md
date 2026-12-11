# CU-070 · Nachprüfung der acht Befundgruppen

## Wiedereinstieg · 11.12.2026

1. **Ziel und Abnahmefrage.** Der Owner hat die acht Gruppen der Nachprüfung auf einem eigenen Branch freigegeben. Bleiben die Warnungen nach vorzeitigem Schließen oder Ersetzen des Z-Scan-Ergebnisses sichtbar und entfallen die ungenutzten EEPROM-Schreibzweige und Optionen bei sonst unveränderten Verträgen?
2. **Referenz.** Main [a2947440](https://github.com/Nibbels/Repetier-Firmware/commit/a29474404572a85da133ff1d3bdafb4e3b506fb5), seit [7b8ddb51](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) nur Koordination und Dokumentation. [Native](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047) und [Supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) ebenfalls erfolgreich.
3. **Gesichert.** Alle acht Gruppen auf `cleanup/CU-070-followup-eight` bis [74fbaff4](https://github.com/Nibbels/Repetier-Firmware/commit/74fbaff47ddfb6c71bf66ba49e6b7ab1b74f9479). Auf der Basis scheiterten 16 von 64 LCD-Fällen. Im erweiterten Replay bestehen 192 Fälle einschließlich Zeitüberlauf. Die separate [X45-Arbeit #260](https://github.com/Nibbels/Repetier-Firmware/pull/260) und [Task0043 #259](https://github.com/Nibbels/Repetier-Firmware/pull/259) sind nicht enthalten.
4. **Weiter.** Die [PR-Akte](https://github.com/Nibbels/Repetier-Firmware/pulls?q=is%3Apr+head%3Acleanup%2FCU-070-followup-eight) hält den Qualifikationsstand für den Test-Merge fest. 0032/0039 übernehmen die Komposition und prüfen den tatsächlichen Integrationsstand erneut. Kein eigener Merge, kein Flashen.

## Prüfumfang

- LCD (1, 4, 5). Jede neue Meldung beginnt ohne geerbte Frist. Die Z-Scan-Anzeige fordert ihre 30 Sekunden weiterhin selbst an. Direkteditoren beenden den Bearbeitungsmodus ohne den Abschluss einer Modifikationsseite. Die sechs Bestätigungsaktionen bleiben erhalten. Die drei verwaisten externen Menüdeklarationen und der leere Formatfall entfallen.
- EEPROM (2). Ganze Blöcke schreibt der Live-Encoder nur für bestückte Hotends, Bett-PID und Vorheizprofile. Andere Blöcke werden abgewiesen. Die vollständige Rückleseprüfung bleibt über eine reine Testprojektion erhalten, einschließlich der persistenten und flüchtigen Timeouts. Layout, Prüfsummen, Feldschreiber und Laden bleiben erhalten. Der ungenutzte Z-Scan-Getter entfällt.
- Temperatur (3). Nur die ungenutzte Halteprobe entfällt. Vollleistungsprüfung und getrennte Behandlung ungültiger Messungen bleiben erhalten. Sensorfehler werden gesetzt, die Messwertaufnahme und das Bettlimit brauchen keine Scheinoptionen.
- Queue (6). Die Vorbereitung reserviert, zählt und publiziert dieselben vier Warmup-Einträge mit Wartezielen 3/2/1/0. Zwischen Entscheidung und Publikation läuft kein weiterer Vordergrundproduzent. Der Timer kann die leere Queue nicht füllen. Alle vier Warteaufrufer brauchen genau einen freien Platz.
- Stop und Optionen (7, 8). Mechanischer Druckstopp behält Z-Block, der unbenutzte Meldegrund ZMin entfällt. Endstopps bleiben unverändert. Normaler Abschluss meldet Fehler, die Präsentation nach Stop bleibt still. G0/G1 melden abgewiesene Bewegungen. Die IRQ-Sperre sichert und sperrt sofort und stellt den vorigen Zustand wieder her.

## Bei der Komposition

- #260 ändert den früheren Lighting-Encoder. Dessen Abbildung für die Rückleseprüfung gehört in `projectRestored` im EEPROM-Test. X45-Leseweg, Feldschreiber und Auto/Off-Bedienung beibehalten.
- #259 ändert dort das reservierte SenseOffset-Byte. Null in der Testprojektion sichern, reale Lade- und Patchlogik übernehmen. Am Druckabschluss nur die neue Auswahlgrenze als Parameter führen. Selektion vor dem Retract und die stille Stop-Präsentation erhalten. Tests auf den tatsächlich integrierten Code ausrichten, Warmup-Anker und Quellbindungen des kombinierten Stands nachprüfen.
