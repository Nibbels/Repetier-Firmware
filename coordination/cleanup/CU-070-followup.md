# CU-070 · Nachprüfung der acht Befundgruppen

## Wiedereinstieg · 11.12.2026

1. **Ziel und Abnahmefrage.** Der Owner hat die acht Gruppen der Nachprüfung auf einem eigenen Branch freigegeben. Bleiben die Warnungen nach vorzeitigem Schließen oder Ersetzen des Z-Scan-Ergebnisses sichtbar und entfallen die ungenutzten EEPROM-Schreibzweige und Optionen bei sonst unveränderten Verträgen?
2. **Referenz.** Main [a2947440](https://github.com/Nibbels/Repetier-Firmware/commit/a29474404572a85da133ff1d3bdafb4e3b506fb5), seit [7b8ddb51](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) nur Koordination. [Native](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047) und [Supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) ebenfalls erfolgreich.
3. **Gesichert.** Eigener Branch `cleanup/CU-070-followup-eight` ab a2947440. Unveränderte Basis des LCD-Gegenbeispiels mit 16 Fehlschlägen in 64 Fällen. Die separate [X45-Arbeit #260](https://github.com/Nibbels/Repetier-Firmware/pull/260) und [Task0043 #259](https://github.com/Nibbels/Repetier-Firmware/pull/259) sind nicht enthalten.
4. **Weiter.** Meldungslebensdauer, schmaler Live-Encoder, Temperaturbereinigung, direkte Editoren, Menüdeklarationen, Warmup, Stopgrund und konstante Optionen in isolierten Commits prüfen. Gemeinsame PR-CI und Kompositionshinweise an 0032/0039. Kein eigener Merge, kein Flashen.
