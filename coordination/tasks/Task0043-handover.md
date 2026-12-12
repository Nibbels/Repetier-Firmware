# Task0043 — historische Übergabe vom 11. Dezember 2026

Historischer Stand: 11.12.2026. Die damaligen offenen Implementierungsaussagen sind durch den qualifizierten Runtime-Stand und die Main-Integration aus PR#259 überholt. Aktuelle Entscheidungen und Fortsetzung stehen in [Task0043.md](Task0043.md), der Abschlussumfang in [Task0043-integration.md](Task0043-integration.md). Seit dem Owner-Auftrag vom12.12. ist automatische M3912-Kraftreferenz/P-Erkennung vollständig an [Task0045](Task0045.md) ausgelagert und kein 0043-Abschlussgate.

## Auftrag und gesicherte Branch-Übernahme

- Weiterarbeiten als **Task0043** auf **`task/Task0043-runtime-integration`**. Der Owner hat den neuen Branch und die anschließende Stilllegung des bisherigen ausdrücklich angefordert.
- Ausgangspunkt ist Main **`8f9ec4ea05ab70c2d0b0190c426a0bcbff27a28d`**. `task/Task0043-first-state` stand bei der Live-Prüfung auf exakt derselben SHA, mit null vor- oder nachlaufenden Commits und ohne Dateidifferenz. Der neue Branch enthält daher die gesamte bisherige Arbeit und deren integrierte Historie.
- Dieser Übergabecommit ändert nur diese Datei, den eigenen Task-Einstieg und den eigenen Integrationsplan. Produktionscode, Tests, Tools und CI bleiben unverändert. Main und der alte Branch werden dafür nicht verschoben; der alte Branch wird hier nicht gelöscht.
- Unmittelbar vor späterer Löschung den tatsächlichen alten Head und seine vollständige Erhaltung erneut prüfen. Keine alte Forschungs-/Archiv-Historie zurückmergen. Die benötigten aktuellen Quellen und Assertions sind bereits in Main.

## Fertig und noch offen

**Fertig:** PR #189 integriert den gepflegten Forschungs-/Quell-/Teststand. Tatsächlich gebauter und vollständig abgenommener Main ist **`7b8ddb5144220c13cfeeff3155acb191a4aacbfc`**. Canonical [#2795](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799119987), Native/CMake/Pair [#1231](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120047) und Supplemental [#1751](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48799120085) sind im ersten Versuch grün; vollständige Originalabnahme und alle **53 Task0043-Ausgaben** bestanden. [Exakte Identitäten und Belege](../../docs/first-layer-control/research/checkpoint-integration.md). PRs #257/#258 schließen nur die Dokumentation ab.

**Offen:** Die neue SenseOffset-Laufzeit ist noch **nicht** in der Firmware installiert. Der vorhandene Nachweis verwendet private Source-Replays/Overlays; die bisherigen gelinkten Ressourcen-/Zeitwerte betreffen die unveränderte Main-Firmware. Der erste echte Funktionskandidat braucht seine eigene Qualifikation. Die abgeschlossene Quellintegration hat keinen verbleibenden CI-Blocker.

## Verbindliche Owner-Entscheidungen

| Thema | Geltender Vertrag |
| --- | --- |
| Kraftgrenze P | **500 Digits Minimum**, **7500 Standard**; keine öffentliche 0-/Aus-Stellung und kein Wrap auf 0. Der erinnerte Flexwert um 800 ist kein zusätzliches Materialpreset. |
| Bedienung / Speicherung | Gespeichertes P/S-Paar und flüchtiges P; Live-Änderungen schreiben nicht automatisch EEPROM. AutoStart-/M3909-/Aktivierungstask-Reste vollständig ablösen. |
| Offset S | Factory-Maximum weiterhin **180 µm**; Cap begrenzt neue Erhöhungen, senkt bereits angewandtes S nicht nachträglich ab. Kalibrierung, manuelles Z, Mesh und manuelle 5-µm-Übernahme erhalten. |
| Druckhöhe | Minimum der geeigneten **tatsächlich ausgeführten** gewöhnlichen positiven XY/E-Druckbewegungen. Gleich: Lernen bei sonst gültigen Bedingungen. Höher: Lernen pausiert, S bleibt. Erst niedrigere tatsächliche Aktivierung: flüchtiges S und alte Mess-/Commit-Berechtigung zurücksetzen. Kein Reset durch Planner-Vorauslesen. |
| Auswahllebensdauer | G28, Idle-Lücken und CMP-/Referenzunterbrechungen erhalten P und die verbrauchte optionale Erkennung. Angenommener Stop bzw. regulärer Abschluss beginnt die nächste Auswahl. Vollständiger erfolgreicher Settings-Load hat seine eigene Grenze. |
| Startlinie / spätere Erkennung | Dynamische M3912-Startlinie aus gewöhnlichem Höhenlernen ausschließen. Folgen gleich hoher/niedriger manueller Purge-Linien sind akzeptiert, ohne neue Erkennungsheuristik. Optionale einmalige automatische P-Erkennung darf nach dem kohärenten Standardcontroller folgen; keine ungenutzten Erkennungszustände vorsorglich einbauen. |

Normaler fortlaufender Druck behält die Bettkompensation. Der bereits geprüfte CMP-Aus/Ein-Fall ist eine künstliche Unterbrechung zwischen Vorbereitung und Commit, um den Widerruf alter Berechtigung zu prüfen; kein beobachteter normaler Druckpfad und keine neue Bedienmöglichkeit. Keine zusätzliche allgemeine Forschungsschleife daraus machen.

Historische interne P0-Schreibungen beim Homing oder bei CMP-Verlust nicht blind auf 500 klemmen: Auswahl erhalten und die passende physische/messtechnische Berechtigung bereinigen. Ein positives P erteilt keine Erlaubnis während unzulässigen Kontexts.

## Erster Arbeitsschritt und Abnahme

**Konkrete Frage:** Erfüllt ein zusammenhängender installierter Standardcontroller die positive P-Domäne, Auswahllebensdauer, ausgeführte Minimumregel und frische/sichere Z-Übernahme gemeinsam?

1. Live Main, neuen/alten Branch, offene PRs und Task0032-Einstieg prüfen. Bei dieser Übergabe war keine PR offen; **0032/0039 bleibt dennoch alleiniger Produktionsintegrator**. Gemeinsame Motion-/Printer-/Homing-/Thermal-/EEPROM-/UI-Flächen vor Schreibarbeit serialisieren. Der neue Branch ist der Nachfolger des bisherigen 0043-Branches, kein weiterer paralleler Worker.
2. Den [viergliedrigen Integrationsplan](Task0043-integration.md) umsetzen: Auswahl/Einstellungen, Lebensdauer, tatsächlich aktiviertes Minimum/Reset, frische DMS-Konversionen und Z-Commit. Bestehende Replays gezielt auf installierten Code migrieren. P7500 allein zu aktivieren würde die noch alte Fade-basierte Regel nicht ersetzen.
3. Beobachtbar nachweisen: öffentliche 0/1/499 werden abgewiesen, 500 angenommen; Abwärtstaste sättigt bei 500. Bei **0,30 → 0,40 → 0,20 mm** bleibt S auf der höheren Bewegung erhalten; erst die niedrigere Ausführung setzt flüchtiges S zurück. Kein verlorenes kurzes Lower-Ereignis, keine Wiederverwendung alter DMS-/Commit-Berechtigung, neue Entscheidung erst nach tatsächlichem Z-Settlement. P, Mesh/Referenz und manuelle Übernahme bleiben korrekt.
4. Kleine nachvollziehbare Commits auf diesem Branch sichern. Den tatsächlichen Kandidaten und später exakten Main-Push gemäß CI-Vertrag qualifizieren: vier AVR-Bilder, Ressourcen und beide Recovery-Margen, Native/CMake/Pair, Supplemental sowie geänderte gelinkte Zeit-/IRQ-/Servicekosten. Alte unveränderte Bilder sind kein Nachweis des neuen Featurepreises.

Zuerst vorhandene Tests nutzen; nur konkrete Lücken ergänzen. Unabhängige Schutzpfade und DMS-Historie vorerst erhalten. Optionale P-Erkennung, räumliche Modelle und Historienverkleinerung sind spätere Schritte. Hardwareversuche, Flashen und Release bleiben gesondert.

## Einstieg und Arbeitsregeln

Im neuen Chat zuerst [AGENTS.md](../../AGENTS.md), [TASKS.md](../TASKS.md), den kurzen [eigenen Einstieg](Task0043.md) und den [Integrationsplan](Task0043-integration.md) lesen. Vor Produktionsänderungen zusätzlich [First-layer-Mechanismen](../../docs/first-layer-control/README.md), [Z-Offset](../../docs/z-offset/README.md) und die betroffenen Abschnitte der [Modulreferenz](../../docs/firmware-worker-reference.md). Aktuelle Branch-/PR-Daten gehen historischen Statuslisten vor.

Nur eigene Task-/Nachweisdateien aktualisieren; gemeinsame Indizes und fremde Taskakten nicht nebenbei ändern. CI über vorhandene GitHub Actions, keine zusätzlichen Rohartefakte in Git. Diese reine Prosaübergabe benötigt gemäß Pfadvertrag keine Firmware-CI und behauptet kein neues gebautes Image. Die minimale Kraftgrenze ist entschieden; dafür keine erneute Rückfrage.
