# CU070 – aktiver Eventlog, requested PWM und X45

## Fragestellung und Prüfgrenze

Ownerfragen vom 11.12.2026: Wo wird R05 berichtet? Ist der Eventlog schon aktiv oder nur vorbereitet, und ändert dies die Bewertung von R03? Welcher Anschluss ist X45 und könnte er genutzt werden?

Lesende Prüfung der unveränderten Thermal-/Eventlog-/Portquellen des CU070-Kandidaten `687d70c07a68dd79ecdd899996932b025c799789`, fortgeführt auf `e455db0708ffe75e9ffdb794c0f10d6688e64dd9`. R01/R02/R04 verändern diese Pfade nicht. Ergebnis: **Der Eventlog ist in der aktuellen Entwicklungsfirmware tatsächlich installiert. R03 ist ein zusätzlicher alter Testzugang; R05 ein unbefülltes optionales Diagnosefeld. X45 ist auf RF2000/RF2000v2 ein aktiver Lüfterausgang.** Keine Änderung dieser drei Bereiche in Runde2.

## 1. Installierter Aufruf- und Datenweg

| Stufe | Tatsächlicher Einstieg / Vertrag |
|---|---|
| Firmware | FirmwareMain → Printer::setup → Commands::commandLoop; DiagnosticHistory wird an äußeren Dispatchgrenzen bedient. |
| Thermische Quelle | TemperatureControl und Boot-/Lease-Fehlerpfade erzeugen bestätigte ThermalEmergency-Ledgereinträge. Writer beobachtet das aktive Ledger. |
| Scanquelle | HeatBedScan::abort und ZOffsetScan::abort rufen DiagnosticHistory::recordScan; zusätzlich der bestätigte fehlende/unlesbare Meshzustand beim ZOS-Start. |
| Reale Instanz | EepromZoneAvr.cpp instanziiert EventLog::Service mit NUM_TEMPERATURE_LOOPS und UsbSerial sowie den zugehörigen DiagnosticMedia-Backend. |
| Schreiben | Service → Writer → Recovery → Auswahl unveränderlicher Evidence → Append oder Vergleich und repeatRead → Veröffentlichung erst nach verifiziertem Abschluss. |
| Medium | DiagnosticMedia nutzt reale TwiTransfer-Operationen zum externen EEPROM an 0x50, einschließlich STOP, Bereitschaftsprüfung, Deadline und Readback. |
| Lesen | M3950 → DiagnosticHistory::request → Reader → verifizierte Seiten → EventLogText → begrenzte vollständige Zeilen über UsbSerial. |

Quellen: [FirmwareMain.cpp](../../Repetier/FirmwareMain.cpp), [Commands.cpp](../../Repetier/Commands.cpp), [EepromZoneAvr.cpp](../../Repetier/EepromZoneAvr.cpp), [EventLogService.h](../../Repetier/EventLogService.h), [EventLogWriter.h](../../Repetier/EventLogWriter.h), [EventLogMedia.h](../../Repetier/EventLogMedia.h), [EventLogRead.h](../../Repetier/EventLogRead.h), [EventLogText.h](../../Repetier/EventLogText.h), [DiagnosticHistory.h](../../Repetier/DiagnosticHistory.h).

Die Ringgeometrie ist aktuell **256 Slots à 64 Byte im unteren 16-KiB-Bereich**, davon 56 verwendete Bytes je Datensatz einschließlich 26-Byte-Payload; Formatversion3. Das sind die Konstanten des tatsächlichen [EventLogPage.h](../../Repetier/EventLogPage.h), nicht die Blockgeometrie der separaten Einstellungszonen. Die CU066-Anbindung ist zusammen mit CU062 über PR251 / Main `c4d7284e5bc721c3a1df8bd4fbbcb3dea68cc2f7` integriert. Ältere Kommentare über einen „detached“ Writer beschreiben die Trennung von Zuständigkeiten und keine ausgeschaltete Funktion.

## 2. Welche Ereignisse wirklich erzeugt werden

**Bestätigte thermische Ereignisse:** ungültiger Sensorwert, veraltete Messung, ausbleibender Temperaturanstieg, Haltefehler, Übertemperatur, ausgelaufene Ausgangsfreigabe, Watchdog-Reset, unterbrochene Heizsitzung beim Start und aggregierte Kanalfehler. Übertemperatur kann auch bei Solltemperatur0 erkannt werden. Die Lease-Sicherheitsabschaltung geschieht vor dem nachfolgenden Foreground-Diagnoseeintrag.

Das Ledger bewahrt den ersten Fehler-Snapshot und gegebenenfalls den ersten Fire-Snapshot. Der Writer speichert diese erhaltenen Snapshots. Weitere Ursachen können den RAM-Zustand und den seriellen Bericht erweitern; daraus folgt **kein eigener persistenter Datensatz für jede spätere Einzelursache**. Identische Ereignisse können als Wiederholungszähler des bestehenden Datensatzes zusammengefasst werden; der erste Snapshot bleibt dabei bestehen.

**Finale HBS-/ZOS-Scanfehler:** beispielsweise verlorenes DMS, Überlast, Drift-/Idle-/Mittelwertprüfung, Probe-/Z-/CMP-/Endstopplimits, unebenes Bett, ungültige Meshdimensionen/-höhen oder Überlauf, XY-Positionierfehler sowie der genannte ZOS-Mesh-Startfehler. Ein regulärer Benutzerabbruch und None werden absichtlich nicht als Fehler aufgenommen. Manche frühzeitigen Startablehnungen erzeugen lediglich eine Meldung.

**Keine vollständige Fehlerchronik:** Motion-, Transport- und DiagnosticStorage-Terminalfehler besitzen eigene aktuelle Fehlerpfade und werden nicht pauschal in Thermalrecords umgewandelt. Für Reason-IDs wie ExcessiveRise, HeatingWhileOff oder CalibrationMismatch wurde kein aktueller Producer gefunden; ihr Decodername ist keine implementierte Überwachung. Ebenso sind vorhandene Scan-/Bediencodes wie StartPressure, MinEndstop, MaxEndstop oder HeaterTargetRejected/Changed allein kein Beleg für heute aktive Producer.

Quellen: [TemperatureControl.cpp](../../Repetier/TemperatureControl.cpp), [HAL.cpp](../../Repetier/HAL.cpp), [ThermalEmergency.h](../../Repetier/ThermalEmergency.h), [ThermalEventSource.h](../../Repetier/ThermalEventSource.h), [EventLogRun.h](../../Repetier/EventLogRun.h), [HeatBedScan.cpp](../../Repetier/HeatBedScan.cpp), [ZOffsetScan.cpp](../../Repetier/ZOffsetScan.cpp), [ScanProbe.cpp](../../Repetier/ScanProbe.cpp), [Printer.cpp](../../Repetier/Printer.cpp).

## 3. Wo R05 erscheint

| Oberfläche | Ausgabe und Reichweite |
|---|---|
| Automatischer serieller Thermalbericht | `Thermal first requested_PWM: unknown`, gegebenenfalls zusätzlich `Thermal fire requested_PWM: unknown`. Tatsächlicher Weg: Temperaturverwaltung → serviceReport → ReportCursor → recordLine. |
| M115 im Thermalterminalzustand | Wiederholt die erhaltene aktuelle RAM-Diagnose; Wiederholungsanforderungen mindestens fünf Sekunden auseinander. Normales M115 außerhalb dieses Zustands bleibt Firmwareinformation. |
| Persistente Historie über M3950 | EventLogText gibt dasselbe optionale Payloadfeld als `req_PWM:unknown` aus. Die aktive Lese-/Textkette ist vorhanden. |
| LCD | Zeigt Fehlergrad/Ursache/Kanal/Temperatur und den Hinweis auf die serielle Diagnose; kein requested-PWM-Detailfeld. |
| M105 im Thermalterminalzustand | Liefert den begrenzten aktuellen Temperatur-/Ausgangsbericht, keinen vollständigen Evidence-Snapshot. |

`capture()` und `invalidEvidence()` in TemperatureControl.cpp setzen die jeweils verfügbaren Werte und Gültigkeitsbits, insbesondere zugelassene PWM, Sollwert und Sensor-/Leistungsdaten. `latchSystemFault()` übergibt dagegen leere Evidence; insbesondere Boot-/Watchdogereignisse besitzen keinen rekonstruierten Vorfehler-Snapshot. **Kein aktueller Producer setzt `Evidence::Requested` oder erfasst `Evidence::requestedDuty`.** Der Serializer trägt folgerichtig keinen gültigen angeforderten PWM-Wert ein. Der Leser zeigt unbekannt an, statt die gespeicherte Null als bekannte Leistungsanforderung zu deuten.

HALs laufendes requestedDuty-Array hat eine andere, aktive Aufgabe in der Ausgangssteuerung. Ein Befüllen der Evidence würde eine fachlich bestimmte Erfassungsstelle und den zeitlichen Bezug zur Abschaltung benötigen. Gerade Watchdog-/Bootfälle haben keinen wiederhergestellten vollständigen Vorfehler-Snapshot. Ein bloßes Setzen des Validbits wäre falsch. Für den Owner bleibt zu entscheiden, ob dieses zusätzliche Diagnosefeld künftig wirklich gemessen oder nur im aktuellen Report entfernt werden soll; reserviertes Wirefeld und historischer Decoder bleiben nach bestehendem Vertrag.

Quellen: [ThermalEmergencyReport.h](../../Repetier/ThermalEmergencyReport.h), [GCodeInput.cpp](../../Repetier/GCodeInput.cpp), [ThermalEmergencyPanel.h](../../Repetier/ThermalEmergencyPanel.h), [EventLogText.h](../../Repetier/EventLogText.h), [ThermalEventSource.h](../../Repetier/ThermalEventSource.h). Vorhandene temperature-control- und thermal-emergency-report-Replays prüfen bekannte admitted-PWM-Werte bzw. korrekt unbekannte Requested-Werte.

## 4. Grenzen von Speicherung und Abruf

- Eine Erfassung im RAM ist noch kein dauerhafter Commit. Scanabbruch stellt nur den RAM-Auftrag ein und wartet nicht vor dem Rückzug auf EEPROM.
- Neue normale Medienarbeit wartet bei Druck, Pause, Queue-/Direktbewegung, CMP-Warten, Scan, Autotune oder Einstellungszugriff. Interrupts müssen aktiv sein. Eine bereits physisch zugelassene Einheit wird vor dem nächsten normalen Dispatch weitergeführt; der fertige, verifizierte Zustand wird anschließend übernommen.
- Im Terminalzustand geht die vorhandene Thermalbedienung und DMS-Beruhigung einer neuen Medienzulassung voraus. Bei Busbesitz eines anderen Teilnehmers kann die erste Zulassung warten. Ein physischer Fehler wird begrenzt behandelt; unsichere Schreibvorgänge werden nicht blind wiederholt.
- Der Scanpuffer ist kein unbegrenztes FIFO. Wiederholungen können gezählt werden, andere verlorene Ereignisse werden als Verlust dieser Sitzung ausgewiesen. `LOG DROPPED (THIS BOOT)` ist keine zusätzliche persistente Fehlerchronik.
- M3950 ist im normalen Betrieb und im thermischen Terminalzustand verfügbar. Im thermischen Terminalzustand leitet GCodeInput::checkAndPushCommand die Anforderung unmittelbar an DiagnosticHistory::request weiter; sie gelangt nicht in die Maschinenbefehlsqueue. Der Reader liest verifizierte V3-Datensätze vom jüngsten rückwärts. Bei gleichzeitiger Änderung kann `LOG CHANGED; RETRY` erscheinen. In nichtthermischen Terminalzuständen bzw. bei ausgefallenem Transport nimmt der normale Receiver keine neue M3950-Anforderung an; die vorhandene Speicherfunktion macht den Hostzugriff dort nicht automatisch verfügbar.
- Ein gesunder Start erzeugt keinen allgemeinen Bootdatensatz. Watchdog-/Heizsitzungsindikatoren können neue Reset-/InterruptedHeating-Records auslösen; die vollständige verlorene RAM-Evidence wird nicht rekonstruiert. Ein absichtlich über Watchdog ausgelöster Reset ist allein anhand WDRF ebenfalls keine bewiesene Fehlerursache.
- Sofortiger Stromverlust, Reset, Stillstand vor weiterer Foreground-Arbeit oder ein fehlerhaftes Medium können einen neuen Datensatz verhindern. Vorhandene Recovery-/CRC-/Readback-Prüfungen ersetzen keinen physischen Nachweis für jedes Stromausfallszenario. Lesen alter Records verriegelt nicht erneut den alten Thermalfehler.

Diese Grenzen stammen aus [EepromZoneAvr.cpp](../../Repetier/EepromZoneAvr.cpp), [Commands.cpp](../../Repetier/Commands.cpp), [EventLogMedia.h](../../Repetier/EventLogMedia.h), [EventLogRun.h](../../Repetier/EventLogRun.h), [EventLogRead.h](../../Repetier/EventLogRead.h), [GCodeInput.cpp](../../Repetier/GCodeInput.cpp) und den dokumentierten Bootindikatoren in [HAL.cpp](../../Repetier/HAL.cpp).

## 5. R03 und vorhandene Nachweise

Der installierte Writer prüft sein jüngstes Page-Abbild über readPage/readRecord und verwendet danach repeatRead. Der ältere repeat(slot,page,delta)-Weg bekommt dagegen ein Page-Abbild von außen und benutzt den decode-Wrapper. **Zwei** gepflegte Testfamilien greifen darauf zu: CU066s Page-Transaktion und task0034-event-log.py. Ihre unabhängigen CRC-/Torn-Write-/Zählersättigungs-/Textoracles sind bei einer späteren genehmigten Bereinigung zu erhalten. Diese API-Dopplung verhindert keinen aktuellen Eventlogeintrag.

Bestehende Softwarebelege:

- [task0034-event-log-integrated.py](../../tests/task0034-event-log-integrated.py) komponiert tatsächliche DiagnosticHistory-/Commands-/Service-/Writer-/Reader-/Report-/TwiTransfer-Quellen für zwei/drei Heizkreise. Es prüft Zulassungssperren, Terminalpriorität, fremden DMS-Besitz, sieben Deadline-/Überlauffälle, vollen Ring, 260 Append-Vorgänge, Recovery, Zähler, Verlust-/Änderungsanzeigen und Medienfehler.
- Dabei sind MMIO, EEPROM und TX modelliert und thermische Records gezielt injiziert. Separate Thermalreplays prüfen die tatsächliche Capture-/Regel-/Ledger-/Reportkette. Das ist kein durchgehender physischer Sensor→EEPROM→USB-Messlauf am Drucker.
- [cu066-page-transaction.py](../../tests/cu066-page-transaction.py) hat ein unabhängiges Python/zlib-Oracle einschließlich unterbrochener Schreibvorgänge. [task0034-event-log.py](../../tests/task0034-event-log.py) erhält eigene CRC-/Zähler-/Textprüfungen.
- [task0034-event-log-avr.py](../../tests/task0034-event-log-avr.py) prüft den tatsächlichen AVR-Linkpfad über TWI/USART in vier Profilen mit sieben Negativkontrollen. Die Canonical-CI führt die gepflegten Tests aus und reicht Fehler weiter.

Runde1-CI [Canonical2800](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48830819756), [Native1236](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48830819729), [Supplemental1756](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48830819986) war SUCCESS auf dem oben genannten Kandidaten. Das belegt installierten Entwicklungscode und gepflegte Softwareprüfungen. Es belegt weder die aktuell auf dem Ownerdrucker geflashte Version noch dessen reale EEPROMinhalte; die separate aktuelle Originalartefakt-/Integrationsabnahme bleibt offen.

## 6. X45: heutiger Anschluss und alte alternative Rolle

| Board / Konfiguration | Tatsächliche Rolle |
|---|---|
| RF2000 / RF2000v2 | X45 = OUT5 / FET3, digital58 / AVR PF4, X45_IS_CASE_FAN=1. Heutiger Gehäuse-/Boardlüfter. |
| RF1000 | X45_PIN=-1; kein entsprechend zugewiesener Firmwareanschluss. |
| Historischer FET3-Zubehörmodus | Nur möglich, wenn X45 vorhanden und weder CaseFan noch HotendCooler zugeordnet ist. In allen vier unterstützten physischen Profilen false; künstlich aktiviert in zwei Vertrags-Testfamilien. |

Der offizielle [RF2000-Schaltplan I851CTC V3.0, Blatt6](https://asset.conrad.com/media10/add/160267/c1/-/en/001395717CD01/schema-electrique-1395717-renkforce-rf2000-imprimante-3d-appareil-pret-a-lemploi-banc-dimpression-chauffant.pdf) zeigt den zweipoligen X45 am geschalteten OUT5-Ausgang. Die heutige Softwarezuordnung stammt aus [Pins.h](../../Repetier/Pins.h) und [Boardanschlüsse](../../docs/board-connectors.md), nicht allein aus dem Schaltplan. GCodeThermal bezeichnet den Port als `24V X45/BoardFan FET3`.

[CaseFan.cpp](../../Repetier/CaseFan.cpp) schaltet im automatischen Betrieb anhand der **Hotend-Solltemperaturen**: oberhalb der konfigurierten 50°C einschalten; nach Wegfall dieser Anforderung mit dem konfigurierten 60-Sekunden-Nachlauf ausschalten. Thermalfehler erzwingen den Lüfter. Reale manuelle/automatische CaseFan-Befehlswege bleiben vorhanden. Der dokumentierte RF2000-Single-Extruder-Umbau mit E3D/Volcano ordnet den Hotendkühler X44 zu; das ist ein anderer Anschluss und keine Feststellung über die heutige Ownerverdrahtung.

**Folgerung für R06:** Der Owner kann X45 regulär nutzen. Eine spätere Entfernung der ungenutzten *alternativen Zubehörrolle* könnte diese aktuelle CaseFan-Nutzung vollständig erhalten. Dafür müsste der historische CU004-Rollenvertrag ausdrücklich beendet und seine exklusive Testversorgung sauber disponiert werden. Ohne diese Entscheidung bleibt alles erhalten. Aktuelles Druckermodell/Mainboard und Verkabelung sind noch offen.
