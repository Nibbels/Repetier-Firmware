# Task0043 – CU070-Cleanup zur eigenen Disposition

## Current closeout disposition — 12 December 2026

The standard SenseOffset runtime from PR#259 is installed at Main `4f169e38`.
The old regulator, M3909/AutoStart, queued activation and duplicate zero getter
are retired. Automatic prime-reference selection now belongs to deferred
[Task0045](Task0045.md); it is not a reason to retain unused production state.

- **TS-02 selected and removed:** `ScanPressure::waitForStability()` no longer
  writes an output that all three production callers discarded. The accepted
  mean remains local for the unchanged idle gate. The HBS member and Z-offset
  local used only to receive that output are removed. Existing mean, timing,
  drift, abort, retry and protection assertions are preserved; the mean oracle
  observes the actual local result only in the extracted host fixture. The
  scan-beta-probe, scan-beta-dynamics, heat-bed-scan and z-offset-scan replays
  pass. Actual linked resource deltas belong to the finished closeout images.
- **M5 retained for this closeout:** the active Z-homing path still calls the
  generic direction helper once with Z. Its result is -1; simplifying this
  independent homing path is not a missing SenseOffset implementation or a
  prerequisite for the controller. No Flash saving is attributed to it.
- **Drift/Fit/ActiveMove result surfaces retained:** independent numerical and
  ownership assertions still consume them. They are test/analysis interfaces,
  not a second production regulator or automatic-reference collector. The
  existing raw DMS acquisition/history and real scan state remain necessary.
- **Status-page P control verified:** the actual key, action, controller and
  rendering path is covered by `tests/task0043-panel-live.py`, including both
  LCD widths, normal printing, terminal rejection, live/saved separation and
  five deliberately broken dispatch/admission/render variants. This adds no
  production state or alternate implementation.

The [Task0043 checkpoint](Task0043.md) owns current combined qualification.
The historical observations below retain their inspected source and do not
override this disposition or the new Digit-CMP removal instruction.

## Historical handover — 11.12.2026

1. **Ziel / Ownerauftrag:** Die zu SenseOffset, DMS, Scan-/Homingreferenz und aktiven Segmenten gehörenden Auditbefunde werden an Task0043 übergeben. **Der Owner gibt ausdrücklich die Option, sie für die aktuelle Planung zu behalten.** Task0043 entscheidet je Punkt über sinnvolle Bereinigung, Zusammenführung, bewusste Testoberfläche oder Erhalt für einen konkreten vorbereiteten Verbraucher. Fehlende heutige Aufrufer allein begründen keine Löschung.
2. **Geprüfter Stand:** Restbefunde auf CU070-Kandidat `687d70c07a68dd79ecdd899996932b025c799789`; 0043-Abgleich mit [PR259](https://github.com/Nibbels/Repetier-Firmware/pull/259), Head `92cd92a1ec29e8de649e7c5989da5779d5b212e6`. Aktuelle eigene Taskakte, Handover und Integrationsplan auf diesem Branch gelesen. P500/P7500-/Panelarithmetik und SenseOffsetMinimum sind ausdrücklich vorbereitete APIs; die kohärente Runtimeaktivierung ist noch offen.
3. **Gesichert / Grenze:** CU070-Runde1 ist in [PR260](https://github.com/Nibbels/Repetier-Firmware/pull/260) mit drei SUCCESS-Workflows gesichert, aber noch nicht vollständig anhand der Originalartefakte abgenommen oder in Main integriert. Sie entfernt keinen der nachfolgenden Befunde. Die gemeinsame Pause-Fixture ändert dort nur eine obsolete Textdeklaration; keine 0043-Lebenszyklus-/P-/S-Assertions wurden umgebaut.
4. **Nächster Schritt:** Die untenstehenden Punkte beim eigenen tatsächlichen Runtime-Schnitt nach Nutzen disponieren, ohne den Featureabschluss für einen optionalen Cleanup zu verschieben. Ein dokumentierter aktueller Planungs-/Testzweck ist ein gültiger Erhaltungsgrund. Gemeinsame Motion-/Z-/Homingdateien im bestehenden serialisierten Fenster mit 0032 bearbeiten. Keine parallele CU070-Löschung dieser Gruppen.

## Übergebene Befunde und Erhaltungsoption

| Auditfall / Quelle | Heutiger Referenzbefund | Entscheidung bei 0043 / unverzichtbare Wirkung |
|---|---|---|
| 5 / TS-02 – `ScanPressure::waitForStability(short&)`, `HeatBedScan::baselineDigits_`, lokale ZOffset-Ausgabe | Drei produktive Aufrufstellen benötigen ausschließlich PressureResult; zweimal HBS und einmal ZOffset verwerfen den ausgegebenen Mittelwert. Sechs Hostaufrufstellen verwenden die alte Schnittstelle. | Ausgabeparameter/Wegwerfzustände entfernen, falls kein eigener aktueller Verbraucher vorgesehen ist; andernfalls Zweck vermerken und behalten. Mittelwert innerhalb der Methode für Idle-Gate, Driftprüfung, frische Kontaktreferenz, Timeout/Abbruch/Überlast und Rückzug bleiben. |
| 6 / M5 – `Printer::anyHomeDir`, `nHomeDir` | Ein produktiver Aufrufer mit festem Z_AXIS; Ergebnis −1. nHomeDir hat danach sechs Leseverwendungen. | Konstanten Z-Min-Ablauf ggf. vereinfachen, wenn es zur eigenen Homing-/Selektionslebensdauer passt; auch Zurückstellung/Erhalt ist zulässig. Keine Änderung der tatsächlichen Such-/Freigabe-/Rückkontakt-/Referenzpublikationsfolge oder P-/S-/CMP-Regeln. |
| 9 / TS-03 – `StrainGauge::zeroOffset()` und `effectiveZeroOffset()` | Beide geben zeroOffset_ zurück. zeroOffset: null Firmwareaufrufe, neun Hostaufrufe in drei Dateien. effectiveZeroOffset: zwei Firmwareaufrufe, sieben Hostaufrufe, zwei Stubdefinitionen. | Doppelte Getter bei passendem Schnitt vereinigen oder als beabsichtigte semantische/testseitige Grenze behalten. Offsetzustand, erfolgreiche/fehlgeschlagene Homingpublikation, Fehlerlöschung und Rohhistorie bleiben; eigene Epoch-/Homingtests sind betroffen. |
| 9 – `PressureMeasurement::Drift::slope_` / `slopeMilliDigitsPerSecond()` | Gesättigter Diagnosewert: null Firmware-Getteraufrufe, zwei Hostaufrufe. Wirksames Gate benutzt die lokale ungesättigte Steigung. | Gespeicherten Diagnosewert/API bei fehlendem aktuellem Nutzen vereinfachen; für eigene geplante Mess-/Diagnosenutzung oder unabhängiges Oracle bewusst behalten. Die echte Driftberechnung/Gateentscheidung bleibt. |
| 9 – sechs zusätzliche `ProbeTrace::Fit`-Felder | zUnroundedSteps, slopeDigitsPerStep, baselineDigits, residualSse, loadedCount, freeCount: null produktive Feldleser. finishFit liest nur zSteps. Zwei Hosttestdateien lesen Zusatzfelder; tools/scan-beta-linked-fit.py enthält ausdrückliche Ergebnislayoutoffsets. | Resultatform vereinfachen oder für aktuelle Analyse/Planung behalten. Unabhängige Fit-Orakel, notwendige Zwischenberechnung und der gelinkte Layoutprüfer müssen bei einem Schnitt gleichwertig migrieren. Keine aus Feldbreiten abgeleitete Stack-/SRAMzusage. |
| 9 – `PrintLine::ActiveMove::source` | Vier Aggregatrückgaben setzen Owneridentität; null produktive Feldleser, sechs Hostassertionen. Der produktive activeMove-Aufruf benötigt Achseninformation. | 0043 disponiert den Beobachtungs-/Planungszweck der Ownerausgabe; technische Änderung von Motion nur mit 0032. Ausgabe kann bleiben. Bei Verkleinerung echte Ownerauswahl gleichwertig prüfen; activeMove, Achseninformation und Druckschutz bleiben. |

## Gemeinsame 0032-Flächen, keine doppelte Umsetzung

Die technische Verantwortung für Packing-Einzelschleife, START_FIXED/alte Plannerflags, alte Koordinaten-/Panel-/Z-APIs und Queue-ETA liegt in der [0032-Übergabe](Task0032-cu070-audit-handover.md). 0043 liefert dazu seine tatsächlichen Segment-, Homing-, Referenz- und Testbedarfe. Besonders: das nominell alte FLAG_NOMINAL benennt auch den lebenden Wert von FLAG_SCAN_REFERENCE_REQUIRED; readIndex() hat 23 Testaufrufe in sieben Dateien. Diese Abhängigkeiten nicht im Zuge eines anderen Schnitts verlieren.

## Ausdrücklich geschützt: aktuelle Vorbereitung und echte Verträge

- `SenseOffsetControl::validSelectionDigits()` und `thresholdAfterPanelStep()` sowie die P500/P7500-Domäne und saturierende Panelarithmetik.
- Die vorbereitete Policy in `SenseOffsetMinimum.h` und ihre Minimum-/Eligibility-/Publish-/Activate-/First-layer-Verwendung. Aktuell fehlende reguläre Aufrufer vor der zusammenhängenden Aktivierung sind beabsichtigt.
- Die aktuelle M3909-/AutoStart-/Selektionslebensdauer-Migration bleibt Teil von 0043; kein zweiter Cleanupowner wird dafür eingesetzt.
- DMS-Erfassung im vereinbarten 1–8-Hz-Bereich, acht publizierte Rohsamples plus Reserve, Freshness/Gap/Fault/Conversion-Identität, tatsächliche Z-Abwicklung und unabhängiger Schutz.
- Die manuelle Übernahme von 5 µm in den gespeicherten Z-Anteil, Mesh-/Kalibrier-/Referenzverträge und ausgewählte P-Lebensdauer.

## Erledigung festhalten

**Erhalt ist eine zulässige Abschlussdisposition dieses Cleanupbefunds**, wenn Task0043 den aktuellen Zweck benennt; es muss nicht allein für eine kürzere Auditliste gelöscht werden. Wenn erst ein kommender eigener Schnitt entscheidet, den konkreten Prüfzeitpunkt/Verbraucher im eigenen Einstieg oder Integrationsplan nennen. Keine neue pauschale Abnahmehürde für die Runtimefunktion. Diese Übergabe behauptet weder Übernahmebestätigung noch schon erfolgte Bereinigung durch 0043.

[Unzugewiesene Restliste für den Owner](../cleanup/CU-070-open-findings.md) · [CU070-Status und genaue CI-Läufe](../CLEANUP_TASKS.md#cu-070--audit-runde-1-verwaiste-apis-und-textobjekte).
