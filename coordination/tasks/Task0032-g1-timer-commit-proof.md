# Task0032: gepflegter nominaler Arm→Timer1-Commit-Nachweis

## Wiedereinstieg

1. **Ziel / offene Abnahmefrage:** Stimmen für alle 36 deklarierten Ein-Schritt-Generationen die unabhängig erwarteten nominalen Zielzeitpunkte mit den wirklichen Timer1-Commits, Restfortsetzungen und Verbräuchen überein? Zeitursprung und TOP müssen aus tatsächlichen Latch-/Storebytes folgen, nicht aus gespeicherten Zusammenfassungen.
2. **Qualifizierte Grundlage:** Main `1418a5f907adb07aa5b5a83716f653d4d9579b04` ist mit Canonical #2778 / Native #1214 / Supplemental #1734, tatsächlichen Artefakten, frischen CU02772, neun G1-Fällen, Full36 und bewusstem KEEP vollständig abgenommen; [exakter Abschluss](Task0032-throughput-next.md#exakter-main-1418--abgenommen). Der ältere qualifizierte RF1000/43291-Pilot bleibt getrennt erhalten. Seitdem liegen vier echte d162-Timeraufzeichnungen vor, deren Gesamtvalidierung noch nicht bestanden ist.
3. **Gesicherte Reparatur / Prüfstatus:** Die d162-Pflicht-CI und vier tatsächlichen XE-Ausführungen sind erfolgreich, der unveränderte Erstfehler der zusätzlichen Timer-CLI bleibt erhalten. Die gesicherte enge Reparatur `39e64802c1ef679e448808cb76902c3c61b1cb6c` auf `task/Task0032-g1-timer-irq-boundary` ändert ausschließlich den Offline-Verbraucher und seinen Regressionstest. Quellenhashes: Consumer `76ce323eeb9ee90d97b55a897dd30d41fbf894ab53213d2666fb2efaaea00ff5`, Test `fa3e96e1a5063ed8cde3a2eca2910890c456a4ebdccff6a54d71de956f3ae0da`. Gezielter Hosttest mit alten 30+2, realem G70-Grenzfall und fünf zusätzlichen Ablehnungen PASS; unabhängige Quellreview PASS. Der vollständige Offline-Vierlauf gegen die originalen d162-Berichte besteht mit 4×36 Nominal-/Energie-/Timerfällen und sieben Berichtskontrollen. Das ist Reparaturvorprüfung, keine neue exakte Main-Abnahme.
4. **Nächster Schritt:** Exakter Reparatur-Main `6745d22e4aa3eb0daa8909903a4bb236f9b7cfac`, Tree `4db2597ec13cbdba39d495578b604d5212500f71`, Eltern `c6c3ad3d` und `39e64802`: Canonical #2780 / `48742121083` und Native #1216 / `48742121023` laufen, Supplemental #1736 / `48742120982` ist SUCCESS (je Attempt1). Tatsächliche Artefakt-/Imagebindung, vier frische XE-Ausführungen sowie verpflichtenden Timer-/Full36-/Passivitätsnachweis abschließen. Dieser reine MD-Nachfolger enthält keine geänderten CI-Eingaben und ist kein weiterer exakter Build. Keine Firmware- oder Observeränderung, keine freie Zeittoleranz. Alle älteren Fehlerbelege und die getrennte heterogene Vorbereitung bleiben erhalten. Letzter vollständig qualifizierter Main bleibt bis dahin 1418.

## Reproduzierter Verbraucherfehler auf d162

Die technische Teilabnahme ist eingefroren in `ci-audit/d1626aad/technical-artifact-gates.json`, 184282 B, SHA-256 `b5d178ba5d3cc2037a9c384f3c72953021026ec1bbbcd3933922b6c40affd0ba`. Canonical-Artefakt `16497258150`, 80960329 B, SHA-256 `0c900da101f035d9860730df411bc75cc338722637841faf6f88b0280e738499`; Native `16497704264`, 30175093 B, SHA-256 `82d0fae9721c96f1cd968952294b3aafba5f0ef8be2f862d7564f5628489094d`. Alle 20 Images einschließlich ELF und M115 sowie sämtliche verglichenen numerischen/booleschen IRQ-, Stack-, Lease- und Ressourcenwerte sind gleich 1418. Dies ist keine bestandene Timer-Gesamtannahme.

Vier Ausführungen auf genau diesem Archiv mit unveränderten sieben Producerquellen: `diagnostics/main-d1626aad-g1-timer/matrix.json`, SHA-256 `b5187d0ecce6631bd1b134ed23591c7a5bbdd8957fa3c922e460686adc082cfa`. Die Originalberichte bleiben unverändert:

| Board | SHA-256 des tatsächlichen XE-Berichts |
|---|---|
| RF1000 | `a108407b8f759d166e1a589aaf7545b8691e049c22f9ee5f26ffad63f73d4612` |
| RF2000 | `0148fe4e2cbdbdf7e174fa1d1cbac59bb1621ecabfaa1858c55f8661d7a2c421` |
| RF2000v2 | `6448056471347f9efa0b45298776a128c7d488dea99f9b96756a2b14e8cc4f75` |
| RF2000-X44 | `b0f9169ffe1e5e5cf9ca3d551c065d1d24d6aaf62143427d1e9d8f54acda0de8` |

Der Erstfehler bleibt in `timer-verification-first.log`, 1515 B, SHA-256 `b1c57b8b6292e5e73ffe8026156c534184495c2e967ef69527c3e84c60edfcea`. Er betrifft RF1000, Energy-Record 103, Generation 70, Slot 5: vier tatsächliche STS-PCs `0x24f00/0x24f04/0x24f08/0x24f0c` schreiben `ea b8 00 00`, vollständig 47338 Takte. Das zweite STS belegt `[5411880,5411882)`. Genau anschließend läuft RX25 in `[5411882,5411965)`; das dritte STS belegt `[5411965,5411967)`. Der Abschluss des zweiten Stores liegt daher nicht innerhalb des RX-Handlers. Die 85 Takte bis zum nächsten Abschluss sind vollständig durch 83 Takte RX und zwei Takte STS erklärt.

Die ursprüngliche CPU schreibt STS nach beiden Instruktionstakten; die nächste Boundary entscheidet erst danach über die IRQ-Übernahme. Der passive Hook und die tatsächlichen Rohdaten sind korrekt. Die Reparatur muss halboffene tatsächliche STS-Ausführungsbereiche ohne IRQ-Überlappung prüfen und direkte aufeinanderfolgende STS-PCs positiv binden. Jede Lücke zwischen vorherigem Abschluss und nächstem Instruktionsbeginn muss vollständig und lückenlos durch wirkliche Nested-Intervalle gedeckt sein. Keine freie Toleranz, keine pauschale Änderung sämtlicher Ereignisgrenzen. Call-Entry/Resume-Punktprüfungen sowie maskierte TCNT-/OCR-Regeln bleiben unverändert. Die reine Sichtung findet diesen Fall einmal in den vier Aufzeichnungen; das ersetzt keine erfolgreiche vollständige Verbrauchervalidierung.


## Enger Reparaturstand und vollständige Offline-Vorprüfung

Die Reparatur betrachtet jede STS-Ausführung als halboffenes Intervall. Ein direkt nach ihrem Abschluss übernommener Interrupt ist zulässig, eine echte Überschneidung bleibt verboten. Zusätzlich müssen die vier gebundenen Periodenstore-PCs jeweils genau vier Bytes auseinanderliegen. Zeitlücken zwischen diesen Instruktionen sind nur bei vollständiger, lückenloser Abdeckung durch die tatsächlichen Nested-Intervalle zulässig. Call-Entry-/Resume-Punkte, TCNT-Lesezeitpunkte, OCR-Commit-/Maskenprüfungen und sämtliche nominalen Zielgleichungen bleiben unverändert.

Die unabhängige Review bestätigt Observerklasse und statisches Timerlayout sowohl als identische ASTs als auch identische Quellbytes. Außerhalb des Consumers ist das gesamte Modul AST-identisch; auch im Consumer bleibt nach Abzug genau der beiden erklärten Prüfänderungen alles unverändert. Es wurde kein CPU-, Firmware-, Hook- oder Peripherieverhalten geändert.

Separater Reviewrecord: `ci-audit/timer-boundary-review/review.json`, 7029 B, SHA-256 `bae48c190df161a3ae87b0773b71b925a772e1b91446fab001b0835401f03ab6`. Der Reviewer las Quellen, Original-G70-Daten und vorhandene Logs; keine zusätzliche Test-/CLI-/CPU-Ausführung.

Der gezielte Hostlauf behält die bisherigen 30 Roh-/Layout- und zwei Hookkontrollen samt Resultaten exakt bei. Eine vollständige 36er-Kette trägt zusätzlich die echten RF1000/G70-PCs, Bytes, Zeitstempel, Slot 5 und das 83-Takte-RX-Intervall. Fünf neue Negativfälle weisen tatsächliche STS-/IRQ-Überlappung, einen unbelegten Takt, fehlenden IRQ, fehlendes Byte und nicht benachbarten Store-PC ab. Der erste neue Hostversuch scheiterte an der Wahl des asymmetrischen synthetischen 176/177-Paars; nur die neue Fixture wählt nun das bereits vorhandene unabhängige 676/676-Golden. Erstlog und Erstpatch bleiben erhalten. Erfolgreicher Hostlog: SHA-256 `63f7711f88297d03bc8849e0523072fe0665206303b14c65f8c90e5f650abb56`; kompakter privater Abschluss `multi-review/timer-irq-boundary-fix/completion.json`, SHA-256 `74c02dcbd6903f1ad8043fa2bae037483616d0f2e9d2f8bda0666917d41288dc`.

Genau ein vollständiger Offline-Vierlauf verwendet die unveränderten Original-d162-Berichte mit ihrem ursprünglichen Producerquellbaum und den separat gepinnten reparierten Consumer. Kein Reporthash oder Produceridentitätsfeld wurde umgeschrieben; keine Firmware erneut ausgeführt. Alle übrigen gemeinsamen Funktions-/Klassen-ASTs und alle ursprünglichen Producerhashes werden vor dem Lauf geprüft. Der maintained vollständige CLI besteht 4×36 Maxima, nominale Perioden, Energie- und Timerbezüge sowie sieben Berichtskontrollen.

| Board | tatsächliche Timer1-Ränder | Starts / Transfers | Restfortsetzungen | größter beobachteter Guardzuschlag |
|---|---:|---:|---:|---:|
| RF1000 | 143 | 25 / 11 | 82 | 710 Takte |
| RF2000 | 162 | 26 / 10 | 100 | 724 Takte |
| RF2000v2 | 121 | 25 / 11 | 60 | 883 Takte |
| RF2000-X44 | 157 | 26 / 10 | 95 | 792 Takte |

Je Board sind alle 36 Publikationen und Verbräuche gebunden. Größter beobachteter Guard-Lesezeitpunkt bis ISR-Rückkehr: 112 Takte; kleinster beobachteter Abstand von Rückkehr bis festgeschriebenem Compare: 38 Takte. Diese Werte stammen aus den endlichen tatsächlichen d162-Spuren; sie sind keine neue allgemeine Deadline-/Arrival-/WCET-Grenze.

Vorprüfungsbericht `four-offline-preflight.json`, 245161 B, SHA-256 `36c282159471f1b69af8ca3cf0f4eff05a5a23503e3cbdc712955616294223ba`; getrennte Quellen-/Eingangsbindung `four-offline-preflight-binding.json`, SHA-256 `e5b930bb227d01c1749bae2ebd54ea6f2e47982ea4266847e403023da804d74c`; unveränderter Erstlauf-Log SHA-256 `934db8735cf458f90a16a41ff42f6b58ba0f7a58fdada915014fad13a57e29dc`. Die reguläre neue Main-Qualifikation und Gesamtpassivität folgen separat. Allgemeine Scopeflags bleiben false.

## Kleiner gepflegter Vertrag

`QueueEnergyBoundaries` bleibt der einzige Beobachter. `timer_commit_layout(image)` bindet tatsächliche Symbole, Zugriffstellen, vier Periodenstores und Helper-Returnsites an die authentifizierten Instruktionsbytes. Die bisherige `timerCommit.binding` bleibt erhalten. `verify_timer_commits(row, expected, blocks, layout)` konsumiert erst die bereits unabhängig geprüften vollständigen Nominal36-/Energy36-Erwartungen.

Für jedes wirkliche TCNT-Latchpaar gilt im ausdrücklich begrenzten No-Wrap-Fall `C = Low-Lesezyklus − Zählerwert`. High-Store und Low-Commit bleiben getrennt; der nächste Compare folgt aus den tatsächlichen TOP-Bytes mit `C_neu = C + TOP + 1`. Starts verwenden die unabhängig erwartete Periode. Ein kontinuierlicher Übergang verwendet den alten tatsächlichen Anker; eine spätere Periodenpublikation ist kein Ersatzanker. Fortsetzungen rechnen mit `Rest−1`. Nach jedem Commit muss das ursprüngliche nominale Ziel unverändert bleiben und beim Verbrauch exakt erreicht werden. Gespeicherte Epoch-, TOP-, Rest- und NextCompare-Felder sind ausschließlich Gegenchecks; der erste alte TOP beziehungsweise ein ausdrücklich inaktiver neuer Einstieg ist beobachteter Carry-in.

Die Zahl J kontinuierlicher Übergänge kommt aus der vollständigen disjunkten Aufteilung aller elf X-Nachbarpaare in `joins` und `stationaryPairs`. Für die vier belegten Pfadformen werden 36 Publikationen/Verbräuche, J Transfers, jeweils `36−J` Starts und stationäre Rückgaben sowie `72−J` Queue-Rückgaben verlangt. Die Fortsetzungen folgen aus vollständiger IRQ-Abdeckung. Das erlaubt sowohl elf echte Joins als auch den positiv nachgewiesenen Schutzfall G86/G90 mit zehn Joins. Während eines offenen Arms oder positiven Rests darf kein Rand fehlen; außerhalb einer offenen Kette werden keine ungemessenen Idle-Commits erfunden.

Der CLI-Adapter verlangt für Timerdaten ein passendes authentifiziertes Archiv und dessen vorhandene Extraktion. Archivdigest, getesteter Commit, ELF/HEX/Disassembly und DWARF-Bindung gehören zum tatsächlichen Report. HAL.cpp, CompareDeadline.h und StepExecutor.cpp/.h werden zusätzlich aus den vier tatsächlichen ZIP-Membern gelesen, ausschließlich um bekannte `#line`-Zeilen bereinigt und gegen die Gleichungsquellen gepinnt. Raw-Memberdigests bleiben sichtbar. Vorhandene oder angeforderte Timerdaten benötigen vollständige Records und beide 36er-Voraussetzungen; fehlende Daten erzeugen keinen erfolgreichen Timerbeweis. Historischer Producer und aktueller Validator werden getrennt gebunden.

## Ausgeführter unveränderter RF1000-Referenzfall

Raw-Report `a44da2bd87c0560e6d202bc64999c5881ada1f27846333b81188b121ebc16256`, tatsächliches 43291-Archiv 16486502188/SHA256 `a6548de6cdd46f00ff5f419392072fb960930ed2b5803a75b2b532c4f4a962b4`. Keine Firmware erneut ausgeführt, keine alten Reports geändert. Der bereits separat bewiesene passive Capture bleibt Eingabe; die neue Auswertung ist offline.

Erster vollständiger CLI-Lauf: 193 relevante Timer1-Ränder, 36 vollständige Periodenstores und nominale Verbräuche, elf Transfers, 25 Starts, 25 stationäre Rückgaben, 132 Fortsetzungen, 229 Latchpaare, 61 Queue- und 168 Correction-Rückgaben. Sämtliche nominalen Ziele stimmen exakt. 25 Guardverlängerungen betreffen ausschließlich stationäre Rückgaben, maximal 938 Zyklen. Größter gemessener Guard-Low-Read→ISR-Ende-Abstand 112 Zyklen; kleinste Ende→Compare-Reserve 38 Zyklen. Diese Zahlen gelten für genau diesen gespeicherten RF1000-Fall, nicht als allgemeine Schranke oder Vier-Board-Ergebnis.

Ergebnis unter multi-review/timer-commit-maintained-plan/timer-pilot-cli-first.json: 65997 B, SHA256 `ab68b201edf79f61573b04db498fa843f857b62aa15e2a405a117e8c077c4d59`. Während des 6,27-s-Laufs unveränderte Quellen: Consumer `7e0280d778d6b5b2c964042389b908b18a82029968d2bb4a73932098875364e4`, CLI `5779b11bd125d751d1e75ed2153ecaaf631745ce4fbbeeef7aa7ac5cf597c207`. Alle sieben Berichtskontrollen abgelehnt, einschließlich einzelner beziehungsweise vollständig entfernter Timerrecords. Der vorgeschaltete tatsächliche Layoutaufruf fand 46 Zugriffstellen, elf zulässige TCNT-Paare und zwei Helper-Returnsites; alte Observerbindung exakt erhalten.

Der unabhängige Adapterreview erkannte zunächst die fehlende direkte Kopplung der vier Root-Quellen an die ZIP-Member. Diese Lücke ist geschlossen; Reviewrecord `a3b9c9f3e28289eb6a83d32b72e93ad183b052d8b117835bbd9fe675a581ea4d` bindet den korrigierten CLI-Stand. Der unabhängige Consumerreview fand im oben genannten Quellenstand keinen konkreten Rechen-/Owner-/Vollständigkeitsfehler. Das ersetzt weder neue Hostkontrollen noch zukünftige tatsächliche Vier-Board-Captures.

## Gezielte Hostkontrollen und Reviewabschluss

Der eingefrorene Consumer blieb während der Testschärfungen unverändert. Neue Hostdatei SHA256 `9339e70ec5fefe46b1ed099db3a6fb1a8b5423fb8fd19a92062d5f7634d38beb`; finales Protokoll timer-host-review-final.log SHA256 `0e504fc54a78203ef4048c6da905530188d88640059cdc95c1125109a194e934`. Positive Fixtures verwenden unabhängige feste Erwartungen für alle 36 Generationen sowie J=11 und J=10. Die 30 Fehlerkontrollen decken Rohinstruktionen, Latchpaare, Compare-Commit, Rest-/Ankerrechnung, Owner, Quellenbindung und vollständige IRQ-Abdeckung ab. Zwei weitere Kontrollen sichern die einmalige gemeinsame Reader-Verkettung und unveränderte CPU-/RAM-Fingerprints.

Der unabhängige Review fand zwei konkrete Testlücken. Die erste Compare-Return-Mutation erreichte nur die frühere IRQ-Census-Prüfung; sie ändert jetzt Record- und zugehöriges IRQ-Ende kohärent und verlangt ausdrücklich die Ablehnung am verpassten Compare. Die zweite ergänzte Kontrolle erfindet ausschließlich in den tatsächlichen Records des geschützten J10-Falls einen elften Transfer G86→G90. Unabhängige Erwartungen und die zehn zulässigen Blöcke bleiben unverändert; die Ablehnung ist an den nicht zugelassenen tatsächlichen Übergang gebunden. Beide Lücken wurden nur im neuen Test geschlossen. Frühere PASS-Protokolle bleiben erhalten; kein nachträgliches Umdeuten ihrer Abdeckung.

Die bestehenden Energy-, Queue- und Junction-Prüfungen wurden jeweils einmal ausgeführt; alle bestanden und ihre Protokolle sind byteidentisch zu den eingefrorenen 1418-Vorläufen. Diese Kompatibilität ergänzt die gezielten neuen Gegenkontrollen und den gespeicherten tatsächlichen RF1000-Pilot, ersetzt jedoch keinen neuen Main-Push und keinen Vier-Board-Timernachweis.

Die Aufnahme in die bestehende CI ist ohne Workflowänderung belegt: firmware-check.yml ruft tools/task0003-baseline.py ohne AVR-only auf; dessen host_tests führt jede tests/*.py mit dem Python-Interpreter und check=True aus. Auch der neue Test wird damit einschließlich Protokoll und Fehlerstatus in das bestehende Canonical-Artefakt aufgenommen. Workflow und Runner sind unverändert.

## Bewusst offene Grenzen

Der erste gepflegte Vertrag erzwingt No-Wrap, nicht-pending Compare, Correction-Rückgaben null und die vier belegten Pfadformen. Positive CMP-Vorziehungen, Sticky-/Pending-Compare, Wrap, erschöpfte E-Retries und generische Cruise-Arms ohne neuen Periodenstore erhalten daraus keinen Nachweis. Der bestehende CompareDeadline-Arithmetikreplay bleibt separat erhalten.

Advance ist im Pilot aktiv. Ein nominales E-Timerziel ist kein identischer physischer E-Pulsabstand; die vorhandene E-Publikations-/Puls-/Drain-Prüfung bleibt maßgeblich. Die allgemeinen Deadline-, Full-Case-, sustained-20k-, thermischen, Stack-, Hardware- und Releasepflichten bleiben offen. Neue Ergebnisse stehen ausdrücklich unter `timerCommitScope`; bestehende allgemeine Scopeflags werden nicht umgedeutet. Keine generierten Rohbelege in Git, kein Flashen.

## Nächste Vier-Board-Abnahme: verbindliche Trennung der Befunde

Vier neue XE-Fälle werden auf dem tatsächlichen neuen Main-Artefakt einmal erfasst. Vor- und Nachhashes aller sieben Producer sowie ihre exakten Git-Blobs müssen gleich sein. Der vollständige CLI benötigt die beiden Timerarchivargumente, die verbindliche Timerprüfung und den tatsächlichen same-image FastRoot98-Beleg. Positive neue Timerdaten dürfen nicht als optionale, ungeprüfte Zugabe durchrutschen.

Die Wiederverwendung der fünf alten X-/Slow-Fälle ist eng begründet: im Streamdiff werden nur fünf Zeilen ergänzt, sämtliche neuen Pfade durch energy_boundaries beziehungsweise energy_before geschützt; die Instanz entsteht ausschließlich für xe-quarter-96. Der bloße Modulimport installiert keine Hooks. Tatsächliche Image-/Produktions-/Parameter- und übrige Producer-Gleichheit sind vor Wiederverwendung erforderlich. Originalberichte behalten ihre alten Identitäten; kein alter Bericht wird als neuer Capture bezeichnet. Eine reale Eingabe- oder Imageabweichung hebt diese Wiederverwendung für den betroffenen Fall auf.

Für vier frische XE ist nach getrennter echter Commit-/Archiv-/Imageauthentifizierung ausschließlich folgende Vergleichsprojektion erlaubt: rows[*].newGenerationEnergyBoundaries.records[*].timerCommit entfernen, zwei Producerhashes für g1_stream_linked.py und g1_energy_witness.py auf die alten authentifizierten Werte zurückprojizieren sowie oberste testedMerge-/archiveSha256-Werte in der Vergleichskopie explizit auf die Referenz abbilden. ELF/imageAuthentication, die übrigen fünf Producerhashes und alle Ausführungsdaten bleiben unverändert. Vollständig serialisierte Bytes müssen gleich den tatsächlichen1418-Referenzen sein; Rohberichte bleiben unverändert.
