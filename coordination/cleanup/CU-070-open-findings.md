# CU070 – verbleibende Findings zur Owner-Durchsicht

**Stand: 11.12.2026 nach den ausdrücklichen Übergaben an Task0032 und Task0043.** Diese Liste enthält ausschließlich Befunde, die weder in Runde1 gelöst noch einem der beiden Chats zur eigenen Disposition übergeben sind. Keine weitere Löschrunde wurde begonnen.

## Wiedereinstieg

1. **Ziel / offene Frage:** Die sechs verbleibenden Befundgruppen gemeinsam prüfen und über einen weiteren begrenzten Schnitt oder bewussten Erhalt entscheiden. Drei sind konkrete API-/Optionsvereinfachungen, eine betrifft veraltete UI-Dokumentation, zwei benötigen eine ausdrücklich benannte Vertragsentscheidung.
2. **Basis:** vollständiges Audit auf `7db7839b84602b4a80b55110f91b217f1a451cdb`, Restprüfung auf Kandidat `687d70c07a68dd79ecdd899996932b025c799789`. Die untenstehenden Stellen wurden in Runde1 nicht verändert. Aktuelle Quellen, Testverbraucher und frühere Erhaltungsentscheidungen wurden für die Disposition erneut gezielt gelesen.
3. **Gesicherter Fortschritt:** [PR260](https://github.com/Nibbels/Repetier-Firmware/pull/260) mit 17 entfernten Methoden/Überladungen, 16 Textobjekten, einer Konstante und zehn Makronamen; alle drei Pflichtworkflows SUCCESS. Die separate Originalartefakt-/Integrationsabnahme bleibt offen. [Aktueller CU070-Status](../CLEANUP_TASKS.md#cu-070--audit-runde-1-verwaiste-apis-und-textobjekte).
4. **Nächster Schritt:** Owner-Durchsicht dieser Restliste. Übergebene Punkte verfolgt der jeweilige technische Owner; sie sind dort nicht automatisch gelöscht. Task0043 darf für seine aktuelle Planung ausdrücklich Erhalt wählen. Keine Wiederaufnahme bereits bewusst erhaltener Verträge ohne neue Deltafrage.

## Die sechs offenen Befundgruppen

### CU070-R01 – Kommaoption des Zahlenformatierers (U4)

**Konkreter Vereinfachungskandidat.** `komma_as_dot` ist Parameter von `Com::printF`, `printFLN` und `printFloat`. Alle produktiven Eintrittsstellen verwenden den Default false; zwei interne Aufrufe reichen ihn weiter. Drei Deklarationen, drei Definitionen, zwei Weiterreichungen und ein Komma/Punkt-Zweig ergeben neun produktive Namensstellen. Die reale Wertemenge ist ausschließlich false. Vier explizite Testaufrufstellen verwenden die Option, drei davon true; zusätzlich bestehen Stubsignaturen.

**Zu entscheiden:** die drei Parameter samt Kommaalternative entfernen und die Tests auf den tatsächlich verwendeten Dezimalpunkt konzentrieren? Zahlenextreme, Rundung, Präzision, Sonderwerte und unabhängige Byteoracles bleiben.

**Betroffene Quellen:** [Communication.h](../../Repetier/Communication.h), [Communication.cpp](../../Repetier/Communication.cpp), [communication-format.py](../../tests/communication-format.py), [cu027-z-screw-window.py](../../tests/cu027-z-screw-window.py). Kein gemessener Flash-/Zeitgewinn behauptet.

### CU070-R02 – zweiter Getter für die Bettgrenze

**Kleine offene API-Konsolidierung.** `BedTemperatureLimit::maximumTarget()` hat keine Firmwareaufrufer. Nur die CU037-Domaintests benutzen ihn. Die Firmware benutzt bereits `TemperatureController::maximumTargetC()`, das den tatsächlichen Controller-/Grenzvertrag abbildet. Der kleine Getter ist nicht die vollständige aktuelle Freigaberegel.

**Zu entscheiden:** Assertions auf den tatsächlichen Controllerpfad migrieren und den alten Getter entfernen? Die unabhängige Erwartungsrechnung und vollständige Übergangsmatrix bleiben ebenso erhalten wie commissioned_, monitor_, publish() und sämtliche Grenzregeln. Das ist keine neue Temperaturbereichs- oder Speichercodierungsentscheidung.

**Betroffene Quellen:** [BedTemperatureLimit.h](../../Repetier/BedTemperatureLimit.h), [Extruder.h](../../Repetier/Extruder.h), [cu037-bed-temperature-domain.py](../../tests/cu037-bed-temperature-domain.py). CU037 schützt Zustände und Regeln; keine ausdrückliche dauerhafte Erhaltungsentscheidung für genau diesen Getter gefunden.

### CU070-R03 – alter Eventlog-Zulieferungsweg neben repeatRead

**Konkreter Konsolidierungskandidat.** `EventLogPage::Transaction::repeat(slot,page,delta)` und der dabei verwendete `EventLogPage::decode()`-Wrapper werden von älteren Stage-A-Tests genutzt. Der produktive Writer arbeitet bereits mit `repeatRead()` und einer bestehenden verifizierten Read-Lease. Es bestehen damit zwei Zulieferungsformen im Produktionsheader, obwohl der Livewriter nur die zweite benötigt.

**Zu entscheiden:** alte Tests auf den echten Lease-Pfad migrieren und repeat/decode entfernen, oder eine weiterhin benötigte reine Fixturehilfe aus dem Produktionsheader herausnehmen? decodePage(), beginRepeat(), Transaktionszustand und Eigentumsregeln bleiben. Die vorhandenen unabhängigen Torn-Write-/CRC-/Zählerassertionen dürfen nicht mit der alten API verschwinden; CU066 hat deren Stage-A-Nachweis ausdrücklich erhalten.

**Betroffene Quellen:** [EventLogPage.h](../../Repetier/EventLogPage.h), [EventLogWriter.h](../../Repetier/EventLogWriter.h), [cu066-page-transaction.py](../../tests/cu066-page-transaction.py), [cu066-page-transaction.cpp](../../tests/cu066-page-transaction.cpp).

### CU070-R04 – veraltete UI-Platzhalterbeschreibung (U8, nur UI-Anteil)

**Reine Dokumentationskorrektur.** Die Liste beschreibt elf nicht mehr unterstützte Platzhalter: `%do/%di/%de`, `%O0/%O1/%O2/%Or/%Ob/%Od`, `%Xa`, `%li`. `%Oa` wird einmal noch mit der früheren OPS-Bedeutung und später korrekt als aktiver Extruder erläutert. Die Beschreibung `%j0..2` lässt das vorhandene `%j3` aus. Der Kommentar „ops related stuff“ gehört zum selben Abgleich.

**Zu entscheiden:** diese Kommentare an den aktuellen Renderer angleichen? Das entfernt oder ergänzt keine Anzeige. Die Receiver-/ResendPolicy-/StepClock-/ETA-Dokumentationsreste sind bereits an 0032 übergeben und stehen deshalb nicht hier.

**Betroffene Quellen:** [UiMenu.h](../../Repetier/UiMenu.h), [UiFormatting.cpp](../../Repetier/UiFormatting.cpp).

**Auditkorrektur:** Der im ursprünglichen Bericht beiläufig genannte Include-Verdacht ist widerlegt. UiFormatting.cpp verwendet `StepExecutor::nominalFeedrate()` für `%ov`; `StepExecutor.h` ist erforderlich und kein offener Löschkandidat. `%on` ist die lebende FET2-Zustandsanzeige und bleibt ebenfalls.

### CU070-R05 – stets unbekannte requested_PWM-Livediagnose

**Offene Vertragsentscheidung, keine einfache Löschung.** Kein aktueller Fehlerproducer befüllt `ThermalEmergency::Evidence::requestedDuty` oder setzt das Requested-Gültigkeitsbit. Der aktuelle Livebericht zeigt daher stets `requested_PWM: unknown`. Das unterscheidet sich von HALs produktivem requestedDuty-Array; dieses ist kein Kandidat.

**Zu entscheiden:** wird ein realer aktueller Producer gewünscht, oder soll nur das unbefüllte Live-Evidence-/Reportfeld entfallen? Ohne neue Entscheidung gilt der bestehende Diagnosevertrag weiter. Historischer Decoder, reserviertes Wirefeld/Gültigkeitsbit und Diagnosekennungen bleiben nach bestehendem Vertrag erhalten. Das ist weder eine automatische Schemaänderung noch ein festgestellter Fehler der Heizregelung.

**Betroffene Quellen:** [ThermalEmergency.h](../../Repetier/ThermalEmergency.h), [ThermalEmergencyReport.h](../../Repetier/ThermalEmergencyReport.h), [ThermalEventSource.h](../../Repetier/ThermalEventSource.h), [thermal-emergency-report.py](../../tests/thermal-emergency-report.py). Historischer A25/A26-Vertrag in [Task0034 bei 2e89bbc5](https://github.com/Nibbels/Repetier-Firmware/blob/2e89bbc5c441c4a0d6607700163421483e37b5bf/coordination/tasks/Task0034.md).

### CU070-R06 – historischer FET3-/X45-Zubehörmodus (I-05)

**Offene Vertragsentscheidung, keine sofortige Löschung.** In den vier unterstützten physischen Profilen ist FET3_IS_ACCESSORY false: X45 fehlt oder ist CaseFan. Zwei gepflegte Testfamilien schalten die frühere Zubehörrolle künstlich ein. CU004 bewahrte diesen historischen Rollenvertrag ausdrücklich; er wird durch CU070 nicht stillschweigend aufgehoben.

**Zu entscheiden:** diesen historischen Modus als klar bezeichneten Test-/Konfigurationsvertrag im Produktionsbaum behalten oder kohärent beenden? Bei gewähltem Retirement wären exklusive Enum-/State-/Apply-/Reset-/G-Code-/EEPROM-Live-Pfade gemeinsam mit der Testversorgung zu behandeln. X45 selbst, CaseFan, dessen echte Befehle und die reservierte EEPROM-Adresse bleiben davon unabhängig notwendig. Ohne Entscheidung gilt Erhalt.

**Betroffene Quellen:** [AccessoryOutputs.h](../../Repetier/AccessoryOutputs.h), [Pins.h](../../Repetier/Pins.h), [RF.cpp](../../Repetier/RF.cpp), [GCodeThermal.cpp](../../Repetier/GCodeThermal.cpp), [EepromZoneLive.cpp](../../Repetier/EepromZoneLive.cpp), [RF2000.h](../../Repetier/RF2000.h), [cu004-accessory-role-contract.py](../../tests/cu004-accessory-role-contract.py), [task0014-accessory-output.py](../../tests/task0014-accessory-output.py).

## Vollständige Disposition außerhalb dieser Restliste

| Disposition | Enthaltene Gruppen |
|---|---|
| **In Runde1 gelöst, Kandidat CI-grün** | TS-01 Recovery latest/next; I-03 Lighting::Red; U2 fünf GCode-Accessoren; U3 zehn Com-Methoden/Überladungen plus zwei Texte; U5 14 LCD-Objekte und exklusive Makros. Noch keine Main-Integrationsbehauptung. |
| **An Task0032/0039 übergeben** | M1–M4 und M6: Packing, Plannerflags, Queue-ETA, alte Koordinaten-/Panel-/Z-APIs; U1 Formatfehlerzustand und U6 ASCII-Report; I-01/I-02 HAL; Referenzalgorithmen/Testflächen des Druckkerns und dessen veraltete Kommentare. [0032-Handover](../tasks/Task0032-cu070-audit-handover.md). M5/Homing wird bei 0043 fachlich disponiert; eine technische Motionänderung wird mit 0032 integriert. |
| **An Task0043 zur Disposition einschließlich Erhalt übergeben** | TS-02 Scan-Ausgabe; TS-03 doppelte Zero-Getter; Drift-/Fit-/ActiveMove-Ergebnisfelder; Homingrichtung/Referenz und Abstimmung der Segment-/Z-Testgrenzen. Technische Motionintegration bleibt bei 0032. [0043-Handover](../tasks/Task0043-cu070-audit-handover.md). |
| **Heute sinnvoller Testzweck, kein neues offenes Finding** | Inspection::eligible; EventLog ownsFrame/outstanding/failed/cancel/sourceKey; Bool-Ergebnis von PreheatProfiles::readStored. Diese beobachten reale Speicher-, Eigentums-, Fehler-, Reset-, Identitäts- oder Korrektureigenschaften. Kein zugrunde liegender produktiver Zustand ist dadurch zwecklos. |
| **Bekannte Erhaltungsentscheidungen / echte Verträge** | CU047 LCD-Fehlerstatus; CU055 restoreDefaults; I-04 UsbSerial-Testzugänge und I-06 ResendPolicy-Testleser (0032 kennt diese Grenze); Glyphen/M117; DMS-Rohhistorie/Abtastrate; EEPROMreservierungen/virtueller Manual-Z; historische ThermalReason-Kennungen. Keine neue Deltafrage und kein automatisches Wiederöffnen. |

Die sechs Punkte oben sind damit der vollständige noch unzugewiesene Diskussionsstand dieses Audits. Eine spätere Ownerentscheidung wird hier als konkrete Bereinigung, Erhalt oder benannte Übergabe nachgetragen; nicht durch bloßes Verschwinden aus einer Liste.
