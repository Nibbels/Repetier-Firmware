# Task0032 — Queue-Periode und tatsächliche STEP-Phase

## Ergebnis und Auftrag — 12.12.2026

**Belegte Folgeaufgabe, keine Produktionsänderung:** Die vollständige [heterogene Vier-Image-Kette](Task0032-heterogeneous-cadence.md) auf Main 769 zeigt in allen drei Profilen einen kleinsten physischen Mehrabstand von 459 Takten. Eine gezielte Analyse der vorhandenen RF1000-Rohdaten ordnet diesen ruhigen Anteil vollständig zu. Die gesonderte Task0032-Arbeit betrifft die Queue-Anker-/Compare-Phase; die Daten begründen keine Änderung von Geometrie, Lookahead oder Sollperiodenmathematik. Task0044 behält seine Planerzuständigkeit.

Die aktuelle Regel ist ausdrücklich konservativ. Dieser Befund ist weder eine fehlgeschlagene Hetero-Abnahme noch die Freigabe, 459 Takte pauschal abzuziehen. Die sichere Vorwegnahme eines nächsten Eintrittspfads für sämtliche zulässigen Queue-Fälle und die jeweiligen tatsächlichen Images bleibt zu beweisen.

## Exakte Eingänge

- Commit `769412d1fc192bc628e712fe0a978bb6aa86c4bd`; Original-Canonical-Artefakt 16589599564, SHA256 `4d5459b14bcddad2ab506979f88d32024d555d91aa1f67bb72e1fe9e254795c2`.
- Tatsächlicher RF1000-ELF SHA256 `c13e5766b56f1f88bbccd5b6d01275f32287979b5528534d5431ff7d837fb951`.
- Vollständiger RF1000-Capture SHA256 `cda1df9a3520d3d5ea1f1f6f09d670389e9bafdd4c73d1d26330531f9b382ee4`; unabhängiger Vier-Board-Consumer SHA256 `e9a2c2fbf6a4c9bf9db5cd4fe9e782897406365cfd0758d228b851bd84d3b99b`.
- Die vorliegende Untersuchung liest diese vorhandenen Rohdaten, den exakten Quellenstand und sein Disassembly. Kein zusätzlicher Firmwarelauf, geänderter Observer, Produktionspatch oder Quellenpin.

## Ruhiger Sockel: 459 = 28 + 1 + 430

| Anteil | Tatsächliche Bedeutung im geprüften RF1000-Cruise |
|---|---|
| 28 Takte | Vorige X-STEP-Flanke bis zum als Anker verwendeten TCNT1-Lesesample. Die Motorpositionsbuchung liegt zwischen GPIO-Flanke und Anker. |
| 1 Takt | Inklusives CTC-TOP: nächster Compare nach TOP+1. |
| 430 Takte | Nächste Timer1-Aufnahme bis zur nächsten X-STEP-Flanke, ohne zusätzliche verschachtelte IRQ-Zeit: 233 Takte bis `performQueueMove()`, dann 197 bis STEP. Enthält die im Capture modellierte Hardwareaufnahme. |

Der `energyQueued`-Zweig von [StepExecutor.cpp auf769](https://github.com/Nibbels/Repetier-Firmware/blob/769412d1fc192bc628e712fe0a978bb6aa86c4bd/Repetier/StepExecutor.cpp) gibt `delay + directAnchor` zurück und kommentiert ausdrücklich, dass der nächste Eintrittspräfix zunächst nicht zurückgezahlt wird. Die Sollperiode beginnt somit am Anker nach der vorigen Flanke; beim nächsten Compare folgt vor der Flanke erneut der Eintrittspfad.459 ist kein fest programmierter Korrekturwert.

| Generation, Slots | Rohrecords | Sollperiode | Vorige STEP | Anker | Nächster Compare/Aufnahme | Nächste STEP | Abstand |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1,25→26 | 25→26 | 5252 | 2659062 | 2659090 | 2664343 | 2664773 | 5711 |
| 2,6→7 | 70→71 | 9547 | 2965902 | 2965930 | 2975478 | 2975908 | 10006 |
| 3,8→9 | 200→201 | 7003 | 4262351 | 4262379 | 4269383 | 4269813 | 7462 |

Records liegen unter `rows[0].newGenerationEnergyBoundaries.records`; alle Zeiten sind Takte derselben Capture-Zeitbasis. In diesen Paaren gibt es keinen neuen Periodenstore, keine positive Korrektur, keinen Stepper-Wait und keinen Guard-Clamp. Nach dem vorigen ISR-Ende bleiben noch 4422/8717/6173 Takte bis zum nächsten Compare. Die Rearm-Arbeit ist rechtzeitig beendet und wird deshalb nicht ein zweites Mal als zusätzlicher Abstand gezählt.

Im exakten RF1000-Disassembly: X-STEP-SBI 0x12014, Anker-Low/High 0x1204a/0x1204e, `performQueueMove()`0x12488, Guard-Sample 0x1492e und OCR1A-High/Low-Stores 0x14942/0x14946. `Printer::startXStep()` setzt zuerst die Flanke und bucht anschließend die Motorposition. Die Werte sind Bildbezüge dieser Revision, keine stabilen Adressen zukünftiger Builds.

Der einzige Guard-Eingriff des ausgewählten Protokolls liegt in Record 448 nach dem letzten Slot, beim stationär werdenden Queuepfad: Rückgabe 1000, programmierter TOP 1195. Er erklärt keinen der untersuchten Cruise-Abstände.

## Zusätzliche Streuung

Für 389 vorhandene RF1000-Abstände mit konstantem Cruise-Sollwert stimmt die Zerlegung exakt:

Mehrabstand = 459 + IRQ-Zeit zwischen voriger Flanke und Anker + Verzug der nächsten Timer1-Aufnahme + IRQ-Zeit vor der nächsten Flanke.

Nach Abzug der tatsächlich aufgezeichneten verschachtelten IRQ-Zeit bleibt der eigene nächste Aufnahme→STEP-Pfad in diesen 389 Fällen 430 Takte.

- Generation 3, 120→121, Records 312→313: 1026 = 459  + 2 Aufnahmeverzug  + 485 Timer0-COMPB/PWM  + 80 Timer0-Overflow vor der nächsten STEP-Flanke.
- Generation 2, 86→87, Records 150→151: 719 = 459  + 260 PWM-Takte nach der vorigen STEP-Flanke, aber vor deren Ankersample. Hier verschiebt sich bereits der nächste Ziel-Compare.

Der Aufnahmeverzug ist als Rohwert gebunden; seine jeweilige Unterursache wurde nicht für jeden Fall in Vordergrundmaskierung, laufenden IRQ und Instruktionsabschluss zerlegt. Keine pauschale weitere Aufteilung behaupten.

Der ruhige Anteil allein entspricht gegenüber den drei Sollperioden etwa 8,04/4,59/6,15 Prozent Rateverlust. Die gemessenen RF1000-Cruise-Mittel 8,32/5,37/6,92 Prozent enthalten zusätzliche Streuung. Dies sind endliche reine-X-Beobachtungen der deklarierten warmen Kette, keine globale Fehler- oder Leistungsgrenze.

## Grenze einer späteren Änderung

Eine mögliche Produktionskorrektur muss zuerst begründen, welcher Eintrittsanteil in allen betroffenen Queue-Domains sicher vorweggenommen werden darf: Achsen/Geometrie, Richtung, Aktivierung/Join, E-/CMP-/Retry-/Guard-/Wrap-Zustände und tatsächliche Zielimages. Die beobachteten 430 oder 459 Takte sind kein allgemeiner Mindestwert. Auch die vorhandene Direct-Regel mit ihrem eigenen geprüften Eintrittspräfix ist keine ungeprüfte Queue-Freigabe.

Die vorhandenen tatsächlichen Perioden-, Energie-, Puls-, Compare- und Sicherheitsgrenzen bleiben bindend. Neue Planung, Gruppierung oder Quellenänderungen verlangen erneut gebundene tatsächliche Eingänge. `armToTimerDeadlineBoundaryObserved`, `fullCaseExactPeriodProof` und `releaseProof` der Hetero-Abnahme bleiben false. Die allgemeine Task0032/0036-Arbeit wird durch diese konkrete Ursachenklärung nicht geschlossen.
