# CU062 — Maschinenfehlervertrag und Migrationsgrenze

## Prüfstand und Ergebnis

Quellstand: **`4f169e38b874e2671b24fb00a4cdcd653f1f928f`**, Integration von Task0043 auf `ai-firmware-review`, 12.12.2026. Diese Vorbereitung liest die tatsächlich integrierten Quellen. Sie enthält **keine Firmwareänderung, keinen neuen Testlauf und keinen neuen Zeit- oder Sicherheitsnachweis**. 0032 hat die exakte Main-Integration separat abgenommen; dieser Quellenentwurf bleibt eine reine Vorbereitung und ersetzt keinen eigenen Migrationsnachweis. Maßgeblich bleiben [CU062-Auftrag][queue] und [bestätigte Reihenfolge][order].

Ein gemeinsamer Maschinenfehler-Owner ist sinnvoll, aber ein bloßes Zusammenlegen von `blockAll` und `PrintJob::terminal_` würde bestehende Berechtigungen verändern: mechanischer Z-Notrückzug, Haltekraft, späteres Cleanup und Reset sind heute absichtlich unterschiedlich. Die kleinste vollständige Migration muss diese Unterschiede ausdrücken und alle davon abhängigen Leser gemeinsam umstellen. Die normale Druckphase, die EEPROM-Zulassung und unabhängige Hardware-Schutzlatches sind dabei keine austauschbaren Fehlerflags.

## Explizite CU057-Ergänzung — Main32db2e4a

Der operative HeatWait-Abbruch ist inzwischen [implementiert und exakt qualifiziert](../tasks/Task0032-cu057-heatwait.md). Er erweitert das bestehende Terminalbyte und verwendet den getypten gemeinsamen Foreground-Cut; kein zweiter Fehlerlatch. Host-Cancel, bootslange Heiz-/Bewegungssperre, Erhalt bestehender Stop-/Safety-Besitzer und spätere echte Thermal-Promotion sind Bestandteil des angenommenen Vertrags. Die folgende122-Zeilen-/25-Dateien-Inventur und ihre4f-Links bleiben ausdrücklich historische Ausgangsinventur; diese Ergänzung behauptet keine neu erzeugte Gesamttrefferliste. Die vollständige gemeinsame Owner-Migration bleibt offen und muss HeatWait erhalten.

## 1. Tatsächlich gespeicherte Zustände und Schreiber

| Speicher | Tatsächliche Schreiber auf diesem Stand | Bedeutung und Lebensdauer |
|---|---|---|
| `Printer::blockAll` | Definition mit 0; `Printer::setup()` setzt 0. Laufzeit: `stopTerminalMotionLocked()`, `RF::doEmergencyStop()` und `EepromZoneRuntime::failSettings()` setzen 1. | Kein Laufzeit-Clear gefunden. Gemeinsame Bewegungssperre mit Sonderzulassung für mechanischen Rückzug; allein keine eindeutige Fehlerursache. [Printer][printer], [RF][rf], [Settings][settings] |
| `PrintJob::terminal_` | Initial `None`; `beginMotionEmergency()` → `MotionPending`; `finishMotionEmergency()` → `MotionDisposed`; `beginForegroundEmergency(reason)` → `Transport` oder `DiagnosticStorage`; `beginThermalEmergency()` → `Thermal`. | Eigenständige monotone Fehlerpublikation, getrennt von `phase_`; kein Clear durch Stop, Pause, Homing oder normalen Abschluss. Thermal-Promotion überschreibt den Grund, darf aber notwendiges Cleanup nicht verlieren. [PrintJob][jobh] |
| `settingsFaultLatched` | Initial false; ausschließlich `failSettings()` setzt true, **vor** `blockAll`, Ausgabeentzug und Diagnose. | Verhindert wiederholte EEPROM-/Fehlerausgabe und Rekursion, etwa beim gescheiterten Lesen einer Statistikseite. `accept`, Lese-/Schreibzulassung und Recovery-Anzeige lesen den Wert. Kein Laufzeit-Clear. [Settings][settings] |
| `tempSensorDefectMask` | `Printer::latchOutputInhibit(true)`, vom bestätigten thermischen Fehlerpfad verwendet. | Früher Ausgabeentzug und thermische Diagnose können der allgemeinen PrintJob-Terminalbehandlung vorausgehen. Nicht ohne gleichwertige atomare Reihenfolge und Ursache entfernen. [Thermal][thermal] |
| `legacySimulationRejectedMask` | `latchOutputInhibit(false)` nach abgewiesenem G20 oder M111-Bit 8. | Ablehnung eines unzulässigen Host-Auftrags und Ausgabeinhibit, keine behauptete thermische Ursache. Der aktuelle Pfad benutzt normalen Stop und behält seine eigenen Diagnosen. [GCodeSystem][system], [Thermal][thermal] |

Die drei Laufzeit-Setter von `blockAll` sind somit fachlich verschieden. Eine erfolgreiche EEPROM-Recovery-Bestätigung kann `outputsAdmitted` setzen, **löscht aber keinen Maschinenfehler**. `loaded`, `pending` und `outputsAdmitted` beschreiben gültige/noch zu bestätigende Einstellungen; OrdinaryAlerts und noch nicht kommissioniertes Bettlimit bleiben von einem terminalen I/O-Fehler unterscheidbar. [Settings][settings]

### Vollständige direkte `blockAll`-Trefferliste

Auf diesem Quellstand: **122 Zeilen in 25 Produktionsdateien**, einschließlich Deklaration/Initialisierung und Schreiber. Dies ist eine vollständige Suche nach diesem Symbol, kein vollständiger indirekter Aufrufgraph.

| Verbrauchergruppe | Dateien und Trefferzahl |
|---|---|
| Zentrale Zulassung und Settings | `Printer.cpp` 10; `Printer.h` 1; `EepromZoneRuntime.cpp` 17; `EepromZoneAvr.cpp` 1 |
| Physische Bewegung | `HAL.cpp` 4; `Homing.cpp` 5; `Motion.cpp` 10; `StepExecutor.cpp` 14; `PanelMotion.cpp` 4; `ZMotion.cpp` 1 |
| Job, Wartepfade und Tool | `Commands.cpp` 2; `PrintJob.cpp` 4; `PrintPause.cpp` 15; `Extruder.cpp` 2 |
| Scans, Mesh und Drucksensor | `BedMeshStorage.h` 5; `PressureFeatures.cpp` 2; `ScanProbe.cpp` 1; `RF.cpp` 8 |
| G-Code | `GCodeMotion.cpp` 2; `GCodeThermal.cpp` 1 |
| Anzeige und Einstellungen | `Ui.cpp` 7; `UiActions.cpp` 1; `UiFormatting.cpp` 1; `UiSettings.cpp` 3; `TemperatureControl.cpp` 1 |

Alle Pfade sind relativ zu [diesem Repetier-Quellbaum][source]. Darüber hinaus müssen die bisherigen Terminalabfragen in `GCodeInput.cpp`, `PrintJob.h`, `Commands.cpp`, thermischer Ausgabe und LCD mitmigriert werden; sie erscheinen nicht notwendig in dieser `blockAll`-Liste.

## 2. Bestehende Übergänge und ihre Effekte

| Eintritt | Heutige Reihenfolge / Wirkung | Unverzichtbare Abgrenzung |
|---|---|---|
| Transport oder Diagnose-Speicherfehler | Unter gespeicherter IRQ-Sperre: Terminalgrund publizieren → Heater/SafetyLock entziehen → Bewegung/E sperren → Pause, Direct und Queue verwerfen. Nach Wiederherstellung des I-Zustands: Ziele und Scans bereinigen. | Sicherer äußerer Foreground-Eintritt, nicht mitten in suspendierter Slot-Publikation. Vorhandene Motor-Enable-Zustände bleiben erhalten. [Printer][printer], [Thermal][thermal] |
| Timer1-Motionfehler | `MotionPending` publizieren, Heizer/E/Bewegung sofort sperren; Queue/Direct zunächst nicht verwerfen. `Commands::serviceTransportFailure()` übernimmt `finishMotionFault()` im Foreground. | Aus dem ISR darf kein noch veröffentlichender Foreground-Frame durch vorzeitiges Discard zerstört werden. [Printer][printer], [Commands][commands] |
| Späterer Thermalfehler | Eigenständige Leistungssperre und Ursache zuerst; `beginThermalEmergency()` gewinnt gegenüber vorherigem Grund. Aus `MotionPending` wird noch ausstehendes Discard übernommen; bereits abgeschlossenes Terminal-Cleanup wird nicht wiederholt. | Ursache und Haltekraft müssen gewinnen, auch wenn ein älterer mechanischer oder Stop-Frame später weiterläuft. [Printer][printer], [Thermal][thermal] |
| Mechanischer Z-Notfall | `blockAll=1`, Heater-Leases entziehen, E sperren, Pause/Queue/Direct/Direct-Koordinaten beenden. Danach Diagnose, bestehender `stopPrint()`-Aufruf, abgesicherter positiver Z-Rückzug bis 5 mm. Ohne inzwischen eingetretenen Terminalfehler folgt `switchEverythingOff()`. | Die aktuelle abschließende Motorabschaltung unterscheidet sich von der Haltekraftstrategie des Terminalpfads. Bei Thermal-Promotion kehrt der ältere Frame davor zurück. [RF][rf], [Printer][printer] |
| Interner Settings-I/O-Fehler | I/O-Latch → `blockAll` → `loaded/outputsAdmitted` entziehen → Ziele/Bettfreigabe entziehen und Bewegung verriegeln → nicht reentrant rendernde Diagnose. | Aktuell **kein** PrintJob-Terminaleintritt und kein Aufruf des gemeinsamen Queue-/Direct-Discard. Diese Unterschiede vor Migration ausdrücklich prüfen; sie sind kein Beleg für identische geschützte Cut-Latenz. [Settings][settings] |

Bei mechanischem Stop ist die spätere normale Objektausgabe heute durch `blockAll` in `servicePendingOutput()` gesperrt. Der normale Stop-Phasenablauf kann trotzdem beteiligt sein. Eine Migration darf aus dieser latent vorhandenen Phase kein später ausführbares Ausgabeprogramm machen. [PrintJob][jobcpp]

## 3. Berechtigungen, die der neue Owner erhalten muss

| Bereich | Aktueller Vertrag | Migrationsanforderung |
|---|---|---|
| Normale Queue-/Direct-/Homing-/Jog-/Scan-Bewegung | `blockAll`, Terminal- und normale Job-/Pause-/Referenzgrenzen wirken an Zulassung und Ausführung. | Ein Fehler verbietet gewöhnliche Bewegung und neue Publikation, auch aus einem älteren wiederaufgenommenen Frame. Gespeicherte Fehlerursache und normale Jobphase getrennt halten. |
| Reservierte Brems-/E-Drain-Arbeit | Normaler Stop erlaubt das physikalisch bereits zugelassene Auslaufen; terminaler Fehler sperrt sofort und verwirft gefährliche E-Balance. | `stopBraking` und terminaler Cut bleiben verschiedene Berechtigungen. Keine vereinfachte Gleichsetzung aller blockierten Phasen mit Emergency. [HAL][hal], [PrintJob][jobh], [Printer][printer] |
| Mechanischer Z-Rückzug | `runScanMove(..., true)` verlangt `blockAll && !emergencyLocked`, positive Distanz ≤5 mm, gültigen Maßstab/Rate, freien Direct-Slot und eingeschalteten Z-Treiber; erneute Prüfung im Lock. HAL/Executor verlangen den markierten positiven reinen Z-Scan-Slot. | Rückzug nur nach **spezifischer mechanischer Autorisierung**, einmalig und sofort widerrufbar. Ein Settingsfehler darf künftig nicht allein wegen `blockAll` dieselbe Autorisierung erhalten. Das ist eine Unterscheidung des Prädikats, kein beobachteter falscher Rückzug: der vorhandene normale Aufrufer ist der mechanische Fehlerpfad. Abstand, Richtung, Limits, Treiber und Timervertrag erhalten. [Motion][motion], [Motion-Typen][motionh], [Executor][executor] |
| Heater und E | Terminal: physische Heizer/Duty/Leases unter IRQ-Sperre weg; E-SafetyLock/Emergency beendet pending/lead/drain/Clock. Timer3/Timer5/WDT und thermische Diagnose bleiben unabhängige Schutzmechanismen. | Frühester Entzug muss erhalten bleiben. Kein späteres positives Regrant aus suspendierten Aufrufern. Keine neue behauptete Zeitgrenze aus einem Enum. [Thermal][thermal], [E-Owner][eowner], [HAL][hal] |
| Timer1 und STEP | Terminal wird vor Bewegungsarbeit geprüft und maskiert Compare A. `blockAll` ohne passenden mechanischen Slot lässt keine Bewegung zu. | Ein noch gesetztes TIMSK1 vor seinem nächsten ISR-Eintritt ist beim Foreground-Terminalcut nicht automatisch ein Vertragsfehler. Keine neuen STEP-Anstiegsflanken nach dem geschützten Cut; die Beendigung eines bereits begonnenen Pulses separat betrachten. [HAL][hal] |
| CMP, DMS, SenseOffset | Nicht für Bewegung zugelassene Kontexte dürfen keine Korrektur oder neue Lernberechtigung veröffentlichen. 0043 widerruft Beobachtungen in den realen Abbruch-/Besitzwechselpfaden. | `revokeObservationLocked`, ausgeführtes Minimum, E-/Z-Settlement und endgültige Commit-Prüfung erhalten; keine Reaktivierung durch bloß später wieder gleiche Werte. [PressureFeatures][pressure], [Executor][executor], [Printer][printer] |
| Haltekraft | Transport/Motion/Thermal/Diagnose-Terminal lassen vorhandene Motor-Enable-Zustände stehen. Mechanischer Pfad schaltet nach Rückzug aus, sofern kein Terminalfehler dazwischenkam. | Bestehende beiden Strategien explizit abbilden. Weder generelles Motor-Aus noch generelles Weiterhalten als stillen Cleanup einführen. [RF][rf], [Printer][printer] |
| Foreground-Cleanup und gesunder Service | Terminalpfad drainiert alte Kommandos ohne Ausführung; Temperatur-/Watchdog-/Cooler-, Diagnose-/LCD- und begrenzter Transportservice laufen weiter. DMS darf seinen begonnenen Bus-Transfer sicher beenden. | Nicht durch ein pauschales Früh-Return abschalten. Keine doppelte Bereinigung; kein Cleanup aus der falschen ISR-/Publikationsdomäne. [Commands][commands], [StrainGauge][gauge] |
| Lokaler Reset | `UIDisplay::executeAction()` lehnt alle Terminalaktionen ab. Bei `blockAll` ohne Terminal können OK/Continue den bewussten Reset anfordern. | Unterschiede für mechanischen und Settingsfehler gegenüber Thermal/Motion/Transport/Diagnose erhalten, bis der Owner einen geänderten Resetvertrag entscheidet. [UI][ui] |
| Serieller Reset | Ein validiertes M112 wird nur bei gesundem Transport an `Commands::emergencyStop()` übergeben; dort bilden Terminalprüfung und Resetaufnahme eine IRQ-Transaktion. | Parser-, Loss- und Terminalgrenzen zusammen erhalten. Kein M112/M999 als allgemeiner Fehler-Clear. [Empfänger][receiver], [Commands][commands] |
| Host-Cancel, Diagnose und Ausgabe | Normale Stopausgabe verwendet RequestStop/action:cancel und kann später präsentieren. Terminale Ursachen haben eigene nicht blockierende Ausgabe-/Cancel-Cursor; Thermal und Nichtthermal besitzen unterschiedliche Empfangs-/Diagnosewege. | Keine erfundene Thermalursache für Kommunikations-, Settings- oder Zielerreichungsfehler; kein versehentliches Objekt-Ausgabeprogramm. Backpressure und Ursache erhalten. [Printer][printer], [Thermal][thermal], [Empfänger][receiver] |

## 4. Was nicht blind in dasselbe Fehlerbyte gehört

`settingsFaultLatched` enthält auch eine **I/O-Reentry-Faktinformation**. Eine reine Abfrage „aktueller Maschinenfehler == SettingsFault“ würde diese Information nach späterer Thermal-Promotion verlieren. Der I/O-Owner muss fehlgeschlagene Wiederholungen und rekursive Diagnose weiterhin verhindern; ob der vorhandene Latch bleibt oder durch eine gleichwertige I/O-Fehlerrepräsentation ersetzt wird, ist anhand dieser Nutzung zu entscheiden. Er darf anschließend keine zweite unabhängige Bewegungsfreigabe führen. [Settings][settings]

Entsprechend sind thermischer Cause-Ledger/Debounce, Timer3-Lease-Fault, Timer5-/WDT-Fail-off, gültige EEPROM-Recovery-Zustände und Legacy-Job-Rejection nicht automatisch redundant. `tempSensorDefectMask` kann nur entfallen, wenn seine **frühe** Sperrwirkung, Diagnoseabfragen und Thermal-Promotion nachweislich vom verbleibenden Owner übernommen sind. [Thermal][thermal], [Heatervertrag][heaterdoc]

## 5. Direkte Verbindung zu CU057

Auf dem hier inventarisierten4f-Ausgangsstand lieferte der gemeinsame Single-Heater-Wait bereits `Reached`, `Cancelled` und `Unmet`. Pause wertete das aus; M109/M190 ignorierten dort den Rückgabewert und M116 hatte noch keinen gemeinsamen Teilnehmer-/Cancel-/Unmet-Vertrag. Diese Handler-Lücke ist mit dem oben getrennt qualifizierten32db-Schritt geschlossen. Der vorhandene CU057-Replay charakterisiert unter anderem M109-Rückkehr mit weiter aktivem Ziel außerhalb der Temperaturtoleranz nach dem historischen Hotend-Timeout. Das sind bereits gepflegte Gegenbeispiele, keine in dieser Vorbereitung neu ausgeführten Tests. [GCodeThermal][gthermal], [Thermal][thermal], [vorhandener Witness][waitwitness]

Ein zusätzlicher Aufruf von `stopPrint()` allein schließt die Lücke nicht: `beginStop()` nimmt den Zustand Idle nicht an; beim gewöhnlichen Druck kann Stop nach Drain in `WaitingToOutput` und die spätere Präsentation führen. Der Owner hat am 12.12. die terminale Vollabbruchsemantik gewählt: vorhandene Host-Abbruchmeldungen, dauerhafte Bewegungs-/Temperatursperre bis bewusstem Neustart, keine Druckfortsetzung nach Reset/Stromausfall. Der aktuelle [CU057-Auftrag](CU-057.md) ergänzt dafür einen operativen Grund im bestehenden Terminal-Owner und gemeinsamen Foreground-Cut. Er unterscheidet Idle-Preheat, abgelehnte positive Zielaufnahme, unbesitzte Operator-Cancellation, bestehenden Stop/Safety/mechanischen Besitzer und M116-Teilnehmerverlust. Keine erfundene Thermal-Cause, automatische Wiederfreigabe oder vorgezogene vollständige CU062-Migration. Die übrige Inventur dieses Dokuments bleibt auf 4f gepinnt. [PrintJob][jobh], [PrintJob-Service][jobcpp]

**Entschieden und auf32db exakt qualifiziert:** Host-Abbruchmeldungen und bootslange Sperre des operativ fehlgeschlagenen Heizauftrags ohne Wiederaufnahme nach Reset/Stromausfall. Die begründeten Konvergenzkriterien bleiben davon getrennt offen. Keine neue pauschale Timeoutzahl; keine Änderung des vorhandenen 33-C-/2-C-/4-C-Vertrags und keine erfundene Sensorfehlerklassifikation durch diese CU062-Vorbereitung.

## 6. Empfohlene kleinste nächste Migration

1. **Bestehende Fehlerrechte zuerst ausdrücken.** Ein kleiner Maschinenfehler-Owner mit unterscheidbaren Zuständen für frei, mechanischer Rückzug/abgeschlossen, Settings-I/O, Motion-Cleanup ausstehend/abgeschlossen, Transport, Diagnose-Speicher, operativer HeatWait-Abbruch und Thermal kann die aktuelle Berechtigungsmatrix tragen. Benennung und exakte Kodierung sind Implementierungsentscheidungen; diese Liste ist kein bereits eingebauter Zustand. Normale PrintJob-Phasen bleiben separat.
2. **Eine kohärente Produktionsänderung für dieselbe Autorität.** Schreiber und alle 25 direkten `blockAll`-Verbraucher sowie Terminal-/Reset-/Host-Verbraucher gemeinsam migrieren; `blockAll` und die alte unabhängige Terminalablage anschließend entfernen. Kein dauerhafter Adapter mit zwei synchronisierten Fehlerflags. Spezifische mechanische Autorisierung und Thermal-Promotion gehören bereits in diesen ersten vollständigen Schnitt. Die bereits integrierte CU057-HeatWait-Policy muss mit ihren realen Terminal-/Host-/Handler-Witnesses erhalten bleiben.
3. **Geteilte Stellen vorher mit 0043/0044 abgleichen.** Vor allem `Motion.cpp/.h`, `StepExecutor.cpp`, `HAL.cpp`, `Printer`, `PrintJob/PrintPause`, `PressureFeatures`, Settings-/Mesh-Transfer und thermische Widerrufe. Die aktive Planer-/Queueentwicklung bleibt beim 0044-Owner; die Fehlermigration darf keine Planerformel oder Queuekapazität beiläufig ändern.
4. **Vorhandene unabhängige Orakel migrieren, neue Fälle nur für echte Lücken.** `cu062-terminal-owner`, `cu062-joint-caller`, `task0034-mechanical-emergency`, `task0034-terminal-stop`, Thermal-/EEPROM-/Unwind-/Home-/Panel-Replays, guarded-drive, Serial-/Transport-Terminal, Stop-Tail und 0043s actual-source Beobachtungs-/Commitfälle müssen ihre Aussagen behalten. Settings→Thermal, MechanicalRetreat→Thermal und erneute/stale Zulassung gegen den gewählten neuen Owner ausdrücklich nachweisen; zuerst die vorhandene Abdeckung übernehmen und nur konkrete Restlücken ergänzen. Danach normale vier AVR/Recovery-, Native/CMake/Pair- und Supplemental-Abnahme samt geänderten verknüpften IRQ-/Stack-/Ressourcenverträgen. [Bestehende Owner-Prüfung][ownertest], [Auftrag][queue]

**Konkrete Reihenfolge für 0032:** zuerst den unabhängigen Transport-Cut-Messpunkt abschließen und diesen Vertragsentwurf abstimmen; dann den gemeinsamen Fehler-Owner in einem serialisierten Fenster umstellen. Der Entwurf erteilt keine neue Resetfreigabe, Rückzugsdistanz, Host-Protokollpolicy oder Hardwarefreigabe.

[source]: https://github.com/Nibbels/Repetier-Firmware/tree/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier
[queue]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/coordination/CLEANUP_TASKS.md#cu-062--maschinenfehler-und-notabschaltung-ein-einziger-owner-statt-blockall-und-printjob-terminalzustand
[order]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/coordination/TASKS.md#owner-approved-work-order--2026-12-12
[printer]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/Printer.cpp
[rf]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/RF.cpp
[settings]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/EepromZoneRuntime.cpp
[jobh]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/PrintJob.h
[jobcpp]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/PrintJob.cpp
[thermal]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/TemperatureControl.cpp
[system]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/GCodeSystem.cpp
[commands]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/Commands.cpp
[hal]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/HAL.cpp
[motion]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/Motion.cpp
[motionh]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/Motion.h
[executor]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/StepExecutor.cpp
[eowner]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/ExtrusionOutput.h
[pressure]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/PressureFeatures.cpp
[gauge]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/StrainGauge.cpp
[ui]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/Ui.cpp
[receiver]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/GCodeInput.cpp
[gthermal]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/Repetier/GCodeThermal.cpp
[heaterdoc]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/docs/heater-safety.md
[cu057]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/coordination/cleanup/CU-057.md
[waitwitness]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/tests/cu057-heater-wait-witness.inc
[ownertest]: https://github.com/Nibbels/Repetier-Firmware/blob/4f169e38b874e2671b24fb00a4cdcd653f1f928f/tests/cu062-terminal-owner.py
