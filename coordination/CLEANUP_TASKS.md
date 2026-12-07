# Cleanup-Pässe – zentrale Warteliste

**Owner-Auftrag vom 07.12.2026:** Diese Liste enthält die zur eigenständigen Übernahme freigegebenen Cleanup-Pässe aus der semantischen/strukturellen Cleanup-Suche. Der kurze Auftrag **„Übernehme einen Clean Up Pass und lege los“** (auch gleichbedeutende Formulierungen) autorisiert die Auswahl und Bearbeitung **eines** freien, zulässigen Eintrags ohne weitere Rückfrage. Keine neue Suchrunde und keine weitere Themenauswahl durch den Nutzer erforderlich. Bei „weiter“ erst den eigenen Pass fortsetzen; nach dessen Übergabe/Abschluss bei entsprechendem Auftrag den nächsten freien Pass übernehmen.

Maßgeblich ist ausschließlich `ai-firmware-review`. Ausgangsbefunde: [ffef0b66](https://github.com/Nibbels/Repetier-Firmware/tree/ffef0b66c14a18afa4767a34f91cc58d8d997bff); alle sieben Kandidaten am Main `189523e10468d5f5a09ef50ca0c83e337a1de265` erneut auf ihre wesentlichen Fundstellen geprüft. Das sind noch keine vollständigen Totcode- oder AVR-Fehlernachweise. Methodik: [semantic-cleanup-Skill](../.agents/skills/semantic-cleanup/SKILL.md). [TASKS.md](TASKS.md), AGENTS.md und die aktuelle Task0032-Akte bleiben verbindlich.

## Übernahme, Bearbeitung und Abschluss

1. **Aktuellen Main lesen.** AGENTS.md, TASKS.md, die aktuelle Task0032-Akte, diese Liste und den Skill lesen; tatsächlichen HEAD, offene PRs, Branches und überlappende Schreibbereiche prüfen. Vor der Übernahme feststellen, ob der Befund noch existiert, seine Abhängigkeiten erfüllt und seine Zuständigkeit frei sind. Neuere verbindliche Entscheidungen haben Vorrang. Offene Arbeiten an EEPROM/BedMesh, DMS-Historien, SenseOffset/Extrusionsmessung (0043), Druckkern und bestehende UI-/FastIO-Arbeiten nicht duplizieren.
2. **Genau einen Pass reservieren.** Nimm den ersten freien, zulässigen Eintrag in Prioritätsreihenfolge (niedrigste CU-ID; überspringe gesperrte/überlappende Aufgaben). `WAITING` ist erst nach Prüfung der erfüllten Abhängigkeiten übernehmbar. Trage in *seinem* Statusblock `IN_PROGRESS`, einen eindeutigen Worker-Bezeichner, den vorgesehenen Branch (z. B. `cleanup/CU-001-feedrate-ingress`), UTC-Zeit und die aktuelle Basis-SHA ein. Übernahme als **reinen Dokumentationscommit direkt auf Main** mit geprüftem erwartetem HEAD und ohne Force-Push sichern. Erlaubnis für diesen eng begrenzten Koordinationszugriff erteilt der Owner mit diesem Auftrag; kein anderer Schreibbereich auf Main ist freigegeben. Bei verändertem HEAD: frisch lesen, neue Konflikte/Abhängigkeiten prüfen, nur den eigenen Eintrag ändern und erneut mit erwartetem HEAD pushen. Ist der Pass inzwischen übernommen, einen anderen freien Pass suchen. **Erst nach erfolgreicher Reservierung** den Arbeitsbranch anlegen und Produktionscode bearbeiten. Bestehende Reservierungen niemals eigenmächtig stehlen, auch nicht bei alten Zeitstempeln.
3. **Auf dem eigenen Branch arbeiten.** Aktive Taskakte `coordination/cleanup/CU-NNN.md` mit überschreibbarem Einstieg anlegen (Ziel/offene Abnahmefrage, qualifizierter Stand mit Beleg, gesicherte Änderungen/Prüfstatus, nächster Schritt/Blocker). Untersuchungen und Nachweise dort bzw. im vorgesehenen Archiv verlinken; kleine Commits pushen. Vorhandene Tests nutzen, bei konkreter Lücke gezielte Regression ergänzen; keine Testabschächung, keine unbewiesenen SRAM/Timing-Behauptungen. Schreibbereiche unten sind erwartete Schwerpunkte, keine Erlaubnis, fremde aktive Bereiche zu überschreiben. Bei notwendiger Überschneidung mit anderem Worker/0032 zuerst absprechen. Kein direkter Produktionspush auf Main; allein Task0032/0039 integriert gemäß aktueller Integrations-/CI-Regel.
4. **Status aktuell halten.** Nur den eigenen Statusblock und die eigene Taskakte bearbeiten. Auf Main ausschließlich diesen Koordinationsstatus per geprüftem Dokumentationscommit aktualisieren; keine globalen Taskakten überschreiben. `BLOCKED` mit konkretem Blocker und verantwortlichem Worker kennzeichnet eine nicht selbst lösbare Abhängigkeit; Besitzer bleibt eingetragen. Ein wartender CI-Lauf allein ist kein Fehler und kein Grund zum Abbruch. Kein bekanntes ungelöstes Rot als fertige Arbeit deklarieren. Ist eine Änderung inzwischen tatsächlich integriert oder unnötig, nachgewiesene Entscheidung und exakte Referenz hinterlegen statt neu umzubauen.
5. **Abhaken und übergeben.** Fertigen Pass mit kleinem PR, exaktem Head, Tests/Evidence, Restprüfungen, Konflikten und Übergabe an Task0032/0039 dokumentieren. In der Main-Liste auf `HANDOVER` setzen und `[x]` ankreuzen, wenn die Worker-Arbeit abgeschlossen und übergeben ist (normale noch laufende Pflicht-CI ausdrücklich ausweisen). `HANDOVER` ist **keine** Integrations- oder Freigabebehauptung. Nach tatsächlicher Integration und exakter Push-Qualifikation auf `DONE` setzen, Merge-Commit/Beleg eintragen. Auch ein belegtes Ergebnis „kein Umbau nötig“ darf als `DONE` abgehakt werden, mit Begründung und Nachweis. Wird nach Übergabe ein Fehler gefunden, bei verbleibender Arbeit wieder `IN_PROGRESS` oder `BLOCKED` und `[ ]` setzen (Zuständigkeit klären). `DONE`/ `HANDOVER` nicht erneut übernehmen. Wenn kein zulässiger Pass frei ist, vorhandene Blocker melden, nichts erfinden. Neue Vorschläge erst nach Owner-Freigabe als neue stabile CU-ID anhängen.

Status: `OPEN` = frei; `WAITING` = frei, aber Abhängigkeit prüfen/abwarten; `IN_PROGRESS` = in Bearbeitung/reserviert; `BLOCKED` = reserviert, konkreter Blocker; `HANDOVER` = Worker fertig, an Integrator übergeben; `DONE` = qualifiziert integriert oder nachweislich erledigt ohne Umbau. Checkbox bedeutet Abschluss des Worker-Passes, nicht automatisch qualifizierter Integrationsstand.

## CU-001 – M220/M221: Wertebereich vor Verengung

- [ ] **OPEN** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: —
- **Priorität:** hoch; klein. Kandidat für einen konkreten numerischen Fehler.
- **Fund:** `Commands.cpp::changeFeedrateMultiply(int)`, `Commands.h`, `GCodeMotion.cpp::setFeedrateMultiplier`; im Gegensatz zu `changeFlowrateMultiply(int32_t)`. `GCode::getS()` liefert long; AVR-int ist 16 Bit. Bei M220 S65536 erfolgt die Verengung bereits vor der Begrenzung auf 25..500.
- **Auftrag:** tatsächlichen Fehler mit dem AVR-Wertebereich reproduzieren; vollen 32-Bit-Parameter bis zur Bereichsprüfung erhalten. Erst danach in die interne schmale Darstellung konvertieren. M221 (33..300), gültige M220-Werte, Standardwert 100 und Host-Ausgaben erhalten. Gemeinsame Grenzen bei tatsächlich identischer Zuständigkeit ableiten; keine neue unnötige Abstraktion.
- **Abnahme:** negative/überlange Werte, Grenzen 25/500, 65536, 32767/32768 und INT32_MIN/MAX sowie fehlendes S; Panel und G-Code konsistent, M221-Verhalten unverändert. Actual-source Regression muss AVR-Verengung erfassen, nicht nur einen Host-int32-Test.
- **Schreibbereich:** Commands.h/.cpp, GCodeMotion.cpp, betroffene Fixtures. Nicht gleichzeitig mit CU-002 am selben Handler-Modul; mit 0032 abstimmen, keine Änderung an StepExecutor/UART.

## CU-002 – M84: Sekunden-zu-Millisekunden-Konvertierung

- [ ] **OPEN** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: —
- **Priorität:** hoch; klein. Kandidat für signed overflow und ungültige Abschaltzeiten.
- **Fund:** `GCodeMotion.cpp::configureStepperShutdown` speichert `com->S * 1000` in `Printer::inactivity.setStepperTimeout` (uint32_t). M3121 in GCodeThermal.cpp prüft dieselbe Umrechnung bereits auf negative Werte und uint32_t-Überlauf.
- **Auftrag:** sichere Eingangsvalidierung und Umrechnung vor der Veröffentlichung, vorhandene M3121-Regel als Referenz. Nur dann gemeinsamen Helfer bilden, wenn er tatsächlich einfacher ist. Ungültige Eingaben eindeutig ablehnen, bestehenden Timeout unverändert lassen. Null bleibt „Timeout deaktiviert“, M84 ohne S bleibt bisherige Motorabschaltung, Scan-/Motion-/Pause-Abbruchbedingungen unverändert. Keine Änderung der EEPROM-Zeitfelder.
- **Abnahme:** tatsächlicher Grenzfall-Replay für -1, 0, normale Sekunden, INT32_MAX, UINT32_MAX/1000 und nächstgrößeren Wert, signed overflow und uint32_t-Rollover der Inaktivitätszeit. M3121-Verhalten unverändert, sichere Ablehnung ohne unerwartete Motorabschaltung.
- **Schreibbereich:** GCodeMotion.cpp, ggf. eng begrenzter Zeitkonvertierungshelfer und M3121-Aufruf/Tests. Warten, falls CU-001 oder CU-004/CU-005 denselben Bereich bereits aktiv bearbeitet. Keine neue Timeout-Politik ohne Entscheidung.

## CU-003 – Kommunikationsaltlasten und Textzuständigkeit

- [ ] **WAITING** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: Nach #181 (LCD-/Zahlenformatierung) und Freigabe überlappender Kommunikationsdateien.
- **Priorität:** hoch; klein bis mittel.
- **Fund:** Communication.h/.cpp: zwei `printArrayFLN`-Überladungen, `printSharpLine`, tMS1MS2Pins, tSetOutputSpace, tSpaceToSpace, tMTEMPColon, tFatal und weitere Text-/API-Kandidaten. Sechs PID-Autotune-Texte werden ausschließlich im untersuchten TemperatureControl-Pfad verwendet.
- **Auftrag:** vollständiger produktiver Verbrauchernachweis einschließlich Präprozessor, aller Boards, Tests/Tools; wirklich tote APIs und Texte entfernen; nur lokal benötigte Texte zum bestehenden fachlichen Eigentümer verschieben, soweit sinnvoll. Lebende gemeinsame Protokollkonstanten und legitime AVR-Flash-Zugriffe behalten. Keine pauschale Textkürzung, kein erneuter Umbau der numerischen Konvertierung.
- **Abnahme:** jede Entfernung/Verlagerung inventarisiert und begründet; alle validen Hostmeldungen bytegenau erhalten, einschließlich Resend, Boot, M105/M115/M119/M360, PID-/Fehlerdiagnostik. Tatsächlicher Flash/SRAM-Vergleich; LTO-entfernte Symbole nicht als neue Einsparung zählen.
- **Schreibbereich:** Communication.h/.cpp und belegte lokale Texteigentümer/Tests, keine neuen Protokolländerungen. Aktive #181, #177 und thermische Arbeiten prüfen.

## CU-004 – Zubehör-Ausgänge: ein fachlicher Katalog

- [ ] **WAITING** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: Nach FastIO #160 und Freigabe überlappender UI-/GPIO-/Zubehörbereiche.
- **Priorität:** hoch; mittel.
- **Fund:** wiederholte Verfügbarkeits- und Eigentümerbedingungen in RF.cpp (`AccessoryOutputs`), GCodeThermal.cpp (M3300/M3301/M355), UiActions.cpp, UiMenu.h; X42/X44/X45, CaseFan und HotendCoolers. #159 hat die Pin-Namen bereits vereinheitlicht (frühere FET-Namen nicht wieder einführen).
- **Auftrag:** eine kompakte autoritative Beschreibung der verfügbaren Ausgänge und ihrer Rollen beim bestehenden Eigentümer; redundante Prüfungen zusammenführen, soweit ohne neue Laufzeitregistry/Flash- oder IRQ-Nachteil. Physische Pinbelegung, elektrische Pegel, Besitzkonflikte (Cooler), X45-Gehäuselüfter-Rolle, Persistenzunterschiede (230 V nie automatisch einschalten), Alarm- und Resetverhalten unverändert.
- **Abnahme:** unabhängiger Vergleich aller unterstützten Board-/Tool-/Cooler-Varianten einschließlich X44 und reservierter Ausgänge; G-Code, Menü, Anzeige, Start/Reset und Fehlerpfade stimmen in ihrer Verfügbarkeit überein, keine konkurrierende GPIO-Zuweisung. Bestehende Hardware-/IRQ-Nachweise und CI erhalten.
- **Schreibbereich:** AccessoryOutputs.h, RF.cpp, GCodeThermal.cpp, UiActions.cpp, UiMenu.h und zugehörige Tests. Kein Pin-/FastIO- oder EEPROM-Schemaumbau. CU-005 und CU-007 auf Überschneidung prüfen.

## CU-005 – CaseFan: unnötige Schnittstellen und Zustände

- [ ] **OPEN** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: —
- **Priorität:** mittel; klein.
- **Fund:** CaseFan.h/.cpp: `bool requestOff(bool inhibitAutomatic)` – in untersuchten produktiven Aufrufen wird Rückgabewert ignoriert; `uint32_t offDelay()` – kein produktiver Leser gefunden. `offPending`, `automaticOnInhibited` als getrennte Zustände.
- **Auftrag:** vollständige Verbraucher- und Lifecycle-Prüfung; unbenutzte Getter/Rückgabewerte entfernen, Zustandsmodell nur dann vereinfachen, wenn wirklich verständlicher und mindestens verhaltensgleich. Verbliebene interne Konstanten korrekt zuordnen. Kein neues Kühlkonzept.
- **Abnahme:** M3120/M3121 inkl. P und S, null/verspätete Abschaltung, wiederholte kalte Zielwerte, M3300 P3 Override, manueller Automatik-Inhibit, Autotune-Ende, Alarm/thermische Störung und Reset über alle passenden Profile. Sicherheitsreaktion und bisherige Zeitsemantik erhalten; existierende Zustände nicht blind zusammenwerfen.
- **Schreibbereich:** CaseFan.h/.cpp und zugehörige Tests; möglichst keine GCodeThermal.cpp-/RF.cpp-Änderung, solange CU-002/CU-004 oder ein anderer Owner diese Bereiche schreibt.

## CU-006 – Menü-Pausenstatus aus seinem Eigentümer ableiten

- [ ] **WAITING** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: Freigabe der UI-/Pausebereiche nach laufenden UI-PRs #181/#182 und relevanten Integrationsarbeiten; keine Überschneidung mit Task0043.
- **Priorität:** mittel; mittel.
- **Fund:** Printer.h/.cpp `menuMode_`, `setMenuMode`, `activeMenuModes`. PrintJob liefert Druckmodus bereits als Ableitung, PrintPause setzt/löscht das separate Pausenbit in retract/cancelLocked.
- **Auftrag:** vollständigen Zustandsübergangs- und Verbraucherbeleg erstellen. Menümodus wenn möglich aus PrintJob/PrintPause ableiten; nicht blind `isPaused()` einsetzen, da das bisherige Bit nicht exakt mit jeder Pausephase zusammenfällt. Ziel: redundant gespeichertes/zu synchronisierendes Byte vermeiden; keine Änderung von Pause-/Bewegungs-/SenseOffset-Semantik.
- **Abnahme:** bestehende Menüfilter exakt für Anforderung, Extrusions-Drain, Retract, Park, Standby, Jog, Reheat, Rückkehr, Abbruch/Stop/Notfall und verschachtelte Foreground-Waits; bei nicht sinnvoll ableitbarer Darstellung begründet behalten. Der mögliche 1-B-SRAM-Gewinn ist nur ein Quellcode-Kandidat.
- **Schreibbereich:** Printer.h/.cpp, PrintPause.h/.cpp, UI-Leser/Tests nach Abstimmung. Keine neue Zustandsmaschine, keine Eingriffe in DMS-Historien oder Extrusionsmessungen.

## CU-007 – Neun obsolete UI-Aktionsnummern

- [ ] **WAITING** | Worker: — | Branch: — | Übernommen (UTC): — | Basis: — | PR/Commit: — | Prüfung/Blocker: Freigabe von Ui.h und Menüs nach #181/#182 sowie eventuell überlappenden #185-/UI-Typisierungsarbeiten.
- **Priorität:** hoch; klein.
- **Fund:** Ui.h enthält noch `UI_ACTION_RF_MIN_REPEATABLE`, `UI_ACTION_RF_MAX_REPEATABLE`, `UI_ACTION_RF_MIN_SINGLE`, `UI_ACTION_RF_MAX_SINGLE`, `UI_ACTION_RF_SET_SCAN_DELTA_X`, `UI_ACTION_RF_SET_SCAN_DELTA_Y`, `UI_ACTION_RF_SET_SCAN_XY_START`, `UI_ACTION_RF_SET_SCAN_XY_END`, `UI_ACTION_RF_RESET`. Sie waren zuvor in RF.h, bei dessen Auflösung aber lediglich verschoben worden; kein Verbraucher in den bislang untersuchten UI-/Dispatch-Modulen.
- **Auftrag:** vollständiger Token-/Verbrauchernachweis aller Boards/bedingten Menüs, Tasten, Tests, Tools, Präprozessor- und generierten Verwendungen. Wirklich tote Einträge löschen und passende historische Kommentare bereinigen. Keine Neunummerierung lebender Aktionen; insbesondere UI_ACTION_RF_RESET_ACK, TOPMENU, DUMMY, reale Tasten- und Abbruchlogik erhalten.
- **Abnahme:** bestehende Tasten-, Menü-, Scan-/Reset- und UI-Replays bleiben vollständig, Totcode-Nachweis und Regression gegen Wiederaufnahme der entfernten IDs dokumentiert. Keine unberechtigte Behauptung, dass bloßes Löschen unreferenzierter constexpr Flash spart.
- **Schreibbereich:** Ui.h und konkret betroffene Tests/Kommentare. Nicht gleichzeitig mit CU-004/CU-006 oder aktivem Menüumbau an denselben Stellen.
