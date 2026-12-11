# Task0032: bestehende Arm→Timer-Commit-Frage

## Wiedereinstieg — 2026-12-11

1. **Ziel / offene Abnahmefrage:** Den tatsächlich publizierten Arm einer Queue-Generation über die Timeranforderung an den tatsächlichen OCR1A-Commit und seine Fortsetzungen binden. Nominalperiode und IRQ-Eintritt sind verschiedene Zeiten.
2. **Qualifizierte Grundlage:** Main `43291e7de11ef49515fbb282c48845c6bc75c43d`, Canonical2776/Native1212/Supplemental1732 SUCCESS/Attempt1. Tatsächliche Quellen-/Image-/Timingabnahme, frische CU02772 und neun G1-Fälle bestanden. [Vollständige exakte Abnahme](Task0032-g1-energy36.md#exakter-main-43291--abgenommen). Alle20 kanonischen ELF-/Image-Dateien und M115 sind gleichbb7 und der bereits gesicherten2e9-Referenz; neue Archiv-/Source-/Reportidentitäten bleiben getrennt. Die36 nominalen Perioden und Energiezustände ersetzen diese getrennte Beobachtung nicht.
3. **Gesicherter Stand:** Quellen-/Dateninventur `39974a2e6ddc9d79d6f767efe75367eb73151e20429b234d65b149371e2a0e77` und Plan `a0a3aaee52073d556c930a92320cda260ce54c55dd9a8657055fc30e67367179`, privat unter `multi-review/arm-deadline-next/`. Keine Observeränderung, neue Ausführung oder Capture; alle bisherigen Scopeflags bleiben false.
4. **Nächster konkreter Schritt:** Separat den zusätzlichen passiven Record im bestehenden Energiebeobachter vorbereiten und vollständige Gleichheit aller bisherigen Ergebnisse prüfen. Der [Parser-Batch](Task0032-throughput-next.md) bleibt zuerst; dieser Plan ist keine zusätzliche Voraussetzung dafür.

## Kleinster notwendiger Zusatz

Die bisherigen vier XE-Berichte speichern keine OCR-Commits, Timer1-Lesewerte, stepperWait-Entwicklung oder tatsächlichen Queue-/Correction-Rückgaben. Der Harness besitzt OCR-Schreibereignisse bereits und prüft die No-Wrap-Chronologie, verwirft sie aber später. Ein zusätzlicher timerCommit-Record pro ausgewähltem Energie-/Wait-Rand genügt als Ansatz; vorhandene Hooks jeweils genau einmal ausführen und nur gelesene Werte/Metadaten behalten. Keine neue Timersemantik oder zweite CPU. Der tatsächliche PC wird an NestedE.original_boundary nach IRQ-Auswahl beobachtet; Return-PC/Stacktiefe bleiben gebunden.

Zu speichern sind bestehender Compare-Epoch/alter TOP und Eintritt/RETI, stepperWait vorher/nachher, vollständiger Perioden-Store mit Generation/Slot/Zyklus, tatsächliche performQueueMove-/correctionDeadline-Rückgaben sowie sämtliche OCR-High-/Low-/TIMSK1-Schreibereignisse und tatsächlichen TCNT1-/TIFR1-Reads. High-Store ist Vorbereitung, Low-Store der Commit. Bei einem Join konsumiert der IRQ A und armt B; beibehaltener alter Perioden-SRAM ist kein neuer Arm.

## Beobachtbare Grenze

Initiale Anforderung P, Übergangsanweisung P_neu plus tatsächlichem altem Anker, Fortsetzung R_vor−1 getrennt prüfen. Für einen gewöhnlichen kurzen Aufruf unter3000 gilt die direkte Anforderung; sonst gilt die vorhandene Long-Aufteilung ab65280 mit32768 und gegebenenfalls früherer positiver Correction-Deadline. Abschließend zählt der tatsächliche Guard max(erste Anforderung, TCNT1-Sample+128). Temporärer61000-TOP, Idle3000 und stationäre/E-Auslauf-Wiederkehr1000 bleiben verschiedene Vorgänge.

Im vorhandenen No-Wrap-Fenster bei nicht gesetztem Flag gilt R_nach=max(N−TOP,0), C_neu=C+TOP+1. Positive Restwartezeit darf keinen nominalen Slot konsumieren. Die komplette Chronologie muss vorzeitigen Compare, TOP unter Phase und RETI nach neuem Compare weiter ablehnen. Der aktuelle Harness hat keinen allgemeinen Sticky-Flag-/Mehrfachwrap-Simulator; ein TIFR1-Read erweitert diese Grenze nicht. Vorhandene CompareDeadline-Arithmetiktests behalten ihren separaten Geltungsbereich.

Die gelinkte Compare-Tail-Obergrenze115 innerhalb des128-Guards ist vorhandene lokale Ableitung, kein generationengebundener Verlauf. RF1000 G2 verdeutlicht die Lücke: nominal380953 gegenüber380876 Zyklen zwischen Aktivierungs-/Konsum-IRQ-Eintritten. Physische Flanken und Compare-Epoch dürfen nicht aus diesem Abstand gleichgesetzt werden. Erst vollständige passive Zuordnung aller36 Arme/Konsums und elf Transfers mit erhaltener alter Projektion könnte diese benannte Teilgrenze schließen; keine globale E-/20k-/WCET-/Hardwarefreigabe.
