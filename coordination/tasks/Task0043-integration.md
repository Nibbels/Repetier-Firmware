# Task0043 – nächster Firmware-Integrationsschnitt

## Ziel und Abnahmefrage

Die Standardfunktion soll mit P7500 und dem eingestellten Offsetmaximum arbeiten, nur an der kleinsten tatsächlich ausgeführten geeigneten Druckhöhe lernen und veraltete Messungen/Offset-Inkremente zuverlässig verwerfen. Ein kompakter erster Firmwarekandidat darf die optionale automatische M3912-P-Erkennung später ergänzen.

Beobachtbare Abnahme: Nach 0,30 → 0,40 → 0,20 mm behält die höhere Bewegung S und pausiert Lernen; erst die tatsächliche niedrigere Segmentaktivierung setzt flüchtiges S zurück. P, verbrauchte Erkennung, Referenz, Mesh und manuelle 5-µm-Übernahme bleiben korrekt erhalten. CMP-Aus/Ein zwischen Vorbereitung und Commit kann kein altes Inkrement wieder gültig machen. Neues Lernen benötigt frische Konversionen nach tatsächlicher Z-Korrektur.

## Integrierter Ausgangspunkt und neuer Fortsetzungsbranch

Der gepflegte Quell-/Teststand ist über PR #189 bei `7b8ddb5144220c13cfeeff3155acb191a4aacbfc` integriert und einschließlich aller drei exakten Main-Push-Gates sowie Originalartefakte abgenommen. Die Konsolidierung, der begrenzte CMP-Nachweis und die Rohdaten-Disposition sind abgeschlossen. Nachfolgende Dokumentation führt zu Main `8f9ec4ea05ab70c2d0b0190c426a0bcbff27a28d`; alle tatsächlichen Build-/Testeingaben und Dateimodi bleiben gegenüber Main7b8 identisch. Die neue Firmwarefunktion ist noch nicht installiert.

Auf ausdrücklichen Owner-Wunsch wird Task0043 im nächsten Chat auf `task/Task0043-runtime-integration` fortgesetzt, neu von diesem Main angelegt. Der bisherige Branch war bei der Übergabe mit Main identisch; seine gesamte Arbeit bleibt erhalten. [Konkrete Übergabe und Branch-Disposition](Task0043-handover.md). Die abgeschlossene Quellqualifikation nicht erneut als offene Vorarbeit behandeln.

## Kleinster zusammenhängender erster Firmwarekandidat

1. **Auswahl und Einstellungen:** P7500 als gespeicherter Standard; ein gespeichertes P/S-Paar und flüchtiges P. Die vom Owner ausdrücklich festgelegte P-Untergrenze ist 500 Digits; keine öffentliche P0-/Aus-Stellung und kein Wrap auf 0. Der erinnerte Flex-Wert um 800 ist kein neues Materialpreset. AutoStart und M3909 samt Aktivierungstask vollständig entfernen. Live-Manipulation schreibt nicht automatisch EEPROM. Das Cap begrenzt neue Erhöhungen und darf bereits angewandtes S nicht absenken. Zulässige obere Endpunkte konsistent mit dem bestehenden gespeicherten P-Bereich und unabhängigem Druckschutz behandeln.
2. **Lebensdauer:** G28, Idle-Lücken und CMP-Unterbrechung erhalten die Auswahl. Regulärer Abschluss und tatsächlich angenommener Stop beginnen die nächste Auswahl. Vollständiger Settings-Load veröffentlicht eine neue Auswahl nur nach erfolgreichem finalem Abschluss. Physische Referenz-/Offsetbereinigung bleibt davon getrennt.
3. **Minimum und Reset:** vorhandene private Policy in den tatsächlichen Planner-/Segment-Owner übernehmen: Provenienz nach ablehnenden Preflights; Minimum erst bei Aktivierung; kurze Segmente verlieren keine Lower-Ereignisse. Im Step-Owner nur kleine Integer-/Ereignisarbeit und sofortiger Widerruf, Float-/ADC-/S-Arbeit im Vordergrund. Keine zusätzliche Layer-/Job-Heuristik.
4. **Frische Entscheidung und Z-Commit:** eindeutige frische DMS-Konversionen, ausgeführter positiver Depositionskontext, zusammenhängende gültige Beobachtung und tatsächliche Z-Settlement-Bedingung. CMP-/Referenz-/Pause-/Stop-/Settings-/Tool-/Temperaturänderung widerruft auch vorbereitete Inkremente dauerhaft bis zu deren Verwerfung. Bestehende unabhängige Druck-/Heizungs-/Bewegungsschutzpfade behalten ihre Bedingungen und Latenz.

P7500/AutoStart-Entfernung allein vorab zu aktivieren wäre kein geschlossener Schnitt: der heutige Service verwendet noch die Fade-Grenze statt der Owner-Minimumregel. Die vier Bereiche oben gehören deshalb in denselben qualifizierten Featurekandidaten; kleine Zwischencommits bleiben möglich.

## Verantwortungsbereiche und vorhandene Replays

| Bereich | Tatsächliche Produktionsflächen | Vorhandene Prüfung wiederverwenden |
| --- | --- | --- |
| Auswahl, EEPROM, Bedienung | `SenseOffsetControl.h`, `EepromZoneLive.cpp`, `EepromZoneRuntime.cpp`, `EepromZoneDefaults.h`, Feld-/Validierungsdefinitionen, `UiSettings.cpp`, `UiActions.cpp`, `UiFormatting.cpp`, Menü/Strings | `task0043-standard-selection`, `sense-limits`, `selection-epoch`, `load-selection`, `preset-writers` |
| M3909-Retirement | `GCodeMotion.cpp`, `GCodeCommands.cpp/.h`, `QueueTask.h`, `StepExecutor.cpp`, exklusive Printer-/Meldungsreste | `task0043-m3909-retirement`, bestehender Dispatch-/Inaktivitätsvertrag |
| Job/Homing/CMP | `Printer.cpp/.h`, `PrintJob.cpp/.h`, `Homing.cpp`, tatsächlicher Settings-Load | `job-boundary`, `cmp-selection`, `cmp-full-home`, `cmp-homeaxis`, `cmp-presentation`, `first-model-home` |
| Minimum, Reset, Commit | `Motion.cpp/.h`, `StepExecutor.cpp`, bestehender Layer-/Z-Owner, `PressureFeatures.cpp`, `ZOffset.h`, `ZMotion.h`, `BedMesh.cpp` | `first-model`, `minimum-reset`, `commit-fence`, `z-settle`, neuer CMP-Fall in `motion-context` |
| Messlieferung und Kontext | `StrainGauge.cpp/.h`, tatsächliche Service-Aufrufer sowie betroffene Tool-/Thermal-/Pause-Owner | `adc-events`, `adc-delivery`, `adc-commit`, `fresh-window`, `motion-context`, `thermal-window`, `pause-thermal-fence`, `positive-demand` |

Die Replays sollen nach Integration den installierten Code prüfen. Alte private Overlays gezielt migrieren, ohne gegensätzliche historische Varianten als zusätzliche Laufzeitimplementierungen mitzunehmen. Motion/Printer/Homing/Thermal gemeinsam mit 0032/0039 serialisieren; vor Menüänderungen aktuelle Zuständigkeit erneut prüfen. Menü-PR #256 ist integriert; bei Übergabe war keine PR offen. Das hebt die gemeinsame Produktionszuständigkeit nicht auf. Keine parallelen Änderungen desselben Owners.

## Festgelegte P-Untergrenze und konkrete Migration

Owner-Entscheidung 11.12.: **500 Digits Minimum, 7500 Standard, keine Abschaltstellung.** Das Einstellungsmenü verwendet bereits 500 als Untergrenze; Live-Tasten mit 0/Wrap, ungeprüfte Controller-Writer und EEPROM-Validierung ab 0 sind noch umzustellen. Ein gemeinsamer P-Domain-Vertrag am bestehenden Auswahl-Owner genügt; keine neue Controller-Abstraktion. Die spätere optionale Prime-Übernahme muss dieselbe Domäne einhalten.

Öffentliche P-Eingaben getrennt von historischen internen Nullschreibungen behandeln: `homeZAxis()` und `serviceSenseOffset()/disable()` dürfen nicht pauschal auf P500 umgebogen werden. Nach dem gewählten Lebensdauervertrag erhalten sie die Auswahl und bereinigen am tatsächlichen Kontext-Owner Messfenster, alte Commit-Berechtigung und gegebenenfalls flüchtiges S. Positive Auswahl hebt keine CMP-/Homing-/Pause-/Temperatur-/Bewegungssperre auf. Factory-Datensatz und Load-Validierung im selben Schnitt umstellen; Werte unter 500 durch den bestehenden ungültigen Settings-/Recovery-Vertrag behandeln, ohne eine neue Altmigration einzuführen.

Vorhandene `standard-selection`, `sense-limits`, `selection-epoch` und `load-selection` sowie die gemeinsamen EEPROM-/Pause-SenseOffset-Replays gezielt migrieren: öffentliche Werte 0/1/499 abweisen, 500 annehmen, Abwärtstaste bei 500 sättigen, Factory P7500 zulässig. Homing/CMP- und Job-Boundary-Replays erhalten die Trennung von P und Anwendungsberechtigung. Historische private Null-/Wrap-Vergleiche sind noch kein Nachweis dieser neuen Runtime-Regel.

## Qualifikation des echten Featurekandidaten

- Alle vier AVR-Bilder, Native/CMake/Pair und aktive Supplemental-Prüfungen auf der tatsächlichen Kandidaten-/Merge-SHA; anschließend exakte Main-Push-Prüfungen.
- Tatsächlichen Flash-/SRAM-Preis und beide Recovery-Margen vergleichen. Bisherige Task0043-Ressourcenwerte betreffen unveränderte Main-Firmware.
- Neue Segment-/DMS-/Widerrufsarbeit, atomare Veröffentlichungen und durchgehende Interruptsperren am gelinkten Kandidaten begrenzen; vorhandene IRQ/Service/Timer1-/Heizungs-/UART-Nachweise um genau die geänderten Lastfälle ergänzen. Keine alte Bildzeit als neuen Featurepreis ausgeben.
- Unabhängige Negativkontrollen für frühes Planner-Reset, ausgelassene kurze Aktivierung, CMP-Off/On-ABA, G28-Rearm, Abschluss/Stop mit altem Frame/FIFO, fallendes Cap und verlorene manuelle Übernahme erhalten.

Historische bevorzugte Reihenfolgen oder unverbundene Forschungsfragen dürfen die sinnvolle frühe Entwicklungsintegration nicht pauschal blockieren. Zu schließen sind die tatsächlichen neuen Funktions-/Ressourcen-/Timingrisiken; bestehende globale Task0032/0036-Verpflichtungen bleiben explizit offen und werden nicht als bereits erledigt behauptet.

## Bewusst spätere Arbeit

Optionale erfolgreiche einmalige M3912-P-Erkennung mit Messkurve; DMS-Historienverkleinerung; räumliche Modelle und weitere Regelungsforschung. Bis zur Erkennungsintegration verwendet die bestehende dynamische Startlinie die bisherige Kraftbremse und verstellt P nicht automatisch. Die vorhandene DMS-Historie bleibt zunächst bestehen. Physische Druckqualität/Hardwareversuche und finale globale Task0036-Abnahme bleiben getrennte spätere Schritte.

## Owner-Klarstellung zur CMP-Grenzfallprüfung

Während eines normalen fortlaufenden Drucks bleibt die Bettkompensation aktiv. Der gezielte Aus/Ein-Test ist ein künstlich eingesetzter Widerrufsfall, kein beobachteter normaler Druckpfad und keine neue Bedienmöglichkeit. Abschalten an Abschluss/Objektausgabe, Homing, Scan- oder Referenzgrenzen bleibt davon getrennt. Dies begründet keine zusätzliche allgemeine Forschungsrunde vor der Firmwareintegration. Im ersten Firmwarekandidaten wird kein ungenutzter automatischer Erkennungszustand nur für den späteren M3912-Schritt eingebaut.

## Aktuelle Quellbasis nach Menüübernahme

Die Menü-PR #256 ist bei `dfbbf043afd114c5b9c88536eb66478917d84236` regulär in Main integriert; alle ihre Produktions-/Shared-Test-/Tool-Postimages werden unverändert übernommen. Die sechs nötigen Task0043-Testanpassungen sind lokal und unabhängig geprüft. Die frische kombinierte Qualifikation #2794/#1230/#1750 samt vollständiger Originalabnahme ist bestanden. Der Quellcheckpoint ist über PR #189 bei `7b8ddb5144220c13cfeeff3155acb191a4aacbfc` integriert; die exakten Main-Push-Gates #2795/#1231/#1751 sind ebenfalls vollständig einschließlich Originalartefakten abgenommen. Die Fortsetzung beginnt vom integrierten Head; offen ist die tatsächliche neue Firmwarefunktion samt ihren eigenen Ressourcen-/Laufzeitnachweisen. Die neue Menüoberfläche entfernt AutoStart; sie installiert die Standard-SenseOffset-Laufzeit noch nicht.
