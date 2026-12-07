[<img src="us.png" height="30">](README.md)
[<img src="de.png" height="30">](README.de_DE.md)

# RFx000 Community Mod — experimentelle Firmware-Überarbeitung

> [!CAUTION]
> **ENTWICKLUNGSBRANCH — NICHT FLASHEN UND NICHT AM DRUCKER AUSPROBIEREN!**
>
> `ai-firmware-review` ist ein laufendes, KI-gestütztes Entwicklungs- und Refactoringprojekt, **keine Firmwarefreigabe und auch keine öffentliche Testversion**. Erfolgreiche Builds und grüne automatisierte Tests sind keine Freigabe zur Installation oder zum Betrieb. Die praktischen Druckertests und die physische Sicherheitsqualifikation stehen noch aus. Fehlerhafte Firmware kann unkontrollierte Bewegungen, Überhitzung, Brand oder Geräteschäden verursachen.
>
> **Eine Migration alter Einstellungen oder Bettgitter ist weder zugesagt noch vorgesehen.** Das EEPROM-Layout wird neu gestaltet. Eine spätere ausdrücklich freigegebene Installation setzt eine neue Inbetriebnahme mit neuen Einstellungen und Kalibrierungen einschließlich neuer Bettgitter-Scans voraus. Alte EEPROM-Abbilder dürfen nicht übernommen werden. Dieser Stand ist kein gewöhnliches Firmwareupdate; CI-Artefakte sind keine Firmwaredownloads zur Installation.

Dieses Projekt entwickelt die inoffizielle RF1000/RF2000-Community-Mod auf Basis der Repetier-Firmware und der Arbeiten von mhier, Nibbels, Wessix, StarTony und weiteren Mitwirkenden weiter. Der ursprüngliche Hersteller unterstützt diese Modifikation nicht.

Zielhardware ist der ATmega2560 im RF1000, RF2000 und RF2000v2 einschließlich der RF2000-X44-Umbauvariante. Druckaufträge werden über USB übertragen. Ziel der Überarbeitung ist es, die nützlichen druckerspezifischen Funktionen zu erhalten und die Firmware gleichzeitig einfacher, deterministischer, ressourcenschonender und besser überprüfbar zu machen.

## Entwicklungsstand

**Aktualisiert: 07.12.2026.** Diese Übersicht dokumentiert Meilensteine, nicht einen Release-Changelog oder die garantierte Kompatibilität aller Hardwareumbauten. [PR #117](https://github.com/Nibbels/Repetier-Firmware/pull/117) wurde als Entwicklungszwischenstand integriert. Die weitere Integration erfolgt auf `ai-firmware-review`; der [aktuelle Checkpoint von Task0032/0039](coordination/tasks/Task0032.md) dokumentiert die konkreten Prüfnachweise und offenen Aufgaben.

### Bereits integriert

| Bereich | Änderungen und angestrebter Nutzen |
|---|---|
| Firmwarearchitektur | Abgegrenzte Zuständigkeiten für Bewegung, Extrusion, Druckablauf, Temperatur, Einstellungen, G-Code-Eingang, Display, Bettgitter, DMS-Erfassung und boardspezifische Hardware. Typisierte GPIO-Definitionen erhalten die unterstützten Board- und Umbaurollen. |
| Heizungs- und Watchdog-Sicherheit | Zeitlich begrenzte Heizfreigaben, Überwachung des thermischen Programmfortschritts, terminale Fehlerzustände und Watchdog-/Recovery-Verhalten. Auf gesunder serieller Verbindung hat ein vollständiges, gültiges M112 Vorrang vor gewöhnlicher gepufferter Arbeit; der manuelle Resetpfad schaltet Heizungen und Motorausgänge vor dem Watchdog-Neustart ab. Die abschließende gemeinsame Dienstzeit- und physische Sicherheitsprüfung bleibt offen. |
| Einstellungen und Persistenz | Zonierte interne EEPROM-Datensätze mit Integritätsprüfung, Wertevalidierung, ausdrücklicher Einstellungs-Recovery und typisierten Host-Feldern. Persistentes Fehler-/Ereignisprotokoll. Das alte Rohdatenformat entfällt. |
| Druckkern und AVR-Ressourcen | Gemeinsame Timer1-Ausführung für geplante, direkte, überwachte und kompensierende Bewegungen; kompakte vorbereitete Schrittprofile, ein physischer E-Ausgangseigentümer und explizite Advance-Buchhaltung. Die 24 geplanten Bewegungsplätze bleiben erhalten; ihre Speichergröße sank von 93 auf 65 Byte pro Platz. Optimierte Arithmetik, SRAM- und Flash-Nutzung ohne parallelen alten Ausführungspfad. |
| USB-Kommunikation | Feste 250000 Baud, 8N1, unterstütztes ASCII- und Repetier-Binary-V1/V2-Framing, verlustbewusste Befehlsannahme, ACK-/Resend-Behandlung und Notfallpriorität. Binary V2 ist der vorgesehene effiziente Druckhost-Modus. |
| Bedienung und Kalibrierung | Vierzeilige LCDs: RF1000 16×4, RF2000-Familie 20×4. Vereinfachte Menüs, Panel-Jog, PID-/Autotune- und Kalibrierungsabläufe. Vollständiger Bettgitter-Scan und Einpunkt-Z-Offset-Scan nutzen dieselbe überwachte DMS-Kontaktmessung mit Stabilitätsprüfung, lokaler Nullreferenz und berechnetem Kontaktpunkt. Die gewählte Beta-Implementierung ist integriert; die physische Wiederholgenauigkeit ist noch nicht nachgewiesen. |
| Erste Drucklage | SenseOffset, Digit-Z/Digit Flow, Bettkompensation mit ECMP, Advance, WobbleFix, adaptive Startline M3912 und der lokale manuelle Z-Offset-Ablauf bleiben erhalten. Siehe [First-Layer-Übersicht](docs/first-layer-control/README.md) und [Z-Offset-System](docs/z-offset/README.md). |
| Funktionsbereinigung | SD-Druck, Fräsen, automatische Filamentprogramme M3913/M3914, Betriebszeit-/Verbrauchszähler, alte M3029-Fernbedienung und weitere obsolete optionale Pfade entfernt. USB-Druck, lokale Bedienung und unterstützte Boardausgänge bleiben erhalten. |
| Build und Prüfung | Native AVR-Laufzeit ohne Arduino-Core-Laufzeitabhängigkeit integriert; Arduino-kompatibler Build und CMake bleiben unterstützte Entwicklungswege. Vier Recovery-gelinkte AVR-Varianten, Host- und Linked-Image-Replays, Ressourcen-/Stack-Inventare, IRQ-Analyse und Fehler-Injektionstests. Veraltete Visual-Micro- und Doxygen-Integration entfernt. |

### Ausgewählte nachgewiesene Ergebnisse

Die integrierte [Heizungssicherheitsarbeit (Task0034)](coordination/tasks/Task0034.md) hat ihre abgegrenzte Software-Integrationsprüfung in [PR #102](https://github.com/Nibbels/Repetier-Firmware/pull/102) bestanden. Die [früheren Vier-Image-Sicherheitsnachweise](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46185453819) bleiben eine historische Referenz, keine Timing- oder Stack-Grenze für das heutige ausführbare Programm. Analytische Reaktionsgrenzen der Heizfreigabe sind keine gemessenen Abschaltzeiten der physischen Heizleistung; defekte Leistungsstufen, falsche Verdrahtung und beliebige Hardwarefehler liegen außerhalb dieser Softwarenachweise.

Der integrierte Quellstand [`de80815c`](https://github.com/Nibbels/Repetier-Firmware/commit/de80815c96e8b89b6cc91631461bfdecc63a5c13) hat die maßgeblichen vier Builds und Linked-Replays in [CI #2497](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47879215954) bestanden. Seine tatsächlichen gelinkten Ressourcenwerte sind:

| Variante | Belegter Flash | Statischer SRAM | Verbleibender SRAM vor Stack |
|---|---:|---:|---:|
| RF1000 | 219.568 B | 4.275 B | 3.917 B |
| RF2000 | 226.576 B | 4.385 B | 3.807 B |
| RF2000v2 | 226.566 B | 4.405 B | 3.787 B |
| RF2000-X44 | 222.182 B | 4.280 B | 3.912 B |

Die Werte gelten für genau diesen Recovery-gelinkten Build einschließlich Layout-Padding. Der verbleibende SRAM ist **vor** Nutzung durch Vordergrund- und Interrupt-Stack angegeben, keine nachgewiesene frei verfügbare Allokationsreserve. Der vorausgehende vollständig qualifizierte Entwicklungszwischenstand ist [`34987aea`](https://github.com/Nibbels/Repetier-Firmware/commit/34987aea5e4e0441968287a67cd5dbbeb1f3aab8) mit bestandenen [Canonical-](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797571), [Native-/CMake-/Paarvergleichs-](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797533) und [Supplemental-Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47868797869). Die vollständige exakte Push-Qualifikation des neueren Stands wird in Task0032 verfolgt; die Ressourcentabelle bedeutet keine Gesamtqualifikation.

### In Arbeit

- Druckkern- und UART-Qualifikation abschließen, einschließlich gemeinsamer Bewegungs-, Extrusions-, ADC-/DMS-, Thermik-, Interrupt- und Vordergrund-Dienstzeiten. Ziel sind nachhaltig 20.000 empfangene Bytes/s bei repräsentativem Drucken mit 250000 Baud; dies ist **ein Ziel, kein garantierter Durchsatz**. Automatische Schrittgruppierung und numerischer Arbeitsbereich hängen weiterhin von den tatsächlichen gelinkten Dienstzeitnachweisen ab.
- Den [Kandidaten für normalisierte Bettgitter-/Profil-Speicherung (#176)](https://github.com/Nibbels/Repetier-Firmware/pull/176) einschließlich Live-Z-Offset-Persistenz und der UART-, Bewegungs- und Heizungsdienstzeitprüfungen abschließen. Das neue Profilformat ist noch nicht integriert. Die [Entscheidung zur neuen Inbetriebnahme](https://github.com/Nibbels/Repetier-Firmware/pull/176#issuecomment-7491332008) schließt eine Altformat-Migration ausdrücklich aus.
- Die bestehenden [Cleanup-Aufgaben](coordination/CLEANUP_TASKS.md) abschließen, darunter die noch ausstehende [Heizungsabschaltkorrektur beim mechanischen Notstopp (#231)](https://github.com/Nibbels/Repetier-Firmware/pull/231) und die Unterscheidung zwischen Maschinen-Inaktivität und Host-Kommunikation. Einzeln qualifizierte Kandidaten sind nicht automatisch im kombinierten Image qualifiziert.
- Die [separate First-Layer-Forschung (Task0043)](coordination/tasks/Task0043.md) zu DMS-Beobachtung, adaptivem SenseOffset und Startline fortführen. Forschungsvorschläge sind keine integrierten Funktionen. Compilervergleich, finale IRQ-/Stack-/Sicherheitsprüfung aller Images und separate praktische Druckerabnahme stehen noch aus.

## Build und Prüfung

Die maßgeblichen [GitHub Actions Firmware-Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/workflows/firmware-check.yml) verwenden Arduino CLI 1.2.2, AVR Boards 1.8.6 und AVR-GCC 7.3.0. Alle vier Varianten nutzen die überprüfte Recovery-Linkerbelegung. Die [Anleitung für den nativen AVR-Build und CMake](docs/native-avr.md) beschreibt den alternativen Build mit derselben Recovery-Verifikation; die [native CI](.github/workflows/task0039-native.yml) prüft auch den exakten Canonical-/Native-Image-Paarvergleich. Ein gewöhnlicher Arduino-IDE-Link ohne Recovery-Skript ist kein unterstützter Qualifikationsbuild.

Die CI-Archive enthalten technische Nachweise (ELF, HEX, Map, Disassembly, Ressourcen- und Replay-Ergebnisse), keine freigegebenen Firmwarepakete. Standard-Firmwareartefakte sind sieben Tage verfügbar; ausgewählte Nachweise bleiben in [archive/ci-evidence](https://github.com/Nibbels/Repetier-Firmware/tree/archive/ci-evidence) dauerhaft erhalten. Exakte Quell- und Image-Identitäten, Annahmen und offene Prüfungen sind in den Taskdokumentationen hinterlegt. Grüne CI ist notwendig, aber keine ausreichende Freigabe.

## Dokumentation und Historie

- [G-Code-Implementierungsübersicht](docs/gcodes.md) (Entwicklungsreferenz; vollständige Befehlsreferenz steht noch aus)
- [Dokumentationsübersicht](docs/README.md)
- [Entwicklungsplan](docs/development-roadmap.md) und [Taskkoordination](coordination/TASKS.md)
- [Heizungssicherheit und Watchdog](docs/heater-safety.md)
- [Motion-Timing](docs/motion-timing.md) und [First-Layer-Control](docs/first-layer-control/README.md)
- [Boardanschlüsse und Umbauvarianten](docs/board-connectors.md)
- [Entwicklungsregeln](AGENTS.md)

Die [bisherige deutsche README](https://github.com/Nibbels/Repetier-Firmware/blob/4395454e328f780531624d73373a21aa2ff81b1f/README.de_DE.md) bewahrt die historischen Funktionsbeschreibungen, Mitwirkenden, Forenlinks und G-Code-Beispiele. Sie beschreiben frühere Firmwarestände und **dürfen nicht als Bedienungs- oder Upgrade-Anleitung für diesen Entwicklungsbranch verwendet werden**.

Das frühere Community-Mod-Wiki ist nicht mehr verfügbar. Seine historische URL bleibt in der Git-Historie erhalten. Vor der ersten Firmwarefreigabe wird in diesem Repository eine vollständige, eigenständige und am finalen Quellstand überprüfte G-Code-Referenz einschließlich RF-spezifischer Befehle, Parameter und Einschränkungen benötigt.

Historische Community-Quellen: [Upstream-Repository](https://github.com/RF1000/Repetier-Firmware), [Historie von community_development](https://github.com/Nibbels/Repetier-Firmware/tree/community_development).

Diese Übersicht wird bei wichtigen Integrationsmeilensteinen aktualisiert. Detaillierte Prüfergebnisse und Einschränkungen bleiben in den Taskdokumentationen erhalten.
