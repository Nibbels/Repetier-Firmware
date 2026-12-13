# CU070 – verbleibende Findings zur Owner-Durchsicht

**Stand: 13.12.2026.** R03 ist auf ausdrücklichen Ownerauftrag als isolierter Kandidat implementiert, noch nicht CI-/Main-abgenommen. R05/R06 sind die einzigen verbleibenden nicht entschiedenen fachlichen Gruppen. Die IDs bleiben stabil. [Aktueller Kandidat und Prüfgrenze](CU-070.md#wiedereinstieg--13122026-begrenzter-r03-abschlusskandidat).

## Aktuelle Abschlussdisposition

| Gruppe | Disposition und Nachweis |
|---|---|
| Runde1 (TS-01, I-03, U2/U3/U5), R01/R02/R04, PR261-Follow-up, U1/U6 | Main 5ce, Canonical2817/Native1253/Supplemental1773 SUCCESS; [exakte Abnahme](../tasks/Task0032-cu070-integration.md), [Transport/Layout](../tasks/Task0032-cu070-transport.md). |
| R03 | Tests `123c6e9bd726955956138ec2c9798dae1bbe3455`, Wrapperentfernung `5536a865bb40ddeff6463be9ca89b3ee9fbcf56f`; Pflicht-CI und Main-Integration durch 0032 offen. Unabhängige Oracles und Besitztests erhalten; kein Firmwareverhaltenswechsel beabsichtigt. |
| R05 | Nicht geändert. Owner: zusätzliche reale Vorfreigabe-PWM-Evidence mit definierter Snapshotsemantik beauftragen (Thermalowner), **oder** aktuelles unbefülltes Reportfeld künftig entfernen/unknown beibehalten; historisches Format, gültige Decoder und HAL-Array erhalten. |
| R06 | Nicht geändert. Owner: historischen alternativen FET3-Zubehörvertrag beenden **oder** ausdrücklich erhalten. Vier unterstützte physische Profile haben FET3_IS_ACCESSORY false; zwei gepflegte synthetische Vertragsfamilien nutzen die Rolle. X45 CaseFan Auto/Off, Anschluss, Fehlerpriorität und vorhandene Hostbefehle bleiben. |
| TS-03 | Main 7b, Canonical2823/Native1259/Supplemental1779 SUCCESS; [selektive Abnahme](../tasks/Task0032-cu070-selective-integration.md). |
| TS-02 | Durch 0043 entfernt, Quellcommit eab86b81859891efca3e82b9cbe19fef08f622f6; vier Scanreplays, gemeinsame Main-Abnahme 9503685 (2831/1267/1787). [0043-Abschluss](../tasks/Task0043.md). |
| M5, Drift-/Fit-/ActiveMove-Flächen | 0043-Dispositionsregister: M5 realer Z-Homing-Aufruf (−1), übrige Felder für unabhängige numerische/Besitz-/Linked-Layout-Oracles behalten. [0043-Handover](../tasks/Task0043-cu070-audit-handover.md). Keine neue CU070-Änderung. |
| M1/M2/M3/M4/M6, I-01/I-02, Referenzflächen und Druckkernkommentare | Bei 0032/0039, seit 13.12. auch alleiniger 0044-Owner. [0032-Handover mit engem Quellen-/Linkabgleich](../tasks/Task0032-cu070-audit-handover.md). M1: zwei gepflegte ETA-Referenzaufrufe und Horizontforschung, readIndex 23 Testaufrufe. M2/M6: aktive Scanbit-/Timer-/Cadence-Pins schützen; eigene Planner-/Packing-Qualifikation. M3: alte Wrapper erst bei Referenzmigration; M4: Z-Grenzwertoracle erhalten. HAL: watchdogActive und aktive Primitive bleiben, HAL-Quellenpins separat bewerten. Kein pauschales Kilobyte-Einsparversprechen. |
| Weitere bekannte Test- und Vertragsflächen | Erhalten aus den unten dokumentierten konkreten Gründen: Inspection/Eventlog-Besitz, Preheat-Lesestatus, LCD-Fehler, Restore Defaults, UsbSerial/ResendPolicy, Glyphen/M117, DMS-Historie, EEPROM-Reservierungen/virtueller Z, historische Diagnosekennungen, StepExecutor-Formatter. |

Keine neue Suchrunde, keine Änderung an anderen Ownerdateien. Frühere Detailbefunde im Folgenden bleiben als historische Quellen-/Verbrauchernachweise erhalten; die aktuelle Tabelle ersetzt deren alte Kandidaten-/Main-Statusangaben.

## Die drei ursprünglichen Restbefundgruppen

### CU070-R03 – alter Eventlog-Zulieferungsweg neben repeatRead

**Konsolidierungskandidat, keine fehlende Eventlog-Integration.** Der produktive Writer ist eingebunden: DiagnosticHistory → EventLog::Service/Writer → EventLogPage-Transaktion → externer TWI-EEPROM. Beim Wiederholungszähler benutzt er readPage/readRecord und anschließend `repeatRead()` mit bestehendem verifiziertem Lesebesitz. `Transaction::repeat(slot,page,delta)` und der dabei verwendete `decode()`-Wrapper bieten eine zweite Zulieferungsform über ein von außen übergebenes Page-Abbild.

**Korrigierter Verbrauchernachweis:** Zwei Testfamilien verwenden den alten Weg: cu066-page-transaction.cpp mit unabhängigem Python/zlib-Oracle **und task0034-event-log.py** mit Zählersättigungs-/CRC-/Textprüfungen. Die frühere Kurzbeschreibung „nur ältere Stage-A-Tests“ war unvollständig. Kein vorbereiteter aktueller 0032-/0043-Produktionsconsumer dieses alten Zugangs gefunden.

**Entschieden und implementiert, noch zu qualifizieren:** Beide Familien nutzen jetzt den tatsächlichen Lease-Pfad. repeat/decode entfernt; für den unabhängigen Decodervergleich genügt decodePage. decodePage(), beginRepeat(), Transaktionszustand, unabhängige Torn-Write-/CRC-/Zählerassertionen und Ownershipregeln bleiben. Kein zusätzlicher Produktions- oder Fixture-Wrapper für den alten Zulieferungsweg.

**Quellen:** [EventLogPage.h](../../Repetier/EventLogPage.h), [EventLogWriter.h](../../Repetier/EventLogWriter.h), [cu066-page-transaction.py](../../tests/cu066-page-transaction.py), [cu066-page-transaction.cpp](../../tests/cu066-page-transaction.cpp), [task0034-event-log.py](../../tests/task0034-event-log.py).

### CU070-R05 – unbefüllte requested_PWM-Diagnose

**Offene Diagnoseentscheidung.** Das Feld erscheint tatsächlich: als `requested_PWM` im automatischen seriellen Thermalbericht und dessen M115-Wiederholung im Thermalterminalzustand; als `req_PWM` in der persistenten M3950-Historie. Auf dem LCD gibt es dieses Detailfeld nicht. Aktuelle Thermalproducer erfassen Solltemperatur, zugelassene PWM und weitere verfügbare Daten, befüllen aber weder `Evidence::requestedDuty` noch dessen Requested-Gültigkeitsbit. Deshalb ist die Ausgabe korrekt `unknown`; sie ist kein Beleg für einen ausgefallenen Eventlog.

**Zu entscheiden:** Wird der zusätzliche Momentanwert „vom Regler angefordert, vor der Ausgangsfreigabe“ als Diagnose wirklich gebraucht? Dann braucht er eine definierte Erfassungsstelle samt Snapshotsemantik. Andernfalls wäre nur das unbefüllte aktuelle Evidence-/Reportfeld zu disponieren. HALs tatsächlich verwendetes requestedDuty-Array ist kein Löschkandidat. Historischer Decoder, reserviertes Wirefeld/Gültigkeitsbit und Diagnosekennungen bleiben nach bestehendem Vertrag erhalten; keine automatische Schemaänderung.

Der Eventlog erfasst ausgewählte bestätigte Thermalereignisse und finale HBS-/ZOS-Scanfehler, nicht jeden Firmwarefehler. Transport-/Motion-Terminalfehler und etliche reine Startablehnungen besitzen keinen allgemeinen Eventlogproducer. Vorhandene, aber nicht produzierte Reason-IDs sind keine implementierten Detektoren. [Details, Zugriffsbaum und Grenzen](CU-070-eventlog-and-x45.md).

**Quellen:** [TemperatureControl.cpp](../../Repetier/TemperatureControl.cpp), [ThermalEmergency.h](../../Repetier/ThermalEmergency.h), [ThermalEmergencyReport.h](../../Repetier/ThermalEmergencyReport.h), [ThermalEventSource.h](../../Repetier/ThermalEventSource.h), [EventLogText.h](../../Repetier/EventLogText.h). Historischer A25/A26-Vertrag in [Task0034 bei 2e89bbc5](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md). In Runde2 unverändert.

### CU070-R06 – historischer FET3-/X45-Zubehörmodus (I-05)

**Offene Vertragsentscheidung.** In RF2000/RF2000v2 ist **X45 = OUT5 / FET3, Pin58 / PF4, heutiger CaseFan-/Boardlüfterausgang**. RF1000 hat in der Firmware keinen X45-Pin. In allen vier unterstützten physischen Profilen ist FET3_IS_ACCESSORY false: Der Anschluss fehlt oder besitzt die CaseFan-Rolle. Zwei gepflegte Testfamilien aktivieren die frühere Zubehörrolle künstlich; CU004 bewahrte diesen historischen Rollenvertrag ausdrücklich.

Die nachgereichten Fotos und die Ownerbestätigung ordnen X45 dem lauten Gehäuselüfter des RF2000 zu. Der Owner beauftragt ausdrücklich eine gespeicherte Auto/Off-Wahl im Ports-Menü, damit vorhandene andere Kühlung dessen normale Abschaltung erlaubt. Umsetzung und neue Abnahme stehen im [aktiven CU070-Einstieg](CU-070.md#x45-ausdrücklich-genehmigte-bedienergänzung). Die automatische Lüftersteuerung und ihre echten Befehle bleiben erhalten. Dies ist keine Freigabe zur Entfernung des historischen alternativen Zubehörmodus oder des physischen Anschlusses.

**Zu entscheiden:** Historischen alternativen Zubehörmodus ausdrücklich behalten oder kohärent beenden? Ein Retirement beträfe ausschließlich dessen exklusive Enum-/State-/Apply-/Reset-/G-Code-/EEPROM-Live-Pfade samt Testversorgung. X45 selbst und CaseFan bleiben davon unabhängig erhalten. Die bisherige EEPROM-FET3-Adresse erhält für den CaseFan die kompatible Bedeutung 0=Auto/1=Off; die alternative Zubehörrolle bleibt unverändert. Runde2 änderte keine Portrolle; die neue Bedienergänzung ist ein gesonderter Ownerauftrag.

**Quellen:** [Boardanschlüsse](../../docs/board-connectors.md), [Pins.h](../../Repetier/Pins.h), [CaseFan.cpp](../../Repetier/CaseFan.cpp), [AccessoryOutputs.h](../../Repetier/AccessoryOutputs.h), [RF.cpp](../../Repetier/RF.cpp), [GCodeThermal.cpp](../../Repetier/GCodeThermal.cpp), [EepromZoneLive.cpp](../../Repetier/EepromZoneLive.cpp), [cu004-accessory-role-contract.py](../../tests/cu004-accessory-role-contract.py), [task0014-accessory-output.py](../../tests/task0014-accessory-output.py).

## Auf ausdrücklichen Auftrag in Runde2 umgesetzt

| ID | Änderung | Status |
|---|---|---|
| R01 / U4 | Ungenutzte Kommaoption aus drei Com-Float-APIs entfernt; bestehende Tests auf den tatsächlich verwendeten Dezimalpunkt konzentriert. | Kandidat umgesetzt; Zahlen-/Host-/Schraubenprüfungen PASS. |
| R02 | Redundanten BedTemperatureLimit::maximumTarget-Getter entfernt; Assertions prüfen den lebenden Controllerpfad bei vollständiger Zustandsisolation. | Kandidat umgesetzt; vollständige CU037-Domainprüfung PASS. |
| R04 / U8 UI | Obsolete Platzhalterkommentare berichtigt; keine ausführbare UI-Änderung. | Kandidat umgesetzt; unveränderte vierprofilige Rendererprüfung PASS. |

Gemeinsame Umsetzung und Prüfdetails in der [Taskakte](CU-070.md). CI-/Originalartefakt-/Integrationsstatus separat; diese drei Punkte sind keine noch offenen fachlichen Löschentscheidungen.

## Vollständige Disposition außerhalb dieser Restliste

| Disposition | Enthaltene Gruppen |
|---|---|
| **In Runde1 gelöst, damaliger Kandidat CI-grün** | TS-01 Recovery latest/next; I-03 Lighting::Red; U2 fünf GCode-Accessoren; U3 zehn Com-Methoden/Überladungen plus zwei Texte; U5 14 LCD-Objekte und exklusive Makros. Keine Main-Integrationsbehauptung. |
| **An Task0032/0039 übergeben** | M1–M4/M6: Packing, Plannerflags, Queue-ETA, alte Koordinaten-/Panel-/Z-APIs; U1 Formatfehlerzustand und U6 ASCII-Report; I-01/I-02 HAL; Referenzalgorithmen/Testflächen des Druckkerns und dessen veraltete Kommentare. [0032-Handover](../tasks/Task0032-cu070-audit-handover.md). M5/Homing wird bei 0043 fachlich disponiert; technische Motionintegration mit 0032. |
| **An Task0043 einschließlich Erhaltungsoption übergeben** | TS-02 Scan-Ausgabe; TS-03 doppelte Zero-Getter; Drift-/Fit-/ActiveMove-Ergebnisfelder; Homingrichtung/Referenz und Abstimmung der Segment-/Z-Testgrenzen. [0043-Handover](../tasks/Task0043-cu070-audit-handover.md). |
| **Sinnvoller Testzweck, kein neues offenes Finding** | Inspection::eligible; EventLog ownsFrame/outstanding/failed/cancel/sourceKey; Bool-Ergebnis von PreheatProfiles::readStored. Diese beobachten reale Speicher-, Eigentums-, Fehler-, Reset-, Identitäts- oder Korrektureigenschaften. |
| **Erhaltungsentscheidungen / echte Verträge** | CU047 LCD-Fehlerstatus; CU055 restoreDefaults; I-04 UsbSerial-Testzugänge und I-06 ResendPolicy-Testleser; Glyphen/M117; DMS-Rohhistorie/Abtastrate; EEPROMreservierungen/virtueller Manual-Z; historische ThermalReason-Kennungen. StepExecutor-Include wegen lebendem `%ov` erforderlich; `%on` bleibt lebende FET2-Zustandsanzeige. |

R03 ist als Kandidat umgesetzt; die Ownerentscheidung bleibt auf R05/R06 beschränkt. Keine weiteren unzugewiesenen Findings; die oben dokumentierten delegierten Pflichten bleiben bei ihren Ownern.
