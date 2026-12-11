# Task0032: Passive Energiezustände für alle 36 XE-Generationen

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Alle36 passiven Energiezustände und vollständigen nominalen Perioden des deklarierten XE-Falls sind auf vier tatsächlichen Main-Images abgenommen; alte Ergebnisse und Auswahl bleiben exakt projizierbar.
2. **Letzter qualifizierter Main:** Main `43291e7de11ef49515fbb282c48845c6bc75c43d`, Canonical2776/Native1212/Supplemental1732 SUCCESS/Attempt1. Tatsächliche Quellen-/Image-/Timingabnahme, frische CU02772 und neun G1-Fälle bestanden. [Vollständige exakte Abnahme](Task0032-g1-energy36.md#exakter-main-43291--abgenommen). Alle20 kanonischen ELF-/Image-Dateien und M115 sind gleichbb7 und der bereits gesicherten2e9-Referenz; neue Archiv-/Source-/Reportidentitäten bleiben getrennt.
3. **Gesicherte Ergebnisse:** Je Board36 unabhängig hergeleitete Maxima,36 nominale Perioden,36 Initialarme/Konsums und elf Same-Timer1-Übergänge; die alte12-Projektion mit20 Records und vier Übergängen bleibt exakt erhalten. Aktueller Auswertungsrecord `af4a70a3a6ed9fdf29a54b22065e19bfbdc91d1344e8db902aa7da0a7c139aa9`, neunfache Matrix `79dc6efb6490fdad49e1bc50a12ddd70a985fd65a125ec3626a0d5418d072364`. Vollständiger unabhängiger Abnahmerecord `ff5f1f156997bfbfa6f4c22537070db3096082028e6de67f7d82fcdc579c96fc`. Die tatsächlich relevanten Timer1-Ränder sind193/196/121/194; keine neue Firmware-/Timersemantik. Sämtliche bisherigen und gezielt ergänzten Kontrollen bestehen.
4. **Nächster Schritt:** Dieser deklarierte Teilumfang ist abgeschlossen. Der [begrenzte Binary-Batch](Task0032-throughput-next.md) ist der nächste Produktionsversuch. Die bestehende [Arm→Timer-Commit-Frage](Task0032-g1-deadline.md) ist getrennt konkretisiert; keine globale Kadenz-/20k-/Hardware-/Releasefreigabe. Dieser ausgeschlossene Prosanachfolger trägt die geprüften unveränderten Build-/Testinputs weiter und behauptet keinen neuen exakten Build.

## Exakter Main 43291 — abgenommen

Commit `43291e7de11ef49515fbb282c48845c6bc75c43d`, Tree `aacbe831269ddbc064c8f2a7dc128b5ff714ea5e`; wahre Eltern daedc675a und beb8a026. Sechs exakt geprüfte Tool-/Testpostimages sind integriert. Alle203 Produktionsdateien und Modi sowie die Workflows bleiben unverändert; fünf Stream-Observer bleiben gleich, zwei erweitern nur die passive Auswahl/Aufbewahrung.

| Gate | Exakter Lauf | Ergebnis |
|---|---|---|
| Canonical2776 | [48707282344](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48707282344) | SUCCESS, Attempt1 |
| Native/CMake/Paar1212 | [48707282303](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48707282303) | SUCCESS, Attempt1 |
| Supplemental1732 | [48707282207](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48707282207) | SUCCESS, Attempt1 |

| Tatsächliches Archiv | Artefakt | Bytes | SHA256 |
|---|---:|---:|---|
| canonical | 16486502188 | 80965614 | `a6548de6cdd46f00ff5f419392072fb960930ed2b5803a75b2b532c4f4a962b4` |
| native | 16485622118 | 30166388 | `0acd0bae838d176734c8525f7327d3a68b36436e053a85203ca4bd359592d8bb` |
| phaseSupplemental | 16483904570 | 10549 | `6630725af332596f68e00d1dfa447a734506cd4443c256ba8d374891bcfe4a83` |
| linkedCostSupplemental | 16482209797 | 43437 | `bec3e0c7ddea4a495fc9bf5a110f8144feb39799d9ae77246942cd3a42b20911` |

Alle ZIP-Größen/SHA/CRCs und exakten Checkouts geprüft.143 Runtimequellen,792 gestagte Quellen,780 Native-Abhängigkeiten,204 Objekte,vier Input-Audits,14 Supplementalquellen und77 rekonstruierte Git-Bäume sind gebunden. Vier tatsächliche CMake-/Native-Identitäten und unabhängiger gepflegter Paarvergleich mit sechs Negativkontrollen bestehen.40 ELF-/Map-/Image-Hashes,28 A73-Dateihashes und22 Pflichtberichte mit164 weiteren Bildbindungen wurden gelesen. Das finale Native-ZIP bleibt vom in CI verglichenen Zwischen-ZIP unterschieden.

Alle20 vollständigen kanonischen ELF-/Anwendungs-/EEPROM-/Boot-Imagemitglieder sowie M115-Texte und Flashpositionen sind bytegleichbb7. Disassembly-/Map-Unterschiede sind auf die gebundenen temporären Build-/LTO-Pfade begrenzt. Caller-/DWARF-Bindung und tatsächliche sqrt/sqrtf-/CALL-Adressen wurden frisch geprüft. Der private nm-Parser wurde für den tatsächlichen Alias ohne Größenfeld korrigiert; Adresse und Funktionsbytes bleiben streng gebunden, keine Größe erfunden und kein Firmware-Neulauf daraus abgeleitet.

Flash242150/249406/249366/244462 B, statische SRAM4382/4523/4543/4391 B, bedingt frei2032/1801/1781/1938 B in Boardreihenfolge RF1000/RF2000/RF2000v2/X44; sämtliche Deltas0. Recovery-Padding256,36 Bootfälle je Board; bedingte IRQ-/Foreground-/Stack-/Lease-Grenzen, Group1-Klassen, Endpunkte, Pathbudgets und CRT bleiben gleich. Die20 DMS-Fälle behalten jeweils96 tatsächliche committed RX-Reads im ersten emulierten Hardwarefenster, FIFO≤2 und null Verlust. Keine globale WCET- oder physische Stackhochstandsaussage.

Frische CU02772:24 Capture-/48 Reportfälle mit unverändertem archiviertem Treiber und vollständig neu gebundenen Runtimequellen; alle Ergebnis-Dictionaries gleichbb7, Record `6c8c9447d090d1b6402e1a9e1bdb74735bab8792c08a4f75bddde264ce046bae`. Frische neun G1-Fälle bestanden; Matrix `79dc6efb6490fdad49e1bc50a12ddd70a985fd65a125ec3626a0d5418d072364`. Alle Ausführungsdaten außerhalb des erweiterten Energiecontainers sind exakt gleichbb7. Die vollständigen alten20 Energie-Records je Board sind unabhängig anhand ihrer IRQ-Identität projiziert; der neue Projektionshelper wurde dafür nicht importiert.

Vollständige Vier-Board-Auswertung `af4a70a3a6ed9fdf29a54b22065e19bfbdc91d1344e8db902aa7da0a7c139aa9`: je36 Maxima,36 nominale Perioden,36 Initialarme/Konsums,elf kontinuierliche Übergänge. Relevante Timer1-Ränder193/196/121/194; vier alte CLI-Berichtskontrollen abgewiesen. Die tatsächlich ausgeführten Hostprüfungen erhalten27 alte plus16 neue Energie-Kontrollen,21 Junction-Kontrollen,acht Fortsetzungs-Goldens,sechs Pacing-Kontrollen und die hermetische Importregression. Der einzelne zusätzliche libc-sqrt-Fall ersetzt keinen der622 bisherigen Upper-Root-Fälle.

Der tatsächliche CI-Root-Report ist durch `7c4761ae9281ca686065a104dd0c99e22b7ba4235f5acb2f331bc9ad9788ec96` gebunden. Sein Zwischenarchiv `dd15947965328f834fd85384d431e1d7492052234646696ec932b19611b94159` und das finale G1-Archiv `a6548de6cdd46f00ff5f419392072fb960930ed2b5803a75b2b532c4f4a962b4` sind ausdrücklich verschiedene Identitäten; gleicher getesteter Commit, vollständige ELF-Hashes und tatsächliche ELF-/HEX-/Instruktionsauthentisierung verbinden sie.

**Selektive Aufbewahrung:** Die notwendige identische Programmreferenz bleibt `Repetier-Firmware-Archive/new-evidence/Task0032/main-2772-2e9e7b05-artifact-16477873358.zip`, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`, Transfer48694340641/#30 und Receipt16477438931,80952481 B Upload/Readback identisch. Maintained Test-/Observer-/Verifierquellen sind in Git; keine neue unverzichtbare externe Eingabe und kein redundanter Voll-ZIP-Upload. Gebundene Root-Entscheidung `b4e82d5b2ed0d40232c6dd8aff8cdb56eaad4d8808a22113ef1567f848ba39e3`.

Vollständige private Abnahme `acceptance.json`, SHA256 `ff5f1f156997bfbfa6f4c22537070db3096082028e6de67f7d82fcdc579c96fc`. Arm→Timer-Deadline, physische E-Flankenabstände, Vollfall-,20k-, Hardware- und Releaseabnahme bleiben offen; RF1000 progressGrantDiagnostic=false sowie vorhandene A73-/Native-Overflow-Voraussetzungen bleiben unverändert.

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

Die unabhängige Review ist als privater kompakter Record `review.json` mit16406 B/SHA256 `80a1eab0f0da9360469958aca93d892fe8d1e67ebf567165a82fe9f489859de7` und lesbarem Abschluss `REVIEW.md` mit8063 B/SHA256 `12273ef9d35945c01117cbdad920fa6c372b6381fc4d01d4f0be451d5d059f71` gesichert. Manifest `566fc6f057063b1d5c62e649327a136d2c55092ded0f4f5607a3540cadb56583` bindet beide, den ursprünglichen kanonischen82be-Sollsatz sowie die tatsächlich verwendeten Offline-Auswertungsskripte. Ablage `multi-review/energy36-independent/`; Sicherung ohne neue Prüf- oder CPU-Ausführung.

Der Integrationspreflight `energy36-main-composition.json`,2591 B/SHA256 `6f6a4ec532eb32db330a1756f46fd90ad59dc2a28c5f2cd259d702f1dfece39e`, bindet den echten Merge-Treeaacbe831: genau sechs Codepostimages identisch zur gesicherten Vorbereitung, fünf eigene Taskdokumente,203 unveränderte Produktions-Blobs/Modi und unveränderte Build-Workflows. Fünf Stream-Observer bleiben bytegleich, nur Auswahl/Retention der anderen beiden ist erweitert. Die spätere hier dokumentierte Ergänzung von Lauf-/Reviewidentitäten ist ausschließlich ausgeschlossene Prosa und behauptet keinen zusätzlichen exakten Build.
