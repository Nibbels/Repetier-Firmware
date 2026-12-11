# Task0032: CU067 auf qualifiziertem Präfix-Main

## Einstieg und Abnahmekriterium — 2026-12-11

**Frage:** Bleiben der vollständig qualifizierte CU067-Boot-/Versionsvertrag und der neue Main-Präfix-/Fullqueue-Vertrag auf denselben tatsächlichen vier Images gemeinsam erhalten? Abnahme erst nach vollständiger regulärer Push-CI (Canonical, Native/CMake/Paar, Supplemental), tatsächlicher Quellen-/Imagebindung, Ressourcen-/Timingvergleich, frischen unveränderten CU027 72/72 und allen neun festgelegten G1-Fällen. Keine Worker-Imageabnahme auf die neue Kombination übertragen.

Vorheriger qualifizierter Main ist `7bc4f990c7d71b13a95e006aab141c9e466ef106`; [vollständige Abnahme samt selektiv gesicherter kanonischer Referenz](Task0032-main-2768.md). Aktueller Integrationsparent `a0dd2463f193a178491e4ba8ecc840848e1a0f27` ist ausschließlich ausgeschlossener Markdown-Nachfolger. Worker-Codehead `f2ba83588104b60e38dff585ba2fb1c1894d6200`, seine zwei finalen Dokumentpostimages `16313f9df6da004b0469cf3a695041e650bfd5ae`; [vollständige Worker-Abnahme und Referenzarchive](../cleanup/CU-067-evidence.md). Beide Originaleltern bleiben durch den echten Merge nachvollziehbar.

## Komposition und gezielte Prüfung

22 Workerpfade einschließlich der abschließenden Abnahmenotiz. Außer der gemeinsam betroffenen `tools/task0032/foreground_fixture.py` sind sämtliche übernommenen Worker-Code-/Testblobs einschließlich Modi exakt gleich 16313. Alle nicht betroffenen Main-Quellen/Modi bleiben erhalten. Die neue Owner-Koordinationsprosa wird fortgeschrieben; kein weiterer Produktionskandidat.

Die gemeinsame Foreground-Datei hat SHA256 `8126d24f63a31bfb0516f3f221a16fe624a8fe12dff9e316ac3e27ce5d978776`: AST von `main_entry` gleich CU067, `same_observed_call` und `boundary` gleich Main. Damit bleiben Bootsuffix-Authentisierung und echte Callframe-/Fullqueue-Beobachtung gemeinsam erhalten.

Gezielt auf der Komposition bestanden: `tests/task0032-foreground.py` mit 16 Gruppen; `tests/task0032-g1-activity.py` mit sechs positiven Ownershipfällen, 31 Partition-, acht Layout-, sechs physischen Frame-Kontrollen und drei echten Boundary-Abschlüssen; `tests/boot-eye.py` mit 16x4/20x4, je 4800 Animationsphasen, 56 Startup-/Fault-Pfaden, Bed-only-/Late-fault-Vorrang sowie abgewiesenen Altlogo-, fehlenden Menü- und versteckten Bed-Recovery-Mutanten. Dies sind lokale Kompositionskontrollen, kein Ersatz der vollständigen Push-CI.

Die unabhängige Übergabeprüfung bestätigt zusätzlich die tatsächlichen vier Workerarchive/CRCs, 77 Git-Bäume, 792 gestagte/140 Runtime-/14 Supplementalquellen, tatsächliche Images und CMake/Paarprüfung samt sechs Negativkontrollen. Alle 20 Worker-DMS-Fälle enthalten genau 96 committed Reads im wirklichen ersten Hardwarefenster. Kompakter Prüfrecord SHA256 `03cebcb0d7fff4de6c692b991e198b4877f76412de71abc50864502c696e993b`; keine neuen Worker-CPU-Läufe. Der feste DMS-Stimulus muss mit dem neuen Main-Präfix erneut auf den kombinierten Images bestehen.

## Abgenommenes exaktes Main-Programm

**DONE für den vereinbarten CU067-Entwicklungsumfang:** `336a0c6aff0f269957e970d366e531da954f9d6c`, Tree `0fc1e30aedb043c96ca497fcee0d77e0841419e1`, Eltern a0dd2463 und16313f9d. PR254 ist tatsächlich geschlossen/merged. [Canonical #2770](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544834), [Native #1206](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544937) und [Supplemental #1726](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544826) sind SUCCESS, jeweils event=push/Attempt1/exakter Head336a. Nachfolgende ausgeschlossene Markdown-Koordination ist kein neuer Build.

| Tatsächlich geprüftes Artefakt | ID | Bytes | SHA256 |
|---|---:|---:|---|
| Canonical |16473424466|80926326|`031d11211cd939dda499d2cbedffff6938b9ebafecc0d3d671f79e3eb95fb8d4`|
| Native |16474466103|30163412|`3ed0b3d4405ba2d0b5bc765c3b682120f6f92a712ca61ea45e84f742b8c59228`|
| Supplemental linked |16472865470|43437|`7d182e78951538e10d4476af4c1f007f05eabfa0817904b17010b45b4aaa7111`|
| Supplemental phase |16471689665|10549|`170b358566bd79a757858e380b0441af10e7ea85649b99d8f63578db521391d3`|

Alle Archive mit tatsächlichen Bytes und CRC geprüft. 141 Runtimequellen,792 gestagte Firmwarequellen,780 Native-Abhängigkeiten,204 Objektdateien und14 Supplementalquellen gegen exaktes Git gebunden;40 tatsächliche ELF-/Map-/Image-Hashes,28 A73-Hashes sowie22 Pflichtberichte mit160 weiteren Bildbindungen bestätigt. Vier CMake-Berichte binden die tatsächlichen Native-Bilder. Unveränderte unabhängige Original-Paarprüfung: vier Boards und sechs Negativkontrollen PASS;710/783/725/766 unterschiedliche Anwendungsbytes vollständig erklärt. Finales Native-ZIP und das von CI verwendete Zwischen-ZIP werden getrennt gebunden.

| Board | Flash B | Delta zu7bc | SRAM statisch B | Delta | Abstand Bootloader B | bedingt frei B |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 |242136|-126|4382|+1|11816|2032|
| RF2000 |249390|-142|4523|+1|4562|1801|
| RF2000v2 |249350|-146|4543|+1|4602|1781|
| RF2000-X44 |244448|-142|4391|+1|9504|1938|

Recovery-Margen bleiben256 B, alle36 Recovery-Bootfälle je Board bestehen. Die zusätzlichen SRAM-Bytes gehören zu uid. Hergeleitete Foreground-/IRQ-Stacks1642/136,1731/137,1731/137,1726/137 B, bedingte Leases22868/23725/23725/23112 Clocks und Foreground-Heatergrenzen924/1197/1197/998 Clocks bleiben gleich. Je Board sind sämtliche5820 numerischen Group1-Klassenwerte,192 Admission-Endpunkte und5823 Path-Budget-Zahlen gleich7bc; vollständige cumulative/settled Admission-Strukturen ebenfalls. Die64 Schleifenkomponenten stimmen als benannte Multimenge einschließlich Offset/Counter/Inkrementabstand überein;13 rohe Timingdifferenzen entstehen nur durch Reihenfolge. Tatsächliche CRT-Änderung: je eine zusätzliche Konstruktorinstruktion, RF1000 235→236, sonst233→234; Pre-main-Stack unverändert5 B. Keine Behauptung gleicher Gesamtbootzeit oder physisch gemessener Stackhochstände.

## Frische Funktionsnachweise

Boot-Hosttests auf16×4 und20×4: jeweils4800 Animationsphasen,56 Startup-/Fault-Pfade und drei abgewiesene Mutanten. Neuer authentisierter Bootsuffix und vorhandene Präfix-/Fullqueue-Verträge einschließlich sechs kompilierter Präfixmutanten bestehen gemeinsam.

Alle20 Linked-DMS-Fälle enthalten alle96 committed Reads im ersten tatsächlichen Hardwarefenster, exakter Inhalt/Index, kein Verlust, FIFO≤2. Fester Start1936000 Clocks, Periode640, Completion616; kleinste Endreserve3660 Clocks. Die frühere Workerreserve wurde nicht übernommen.

Frische CU027:24 Capture+48 Report=72/72 auf vier aktuellen ELFs; vollständige Ergebnisdictionaries exakt gleich7bc. Ergebnis69391 B, SHA256 `e8019d7f7673b214eb92d718a76fec7d6be3bec6802eac7baa024fc641dc6226`. Unveränderter archivierter17161-B-Treiber `f1e22837936cf02fa9250fa73554be23a21fe46defbdf541fb9a48efa6a57f4e`; zusätzlicher Stack maximal43/51 B, Maskierung9 und RX-Präfix98 Clocks im deklarierten seeded-fit/caller-report-UART-Umfang. Kein physischer Scan oder gemeinsamer Schedulerbeweis.

Ursprüngliche G1-Matrix9/9, SHA256 `f36b58d633e5df609d186b3e53dea50c2c083d454c613dac9e5cf05d0765d423`: X/XE auf vier Boards plus RF1000 Slow/Fullqueue. Alle96 Kommandos/ACKs/Commits, physische Ledger, Queue/RX/TX/FIFO-Drain sowie deklarierte Scopechecks bestanden; alle neun Reportdigests, tatsächliche ELF/HEX und sechs exakte336a-Observerquellen unabhängig gebunden.

Separat gesicherte additive Observeruntersuchung auf Git a6301607: dieselben neun tatsächlichen336a-Imagefälle mit sieben Observerquellen nochmals bestanden, Matrix `92d2ce8c6bfb436caba64b5e8b20a20a71f08d95b55beecaf21eabd6f1d3c788`. Vollständige alte Berichtprojektionen nach ausschließlich neuer Modulprovenienz, Driverdigest und XE-Energiefeld bytegleich; Vergleich `7e09ea08074a2de66a900bef365cccb61a0d0fa5dd7684bea49201df018f9c1d`. Je Board unabhängiger fester12/36-Energie-/Periodenumfang mit20 Grenzen,12 Initialarmen,12 Prä-Verbrauchszuständen und vier Joins bestanden; Numeric-Record `738af4d613fa69207fb99b99ead453c245438099e65ab02e5cbbe3f13bc8c7e9`. Eigenständiger Byte-/Git-/ZIP-/Image-/Numeric-Audit15305 B, `f4dcbf7bb418208c5cbc1167ac94315a103c0f6ca1527d17c575f8ab5ad87535`. Alle203 Repetier-Blobs/Modi unverändert. Diese Vorbereitung ersetzt weder die ursprüngliche Mainabnahme noch eine spätere Push-CI; Fullcase- und Arm→Timer-Deadline-Beweis bleiben false. Sie ist die fertige Vergleichsbasis der folgenden Nullschrittuntersuchung.

## Aufbewahrung, Entscheidung und Fortsetzung

Unabhängiger vollständiger Abnahmerecord58424 B, SHA256 `69ee51fd7da2b037be1c32ee9144d7a077479af8bbafe643f9ee4a4c8c1a0d0c`; kompakte Prüfauswertung6208 B, `de96af1d578746a617dc010e5d644dc8ba7a23725295c83f9d9a25614102f446`. Generierte Reports bleiben außerhalb Git; dieser gepflegte Text bewahrt die entscheidenden Identitäten und Ergebnisse.

Selektiv gesicherte Referenz: `Repetier-Firmware-Archive/new-evidence/Task0032/main-2770-336a0c6a-artifact-16473424466.zip`. Grund: aktuelle gemeinsame Energy-Witness-Referenz und bevorstehender Nettovergleich der Nullschrittvorbereitung. Requestcommit `7070112e876d49ad54f07a72de7f9540bf5ca3cc`, [Transfer #29](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48687154433) SUCCESS. Tatsächliches Receipt16475041184,740 B, SHA256 `b5d8c1169d70dd515e2ff69aa2f5e68a4b132259317506cb500089ff88e4ee0c`: CRC, PUT201,80926326-B-Upload/Readback mit identischem031d1121-Hash unabhängig bestätigt. Kein redundanter Native-Upload.

**Entscheidung:** CU067 auf diesem gemeinsamen Main DONE. Fortsetzung gemäß aktuellem Task0032-Einstieg mit dem kleinsten Nullschritt-Distanzkandidaten und vorhandenem Energiebeweis. Globale WCET/Stack-/20k-/heterogene Exact-Period-/Hardware-/Releaseabnahme, RF1000 progressGrantDiagnostic=false sowie A73-/Native-Overflow-Voraussetzungen bleiben offen. Kein Flash oder Branchlöschen.
