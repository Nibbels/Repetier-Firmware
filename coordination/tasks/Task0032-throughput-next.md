# Task0032: nächster begrenzter Durchsatzversuch

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Kann ein begrenzter Kopierbatch für die bereits erkannte Binary-Payload in `pendingEmergency` die tatsächliche eigene Arbeit senken und jede Frame-/Klassifikationsgrenze sowie alle bisherigen Servicepunkte erhalten?
2. **Qualifizierte Grundlage:** [2e9 und KEEP-Entscheidung](Task0032-zero-distance.md); [bb7 mit identischen tatsächlichen Programmbildern und frischen Replays](Task0032-g1-pacing.md#exakter-main-bb7--abgenommen). Neun bestehende2e9-Spuren wurden ausschließlich offline ausgewertet, keine neue Firmwareausführung.
3. **Gesicherter Stand:** Priorisierung abgeschlossen, kein Produktionskandidat implementiert oder leistungsabgenommen. Die laufende nominale/Energie36-Prüferweiterung bleibt zuerst abzuschließen. Vollständiger Priorisierungsrecord `7fa4a7902e163b3c36ccdc94f72a64e3391f6147dc0d5c3604b256a31a434f4b`, private Analyse `be2094b53a975912478a82da6a9013546c5be3358c42412bf2aa6b65b4c9acda`, neunfach gebundene Traceauswertung `f3efcf30e256ada3d69da57cc4fdeeab1140279d454c8ea70253fe8b04fff1ff`.
4. **Nächster konkreter Schritt:** Als sole Task0032/0039-Produktionseigner den kleinen zustandslosen Batch isoliert vorbereiten. Zuerst Byte-/Längen-/Klassifikationsgleichheit an tatsächlichen Batchgrenzen, anschließend gelinkte Eintritts-/Byte-/Austrittskosten und reguläre gemeinsame Qualifizierung prüfen. Kein semantischer False-Cache, keine Verschiebung der Servicepunkte. Ein positiver Bruttoanteil ist keine Einsparungszusage.

## Warum dieser Ansatz zuerst kommt

Alle neun akzeptierten Spuren zeigen exakt104 eigene Clocks zwischen zwei inneren Payload-RX-Loads desselben bereits erkannten Frames, ohne IRQ-Anteil, Framewechsel oder anschließende Checksumklassifikation. Wirebytes, fortlaufende Ringindizes und Zahl vollständiger Klassifikationen wurden gegen die vorhandenen Ledgers gebunden.

| Vorhandener Fall | Innere Payloadintervalle | Bruttoarbeit, Clocks | Anteil am ACK-Fenster |
|---|---:|---:|---:|
| RF1000 X |1996|207584|4,95 %|
| RF1000 XE |10327|1074008|16,66 %|
| RF2000 XE |10335|1074840|16,22 %|
| RF2000v2 XE |4564|474656|9,02 %|
| RF2000-X44 XE |10423|1083992|16,43 %|

Diese Werte enthalten weiterhin notwendige Loads/Stores/Index-/Looparbeit. Batchsetup und -austritt kommen hinzu; reale Einsparung und neue Queue-/IRQ-/RX-Phasen müssen am Kandidaten gemessen werden. Der vollständige RF1000-XE-Preview klassifiziert793 Frames; die Checksummen kosten262015 Clocks. Ein bloßer Rücksprung bei bekannt unvollständigem ersten Frame betrifft in RF1000 X/XE je nur einen343-Clock-Aufruf und ist kein eigener sinnvoller Leistungsschritt.

## Quellenvertrag und gezielte vorhandene Prüfungen

Ein Batch braucht einen tatsächlich begonnenen Binaryframe: Länge positiv, binary gesetzt und bekannte erwartete Länge größer als die aktuelle Länge. Nach Ordinary setzt der vorhandene Preview nur die Länge null; alte binary-/expectedLength-Felder dürfen den nächsten Header oder ASCII-Wechsel nicht überspringen. Die V2-Textlänge bleibt bis zur bisherigen Fünftbyte-Regel unbekannt.

Kopierzahl durch fehlende Framebytes, verbleibende Bytes des erfassten RX-Snapshots und lokale Kapazität96 begrenzen; Differenzen vor Summen bilden. Der vollständige Frame wird weiterhin vor dem Kapazitätsabbruch klassifiziert. Neuer Header, ASCII und unbekannte/inkonsistente Länge behalten den gemeinsamen Framer. Resend-/Zeilen-/Modusprüfung, Checksumme, Borrowed-Text, Markerpräfix, ACK-/Sessionzustand, Snapshotumfang, Ring-Wrap und finaler Loss-Fence bleiben erhalten. ISR-Append darf den erfassten Snapshot nicht vergrößern; keine kanonischen Bytes konsumieren.

Bestehende tatsächliche Serialtests: `serial-emergency-prefix.inc` mit prefix-preview-partial/consume-refill/aba/resync/append/loss/no-read/hostile-prefix; `serial-emergency-priority.inc` mit V1/V2/extensions/binary-ASCII-switch/reset-line/duplicate/gap-before-stop/borrowed/partial/scan; `serial-protocol.cpp` mit BinaryFrame-Größen,96-Byte-Grenze,Textlängen80/255 und bounded-receive; tatsächlicher Runner und Mutanten in `serial-protocol.py`. CU040 `callerBoundaries` prüft bereits582 Read- und574 Preview-Schnitte an tatsächlichen Callern: ASCII/Binary95..97, alle kanonischen Teilframes, Klassifikationsanzahl und unveränderte RX-/Framezustände. Sein Klassifikator ist bewusst ein Beobachtungsstub. Neue Header nach Ordinary und das fehlende letzte Binarybyte besitzen ebenfalls bestehende echte Serialfälle. Keine zusätzlichen allgemeinen Grenzvektoren oder erneuten Baseline-Captures erforderlich.

**Ein verbleibender Integrationsfall:** Der unabhängig festgelegte V2-M112-Wireframe `82 10 00 00 70 00 03 40` wird nach122 kanonisch gelesenen Newlines bis einschließlich seines Vier-Byte-Headers kanonisch gelesen. Der leere RX steht dann bei Tail126, die bekannte Framelänge ist8. Drei Payload-/Checksumbytes werden vor dem Snapshot angeboten, das letzte Byte wird über den vorhandenen Nach-Snapshot-Hook angehängt. Die erste Servicevisite muss ruhig bleiben, die zweite ohne kanonisches Weiterlesen resetten. Damit werden bekannter Teilframe, Payload-Wrap und feste Snapshotgrenze mit dem echten Klassifikator gemeinsam geprüft. Der bisherige Scan-Wrap liegt im Header; der bisherige Append-Fall kehrt bereits im Markerfilter zurück. Vollständige Quelleninventur `binary-batch-test-coverage.md`,8849 B/SHA256 `ba695432875dac9288ac95ce07aba9a1e0872d6dfc299dd9174d30e280309682`, privat unter `multi-review/throughput-next/`; keine Firmware-/CPU-Ausführung für diese Inventur.

**Vorhandenes Limit-Control erhalten:** Der CU040-Mutant darf nicht nur den bisherigen äußeren Guard verkürzen, während ein neuer Batch direkt zur Klassifikation eines vollständigen96-Byte-Frames springt. Ein gemeinsames lokales Limit muss Kopierkapazität und Abbruch steuern. Der vorhandene Binary96-Fall wird vor ASCII erreicht und muss am vorgesehenen Preview-/Klassifikationsassert scheitern; keine neuen Grenzfälle, kein Timeout als Ablehnungsbeleg. Nur die Batchkapazität zu verkürzen kann Nullfortschritt erzeugen. Beim Kandidaten ist außerdem genau der geänderte Previewspan von21 ACK-Quellenpins in `joint-chain-window.py` nach Review neu zu binden; alle übrigen Pins und Ownershipkontrollen bleiben erhalten. Keine Umstellung dieser Tests vor der vorhandenen Produktionsquellform.

## Danach verbleibender Core-Bedarf

Die288 RF1000-XYZ-Projektionen kosten in den beobachteten X/XE-Fällen jeweils416748 eigene Clocks. Fehlendes Achsfeld erlaubt keinen ungeprüften Skip: Direct-Versatz, Endstops, finite-Grenzen, Wobble, Jog-Bias und quantisierte Plannerposition gehören zum Vertrag. Extrusion- und CheckedMove-Unterkosten nicht nochmals zum G1-Parent addieren.

Die zusätzliche Quellen-/Traceprüfung findet genau eine Projektion je Achse, keine doppelte vollständige XYZ-Passage. Zwei wiederholte Prüfblöcke umfassen im bestehenden RF1000-Programm zusammen6048 statisch hergeleitete Bruttoclocks pro96 G1, keine gemessene Nettoeinsparung. Der Compiler nutzt die scheinbar doppelten Wobble-Additionen bereits gemeinsam. Ein späterer enger Kandidat braucht den tatsächlich numerisch nullen Korrekturoffset und ausbleibendes nominales Clipping; weder deaktivierte Profilamplituden noch eine leere Active-Maske allein sind ein ausreichender Ownerbeweis. Direct-Ziele können sich durch Timer1-Endstops ändern: bestehende kurze Achssnapshots erhalten, nicht zu einem größeren IRQ-Block zusammenziehen. Offline-Beleg `projection-costs.json`, SHA256 `ad99c0cd37651c743562d42497ad31b6f3f9e34d9d9039585bdbe75113b25d04`, privat unter `multi-review/projection-budget/`. Kein Produktionskandidat und keine neue Firmwareausführung; der Binary-Batch bleibt zuerst.

Die vollständige beobachtete G1-Arbeit beträgt1243681/1477175 Clocks, gegenüber1075200/1382400 Clocks reinen20k-Wirebudgets. Dies begründet weitere Vorbereitungs-/IRQ-Reservefragen, keine universelle Untergrenze oder WCET. Der Fall mit voller Queue bleibt gesondert bewegungsbegrenzt. Keine20k-/Hardware-/Releasefreigabe aus dieser Priorisierung.
