# CU070 – X45-Abnahme und Integrationsreferenz

## Quellen und Aussagegrenze

Funktionsstand: **60232eb5c3197d85974d5314ce7b214894c65c26**, Tree 931e8beab65071a642ca33c7fdbe6672b3bb58a1, [PR260](https://github.com/Nibbels/Repetier-Firmware/pull/260). Tatsächlich getesteter PR-Merge: **031d82498b21bafd6777e8da529f2ce523862abb**, Tree 9e0bebbc13ecba0837065662e33df7afe8c853a1. Verifizierte Eltern: Main da643a555e496a18c63710b15b657df278cd1513 und der genannte Funktionsstand. Testmerge gegen PR-Head unterscheidet ausschließlich coordination/CLEANUP_TASKS.md. Spätere reine Koordinations- oder Dokumentationsstände sind keine neu gebauten Images.

**Worker-Abnahme bestanden.** Der Kandidat enthält die früheren genehmigten CU070-Runden plus die ausdrücklich beauftragte dauerhafte X45-CaseFan-Wahl Auto/Off. Verträge und gezielte lokale Nachweise stehen in der [Taskakte](CU-070.md). Die [Task0043-Komposition](CU-070-x45-task0043-composition.md) ist eine separat geprüfte Quellenvorbereitung, kein Bestandteil dieses CI-Merges. Die Produktion integriert ausschließlich Task0032/0039; gemeinsame Main-Images, Hardware, Flash und Release werden hier nicht freigegeben.

## Pflichtläufe

| Lauf | Exakter Quellenbezug | Ergebnis |
|---|---|---|
| [Canonical2811](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48877296618) | Testmerge 031d8249, PR-Head 60232eb5 | SUCCESS; Hostreplays, vier AVR-Recovery-Builds, A73-/IRQ-/Motion-/Transportprüfungen. |
| [Native1247](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48877296725) | Derselbe Testmerge | SUCCESS; vier Native- und vier tatsächliche CMake-Builds sowie exakter Paarvergleich. |
| [Supplemental1767](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48877296890) | Beide tatsächlichen Checkoutdateien nennen 031d8249 | SUCCESS; beide aktiven Jobs und Originalartefakte geprüft. Historische Varianten SKIPPED. |

Original-Checkoutlogs und Run-API bestätigen die Quellenbindung und completed/success. Keine Neustarts oder Cancels für diesen Stand.

## Tatsächlich geprüfte Buildarchive

| Artefakt-ID | ZIP-Bytes / Mitglieder | Veröffentlichter und tatsächlich berechneter SHA-256 |
|---|---:|---|
| 16573157440 – Canonical | 81.046.102 / 1.855 | 783a6f85e34c6581def29692c9c26b9b23faf3f81f27419337a517aea94140bd |
| 16574765962 – Native | 30.180.425 / 730 | 9db2db2bf298c188b3abde4625e78fc41be9b89c332e65149c9edf3b80583215 |

Beide Original-ZIPs wurden vollständig heruntergeladen und gelesen; sämtliche Mitglieder bestehen die CRC-Prüfung. Metadaten, Uploadlog und berechnete ZIP-Digests stimmen überein. Alle acht tatsächlichen ELF-/Map-Paare und sämtliche in beiden Summarys bezeichneten EEPROM-/HEX-/Bootloader-Images stimmen mit ihren deklarierten Hashes überein. Beide Summarys nennen denselben Testmerge und keine Fehler. Canonical ist standard-recovery mit Host/AVR aktiv, Core 1.8.6 und Mega2560-FQBN; kein Compilerexperiment.

### Quellen und Hostabdeckung

Alle **198 archivierten C/C++-Quellen/Header je Board** stimmen nach exakt verifizierter einzelner Arduino-Pfadzeile bytegleich mit den Git-Blobs von Testmerge und PR-Head überein. Keine fehlende oder unerwartete Quelldatei; die vier generierten INO-Einstiege enthalten ausschließlich die erwarteten Arduino-Ergänzungen. Das enthaltene Mesh-Reproduktionsbundle besitzt 145/145 korrekte Manifest-/Git-Hashes und den passenden Testmerge; ZIP-SHA256 462f6549b303530e467eb4e2abba891d2fd9dc394a27717aa66e40c600b993f2. Es ist kein vollständiges Hosttest-Quellenarchiv.

Hostinventar vollständig: **246/246 Python-Tests**, jeder genau einmal mit Ergebnislog; insgesamt 251 Kommandos einschließlich Compilerabfrage und zweier zusätzlicher C++-Compile/Run-Paare. Quellenbindung der Hosttests folgt dem exakten sauberen Workflow-Checkout und der tatsächlichen Kommandoliste.

Die tatsächlichen Logs bestätigen zwei CaseFan-Ownerprofile einschließlich echter Thermal-Fault-/Autotune-Zweige; 13 X45-Szenarien mit 26 GPIO-Beobachtungen ohne verpasste Deadline; je 1.685 Timerprüfungen und sechs Lifecycle-Übergänge; vier ASan/UBSan-UI-Profile; 50 Zubehörrollen; acht EEPROM-Storageprofile mit erhaltenen 145.190/151.382 Cut-/Torn-/Bitflip-Fällen; vier EEPROM-Protokollprofile mit 63/82/82/66 Hostfeldern. Drei Protokollprofile prüfen den tatsächlichen CaseFan-Modus und seine ursprüngliche Deadline bei M206-Nachbaränderungen. Ein identisches Readonly-Echo bleibt zulässig, eine echte Änderung wird abgewiesen.

UI und Teile des Storage-Replays verwenden aufgezeichnete bzw. modellierte Owner-Schnittstellen. Der EEPROM-Protokolltest komponiert den tatsächlichen CaseFan-Owner. Canonical communication-format wurde ohne --ubsan ausgeführt; der gesonderte lokale UBSan-Nachweis wird nicht dem Canonical-Lauf zugerechnet.

### Buildpaar und CMake

Der vorhandene tools/task0039-compare-builds.py wurde unabhängig erneut auf **den beiden endgültigen Original-ZIPs samt den oben genannten Digests** ausgeführt: Exit 0, alle vier Boards allDifferencesResolved=true, sechs Negativkontrollen abgewiesen. Die vollständigen Images sind nicht byteidentisch. Erklärte Änderungen RF1000/RF2000/RF2000v2/X44: 474/759/779/640 Bytes; je 216 Stubs und 15 Switchtabellen im vorhandenen Vergleichsmodell. 51 Firmware-Translation-Units pro Native-Build; der zusätzliche generierte Arduino-Wrapper bleibt die einzige Einheitenabweichung, kein Arduino-Core-Archivmember wird eingebunden.

Die sechs erhaltenen Negativkontrollen betreffen unerwarteten Core-Archivmember trotz neu berechnetem Map-Digest, Arduino-Headerabhängigkeit im Native-Build, falschen Objekt-Hash, unerwartetes ausführbares Byte, veränderte Far-Jump-Zielmenge und verändertes Konstruktorziel. Die entsprechenden Fehlermeldungen unter negativeChecks sind erwartete Kontrollbefunde.

Der im Native-ZIP enthaltene frühere Paarbericht bezeichnet dessen internes ZIP vor dem abschließenden Upload. Dessen äußerer Digest wird deshalb nicht mit dem finalen hochgeladenen Native-ZIP verwechselt; der unabhängig wiederholte Vergleich bindet ausdrücklich die endgültigen zwei Digests.

Vier CMake-Reports sind an denselben Testmerge gebunden. Ihre vier ELF- und acht HEX-/EEP-Hashbezüge stimmen mit den tatsächlichen Native-Dateien überein; Sections, Ressourcen, Recovery-Textbytes, NoInit-Grenzen und Padding wurden an diesen Images nachgerechnet. Die gemeinsamen Metadaten einschließlich 28 Toolchain-Hashes stimmen überein. Je Board sind 51 Compile-Commands, 51 tatsächliche Objekte mit passenden Audit-Hashes, 51 Dependency-Dateien und 74 zur Map passende Link-Inputs vorhanden. Die über vier Boardprofile 196 unterschiedlichen Firmware-Dependency-Blobs stimmen mit Git 031d8249 überein.

CMake ruft dasselbe Native-Buildskript auf und ist kein unabhängiger zweiter Compiler. Der geprüfte Workflow vergleicht seine HEX-Ausgaben vor Übernahme des Reports. Separate CMake-Maps und Input-Audits sind nicht als Dateien im ZIP enthalten; ihre abweichenden Report-Hashes werden nicht als nachgewiesene Bytegleichheit oder lediglich normalisierte Pfadabweichung ausgegeben. Ausschließlich diese beiden Target-Hashfelder unterscheiden sich zwischen CMake- und Native-Reports.

### Gelinkte Berichte und verbleibende Grenzen

Die 23 vorhandenen Berichte (A73 und 22 direkte task0032-JSONs) wurden im Original-ZIP geprüft. Alle 22 expliziten Commitfelder nennen 031d8249; in 14 Berichten stimmen die direkt geprüften vier ELF-Verweise mit der Summary überein. A73s zusätzliche Map-/Imagebezüge stimmen ebenfalls. Die 158 Quellhashes des Tool-Motion-Berichts sind gegen die Git-Blobbytes des Testmerges geprüft. Der gemeinsame Archivverweis 25dc52ef…0454bc8 bezeichnet den vorherigen Workflow-Snapshot a73-input.zip, nicht das finale Canonical-ZIP.

A73 enthält archiveFailures=[]; Decimal32 und FastRoot98 haben je Board 3.437 bzw. 622 Fälle ohne numerische Abweichung. Weitere vorhandene Ergebnisfelder: Ramp 64 Endpoint-/135 Cap-Fälle, CMP/Digitflow/Queue-Packs 2/1.944/224 Datensätze, Linked Energy 29 Pfade plus je fünf Queue-Energy-/Join-Ergebnisse, Transport auf allen Boards RX/UDRE 83/84 Takte und konkrete Pfadbezüge. Tool-Motion enthält zehn Direct-, vier Reset- und sechs Pressure-only-Wake-Fälle; Z-Chain und Advance-Debt enthalten die gebundenen Traces. Diese Angaben bezeichnen die jeweiligen Berichtsfälle, keine allgemeine Lastabdeckung.

Die bestehenden offenen Pflichten bleiben ausdrücklich erhalten: A73 reviewedOwners=false, releaseProof=false, timer1FullInvocationWcet=null und task0036StillMandatory=true. Auch IRQ-/Serviceberichte ergeben keine abgeschlossene Gesamt-WCET-Freigabe. finite-window-demand enthält noch nicht vollständig zugeordnete Nachfrage für Advance, LeaseTimer3, MotionTimer1 und Foreground; conditionalDemandFits, conditionalSlackCycles und motionCapacityCycles bleiben null. Keine zertifizierte freie CPU-Kapazität daraus ableiten. Shared-Period allDenominatorsExecuted=false bleibt sichtbar. compare-tail besitzt Commit-/Adressbezug, aber keinen eigenen ELF-Hash; planner-window ist ein Selftest mit 18.432 Fällen ohne eigenes Commit-/ELF-Feld, conditionalCpuBound=null und releaseProof=false. Beide sind keine eigenständigen Image-Zertifikate. Mechanische, thermische und konkurrierende Gesamtlastfreigaben folgen daraus nicht.

## Gemessene Ressourcen und Recovery

Vergleich ausschließlich gegen Runde2-Head fe1db7dd031b1df0df250f0ba384d665ef9949fa, Testmerge 2b9df4ea3edca17e136487a91ee730374d14023a. Dessen Canonical2804/Native1240/Supplemental1760 sind SUCCESS. Tatsächlich heruntergeladenes Canonical-Artefakt 16559739111: 81.015.920 Bytes, ZIP-SHA256 f9b779a8449a1faa6456f44e0a96a03ce350228be21ebf61d5791d204fcf70a0; CRC und vier tatsächliche ELF-/Map-Hashes geprüft. Dieser Vorgänger dient als Ressourcenbaseline; keine nachträgliche vollständige Paarabnahme dieses Vorgängers behauptet.

| Board | Flash vorher | Flash jetzt | Differenz | Globaler SRAM jetzt / Differenz | SRAM vor Stack |
|---|---:|---:|---:|---:|---:|
| RF1000 | 242.424 | 242.424 | 0 | 4.382 / 0 | 3.810 |
| RF2000 | 249.682 | 249.876 | +194 | 4.523 / 0 | 3.669 |
| RF2000v2 | 249.642 | 249.836 | +194 | 4.543 / 0 | 3.649 |
| RF2000-X44 | 244.728 | 244.940 | +212 | 4.391 / 0 | 3.801 |

Alle Angaben in Bytes aus den tatsächlichen gelinkten Images; SRAM vor Stack ist kein vollständig qualifiziertes Stack-/Laufzeitbudget. Die vorhandene Modusvariable wird wiederverwendet.

Vier Recovery-Prüfungen behalten Eintritt 0x20000, 256 Byte Padding in beiden zugehörigen Angaben und je 36 Bootfälle. Bootloader-Hash unverändert: 081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b. Renewal-Audit bei 16 MHz: Timer3/Timer5/Lease-Leaf für RF1000 und X44 230/80/135 Takte, für RF2000/v2 245/80/150 Takte; Guard 1.024 Takte. Das sind die abgegrenzten Linked-/Auditangaben unter ihren vorhandenen Voraussetzungen, keine neue physische oder globale Echtzeitfreigabe. Die laufenden Task0032-/Task0036-Gesamtpflichten bleiben erhalten.

## Supplemental-Artefakte

| Artefakt-ID | ZIP-Bytes | Veröffentlichter und tatsächlich berechneter SHA-256 |
|---|---:|---|
| 16570770580 – compare-phase-clock | 10.549 | c8c19781f7873c619bb03dc57cd727b3390bc812bdc1828948d0177767478cfb |
| 16569378970 – archived-linked-costs | 43.437 | 49e9a28ba7cae0c2ada5f8da43e97ac260f1034031decf3ddccf43736612d3a0 |

Beide Original-ZIPs heruntergeladen; acht Mitglieder CRC-fehlerfrei. Alle 14 enthaltenen Quellhashes stimmen mit den tatsächlichen Git-Blobbytes sowohl des Testmerges als auch des PR-Heads überein. Uploadprotokolle, Artefaktmetadaten und unabhängige Berechnung stimmen überein.

Aktiver Phase-Clock-Job 150309283024: C++11/O2/UBSan mit unabhängigem Zeitoracle; 3.200.000 Operationen, 76.836 zugelassene Flanken, 991.480 zurückgestellte Fälle, 336.149 Zusammenfassungsfälle und 465.151 mehrdeutige Samples; keine vorzeitige Zulassung.

Kostenjob 150309282578 bleibt historisch: Schema1, vier Boardprofile, 16 Zusammenfassungen, 1.440 Modellzeilen. Step-/Receiver-Quellen c1db668629ceebdb880399fdc8cf9e6f9583d910 / 635aa34c877dfb3adb62beee95ff08d8c71a466c; Transport 4cdb22106e66c02f86dffeb3f49a6a15506c2038. Isolierte historische Stichproben und affine Schätzungen ersetzen keine aktuelle Gesamtlast-/Echtzeit-/P0-Qualifikation. Weitere historische Jobs sind SKIPPED.

## Selektive externe Sicherung

Begründung: Genau die beiden finalen Buildarchive dienen als notwendige Vergleichsreferenzen für die noch ausstehende gemeinsame Main-/Task0043-Integration. Kein zusätzlicher Export der Zwischenläufe, reproduzierbarer Supplemental-Modelle oder separat kopierter Git-Quellen. Keine generierten Payloads in Git.

| Referenz | Dauerhafter Nextcloud-Pfad | Erfolgreicher Transfer |
|---|---|---|
| Canonical / Artefakt 16573157440 | Repetier-Firmware-Archive/new-evidence/CU-070/canonical-2811-031d8249-artifact-16573157440.zip | [Run48885859330](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48885859330), Requestcommit fc997e2c34251274d785e6b11d4de8f5bd78892b |
| Native / Artefakt 16574765962 | Repetier-Firmware-Archive/new-evidence/CU-070/native-1247-031d8249-artifact-16574765962.zip | [Run48886167128](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48886167128), Requestcommit 65acffb3f8458a1f06176d67b35d57b611c7cf64 |

Beide Transfers durch die unveränderte dokumentierte Einzelrequest-Bridge: PUT 201, write_readback PASS; Upload und Rücklesung stimmen in Bytezahl und SHA-256 exakt mit den oben geprüften Originalen überein. Die privaten Ergebnisartefakte wurden tatsächlich heruntergeladen, CRC- und Inhaltsprüfung durchgeführt: 16573382422 (737 Bytes; SHA256 fdf5ce14af3fb4af9c1942d74d54da98244e6759defaf92c0f777988bd06cf28) und 16574132269 (731 Bytes; SHA256 2d81663277239c31ca7a129c932a60345a055fdee39d94c7f51fbebb332f5122). Vorausgehende Verzeichniserstellung: Run48879146796, mkdir_status 201, tatsächlicher Ergebnisinhalt PASS.

## Übergabe

Funktions-Head 60232eb5 bleibt unverändert. Dieses ausschließlich dokumentarische Postimage samt aktualisierter Taskakte und Kompositionshinweis wird separat gepinnt und aus PR/Main-Queue verlinkt; vorhandenes CU056/CU067/CU068-Übergabemuster. Task0032/0039 übernimmt die Abschlussprosa bei der Integration und qualifiziert seinen tatsächlichen gemeinsamen Integrationspush nach dem geltenden CI-Vertrag. Keine neue Ausnahme von Prüfpflichten; kein weiterer permanenter Branch. CU070 ist HANDOVER, nicht bereits auf Main integriert.
