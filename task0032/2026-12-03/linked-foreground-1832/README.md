# Task0032 — Retention des tatsächlichen Main-/IRQ-Checkpoints

## Maßgeblicher qualifizierter Stand

**Quelle `30a9a38a402eeb67c8ef6a609b6e3a14420a01b2`**, Tree `1e375196971c0176fb53e2f79cb2cfb3a5d674e0`, Parent `3ad16afcfa982a5e7374b6d578edbfdf97bfbf0d`. Dieser Retentionsstand belegt die erfolgreiche exakte Push-CI des neuen Foreground-Checkpoints. Die mitarchivierten Commit-Dokumente mussten vor dem Push die neue CI noch als ausstehend beschreiben; für ihren inzwischen abgeschlossenen Qualifikationsstatus gelten diese Provenienz und die originalen Rohberichte.

| Workflow | Nummer | Run | Ergebnis |
|---|---:|---|---|
| RFx000 firmware | #1832 | [47148687002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687002) | success |
| RFx000 native AVR candidate | #268 | [47148687000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687000) | success |
| Task0032 simulation checks | #788 | [47148687046](https://github.com/Nibbels/Repetier-Firmware/actions/runs/47148687046) | success |

`provenance/ci-query.json` hält den exakt abgefragten Commit und das Ereignis `push` fest. `workflow-runs.json`, `jobs.json`, `ci-artifacts.json` und der vollständige Canonical-Joblog belegen die aufgeführten Läufe. Die beiden aktiven Zusatzjobs sind erfolgreich; die übrigen optionalen Zusatzjobs wurden regulär übersprungen. In beiden neuen Artefakt-Summaries ist `failures` leer. Native- und CMake-Recovery-Prüfungen sowie der Vergleich der exakten Canonical-/Native-Paarung sind erfolgreich.

Dies ist ein **endlicher Entwicklungscheckpoint, `releaseProof=false`**. Es wurde keine Firmware geflasht und kein Hardwareversuch ausgeführt. Die Produktionsfirmware und ihre 40 finalen Image-Dateien bleiben bytegleich zum qualifizierten Vorgänger #1831/#267. Die neue Fähigkeit liegt im bestehenden Diagnose-Interpreter, Dispatcher und den eng begrenzten Fixtures.

## Was die originalen Berichte belegen

Alle bisherigen Board-Felder von `linked-advance-debt.json` sind nach Entfernen ausschließlich des neuen Feldes `jointForegroundCases` exakt gleich #1831. Das umfasst auch die 16 bisherigen Joint-Peripheriefälle. Die bestehenden IRQ-Boardobjekte sind unverändert; beim Transportvergleich wird nur der durch Buildpfade bedingte Disassembly-Hash separat behandelt. A73-, Native-Paar- und CMake-Nutzdaten bleiben gleich. Die einzeln geprüften Änderungen der oberen Beschreibung-/Provenienzfelder sind in `comparison/top-level-review.json` festgehalten.

Alle 40 ELF/HEX/BIN/EEP-Mitglieder stimmen in Größe und SHA-256 mit den unveränderlichen Vorgängerzuordnungen überein. Map und Disassembly stimmen nach den bereits gepinnten temporären Pfadnormalisierungen überein. Ressourcen und Recovery-Merkmale sind unverändert:

| Board | Flash in Byte | Statisches SRAM in Byte | Gegenüber #1831 |
|---|---:|---:|---|
| RF1000 | 244030 | 5775 | unverändert |
| RF2000 | 250408 | 5739 | unverändert |
| RF2000v2 | 250412 | 5857 | unverändert |
| RF2000-X44 | 246348 | 5754 | unverändert |

Der unabhängige Vergleich steht in `comparison/comparison-1831-current.json`. Er verifiziert außerdem die tatsächlich enthaltenen Native-Objekthashes und hält dort verbleibende Objektänderungen separat fest; die finalen Images bleiben exakt gleich.

## Die 32 neuen Fälle

Vier Boards laufen mit jeweils zwei deklarierten Warmzuständen und vier Kombinationen der ADC-Start-/TCNT-Lesereihenfolge. Der tatsächliche Main-PC, der reale CRT-Callerframe und der Stack bleiben zwischen IRQs erhalten. Dieselbe Opcode-Maschine führt die Main-Anweisungen und realen Handler aus. Die Return-PC-/Frame-Prüfung, SREG-/Far-Register-Erhaltung und tatsächliche erste Anweisung nach RETI sind Teil dieses bestehenden Ausführungspfads.

Jeder Fall enthält zwei vorbereitete 96-Slot-Segmente mit Advance 1310, Limit 5000, ECMP-Verhältnis und CMP-Ziel null. Das angebotene RX-Muster umfasst 96 vollständige Kommentarbytes. Alle 96 tatsächlichen UDR-Leseereignisse stimmen in Wert und Reihenfolge mit den realen Foreground-Ringzugriffen und Tail-Writes überein. Der finale Rohbericht exportiert RX-Head/Tail=96, Lossflags=0, TX-Head/Tail=0, Command-Queue=0 und UCSR0B=`0x98`; der unabhängige Prüfer kontrolliert diese Werte in **allen 32 Fällen**.

Jeder Fall führt 400 PWM- und 100 Overflow-Handler aus, konsumiert 400 ADC-Samples, publiziert zwölf ADC-Blöcke und schließt genau einen tatsächlichen Thermal-Aufruf samt regulärem Feed, OCR5A-Commit und WDR in strenger zeitlicher Reihenfolge ab. Die Firmwarezeit endet bei 102 ms plus 50 Bruchteileinheiten. Die Temperature-Controller publizieren die erwarteten Rohwerte, gültige Historie und Board-spezifische Temperaturen bei Ziel und Integral null. Die angenommene Warminitialisierung und ihre Grenzen sind im Originalbericht und in `source/coordination/tasks/Task0032-foreground.md` dokumentiert.

| Board | Abgeschlossene Main-Runden | CPU-Zyklen gesamt | Stackmaximum in Byte | Längstes beobachtetes I-clear | Max. PWM-Flag bis Rearm | Max. TOV0 bis Ack | Min. FIFO2-Nachfolgerspielraum |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 275 | 1639834–1639981 | 264 | 630 | 864 | 826 | 885 |
| RF2000 | 273 | 1641370–1641380 | 271 | 630 | 704 | 857 | 724 |
| RF2000v2 | 273 | 1639171–1639762 | 274 | 630 | 678 | 923 | 889 |
| RF2000-X44 | 275 | 1640849–1640857 | 269 | 630 | 889 | 1093 | 897 |

Alle Zeitspalten sind CPU-Zyklen. Die I-clear-Intervalle enthalten auch den tatsächlichen Hardware-Eintritt und das RETI-Ende. Diese Werte sind Beobachtungen der endlichen Fälle, keine globale WCET-, Stackreserve-, Masken- oder Durchsatzgrenze. Thermal-Aufrufintervalle enthalten dazwischen ausgeführte Interrupts.

### Unabhängige Ordnungskontrolle

Der Prüfer `foreground_observations.py` liest die vollständigen Rohfälle. Alle vier globalen Ordnungskombinationen jeder der acht Board-/Phasengruppen sind nach genau angegebenen Feldausnahmen vollständig gleich. Er hält die Ausnahme-Pfade in `ignoredPaths` fest. Bei ADC-Koinzidenzen bleibt insbesondere der Schreibzeitpunkt erhalten; nur der Startzeitpunkt darf sich um exakt 128 Zyklen verschieben, und dieselbe Verschiebung muss zu den zugehörigen protokollierten Start-/Completion-Ereignissen passen. Es gibt 10 verschiedene ADC-Start-Koinzidenzen und 1 TCNT-Lesefenster über die acht Gruppen.

Ausgenommen sind nur die deklarierten Ordnungsnamen, die gewählte TCNT-Beobachtung samt logischer Zugriffsgrenze und die einzeln geprüften ADC-Zeitpunkte. Alle übrigen Felder, inklusive realer Funktionszeiten, Interrupts, RX, GPIO, Maskenintervalle und CPU-/SRAM-Enddigest, stimmen exakt überein. Globale Früh-/Spätordnungen decken keine beliebigen gemischten Entscheidungen an jedem Ereignis ab und identifizieren keine unbekannte Silizium-Busreihenfolge.

### Erhaltene strikte X44-Ablehnung

Der frühere eingefrorene Kandidat C wird unverändert bewahrt: Der tatsächliche `LDS r20,0x0094` bei PC `0x26ef0` erreicht Timer3 im Intervall [1613824,1613825] nach 393 PWM-Services. Das strikte Modell lehnt diese Koinzidenz ab. Der Rohfehler, alle damaligen Quellenhashes und eine vollständige Quellrekonstruktion sind unter `research/root-development/candidate-c/` enthalten. Die später ausdrücklich parametrisierten Früh-/Spätfälle ersetzen diesen negativen Beleg nicht; andere unzulässige Zugriffe und Koinzidenzen bleiben ausgeschlossen.

## Ausgeführte Reproduktion und portable Werkzeuge

Die ausgeführte Wiederholung mit den exakt archivierten finalen Quellen besteht: **32/32 vollständige Fallobjekte sind mit dem originalen CI-Rohbericht exakt gleich**. Es werden keine Felder für diesen Vergleich normalisiert. Beide gepflegten Host-Tests `task0032-avr-peripherals.py` und `task0032-foreground.py` wurden dabei ausgeführt; die Quellhashes blieben während des Laufs unverändert. Laufzeit: 179.049 Sekunden. Der Ergebnisbericht ist `reproduction/local-foreground-reproduction.json` (SHA-256 `0b88282306c91560dbab9254b929ba39bb74e971865a46edeb34254e493e643a`).

`replay_cases.py` verwendet die archivierte Opcode-Maschine und das bestehende Fixture. Seine Eingaben sind der Quellordner (`--source`), die vollständigen Python-Quellpins (`--source-pins`), das unveränderte #1831-Retentions-ZIP (`--predecessor`), eines der beiden ausdrücklich gepinnten Image-ZIPs (`--images`), die Fallauswahl (`--case-set`) und der Ergebnisort (`--out`). Für `foreground` kommt der vollständige finale gehostete Bericht als `--expected` hinzu; `--maintained-tests` führt die beiden gepflegten Host-Prüfungen aus. Für `old-joint` liefert der gepinnte Vorgänger die 16 erwarteten alten Fälle. Dies beschreibt die reproduzierbare Schnittstelle und ist keine Aufforderung an den Owner, einen späteren Befehl auszuführen.

`verify_retained.py` prüft Mitgliedshashes, aufgezeichnete CI, die unabhängigen Rohdatenbeobachtungen und die vollständige final-source-Reproduktion. Mit dem Vorgänger-ZIP prüft er zusätzlich alle alten Boardobjekte direkt. Er rekonstruiert außerdem die vier vollständigen Kandidat-D-Rohberichte bytegenau. Der Verifier kann ein ausgepacktes Paket oder dessen ZIP über `--package`, den Vorgänger über `--predecessor` und einen optionalen Ergebnisort über `--out` annehmen. Diese Integritätsprüfung führt selbst keinen Firmwarelauf aus.

`restore_snapshot.py` stellt Kandidat-C-/D-Quellen über das jeweilige `source-reconstruction.json` aus den enthaltenen gehashten Dateiobjekten und unveränderten Vorgängermitgliedern wieder her. Die benötigten Argumente heißen `--package`, `--descriptor`, `--predecessor` und `--out`; das Zielverzeichnis muss neu sein. Die Rekonstruktion beider vollständigen Quellmengen wurde ausgeführt und ist im separaten Source-Restoration-Bericht belegt.

## Vollständige historische Rohdaten ohne unnötige Duplikate

Die vier Kandidat-D-Berichte werden nicht auf ausgewählte Maxima reduziert. `research/root-development/candidate-d/raw-reconstruction/candidate-d-delta.json` enthält sämtliche ursprünglichen Top-Level-Metadaten und jede strukturelle Felddifferenz der kompletten damaligen Fälle. Zusammen mit den finalen gehosteten Fallzeilen stellt `reconstruct_candidate_d.py` die exakten früheren JSON-Bytes wieder her. Der rekonstruierte Gesamtbericht muss jeweils dieselbe Größe und denselben SHA-256 wie das Original besitzen. Die Eingaben sind `--final-report`, `--delta` und ein neues Ziel `--out`; der Capture-Modus dient nur der dokumentierten Paketerstellung.

| Historischer Bericht | Vollständige Bytezahl | Strukturelle Patchoperationen | Exakt rekonstruierter Original-SHA-256 |
|---|---:|---:|---|
| RF1000 | 12904552 | 24 | `13caf3c975f79c0dc0123ad8c2fa850572a8ad7e08226a755832090c5dd85014` |
| RF2000 | 12839953 | 32 | `de5ec00a1e8dbaf3d4dcf8a31d20114b0cd3253d69e0294ddc81da35ec39e953` |
| RF2000v2 | 12849274 | 32 | `1c12c8653823bcfadf6a41635911f75df83815f5f1b7143cff3c52f9f47e0063` |
| RF2000-X44 | 12892418 | 24 | `0cd35eb7cab417e74d2abf05264b0c8c6c406722033112994b2c44ce8a81f9f1` |

Die vollständigen Quellpins von Kandidat D und der ausgeführte Vergleich seiner 16 alten Joint-Fälle bleiben separat enthalten. Die frühen Root-`*-first.json` sind vorläufige Entwicklungsausgaben ohne vollständigen damaligen Quellsnapshot; sie werden ausdrücklich nicht als Beleg für den finalen Stand verwendet.

## Unabhängige Reviewpakete und Versionen

| Paket | Erhaltene Arbeit | Versionsgrenze |
|---|---|---|
| `research/dispatch` | Ausgangsmodell-/Boundary-Prüfung, neun gerichtete Fortsetzungsgruppen, 512 tatsächliche Overflow-Kontexte und 36 Main-CALL-/Timer1-Kontexte; Treiber, Rohberichte und exakte lokale Quellen | Baseline 3ad16afc und getrennte Kandidaten A/B; kein Umbenennen der früheren Ergebnisse in finale CI |
| `research/main` | Originale Main-Präfix-/DMS-Komponentenforschung, vier DWARF-Layouts sowie ein ergänzter realer RF2000v2-Lauf | Präfixe auf #1829 mit 3ad16afc-Werkzeugen; semantische Prüfung auf separat eingefrorenem Rootstand |
| `research/main/review_current/overlay` | Geprüfte Quellrekonstruktion aller 109 damaligen Dateien über Git-Basis plus Patch | 103 unverändert, fünf geändert und eine neue Datei; historischer Driver und Ergebnis bleiben byteunverändert |
| `research/peripherals` | Expliziter 16-Bit-Lesevertrag, acht Thermal-Komponentenläufe und 4088 Preview-Vergleiche | Isolierte ältere Komponenten ohne Main-/IRQ-Chronologie |
| `research/peripherals/current_adapter_audit` | Reale Main-/DWARF-Endzustände, X44-Strict-Ablehnung, Früh-/Spätvergleich und negative Guard-Prüfungen | Zwei lokale Source-Overlays gegen 3ad16afc; vollständige gehashte Manifeste |
| `research/peripherals/retention_observations` | Unabhängige Auswertung sämtlicher 32 Kandidat-D-Rohfälle ohne weitere Replays | Fehlende damalige finale TX-/Queue-Felder bleiben ausdrücklich als nicht roh verifiziert markiert; endgültiger Bericht wird separat geprüft |
| `research/root-development` | Strikte Kandidat-C-Ablehnung, Kandidat-D-Altvergleich, vollständige Source-Pins und verlustfreie D-Rohrekonstruktion | Lokale Entwicklung; klar vom finalen hosted Replay und dessen kompletter Wiederholung getrennt |

Die alten Main-Entry- und Thermal-Komponententreiber werden über ihre im Vorgänger archivierten Mitgliedshashes referenziert. Unveränderte vollständige ELF- oder Tools-Kopien sind dafür nicht erneut erforderlich. Der historische Main-Review-Driver nutzt dokumentierte Workspace-Pfade; sein separat enthaltener Source-Verifier ist portabel. `research/versions.json` und die Originalmanifeste halten jede dieser Grenzen maschinenlesbar fest.

`next-step-research/main/NEXT_DMS_TWI.md` ist eine getrennte statische Fortsetzungsnotiz auf Quelle 30a9a38a mit unveränderten Image-PCs aus 3ad16afc. Sie ordnet die ersten wirklichen DMS-/TWI-Transaktionen und weiterhin offenen Hardwarezeitannahmen ein; sie fügt diesem Checkpoint keine ausgeführten Fälle oder Qualifikationsbehauptungen hinzu.

## Originalartefakte und unveränderliche Abhängigkeiten

Dieses kompakte ZIP ist **nicht** das unveränderte GitHub-Actions-Artefakt. Es bewahrt ausgewählte originale Rawreports und Hostlogs bytegenau sowie die vollständige Provenienz und Zuordnungen der unveränderten Images.

| Familie | Artifact-ID | Original-ZIP-Bytezahl | Original-ZIP-SHA-256 |
|---|---:|---:|---|
| canonical | 15749607534 | 41094025 | `b5081e4b01a558eebb4e68199d24a2f8fd4f72a533ceb35c16cc088ba9417814` |
| native | 15751330098 | 26808553 | `33bc4e17a544e269933fa824f384190e51d7dffd6490fa48f5a7e5b2f2971cf0` |

Vorgänger: Archivecommit `dddccbb7f84765ae046a759d3cfa3a07e4a4d8eb`, Pfad `task0032/2026-12-03/joint-peripherals-1831/joint-peripherals-1831.zip`, SHA-256 `65123c95ba87d065f31be3e59338d19c612a0533b867e268081177e4c3e72da4`. Er bewahrt die qualifizierte Quelle 3ad16afc, Canonical #1831 und Native #267. Deren Original-ZIP-Hashes sind `958ba4266c056f4c4679928e4edd86b5cf77ca6a0ef8712b704447d4ad27ff81` und `e31c2f01aad45a4b0ac9c8294cf9d954ae704134fd5562530d1936008ae9aab6`.

Die unveränderten ausführbaren Canonical-Images sind auch im ausgewählten #1825-ZIP am Archivecommit `ff08330b064b40742c76e99fb52977b72a6799d5` erhalten: Pfad `task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip`, SHA-256 `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`. Das bezeichnet den älteren Container; die 40 Mitgliedszuordnungen und der neue exakte Artefaktvergleich belegen die Identität der tatsächlich verwendeten Imagebytes bis zum neuen Checkpoint. Unveränderte komplette Binaries werden in diesem Paket nicht dupliziert.

## Finale Quellidentität

Alle 17 Python-Abhängigkeiten stehen unter `source/` und sind in `source-pins.json` erfasst. Sie stammen direkt aus dem unveränderlichen Git-Objekt des qualifizierten Pushs, nicht aus einem späteren Arbeitsbaum.

| Zentrale Quelldatei | SHA-256 |
|---|---|
| research/task0032-step-output/linked_timer1.py | `cfb6ff024803c8cb00a84d23bed2ebb17b832f15bbdc3e3ba6ed9518ca73467a` |
| tools/task0032/nested_e_linked.py | `3eb16939091c10fdfc5b7c863a948c205115fa3086a000c8164e7574a9328937` |
| tools/task0032/foreground_fixture.py | `6e7d9193d8051d818faca714d5116da358e93b748925cfee655054b88e1fb3ec` |
| tools/task0032/peripheral_fixture.py | `4e234f5d8a0524c9030f63cff3da5ed80f9e511e1ce58166d031e5d8107822bc` |

## Weiter offene Aufgaben

Die bedingte Warminitialisierung beweist weder einen kalten Boot noch einen ausgeführten EEPROM-Load oder eine kalibrierte Host-Zulassung. Die Queue ist vorbereitet; Kommentarverbrauch belegt keine G-Code-/ACK-/TX-Last oder nachhaltige Druckrate. Der echte DMS-Pfad läuft vor seiner ersten TWI-Transaktion bei 120 ms; TWI-Zugriffe, spätere Druckwerte und Schutzreaktionen bleiben offen. Allgemeine UI-Arbeit, reale thermische Anlage, beheizte Lease-/Expiry-Szenarien, Hardware-Watchdog-/Resetverhalten, beliebige gemischte Eventordnungen, vollständige Phasenräume, E/ECMP-Lag, globale Reaktions- und Maskengrenzen, Stackabschluss, P0 und sämtliche übrigen Task0032-C–H-Gates sind durch diese Fälle nicht geschlossen.

**Keine Release-, Flash-, Hardware- oder Geschwindigkeitsfreigabe. `releaseProof=false`.**
