# Task0032: Passive Energiezustände für alle 36 XE-Generationen

## Wiedereinstieg

1. **Ziel / offene Abnahmefrage:** Kann derselbe passive Timer1-Beobachter alle 36 Initialarme und Konsums sowie elf kontinuierliche Übergänge des unveränderten `xe-quarter-96`-Falls prüfen, bei exakt erhaltener alter Zwölf-Projektion? Kein zusätzlicher SRAM-Hook, kein Firmwareeingriff und keine Arm-/Deadline- oder Full-Case-Freigabe.
2. **Qualifizierte Referenz / Voraussetzung:** Tatsächliche Firmware `2e9e7b0512919882cc2726b284339f30bd508017` mit vier vorhandenen Zwölf-Energiebelegen. Die unabhängige 36-Nominalvorbereitung ist in `f7d5aa86103305fa880155e78edf00857e682f51` gesichert. Deren exakte neue Main-Integration bleibt beim alleinigen Task0032/0039-Integrator.
3. **Gesicherte Vorbereitung / Prüfstand:** Isolierter lokaler Branch `task/Task0032-energy36-preparation` ab f7; erster gemeinsamer Observer-/Validator-Schritt in `29860c58fb8046be16c17edb5305e4acb5232bcc`. Vollständige Auswahl, gemeinsame Erwartungen und Dispatch bestehen lokal für vier synthetische Boards mit 27 unveränderten und 16 neuen Ablehnungen, exakter Zwölf-Projektion und unveränderten passiven CPU-/Event-Fingerprints. Historische tatsächliche Zwölf-Berichte liefern mit explizitem f7-Root exakt dieselben vier 20-/36-Nominalergebnisse und bisherigen Berichtskontrollen. Noch kein neuer tatsächlicher CPU-/G1-Lauf.
4. **Nächster Schritt / Gate:** Quellen lokal einfrieren und unabhängig prüfen. Der Integrator hat anschließend genau vier neue XE-Captures mit den qualifizierten 2e9-Images freigegeben. Dieses Gate bleibt bis zu den tatsächlichen Aufnahmen und dem vollständigen passiven Vergleich offen. Danach folgen Übernahme und reguläre exakte Integrationsqualifikation durch den Integrator. Keine GitHub-/CI-/Push-Aktion durch diese Vorbereitung.

## Vertrag

Der bestehende Beobachter liest bereits vor/nach jedem Timer1-Aufruf; nur die feste Auswahl entscheidet über die Speicherung. Alle 36 verwenden dieselben Snapshots und dieselbe Owner-/IRQ-Zuordnung, einschließlich transienter Pointer-Auswahl ohne aktive Generation am Rand. Das vollständige Ergebnis benötigt den passenden tatsächlichen sqrt-Zeugen und die vollständige unabhängige 36-Nominalherleitung; fehlende Voraussetzungen werden verworfen. Alte selected12-Berichte behalten ihren bisherigen 20-Nominal-/12-Energieumfang ohne neuen Wurzelbeleg, bei exakt gebundener historischer Producerquelle über `--root`.

Für jeden Ein-Schritt-Slot sind Energie und Wurzel des bereits ge-armten Endes `exit²` und `exit`, der Horizont ist `ceil(maximum²/(2*acceleration))`. `queuedRate` bezeichnet vor Konsum den tatsächlichen Eintritt, bei kontinuierlichen Übergängen einschließlich der korrekten quantisierten Fortsetzung. Restdreiecksnenner und gespeicherte Endwurzel bleiben getrennt. Stationäres Retirement darf alte Clock-/Direction-Werte behalten; Rate und Exitreserve sind null. Verzögertes E-Retirement bleibt erlaubt.

Die bekannten 2e9-Spuren benötigen 193/196/121/194 relevante Timer1-Ränder auf RF1000/RF2000/RF2000v2/RF2000-X44; bisher sind jeweils 20 für zwölf Generationen gespeichert. Diese Zahlen sind konkrete Referenzdaten, keine universelle Längenvorgabe. Vollständigkeit folgt aus den tatsächlichen Owner-/IRQ-Listen.

## Gezielte lokale Prüfungen

`tests/task0032-g1-energy-witness.py` bewahrt alle 27 bisherigen Mutanten und ihre Ergebnisse. Die 16 zusätzlichen Ablehnungen betreffen ungleiche Fortsetzungsraten in beiden Richtungen, X-/E-Horizonte, falsche Energie bei gleicher Ganzzahlwurzel, ausgelassene G2-/G94-/Wait-/Transient-Ränder, den Restdreiecksnenner als falsche Endwurzel, Retire-Reserve sowie fehlende/unvollständige 36-Nominalvoraussetzungen. Eine synthetische Zeitleiste mit echter Wiederverwendung von 24 Slots und verzögertem E-Retirement wird durch zwei Instanzen desselben Observers ausgewertet; ihre Zwölf-Projektionen sind identisch. Im tatsächlichen Replay bleibt genau eine Instanz.

**Reproduzierter Importfehler:** Der neue Dispatch lud nach `declared_oracle` mit historischem f7-Root dessen altes `g1_energy_witness` und scheiterte am dort fehlenden `project_boundaries`. **Korrektur:** Den aktuellen Validator vor der Producer-Root-Auswahl laden und seinen tatsächlichen Digest separat ausweisen. **Regression:** Ein frischer Python-Prozess mit kollidierendem historischem Modul bestätigt die unveränderte Zwölf-Auswertung. Keine Legacy-Hashliste. Der bestehende Junction-Hosttest besteht ebenfalls unverändert.

## Freigegebene nächste Capture-Eingaben

Exakt `xe-quarter-96`, die vier Boards und die bisherigen E-/TX-Ordnungen; keine weitere Last oder Baseline-Wiederholung. Tatsächliches Archiv `artifact-16477873358.zip`, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`, tested SHA `2e9e7b0512919882cc2726b284339f30bd508017`. Vorher alle Repetier-Blobs und Dateimodi vergleichen und die sieben Observer-Digests vor/nach der Aufnahme binden. Der bereits vorhandene authentifizierte Wurzelbeleg hat SHA256 `af59b6ac3c50c2682ca8067f84c10ac88e106c9c6d27e0d8484fe3e1f595637c`; keine weitere Wurzel-CPU-Ausführung.

Abnahme verlangt unveränderte gesamte Ausführungsdaten nach ausschließlich ausgewiesener Energieauswahl/-Record-/Observerhash-Projektion, exakt erhaltene alte Zwölf-Records, vollständige unabhängige Nominal-/Energieauswertung und Review. Synthetische Hostdaten ersetzen dieses offene Capture-Gate nicht.
