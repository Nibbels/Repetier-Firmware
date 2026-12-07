[<img src="us.png" height="30">](README.md)
[<img src="de.png" height="30">](README.de_DE.md)

# RFx000 Community Mod — experimentelle Firmware-Überarbeitung

> [!CAUTION]
> **ENTWICKLUNGSBRANCH — NICHT FLASHEN UND NICHT AM DRUCKER AUSPROBIEREN!**
>
> `ai-firmware-review` ist ein laufendes, KI-gestütztes Entwicklungs- und Refactoringprojekt, **keine Firmwarefreigabe und auch keine öffentliche Testversion**. Erfolgreiche Builds und grüne automatisierte Tests sind keine Freigabe zur Installation oder zum Betrieb. Die praktischen Druckertests und die physische Sicherheitsqualifikation stehen noch aus. Fehlerhafte Firmware kann unkontrollierte Bewegungen, Überhitzung, Brand oder Geräteschäden verursachen.
>
> Das interne EEPROM-Format wurde geändert. Bestehende Einstellungen werden nicht automatisch in das neue Format übernommen. Dieser Stand ist kein gewöhnliches Firmwareupdate. Die erzeugten CI-Artefakte sind keine Firmwaredownloads zur Installation.

Dieses Projekt entwickelt die inoffizielle RF1000/RF2000-Community-Mod auf Basis der Repetier-Firmware und der Arbeiten von mhier, Nibbels, Wessix, StarTony und weiteren Mitwirkenden weiter. Der ursprüngliche Hersteller unterstützt diese Modifikation nicht.

Zielhardware ist der ATmega2560 im RF1000, RF2000 und RF2000v2 einschließlich der RF2000-X44-Umbauvariante. Druckaufträge werden über USB übertragen. Ziel der Überarbeitung ist es, die nützlichen druckerspezifischen Funktionen zu erhalten und die Firmware gleichzeitig einfacher, deterministischer, ressourcenschonender und besser überprüfbar zu machen.

## Entwicklungsstand

**Aktualisiert: 29.11.2026.** Diese Übersicht wird laufend gepflegt. Sie ist kein Release-Changelog und unterscheidet bereits integrierte Änderungen von Arbeiten in separaten Pull Requests.

### Bereits integriert

| Bereich | Änderungen und angestrebter Nutzen |
|---|---|
| Firmwarearchitektur | Historisch große Module in klar abgegrenzte Zuständigkeiten für Bewegung, Temperaturregelung, Einstellungen, G-Code-Eingang, Display, Bettgitter, Sensoren und boardspezifische Hardware aufgeteilt. Weniger doppelte Zustände und besser überprüfbare Verantwortlichkeiten. |
| Heizungs- und Watchdog-Sicherheit | Zeitlich begrenzte Heizfreigaben, Überwachung des thermischen Programmfortschritts, terminale Fehlerzustände, begrenzte Abschaltreaktion sowie Watchdog- und Recovery-Verhalten. Fehlerursachen besser vom Normalbetrieb getrennt. |
| Einstellungen und Persistenz | Neues zoniertes internes EEPROM-Format mit Integritätsprüfungen und Wertevalidierung. Host-Schreibzugriffe auf unterstützte typisierte Einstellfelder begrenzt. Altes Rohdatenformat entfernt, persistentes Fehler-/Ereignisprotokoll ergänzt. |
| AVR-Ressourcen | Kompaktere Bewegungsdaten, geeignete unveränderliche Daten im Flash statt SRAM, weniger redundante Zustände und temporäre Objekte, Vermeidung unnötiger dynamischer Speicherallokation sowie optimierte Rechen- und Registerzugriffe. |
| Druckkern und Kommunikation | Vorarbeiten an eindeutiger Motion-/Queue-Zuständigkeit, Z-Positionsbuchhaltung, überwachten Bewegungen, Treiberzugriffen und begrenzter serieller Verarbeitung. Die weitergehende Echtzeitoptimierung läuft noch. |
| Bedienung und Kalibrierung | Vierzeilige LCD-Darstellung für RF1000 (16×4) und RF2000-Familie (20×4), vereinfachte Menüs, Vorheizprofile, Temperatursensoren und Einstellungsverwaltung sowie PID-/Autotune-Bereinigung. |
| Funktionsbereinigung | SD-Druck, Fräsen, nicht mehr benötigte optionale Funktionen, Betriebszeit-/Verbrauchszähler und die alte M3029-Fernbedienung entfernt. USB-Druck, lokale Bedienung und unterstützte Boardausgänge bleiben erhalten. |
| Build und Prüfung | Reproduzierbare AVR-Builds für vier Varianten, Recovery-Linkerbelegung, funktionale Host-Replays, Analyse des gelinkten Maschinencodes, Ressourcen-/Stack-Inventare und Fehler-Injektionstests. Veraltete Visual-Micro- und Doxygen-Integration entfernt. |

Die besonderen Funktionen der Community-Mod bleiben wichtig: SenseOffset, DMS-basierte Z-/Flow-Kompensation, Bettgitter und Z-Offset-Scan, ECMP, Advance, WobbleFix, adaptive Startline und die etablierten lokalen Bedienabläufe sollen erhalten bleiben. Physische Microsteps, Druckergeometrie und Gitterauflösung werden nicht für Performancegewinne reduziert.

### Ausgewählte nachgewiesene Ergebnisse

Die integrierte [Heizungssicherheitsarbeit (Task0034)](coordination/tasks/Task0034.md) hat ihre abgegrenzte Software-Integrationsprüfung in [PR #102](https://github.com/Nibbels/Repetier-Firmware/pull/102) bestanden. Die Nachweise für die vier konkreten Images aus [CI #1327](https://github.com/Nibbels/Repetier-Firmware/actions/runs/46185453819) enthalten unter anderem:

| Variante | Statischer SRAM | Verbleibender SRAM nach analysiertem Vordergrund-/Interrupt-Stack | Ablauf der Heizfreigabe (Compare) bis alle Heiz-GPIO LOW |
|---|---:|---:|---:|
| RF1000 | 5973 B | 516 B | 1,407 ms |
| RF2000 | 5941 B | 588 B | 1,458 ms |
| RF2000v2 | 6059 B | 470 B | 1,458 ms |
| RF2000-X44 | 5952 B | 581 B | 1,421 ms |

Dies sind analytische Softwaregrenzen für die überprüften Images unter den dokumentierten Takt-, Ausführungs-, Speicher-, Peripherie- und Hardwarevoraussetzungen, **keine gemessenen Abschaltzeiten der physischen Heizleistung**. Die Reaktionszeit nach Ablauf der Heizfreigabe ist nicht mit der Zeit ab Ausbleiben des thermischen Fortschritts gleichzusetzen: Für Letztere gilt unter den überprüften Voraussetzungen eine separate konservative Grenze von rund 401,46 ms ab der letzten Fortschrittserneuerung. Defekte Leistungsstufen, falsche Verdrahtung oder beliebige Hardwarefehler sind nicht abgedeckt. Die verbleibende SRAM-Reserve ist keine uneingeschränkt verfügbare Allokationsmenge. Weitere Änderungen am ausführbaren Code erfordern neue Nachweise.

### In Arbeit

[Task0032 und Task0039 laufen gemeinsam in PR #117](https://github.com/Nibbels/Repetier-Firmware/pull/117) und umfassen Druckkern, Kommunikation und native AVR-Integration. Der [Task-Checkpoint](coordination/tasks/Task0032.md) hält Nachweise und offene Punkte fest. Die [Aufgabenkoordination](coordination/TASKS.md#task-index) zeigt die nächsten Schritte für Toolchain, Bedienhinweise und Abschlussprüfung. Praktische Hardwareabnahme und ausdrückliche Firmwarefreigabe bleiben eigenständige Voraussetzungen.

## Build und Prüfung

Die maßgeblichen [GitHub Actions Firmware-Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/workflows/firmware-check.yml) verwenden derzeit Arduino CLI 1.2.2, AVR Boards 1.8.6 und AVR-GCC 7.3.0. Alle vier Varianten werden mit der überprüften Recovery-Linkerbelegung gebaut. Der Arduino-Sketch bleibt verfügbar. Die [Anleitung für den nativen Build und CMake](docs/native-avr.md) beschreibt den geprüften alternativen Build mit derselben Recovery-Verifikation. Ein gewöhnlicher Arduino-IDE-Link ohne Recovery-Skript ist jedoch kein unterstützter Qualifikationsbuild.

Die CI-Archive enthalten technische Nachweise (ELF, HEX, Map, Disassembly, Ressourcen- und Replay-Ergebnisse), keine freigegebenen Firmwarepakete. Artefakte sind sieben Tage verfügbar. Quellstand und exakte Image-Prüfsummen sind in den jeweiligen Taskdokumentationen hinterlegt. Grüne CI ist notwendig, aber keine ausreichende Freigabe.

## Dokumentation und Historie

- [Dokumentationsübersicht](docs/README.md)
- [Entwicklungsplan](docs/development-roadmap.md) und [Taskkoordination](coordination/TASKS.md)
- [Heizungssicherheit und Watchdog](docs/heater-safety.md)
- [Motion-Timing](docs/motion-timing.md) und [First-Layer-Control](docs/first-layer-control/README.md)
- [Boardanschlüsse und Umbauvarianten](docs/board-connectors.md)
- [Entwicklungsregeln](AGENTS.md)

Die [bisherige deutsche README](https://github.com/Nibbels/Repetier-Firmware/blob/4395454e328f780531624d73373a21aa2ff81b1f/README.de_DE.md) bewahrt die historischen Funktionsbeschreibungen, Mitwirkenden, Forenlinks und G-Code-Beispiele. Sie beschreiben frühere Firmwarestände und **dürfen nicht als Bedienungs- oder Upgrade-Anleitung für diesen Entwicklungsbranch verwendet werden**.

Historische Community-Informationen: [Community-Mod-Wiki](http://www.rf1000.de/wiki/index.php/Kategorie:CommunityMod_Firmware), [Upstream-Repository](https://github.com/RF1000/Repetier-Firmware), [Historie von community_development](https://github.com/Nibbels/Repetier-Firmware/tree/community_development).

Diese Übersicht wird bei wichtigen Integrationsmeilensteinen aktualisiert. Detaillierte Prüfergebnisse und Einschränkungen bleiben in den Taskdokumentationen erhalten.
