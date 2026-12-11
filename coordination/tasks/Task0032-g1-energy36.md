# Task0032: Passive Energiezustände für alle 36 XE-Generationen

## Wiedereinstieg

1. **Ziel / offene Abnahmefrage:** Kann derselbe passive Timer1-Beobachter alle 36 Initialarme und Konsums sowie elf kontinuierliche Übergänge des unveränderten `xe-quarter-96`-Falls prüfen, bei exakt erhaltener alter Zwölf-Projektion? Kein zusätzlicher SRAM-Hook, kein Firmwareeingriff und keine Arm-/Deadline- oder Full-Case-Freigabe.
2. **Qualifizierte Referenz / Voraussetzung:** Tatsächliche Firmware `2e9e7b0512919882cc2726b284339f30bd508017` mit vier vorhandenen Zwölf-Energiebelegen. Die unabhängige 36-Nominalvorbereitung ist in `f7d5aa86103305fa880155e78edf00857e682f51` gesichert. Deren exakte neue Main-Integration bleibt beim alleinigen Task0032/0039-Integrator.
3. **Gesicherte Vorbereitung / Teilabnahme:** Isolierter lokaler Quellenstand `763542918353a8b9e09afb81400d1328bc27ac3b`, vom Integrator treeidentisch remote als `5cefa6214bc09aa1884cf9b1a82bf06704007e20` gesichert. Alle 27 alten und 16 neuen Hostmutanten, historische-Root-Importregression, unveränderter Junction-Test und exakte historische 20-/36-Nominalergebnisse bestehen. Die vier ausdrücklich freigegebenen tatsächlichen 2e9-XE-Captures bestehen vollständig: je 36 Nominalperioden, 36 Initialarme/Konsums und elf Übergänge, exakte alte Zwölf-Projektion und alle übrigen Ausführungsbytes unverändert. Fünf zusätzliche tatsächliche Berichtsmutanten werden verworfen. Eigenständige Quellen-/144-Sollzustandsreview läuft noch.
4. **Nächster Schritt / Gate:** Unabhängige Review abschließen; der alleinige Integrator übernimmt anschließend Nominal36 und Energy36 gemeinsam, sichert nötige Referenzbelege über den bestehenden Archivweg und qualifiziert die exakte neue Main-Integration. Die gezielte Capture-Teilabnahme ist geschlossen; neue Integrations-CI und die übergeordneten Timing-/Releasepflichten sind damit nicht erfüllt. Keine GitHub-/CI-/Push-Aktion durch diesen Worker.

## Vertrag

Der bestehende Beobachter liest bereits vor/nach jedem Timer1-Aufruf; nur die feste Auswahl entscheidet über die Speicherung. Alle 36 verwenden dieselben Snapshots und dieselbe Owner-/IRQ-Zuordnung, einschließlich transienter Pointer-Auswahl ohne aktive Generation am Rand. Das vollständige Ergebnis benötigt den passenden tatsächlichen sqrt-Zeugen und die vollständige unabhängige 36-Nominalherleitung; fehlende Voraussetzungen werden verworfen. Alte selected12-Berichte behalten ihren bisherigen 20-Nominal-/12-Energieumfang ohne neuen Wurzelbeleg, bei exakt gebundener historischer Producerquelle über `--root`.

Für jeden Ein-Schritt-Slot sind Energie und Wurzel des bereits ge-armten Endes `exit²` und `exit`, der Horizont ist `ceil(maximum²/(2*acceleration))`. `queuedRate` bezeichnet vor Konsum den tatsächlichen Eintritt, bei kontinuierlichen Übergängen einschließlich der korrekten quantisierten Fortsetzung. Restdreiecksnenner und gespeicherte Endwurzel bleiben getrennt. Stationäres Retirement darf alte Clock-/Direction-Werte behalten; Rate und Exitreserve sind null. Verzögertes E-Retirement bleibt erlaubt.

Die bekannten 2e9-Spuren benötigen 193/196/121/194 relevante Timer1-Ränder auf RF1000/RF2000/RF2000v2/RF2000-X44; bisher sind jeweils 20 für zwölf Generationen gespeichert. Diese Zahlen sind konkrete Referenzdaten, keine universelle Längenvorgabe. Vollständigkeit folgt aus den tatsächlichen Owner-/IRQ-Listen.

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
