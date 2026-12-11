# Task0032: vollständige G1-Prüfung am Lookahead-Schutzrand

## Wiedereinstieg

1. **Frage:** Kann die vollständige Prüfung aller 36 Generationen sowohl zugelassene X-Übergänge als auch den bestehenden stationären Schutz bei weniger als drei veröffentlichten Queue-Einträgen unabhängig prüfen? Eingangsbelegung für Pacing und spätere Belegung für Lookahead sind getrennte Werte.
2. **Qualifizierte Basis:** Main43291, [vollständige Abnahme](Task0032-g1-energy36.md#exakter-main-43291--abgenommen). Der neue Produktionskandidat993 ist trotz grüner regulärer CI und neun bestandener CPU-Replays noch nicht abgenommen.
3. **Gesicherter Fehler:** Tatsächlicher Kandidat `993eb24f2e17aaa55d1e188ca0aa677c9940545a`, Canonical2777/Native1213/Supplemental1733 SUCCESS/Attempt1. Neunfallmatrix39284a451e4cb4b786cd0931d277595517c4a95da3950993d73f6d5825c8b8cc. Die vollständige36-CLI scheitert bei `verify_x_junctions`, Assertion `complete tail chain`; Originalfehlerlog6945dd71c24cd97e90ca2e7a9a6e5ca28d7e82bbc67d74cbf7db585c9c6a28a2 bleibt unverändert. RF2000 und X44 haben 34 statt35 Tailtransaktionen; ausschließlich G86→G90 fehlt. RF1000/v2 haben weiterhin35. Alle36 Publikationen, Verbräuche und ursprünglichen Transport-/Bewegungsprüfungen sind vorhanden.
4. **Nächster Schritt:** Den echten Queue-count-Lesewert im vorhandenen Lookahead-Guard passiv erfassen; daraus die Zulässigkeit unabhängig vor der Prüfung der Endpunkte herleiten. Die vorhandenen 11-Join-Referenzen und sämtliche Kontrollen erhalten, den count3→2-Fall als gezielte Regression ergänzen. Kein Produktionsumbau, keine Fixtureverschiebung und kein Weglassen des fehlgeschlagenen Asserts ohne vollständigen Ersatznachweis. Neue exakte Main-Push-Qualifikation erforderlich.

## Konkreter Befund und Entscheidung

`MotionPlanner::updateLookahead` schützt den aktiven Front-Eintrag und seinen möglichen reservierten Nachfolger: Nur bei mindestens drei veröffentlichten Einträgen darf der vorherige Tail in derselben kurzen IRQ-Sperre reserviert und verändert werden. Bei fehlender Reservierung bleiben die unabhängig vorbereiteten Endpunkte stationär. Dieser Vertrag ist unverändert.

RF2000-G90 hat im gesamten Lookahead-Aufruf Belegung2. X44-G90 tritt mit Belegung3 ein; nach nur zwei eigenen Prologtakten beginnt der IRQ, der G82 bei Zyklus5627092 retiren lässt. Sein tatsächlicher Admission-PC liegt vor dem geraden Prolog und dem Count-LDS. Der Count-LDS liest erst bei5631759 den Wert2. Bis zum Return gibt es keine weitere Belegungsänderung. Entrycount3 wäre hier ein falscher Ersatz für die tatsächliche Guardentscheidung. Der vorhandene gepinnte Instruktions-/IRQ-/Count-Nachweis erlaubt diese Diagnose ohne erneuten Capture.

Die frühere Pacingaufnahme bleibt separat: Bei X44-G90 ist dort Belegung3 maßgeblich und ergibt unabhängig vMax84. Erst am späteren Lookahead-Guard gilt2. Aus den zwingenden Null-Endpunkten und dem bestehenden Ein-Slot-Restorakel folgen RF2000 G86/G90=226951/500000 Takte, X44=201258/380953. Die tatsächlichen Perioden stimmen. Die Endpunkte werden nicht aus ihren beobachteten Nullwerten zum Soll erklärt.

Der gepflegte Fix soll die bestehende Quellen-/Imagebindung verwenden: eindeutiger Count-LDS im tatsächlichen Lookahead-Symbolbereich, Queue-Adresse, CLI davor sowie CPI gegen3 mit demselben Register; Originalread genau einmal, tatsächlicher PC/Zyklus/Wert und I=0. Genau ein zusätzlicher Readrecord pro beendetem Lookahead-Aufruf, gegen das bereits vorhandene Count-Ledger gebunden. Kein neuer CPU-/Timer-Owner. So benötigt eine spätere Phasenänderung keinen weiteren privaten Prologsonderbeweis.

Abnahme bleibt vollständig: alle36 unabhängigen Maxima, Perioden und Energiezustände; alle elf benachbarten X-Paare entweder als nachgewiesener kontinuierlicher Handoff oder als unabhängig begründeter stationärer Schutzfall; unveränderte physische und logische Endpunkte, FIFO/Loss, Quellen-/Image-/Ressourcen-/Timingprüfungen. Die tatsächliche Zahl kontinuierlicher Handoffs ist getrennt auszuweisen. Positive CMP-/Wrap-/Hardware- und übrige globale0032-Pflichten bleiben offen.

Originalarchive und Reports liegen unverändert privat unter ci-audit/993eb24f und diagnostics/main-993eb-g1. Unabhängige Diagnose: multi-review/binary-batch-junction-failure. Das ist eine konkrete Lücke des bisherigen festen Phasennachweises, keine erteilte Integrationsfreigabe.
