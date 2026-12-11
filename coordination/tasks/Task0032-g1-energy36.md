# Task0032: Passive Energiezustände für alle 36 XE-Generationen

## Wiedereinstieg — 2026-12-11

1. **Ziel / offene Abnahmefrage:** Der gleiche passive Timer1-Beobachter prüft alle 36 Initialarme und Konsums sowie elf kontinuierliche Übergänge des unveränderten XE-Falls bei exakt erhaltener alter Zwölf-Projektion. Vorbereitung und unabhängige Review sind abgeschlossen; die exakte gemeinsame Main-Push-Qualifizierung ist noch offen.
2. **Letzter qualifizierter Main / Referenz:** `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f`, [exakte vollständige Abnahme](Task0032-g1-pacing.md#exakter-main-bb7--abgenommen), Canonical2774/Native1210/Supplemental1730 SUCCESS. Seine 20 tatsächlichen kanonischen ELF-/Imagemitglieder sind gleich der bereits gesicherten 2e9-Referenz. Diese unveränderten 2e9-Images wurden für die vier gezielten neuen Captures verwendet.
3. **Gesicherte Vorbereitung / Teilabnahme:** Capturequelle lokal763542918 ist treeidentisch mit remote5cefa621; die abschließende reine Provenienzkonstante und Taskakte lokal683f5d444 sind als [beb8a026](https://github.com/Nibbels/Repetier-Firmware/commit/beb8a026bce88c8addd1e6bcfe0ebed104378825) gesichert. Vier tatsächliche Captures, alle bisherigen 27 plus16 neue Hostkontrollen, hermetische Importregression, Junction-Test, historische20/36-Ergebnisgleichheit und fünf zusätzliche tatsächliche Berichtsmutanten bestehen. Die unabhängige Review bestätigt sämtliche144 erwarteten Zustände, den vollständigen Owner-/IRQ-Census und die vollständigen alten Reportbytes nach ausschließlich ausgewiesener Projektion. Keine offene Änderungsforderung.
4. **Nächster Schritt / Gate:** Der alleinige Task0032/0039-Integrator übernimmt die geprüften Postimages gemeinsam mit Nominal36. Anschließend normale exakte Main-CI und tatsächliche Quellen-/Image-/CU02772-/neun-G1-Abnahme mit36 Nominal-/Energieprüfungen. Selektive Aufbewahrung anhand tatsächlicher neuer Bild-/Belegidentität entscheiden; die notwendige2e9-Referenz ist bereits vorhanden. Vorbereitungs- und Captureabnahme ersetzen dieses offene Integrationsgate nicht. Keine Arm-/Deadline-, Vollfall-,20k-, Hardware- oder Releasefreigabe.

## Vertrag

Der bestehende Beobachter liest bereits vor/nach jedem Timer1-Aufruf; nur die feste Auswahl entscheidet über die Speicherung. Alle 36 verwenden dieselben Snapshots und dieselbe Owner-/IRQ-Zuordnung, einschließlich transienter Pointer-Auswahl ohne aktive Generation am Rand. Das vollständige Ergebnis benötigt den passenden tatsächlichen sqrt-Zeugen und die vollständige unabhängige 36-Nominalherleitung; fehlende Voraussetzungen werden verworfen. Alte selected12-Berichte behalten ihren bisherigen 20-Nominal-/12-Energieumfang ohne neuen Wurzelbeleg, bei exakt gebundener historischer Producerquelle über `--root`.

Für jeden Ein-Schritt-Slot sind Energie und Wurzel des bereits ge-armten Endes `exit²` und `exit`, der Horizont ist `ceil(maximum²/(2*acceleration))`. `queuedRate` bezeichnet vor Konsum den tatsächlichen Eintritt, bei kontinuierlichen Übergängen einschließlich der korrekten quantisierten Fortsetzung. Restdreiecksnenner und gespeicherte Endwurzel bleiben getrennt. Stationäres Retirement darf alte Clock-/Direction-Werte behalten; Rate und Exitreserve sind null. Verzögertes E-Retirement bleibt erlaubt.

Die neuen 2e9-Spuren enthalten 193/196/121/194 relevante Timer1-Ränder auf RF1000/RF2000/RF2000v2/RF2000-X44; die alte Auswahl speicherte jeweils20 für zwölf Generationen. Diese Zahlen sind konkrete Referenzdaten, keine universelle Längenvorgabe. Vollständigkeit folgt aus den tatsächlichen Owner-/IRQ-Listen.

## Gezielte lokale Prüfungen

`tests/task0032-g1-energy-witness.py` bewahrt alle 27 bisherigen Mutanten und ihre Ergebnisse. Die 16 zusätzlichen Ablehnungen betreffen ungleiche Fortsetzungsraten in beiden Richtungen, X-/E-Horizonte, falsche Energie bei gleicher Ganzzahlwurzel, ausgelassene G2-/G94-/Wait-/Transient-Ränder, den Restdreiecksnenner als falsche Endwurzel, Retire-Reserve sowie fehlende/unvollständige 36-Nominalvoraussetzungen. Eine synthetische Zeitleiste mit echter Wiederverwendung von 24 Slots und verzögertem E-Retirement wird durch zwei Instanzen desselben Observers ausgewertet; ihre Zwölf-Projektionen sind identisch. Im tatsächlichen Replay bleibt genau eine Instanz.

**Reproduzierter Importfehler:** Der neue Dispatch lud nach `declared_oracle` mit historischem f7-Root dessen altes `g1_energy_witness` und scheiterte am dort fehlenden `project_boundaries`. **Korrektur:** Den aktuellen Validator vor der Producer-Root-Auswahl laden und seinen tatsächlichen Digest separat ausweisen. **Regression:** Ein frischer Python-Prozess mit kollidierendem historischem Modul bestätigt die unveränderte Zwölf-Auswertung. Keine Legacy-Hashliste. Der bestehende Junction-Hosttest besteht ebenfalls unverändert.

## Tatsächliche Capture-Teilabnahme

Exakt `xe-quarter-96`, die vier Boards und die bisherigen E-/TX-Ordnungen; keine weitere Last oder Baseline-Wiederholung. Tatsächliches Archiv `artifact-16477873358.zip`, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`, tested SHA `2e9e7b0512919882cc2726b284339f30bd508017`. Alle 203 Repetier-Blobs und Dateimodi sind exakt gleich; die sieben Observer-Digests sind vor/nach identisch. Der bereits vorhandene authentifizierte Wurzelbeleg hat SHA256 `af59b6ac3c50c2682ca8067f84c10ac88e106c9c6d27e0d8484fe3e1f595637c`; keine weitere Wurzel-CPU-Ausführung.

Die vier Originalaufnahmen liegen im Arbeitsbereich `diagnostics/energy36-2e9/`, die Prüfbelege in `multi-review/junction-next/`. Tatsächliche Datensätze:

| Board | Timer1-Ränder | SHA256 der neuen vollständigen Aufnahme |
| --- | ---: | --- |
| RF1000 | 193 | `68c83f3c3deb4a9c7e19c80d4802c6cd5360344e6b7ec9f1e8dc97dbcfe54df8` |
| RF2000 | 196 | `9f8ecd8dfa8f1794e144047a6393ae70d47179eb530bd55bb021ef148c39a318` |
| RF2000v2 | 121 | `7dd9febf6c19f6cafd95b80f3a53c70b45f651765d5315fc4ab169239123df2c` |
| RF2000-X44 | 194 | `73664f47b57bea58bbbf2b0f7a2cd311107e48a119ae0f03407ede2b176c6e21` |

Die endgültige Auswertung `energy36-maintained-scope-final.json` hat SHA256 `798b989f226bf871febe796bc49d2cf6f1488609fcff689d1b5f5c2876f2b366`; der tatsächliche Verifierdigest ist `26c4d19834c369d57b3c12a2768a8f8362e1edf00472806a3db42c1cbe8d6536`. Die einmalige Präzisierung des Felds `energyExpectationSource` benennt beide Erwartungswege und den gemeinsamen Terminalcap-Helfer. `energy36-final-provenance.json` (`3e1bd9487966be7f3fcfc609382f0296ea013c7afed600c95d904d3cfe9eb004`) bindet vollständige Wertegleichheit zum ersten CLI-Ergebnis, identische übrige AST-Knoten und unveränderte sieben Capture-Observer; keine neue CPU-Ausführung.

`energy36-passive-identity.json` (`7c1733e37bbf98c01355aaa0180be588f74d42ed950eb33b81a1307ba72d6935`) belegt byteidentische alte Gesamtberichte nach ausschließlich Energieauswahl/-Record-Projektion und Rückprojektion der beiden geänderten Observer-Digests. Sämtliche 20 alten Ränder für zwölf Generationen bleiben je Board exakt erhalten; alle übrigen fünf Observerquellen bleiben unverändert.

`energy36-actual-controls.json` (`fe9aef701ecdc227fb4bd88fced715e50c6696e2361b46acd2ecb38dbc70ee4e`) verwirft fehlenden Wurzelbeleg, falsches ELF, ausgelassenen G2-Wait, G94/v2-Nenner 478 als Clockwurzel sowie den tatsächlichen Übergang mit kopierter 140 statt 141. Der vollständige CLI verwirft zusätzlich seine vier bisherigen Berichtsmutanten. `armToTimerDeadlineBoundaryObserved`, `fullCaseExactPeriodProof` und `releaseProof` bleiben false.

## Unabhängiger Abschlussreview

Der vor der Implementierungslektüre festgelegte vollständige Sollsatz ist durch `82be55932b0ea886afbf4052e9932fd9c700d5c21d9d88ae64e411f476591806` gebunden. Die unabhängige Prüfung verwendet den neuen Validator nicht zur Bildung der Erwartungen:144 Zustände,144 Initialarme,144 Konsums,144 physische X-/E-Basisbindungen und44 Same-Timer1-Übergänge stimmen. Der separat rekonstruierte Census enthält132/135/60/133 reine Same-owner-Warte-Records zusätzlich zu den61 Start-/Konsum-/Join-Rändern je Board. Alle20 alten Records und die vollständigen ursprünglichen Gesamtberichte werden bytegleich projiziert. ZIP, vollständige ELF-Dateien und sieben Producerquellen sind direkt gehasht.

Tatsächlich enthalten diese vier Captures keine ausschließlich transienten Pointer-Records und keine nach dem E-Konsum weiter gehaltenen E-Owner. Diese zulässigen Formen sind gezielt synthetisch geprüft und werden nicht als hier gemessen bezeichnet. Die Snapshot-/before-vector-ASTs und alle27 früheren Kontrolloperationen sind erhalten. Nachträgliche Provenienzänderung ist exakt auf die eine Konstante begrenzt; finale CLI-Werte unterscheiden sich allein im angekündigten Text und zwei Verifierdigest-Feldern.

Finale Codebindungen: Periodenprüfer `26c4d19834c369d57b3c12a2768a8f8362e1edf00472806a3db42c1cbe8d6536`, Energy-Observer/-Validator `ede26b5ac5628fdee405034d64d2ca01d837176480a206dd057f197d21b0c52b`, Stream-Driver `d3ec1d691ede20d8f346824c7bfb248172b29976841fb33aa8ac36467a498ab5`, gezielter Hosttest `a366caad76c491bec919a64f4264bcdc562a9011be7da39d8a3b2dcbeb591bd1`. Der Review gibt diesen begrenzten gemeinsamen Integrationsumfang frei; normale exakte Main-Gates bleiben erforderlich.
