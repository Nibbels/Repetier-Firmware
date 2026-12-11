# Task0032: Eindeutige Pacing-Eingänge und zusätzliche E-Restperioden

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Stimmen auf allen vier deklarierten XE-Fällen sämtliche 36 vorbereiteten Geschwindigkeitsobergrenzen und alle zwölf E-only-Restperioden mit unabhängig aus G-Code, Kalibrierung und tatsächlichem Eingangsfenster hergeleiteten Werten überein? Die bisherige feste Zwölf-Teilmenge einschließlich Energie-/Handoff-Beweis bleibt vollständig erhalten. Nominale Periodenabdeckung wächst damit auf 20 von 36, Energie bleibt bei zwölf; kein vollständiger Fall-, physischer E-Abstands- oder Arm/Deadline-Beweis.
2. **Tatsächliche Referenzen:** Qualifizierter CU067-Main `336a0c6aff0f269957e970d366e531da954f9d6c` samt [Abnahme](Task0032-cu067-integration.md), danach vollständig qualifizierter Nullschritt-Stand `2e9e7b0512919882cc2726b284339f30bd508017`, [exakte drei Push-Gates und vollständige Imageabnahme](Task0032-zero-distance.md). Seine drei Pflichtläufe und frischen CU02772 sowie neun G1-Fälle sind bestanden. Diese erweiterte Auswertung wird mit unveränderten Test-/Tool-Postimages aus53ac7fa8 übernommen; der neue exakte Main-Push ist noch nicht qualifiziert.
3. **Gesicherte Vorbereitung / Prüfstand:** Nur der vorhandene Offline-Verifier und ein gezielter Hosttest ändern sich, keine Repetier-/Observer-/Simulatorquelle. Vier synthetische Boards und sechs gezielte Ablehnungen bestanden. Finaler Verifier auf vier echten336a-Berichten: 144 Maxima,48 E-Restperioden,80 nominale Periodengenerationen,48 ursprüngliche Energieprüfungen und16 ursprüngliche Handoffs PASS; vier alte Reportkontrollen weiter bestanden. Auf allen vier frischen2e9-Berichten dieselbe Abdeckung PASS, ohne weitere CPU- oder Kontrollwiederholung. Quell-/Patch-/Ergebnishashes unten.
4. **Nächster Schritt / Zuständigkeit:** Nullschritt-Nettoentscheidung KEEP und technische Abnahme sind in Main4b38a0db gesichert. Dieser Merge erhält4b38a0db und53ac7fa8 als Eltern; normale exakte Push-CI und Quellen-/Imageabnahme stehen noch aus. Die vier tatsächlichen Callerblöcke sind auf336a und2e9 separat geprüft. Auf jedem späteren Image diese Verbindung erneut binden und die vorhandenen engen Fenster prüfen; keine günstigere Generation oder spätere Queue-Abfrage als Ersatz wählen. Die zusätzlichen16 X-Periodengenerationen und ungleichen quantisierten Anschlüsse sind inzwischen separat in [Vorbereitungf7d5aa86](https://github.com/Nibbels/Repetier-Firmware/blob/f7d5aa86103305fa880155e78edf00857e682f51/coordination/tasks/Task0032-g1-junction.md) hergeleitet, gezielt getestet und unabhängig reviewed. Sie werden erst nach diesem laufendenbb7-Gate seriell integriert und erneut qualifiziert. Die globale Druckkernabnahme bleibt offen. Kein Flash/Release.

## Fehlende Eingangsbeobachtung mit vorhandenen Daten geschlossen

Das breite Fenster von prepareQueueMove bis setSegmentGeometry enthält auf336a drei relevante Mehrdeutigkeiten: RF1000 Generation28 Count9→10, RF2000 Generation74 Count6→7 und X44 Generation74 Count7→8. Diese unterscheiden sich von der älteren7bc-Untersuchung. Generation28 ist E-only: kein tatsächlich ausgeführter XYZ-Wurzelzweig trotz übergebenem Geometry-Bool.

Die drei XYZ-Preflight-Aufrufe enden jeweils vor dem letzten E-Preflight. Dessen Rückkehr bis Geometry-Eintritt umfasst den einzelnen Occupancy-Lesezugriff. In allen144 publizierten Generationen beider untersuchten Imagegenerationen bleibt der Count in diesem engen Fenster konstant; im gesamten vorherigen Prepare-Fenster ist er positiv, somit warmup=false. Keine neue Registerbeobachtung und keine weitere CPU-Schleife erforderlich.

| 336a-Beispiel | E-Rückkehr, Clocks | Geometry-Eintritt, Clocks | enger Count |
|---|---:|---:|---:|
| RF1000 /28 |2811143|2811649|9|
| RF2000 /74 |5433269|5433629|6|
| X44 /74 |5391081|5391441|7|

Auf allen vier echten ELF je Referenz bindet der einfache Symbol-/DWARF-/Callerblock-Audit queuedEntries am nicht geklonten prepareCheckedMove-Eintritt an r16. Ein Count-Load nach E-Preflight versorgt sowohl cpi10/Geometry-Auswahl als auch später prepareCheckedMove; setSegmentGeometry sichert/restauriert r16. Kein anderer Count-Load ersetzt diesen Wert. Die spätere Queue-Belegung beim Planner-Eintritt wäre allein kein Beweis für den früheren Parameter. Quellpins und bestehender Prepared-Queue-Sourceowner sind zusätzlich enthalten; sie ersetzen diese Bildprüfung nicht.

## Unabhängige Rechen- und Coverageverträge

Alle5168 binary32-Geometrien des bereits hergeleiteten X-Abstandsintervalls werden ausgewertet. Pro Count entsteht genau ein ganzzahliges Maximum, obwohl der angeforderte Tickwert teilweise mehrere Werte zulässt. Count0 bis9 ergeben21,43,64,84,103,122,141,159,177,194; ab10 gilt1523. Die neuen Fälle benutzen die tatsächlichen eingegrenzten Counts. E-only-Geometrie ist das erklärte mmPerStep[E]; der geprüfte E-Maximalfeed über10 kann das Intervall nicht weiter begrenzen. Floorhost,512- und F_CPU-Caps sind in diesem Ein-Schritt-Umfang inaktiv. Es werden keine beobachteten Profilraten als Sollwerte übernommen.

Für alle zwölf E-only-Slots ergeben die erklärten X-Nachbarn stationäre Kompatibilitätsbarrieren. Das bestehende skalare Profilorakel berechnet ihre nominal verbrauchten Perioden aus dem unabhängig bestimmten Maximum, der erklärten Beschleunigung und beiden Null-Endpunkten. Publication→Tail-Transaktionen→Latest→Activation sowie der tatsächliche Verbrauch werden verglichen. Die zusätzlichen Periodengenerationen sind4,12,20,28,36,76,84,92; zusammen mit den bisherigen zwölf sind es20/36. Das ist kein neuer Energie-Snapshot für diese acht Fälle und kein physischer E-Flankenabstand.

Die vollständigen36 Generationen müssen genau einmal und in deklarierter Reihenfolge vorliegen; Länge allein reicht nicht. Der Hosttest erhält die bestehende Einzelbericht-CLI, prüft vollständige vier Boards und weist doppelte Board-IDs ab. Die Ausgabe nennt observedBoards und allFourBoardsVerified; Energieabdeckung ist ausdrücklich0 oder12, die Same-Timer1-Aussage bleibt bei vier ursprünglichen X-Joins.

Sechs gezielte Kontrollen: Retirement ins enge Countfenster; gleich lange doppelte/fehlende Generation; kohärent falsches Maximum in allen Profil-Snapshots; falsche E-Restperiode; doppeltes Board; erneuter Count-Read statt gemeinsamem Occupancy-Parameter im Caller. Alle abgewiesen. Die ursprünglichen Assertions und inneren Profile-/Count-/IRQ-Helfer sowie energy_expectations bleiben im AST identisch; keine frühere Bedingung entfernt.

## Reproduzierbare Identitäten

| Beleg | SHA256 |
|---|---|
| Vorbereiteter Verifier |`8c2d82a4c7f6c734749f2db45f030ccf2216e86593695387127fae2f936cd4cd`|
| Neuer Hosttest |`4fc8395dd18a6da6d46743eafa5e641bf2d27889575b959f14b5d487c82531b4`|
| Zwei-Dateien-Patch,24607 B |`95012ac25f9c0578c7bdb397bddd7bcd3b223b56d1ecf021b493def657cbaf88`|
| Finaler336a-Offlinebericht |`c8d95890fd5f353f8b20237c8d7839cb1722bef040fce8138823a82044d89eef`|
| Tatsächliche2e9-Caller-/DWARF-Bindung |`539fbefbb4a5cbe2b0e5b89a61d3680871c792763d88939d9c642c3dcf2230f0`|
| Erweiterte2e9-Auswertung |`57de17efbc862d6321c7e3e5ce0ecb98d9380f9bd1a2b397c823cf6f774da859`|
| Übergaberecord |`5c2b3cc40c14ef91f747840bb6d45381e8e66e67958d98a3c42e5e16fb207a50`|

Referenz2e9: Canonical2772, Artefakt16477873358,80952481 B, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`. Neunfache G1-Matrix `92e4f7540716a6e4b49981964b0ed1af9fa3e0ae952c1b3282543308fc5a27fc`; originale12er Main-Energieabnahme `074b6739824409f61099a17d81eb9ef711e48b6f54ee2171ddb97f4e39fe20ae` bleibt von der neuen Auswertung getrennt. Generierte Reports/Images bleiben außerhalb Git; Source und diese kompakte Entscheidung sind die gepflegte Fortsetzung.
