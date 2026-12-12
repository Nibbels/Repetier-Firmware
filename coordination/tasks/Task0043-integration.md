# Task0043 – nächster Firmware-Integrationsschnitt

## Aktuelle Kandidatenqualifikation — Reparatur und Main-Komposition, 12. Dezember 2026

Der vollständige Standardcontroller ist auf `task/Task0043-runtime-integration` in Draft #259 installiert; Main enthält ihn noch nicht. Die beiden konkreten Canonical-Blocker des ursprünglichen Runtime-Merges `15f08f5da181864da6f5ea64f5ff6c83b3bdef12` sind als Prüfwerkzeugkorrekturen fertig: strenger ExtrusionOutput-Quellenpin mit gezielten Negativmutationen sowie ein fester, real ACK-finanzierter UART-Verlauf, der auch während des Mesh-Speicherns tatsächlich empfängt. Beide Reparaturen bestehen auf allen vier ursprünglichen #2815-ELFs. [Exakte Diagnose und Abnahmegrenze](../../docs/first-layer-control/research/qualification-repair-20261212.md). Der alte Canonical-Lauf #2815 bleibt fehlgeschlagen; Native/CMake/Pair #1251 und Supplemental #1771 waren erfolgreich.

Inzwischen hat Main `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d` CU070 PR260/261, die Transportbereinigung und den thermischen Gleichziel-Fix integriert. Die bisherige PR259-Komposition war dadurch konfliktbehaftet. Die aktuelle Zusammenführung erfolgt ausschließlich im vorhandenen Task0043-Branch und erhält beide Verträge: schmale EEPROM-Speicherpfade, X45 und bereinigte Transport-/Completion-Owner aus Main sowie positive Auswahl, tatsächliches Minimum, frische Messautorität und bewachte Veröffentlichung aus0043. Die neue gemeinsame Bildqualifikation und Originalabnahme sind noch erforderlich; frühere Ressourcen-/Timingwerte werden nicht auf diese neuen Bilder übertragen. Task0044 Lookahead bleibt getrennt.

Der Owner hat den Nachfolgechat am12. Dezember mit Task0043 und dem Altcode-/Flashabgleich beauftragt. Unveröffentlichte Dokumentation ist gesichert; der alte1148-Byte-Regler ist bereits entfernt. [Übernahme und Flashaudit](../../docs/first-layer-control/research/flash-retirement-audit-20261212.md) beschreibt den bisherigen Nettozuwachs und die knappe Reserve vor CU070. **Digit CMP bleibt gemäß ausdrücklicher jüngster Entscheidung eingebaut**; der [dokumentierte Ausbau](../../docs/z-offset/digit-cmp-flash-reserve.md) ist nur eine mögliche spätere Flashreserve. Factory-Off bleibt eine getrennte offene Pflicht und ist durch diese Prüfreparatur nicht umgesetzt.

Die ausdrückliche frühere Freigabe „ja, mach das“ und die erneute Aufforderung weiterzuarbeiten umfassen Veröffentlichung, notwendige Korrekturen und vollständige Qualifikation auf diesem Branch. Produktionsmerge bleibt bei0032/0039. Der [Taskeinstieg](Task0043.md) ist maßgeblich; die folgenden älteren Vorbereitungsstände behalten ihren historischen Kontext. Für die aktuelle Komposition alle drei vollständigen Workflows am tatsächlichen PR-Merge nachweisen und ihre Originale prüfen. Hardware, Flash und Release bleiben getrennt.

## Ziel und Abnahmefrage

Die Standardfunktion soll mit P7500 und dem eingestellten Offsetmaximum arbeiten, nur an der kleinsten tatsächlich ausgeführten geeigneten Druckhöhe lernen und veraltete Messungen/Offset-Inkremente zuverlässig verwerfen. Ein kompakter erster Firmwarekandidat darf die optionale automatische M3912-P-Erkennung später ergänzen.

Beobachtbare Abnahme: Nach 0,30 → 0,40 → 0,20 mm behält die höhere Bewegung S und pausiert Lernen; erst die tatsächliche niedrigere Segmentaktivierung setzt flüchtiges S zurück. P, verbrauchte Erkennung, Referenz, Mesh und manuelle 5-µm-Übernahme bleiben korrekt erhalten. CMP-Aus/Ein zwischen Vorbereitung und Commit kann kein altes Inkrement wieder gültig machen. Neues Lernen benötigt frische Konversionen nach tatsächlicher Z-Korrektur.

## Historischer integrierter Ausgangspunkt und Fortsetzungsbranch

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
| Minimum, Reset, Commit | `Motion.cpp/.h`, `StepExecutor.cpp`, bestehender Layer-/Z-Owner, `PressureFeatures.cpp`, `ZOffset.h`, `ZMotion.h`, `BedMesh.cpp` | `first-model`, `minimum-reset`, actual `fresh-runtime`/`adc-commit`, `z-settle`, CMP-Fall in `motion-context` |
| Messlieferung und Kontext | `StrainGauge.cpp/.h`, tatsächliche Service-Aufrufer sowie betroffene Tool-/Thermal-/Pause-Owner | `adc-events`, `adc-delivery`, `adc-commit`, `fresh-window`, `motion-context`, `thermal-window`, `pause-thermal-fence`, `positive-demand` |

Die Replays sollen nach Integration den installierten Code prüfen. Alte private Overlays gezielt migrieren, ohne gegensätzliche historische Varianten als zusätzliche Laufzeitimplementierungen mitzunehmen. Motion/Printer/Homing/Thermal gemeinsam mit 0032/0039 serialisieren; vor Menüänderungen aktuelle Zuständigkeit erneut prüfen. Menü-PR #256 ist integriert; bei Übergabe war keine PR offen. Das hebt die gemeinsame Produktionszuständigkeit nicht auf. Keine parallelen Änderungen desselben Owners.

## Festgelegte P-Untergrenze und konkrete Migration

Owner-Entscheidung 11.12.: **500 Digits Minimum, 7500 Standard, keine Abschaltstellung.** Der veröffentlichte Kandidat verwendet diese Domäne gemeinsam für Live-Tasten, gespeicherte Einstellungen und Load-Validierung. Frühere0/Wrap-Pfade sind entfernt. Der folgende Migrationsvertrag beschreibt die im kohärenten Schnitt umgesetzte Trennung; offen bleibt die vollständige aktuelle Bildqualifikation. Die spätere optionale Prime-Übernahme muss dieselbe Domäne einhalten.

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

## CU070 disposition — 2026-12-11

The owner delegated these findings with an explicit retention option. [Exact incoming handover](https://github.com/Nibbels/Repetier-Firmware/blob/84a0e997ce59f29773cb4f8776daf4c1b83a60d2/coordination/tasks/Task0043-cu070-audit-handover.md). This is an ownership/disposition update, not an additional feature acceptance gate. CU070 does not delete these groups in parallel; the shared 0032 write boundary still applies.

| Finding | Task0043 decision and concrete reason |
| --- | --- |
| TS-03, duplicate DMS zero getter | Remove `zeroOffset()` and keep the already productive `effectiveZeroOffset()`. The former has no firmware caller since Digit Homing became unconditional. Four-file cleanup prepared and existing pause, actual homeAxis and epoch-reopen regressions pass; now published inside the owner-released DMS slice fd29833a, qualified on exact merge a988c0d3 with all three workflows and original acceptance. Independent zero/read-count/homing/failure values remain; only duplicate alias equalities are collapsed. Combine with the actual DMS source cutover. |
| TS-02, scan stability output | No planned standard-SenseOffset consumer needs the exported mean or `HeatBedScan::baselineDigits_`; the new observer uses actual ADC events. Eligible for a small later scan-owner cleanup, not a prerequisite for this feature. Preserve the local mean before `resetStability()` changes the union lifetime, the idle-pressure gate, freshness/timeout/abort/overload and independent scan assertions. |
| M5, fixed Z home direction | Fold into the actual Homing/lifecycle cutover if it simplifies the same diff. Only real caller uses Z and the result is always -1. Preserve the complete search/release/recontact/reference-publication sequence. Do not create a separate qualification wave merely for the constant helper. |
| Drift slope diagnostic | **Retain:** independent pressure-analysis assertions observe the saturated diagnostic separately from the unrounded live stability gate. No new runtime consumer is invented and no diagnostic/history removal is needed by the standard controller. |
| ProbeTrace::Fit extra result fields | **Retain:** numerical and dynamic scan tests plus `scan-beta-linked-fit.py` use these fields and the actual linked 22-byte result layout. These are current qualification consumers. Any later result compression must migrate that proof explicitly. |
| ActiveMove::source | **Retain:** independent owner-choice assertions distinguish direct from queued motion. The productive axis snapshot remains necessary for Z pressure-stop decisions; neither the whole ActiveMove interface nor the pressure guard is obsolete. The standard controller requires the more precise actual executed-minimum/deposition context, not a new use invented for this field. |

Old Z/coordinate/panel convenience APIs, packing, START_FIXED and queue ETA are assigned to 0032 by the matching handover. Supply our real fixture/segment dependencies there; do not implement a competing removal. Prepared P500/P7500/panel and minimum APIs remain intentional. No measured Flash/SRAM/timing gain is claimed from an inline-alias deletion.

Local preparation details and exact finite test results are in [runtime preparation](../../docs/first-layer-control/research/runtime-preparation.md). That earlier separation ended with the published coherent runtime; the current candidate installs selection, minimum/reset, fresh measurement and physical commit together. Its current qualification state is recorded at the top.

### Released DMS preparation window

Owner response “weiter” after the concrete 16-path DMS request releases that package on the existing Task0043 branch. Code [fd29833a](https://github.com/Nibbels/Repetier-Firmware/commit/fd29833a6e9cf1c2168ce16410ca045efc53bc56) installs event return and retires the duplicate getter/private driver generator. The broader settings, Motion, lifecycle and actual controller cutover remains separate; Main integration remains with 0032. Existing full CI, original artifact and linked cost gates apply to this new source.

The first exact DMS qualification failed at a real RF2000 RX-overlap premise; Native/Supplemental and their originals passed. The necessary test-only repair is [6aa6b6f6](https://github.com/Nibbels/Repetier-Firmware/commit/6aa6b6f6bff039d9fad9803adf531d44e220ee72): fixed common192-byte load and explicit terminal disposal of unused status data after STOP timeout. Twenty same-image cases and eleven proof negatives pass. The exact replacement merge `a988c0d3` is qualified: Canonical#2806, Native#1242 and Supplemental#1762 all succeed and original artifacts/source/image/pair/recovery identities are accepted. All eight firmware ELFs remain identical to failed2f329; production is unchanged by the repair. [Exact failure and measured costs](../../docs/first-layer-control/research/runtime-preparation.md#bounded-dms-qualification-failure-and-repair). The coherent local candidate419f7c8 now passes all244 Python runners plus two C++ tests, with actual shared fixture migration and retirement complete. This does not extend the published production scope. [Exact local acceptance and remaining image gates](../../docs/first-layer-control/research/runtime-preparation.md#coherent-local-host-checkpoint).

## Concrete CU070 composition for the feature window

Current read-only scope review binds published0043 `3849127615beddde70454586a41c23d840bb1b3a` and CU070 PR#260 head `60232eb5c3197d85974d5314ce7b214894c65c26`. CU070 is one X45 Auto/Off persistence commit beyond the former `fe1db7d` reference; its three workflows #2811/#1247/#1767 report success. The overlap is now **16 paths:10 production and6 fixtures**. This supersedes the former six-path scope below; it does not merge or qualify the combined candidate.

| Newly shared paths | Integration obligation |
| --- | --- |
| `Repetier/EepromZoneDefaults.h`, `Repetier/EepromZoneFieldDefinitions.h`, `Repetier/EepromZoneLive.cpp`, `Repetier/EepromZoneRuntime.cpp`, `Repetier/EepromZoneValidation.h` | Preserve both X45 persistence and0043 positive P/S/default/load/retired-AutoStart contracts. Requalify the composed EEPROM owners and independent byte oracles. |
| `Repetier/TemperatureControl.cpp`, `Repetier/UiActions.cpp` | Preserve CU070 fan/port behavior and0043 controller/thermal authority. The new TTL method is outside CU070's fan/text hunks. |
| `tests/eeprom-storage.cpp`, `tests/eeprom-storage.py`, `tests/eeprom-zone-defaults.cpp` | Preserve both independent feature assertions and source extraction; do not select one fixture wholesale. |

Three concrete textual conflict sites require deliberate composition: the two adjacent constant deletions in `Communication.cpp/.h` described below, and `tests/eeprom-storage.py`. In the latter retain0043's `selection + section("Field at(", "bool saveLive(")` extraction together with all CU070 Lighting/M206/Restore extractions. CU070's own [composition record](https://github.com/Nibbels/Repetier-Firmware/blob/a30b93e69bad71570aa54d814d392e8e5ee0a560/coordination/cleanup/CU-070-x45-task0043-composition.md) is pinned at documentation commit `a30b93e69bad71570aa54d814d392e8e5ee0a560` and checks0043 `ac98584c`, not the later freshness-budget head. Of the16 shared paths,0043's later changes affect only `TemperatureControl.cpp`, `pause-sense-offset.cpp` and `temperature-control-replay.py`; their budget/fixture hunks are separate from CU070's fan/text changes. No further semantic contradiction was found in this read-only comparison. No current combined patch, build or test is claimed; the serialized0032 integrator must refresh both heads and run the complete combined qualification.

### Historical six-path composition before X45 and final budget repair

Read-only composition binds common base `4b134fa487b91a573a19bdc4d84b9b2c13b38e96`, CU070 `fe1db7dd031b1df0df250f0ba384d665ef9949fa` and local0043 `419f7c8e32ee1d8e574a56d9596727715ce3b3f6`. Exactly six production/test paths overlap. Both actual patch orders produce identical complete files; for the two adjacent-deletion conflicts only obsolete context lines were removed from the second patch, with every added/deleted line preserved.

| Shared path | Composition | Combined Git blob |
| --- | --- | --- |
| Repetier/Communication.cpp | Remove both CU070 `tWarning` and0043 `tSenseOffsetDisabled`; preserve all other CU070 API changes | `22e0ab5ef806d69584f9f273af7e9c38092cc972` |
| Repetier/Communication.h | Same two adjacent deletions | `5c22a89ec5fa63ed59f025e7a3a1c5cc0f1427fb` |
| Repetier/UiFormatting.cpp | Clean three-way merge in both orders | `ef9a32fb16f0406a755b14b0f2a9f418d3a31c3f` |
| tests/cu037-bed-temperature-domain.py | Clean, retain CU070 limit and0043 controller inputs | `dc67626d0efbc16a4441ee3bfd7aea8494951b7c` |
| tests/pause-sense-offset.cpp | Clean, retain actual owner and remove CU070's obsolete constant | `d8e6491aea9997eb56a7ee706a69d0a057cd2d1f` |
| tests/temperature-control-replay.py | Clean, retain both exact changes | `b566bf435871343ec1f0366d3d6bc40c5719e416` |

This is file-composition evidence, not a merged candidate or combined qualification. No source/ref was changed by that check. The serialized integrator must refresh both heads and qualify the combined actual images after composition; no additional production authority follows from these hashes.

## Released coherent feature window — 11December2026

The owner answered **“ja, mach das”** to the concrete request to publish the complete prepared candidate on the existing Task0043 branch and perform its full AVR/CI qualification. This releases the reviewed41 production paths (source treee7152bdb5dda96cef288163ee587de6b3cc67bd5), the maintained tests/reproducers and their retirement/documentation changes, plus necessary corrections found during qualification. Initial complete local81fa0a22 carries the246/246 host-tested source419f7c8 unchanged. The review patch SHA256 is12bc9023e4d0c1d3d8bffc6ed8855f4bbf04130a0dae74bad15d31dbeb2b39e0; its application reconstructs treebc7dbf57f4b594ff5b295a04d46ab0c7f277cfe2 exactly.

This explicit release supersedes the earlier DMS-only publication boundary for the existing task branch. Continue autonomously through exact candidate CI, actual artifacts and changed linked cost acceptance. No second confirmation is required for this work or its necessary qualification fixes. Main production integration remains with0032/0039; hardware/flash and final release are separate.
