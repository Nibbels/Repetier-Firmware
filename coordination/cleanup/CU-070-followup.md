# CU-070 · Nachprüfung der acht Befundgruppen

## Wiedereinstieg · 11.12.2026

1. **Ziel und Abnahmefrage.** Der Owner hat die acht Gruppen der Nachprüfung auf einem eigenen Branch freigegeben. Bleiben die Warnungen nach vorzeitigem Schließen oder Ersetzen des Z-Scan-Ergebnisses sichtbar und entfallen die ungenutzten EEPROM-Schreibzweige und Optionen bei sonst unveränderten Verträgen?
2. **Referenz.** Main [a2947440](https://github.com/Nibbels/Repetier-Firmware/commit/a29474404572a85da133ff1d3bdafb4e3b506fb5), seit [7b8ddb51](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987) nur Koordination und Dokumentation. [Native](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047) und [Supplemental](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) ebenfalls erfolgreich.
3. **Gesichert.** Alle acht Gruppen auf `cleanup/CU-070-followup-eight` bis [74fbaff4](https://github.com/Nibbels/Repetier-Firmware/commit/74fbaff47ddfb6c71bf66ba49e6b7ab1b74f9479). Auf der Basis scheiterten 16 von 64 LCD-Fällen. Im erweiterten Replay bestehen 192 Fälle einschließlich Zeitüberlauf. 52 lokale Prüfläufe grün, erster PR-Lauf rot. In diesem Commit bleibt die IRQ-Sperre explizit inline. Die separate [X45-Arbeit #260](https://github.com/Nibbels/Repetier-Firmware/pull/260) und [Task0043 #259](https://github.com/Nibbels/Repetier-Firmware/pull/259) sind nicht enthalten.
4. **Weiter.** Die erneute Qualifikation des erzwungenen Inline-Konstruktors mit unveränderten Prüfkriterien ist in der [CI-Akte von #261](https://github.com/Nibbels/Repetier-Firmware/pull/261) dokumentiert. Am Linkergebnis prüfen, dass die zusätzlichen Aufrufe verschwinden und der Flashbedarf sinkt. 0032/0039 übernehmen die Komposition und prüfen den tatsächlichen Integrationsstand erneut. Kein eigener Merge, kein Flashen.

## Prüfumfang

- LCD (1, 4, 5). Jede neue Meldung beginnt ohne geerbte Frist. Die Z-Scan-Anzeige fordert ihre 30 Sekunden weiterhin selbst an. Direkteditoren beenden den Bearbeitungsmodus ohne den Abschluss einer Modifikationsseite. Die sechs Bestätigungsaktionen bleiben erhalten. Die drei verwaisten externen Menüdeklarationen und der leere Formatfall entfallen.
- EEPROM (2). Ganze Blöcke schreibt der Live-Encoder nur für bestückte Hotends, Bett-PID und Vorheizprofile. Andere Blöcke werden abgewiesen. Die vollständige Rückleseprüfung bleibt über eine reine Testprojektion erhalten, einschließlich der persistenten und flüchtigen Timeouts. Layout, Prüfsummen, Feldschreiber und Laden bleiben erhalten. Der ungenutzte Z-Scan-Getter entfällt.
- Temperatur (3). Nur die ungenutzte Halteprobe entfällt. Vollleistungsprüfung und getrennte Behandlung ungültiger Messungen bleiben erhalten. Sensorfehler werden gesetzt, die Messwertaufnahme und das Bettlimit brauchen keine Scheinoptionen.
- Queue (6). Die Vorbereitung reserviert, zählt und publiziert dieselben vier Warmup-Einträge mit Wartezielen 3/2/1/0. Zwischen Entscheidung und Publikation läuft kein weiterer Vordergrundproduzent. Der Timer kann die leere Queue nicht füllen. Alle vier Warteaufrufer brauchen genau einen freien Platz.
- Stop und Optionen (7, 8). Mechanischer Druckstopp behält Z-Block, der unbenutzte Meldegrund ZMin entfällt. Endstopps bleiben unverändert. Normaler Abschluss meldet Fehler, die Präsentation nach Stop bleibt still. G0/G1 melden abgewiesene Bewegungen. Die IRQ-Sperre sichert und sperrt sofort und stellt den vorigen Zustand wieder her.

## Bei der Komposition

- #260 ändert den früheren Lighting-Encoder. Dessen Abbildung für die Rückleseprüfung gehört in `projectRestored` im EEPROM-Test. X45-Leseweg, Feldschreiber und Auto/Off-Bedienung beibehalten.
- #259 ändert dort das reservierte SenseOffset-Byte. Null in der Testprojektion sichern, reale Lade- und Patchlogik übernehmen. Am Druckabschluss nur die neue Auswahlgrenze als Parameter führen. Selektion vor dem Retract und die stille Stop-Präsentation erhalten. Tests auf den tatsächlich integrierten Code ausrichten, Warmup-Anker und Quellbindungen des kombinierten Stands nachprüfen.

## Erster PR-Lauf und Korrektur

`pull_request` #261, Head `aa6ee678d1f1743327b7f814118766e28094b7e8`, Testmerge `0dd17ebf7d5723a1b114e952fc2c18f29dd83306`. [Kanonisch #2812](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48881053765) und [Native #1248](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48881053713) rot, [Simulation #1768](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48881053726) grün. Artefakte 16572996905 und 16573306275.

Gegenüber 7b8ddb51 kamen im kanonischen Programm 179/183/183/178 Aufrufstellen des ausgelagerten IRQ-Konstruktors hinzu (RF1000/RF2000/RF2000v2/X44). Trotz 1192–1196 Byte kleinerem Live-Encoder stieg der gesamte Flashbedarf um 524/576/576/532 Byte. Beim RF1000 lädt Timer1 in `ensureMotorsReady` den gesicherten SREG aus Y+1. A73 und IRQ-Analyse weisen die Herkunft am OUT bei 0x28fcc zurück. Der darauf angewiesene Bericht fehlt. Beim RF2000 lehnt der native Vergleich den veränderten Stackaufbau in main mit 12 lokalen Bytes ab. Das bestehende `INLINE` erzwingt nun die direkte Sicherung und Sperre. Keine Prüferleichterungen. Maßgeblich sind die neu gelinkten Images und vollständigen Prüfungen in #261.
