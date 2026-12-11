# Task0032: Eindeutige Pacing-Eingänge und zusätzliche E-Restperioden

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Alle36 unabhängig hergeleiteten Maximalraten und20 nominalen Perioden je deklariertem XE-Fall sind auf vier tatsächlichen Main-Images abgenommen. Die ursprünglichen zwölf Energiezeugen und vier Same-Timer1-Joins bleiben erhalten; vollständige Energie- und Arm/Deadline-Abnahme sind getrennte offene Fragen.
2. **Letzter qualifizierter Stand:** Main `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f`, Canonical2774/Native1210/Supplemental1730 jeweils SUCCESS/Attempt1. Vollständige Quellen-/Image-/Timingabnahme, frische CU02772 und neun G1-Fälle bestanden. Sämtliche20 kanonischen ELF-/Image-Dateien sind gleich dem bereits gesicherten2e9-Stand; neue ZIP-/Checkout-/Reportidentitäten bleiben getrennt.
3. **Gesicherte Änderungen / Prüfstand:** Die beiden Test-/Tool-Postimages entsprechen exakt Vorbereitung53ac7fa8. Vier synthetische Boards und sechs gezielte Kontrollen sowie alle ursprünglichen Assertions bestanden. Die vier frischen XE-Berichte liefern144 Maxima,80 nominale Perioden,48 ursprüngliche Energieprüfungen und16 ursprüngliche Handoffs; vier alte Reportkontrollen bestehen. Vollständiger Abnahmerecord `dc4326695ec47928ba1ea2a544794842cc842afe11282fa52ca850fed388d8aa`.
4. **Nächster Schritt:** Der20er-Teilumfang ist abgeschlossen. Die zusätzlichen16 X-Periodengenerationen und ungleichen quantisierten Anschlüsse sind in [f7d5aa86](https://github.com/Nibbels/Repetier-Firmware/blob/f7d5aa86103305fa880155e78edf00857e682f51/coordination/tasks/Task0032-g1-junction.md) unabhängig vorbereitet und reviewed. Die Erweiterung auf36 Energiezustände wird isoliert im selben Observer/Validator vorbereitet; tatsächliche zusätzliche SRAM-Ränder müssen neu erfasst werden. Nächste Main-Welle erst nach vollständigem Vorbereitungsreview, danach normale exakte Push-Qualifizierung. Keine globale Kadenz-/20k-/Hardware-/Releasefreigabe.

## Exakter Main bb7 — abgenommen

Commit `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f`, Tree `a9d9f90ab2d41123350ddea5b8bf6cb16294b7d1`. Wahre Eltern4b38a0db und53ac7fa8; alle203 Repetier-Dateien samt Modi sowie die sieben Stream-Observer bleiben gleich2e9. Die neue Testquelle ist in der tatsächlichen kanonischen Hostausgabe ausgeführt.

| Gate | Exakter Lauf | Ergebnis |
|---|---|---|
| Canonical2774 | [48696534535](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48696534535) | SUCCESS, Attempt1 |
| Native/CMake/Paar1210 | [48696534439](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48696534439) | SUCCESS, Attempt1 |
| Supplemental1730 | [48696534404](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48696534404) | SUCCESS, Attempt1 |

| Tatsächliches Archiv | Artefakt | Bytes | SHA256 |
|---|---:|---:|---|
| canonical | 16482550245 | 80956953 | `e15c0cfa3b06cf699018ec4ea4d9cb53a276c93f9597d4b28f260eafaa64b78c` |
| native | 16481632982 | 30166441 | `493be4586b319545ea8242b3cf2485e33dca65b1e24bd8e47fe68badcd9deef2` |
| linkedCostSupplemental | 16479790729 | 43437 | `e5e0480814a8ef1779547c16134b38ac30594caf3aaeb7e7d855d302eaa151e1` |
| phaseSupplemental | 16478133725 | 10549 | `88208878cf53fd4bb4cbc050deeea500ed8e05be6feb63368b115f0447c7eef4` |

Alle ZIP-Größen/SHA/CRCs und exakten Checkouts geprüft;143 Runtimequellen,792 gestagte Quellen,780 Native-Abhängigkeiten,204 Objekte,vier Input-Audits,14 Supplementalquellen und77 rekonstruierte Git-Bäume gebunden. Vier tatsächliche CMake-/Native-Identitäten; unabhängiger gepflegter Paarvergleich auf vier Boards mit sechs Negativkontrollen. Alle40 ELF-/Map-/Image-Hashes,28 A73-Dateihashes und22 Pflichtberichte mit160 weiteren Bildbindungen geprüft. Der tatsächliche finale Native-ZIP bleibt vom in CI verglichenen Zwischen-ZIP unterschieden.

Alle20 tatsächlichen kanonischen ELF-/Anwendungs-/EEPROM-/Boot-Imagemitglieder sowie M115-Inhalte/Positionen sind bytegleich2e9. Disassembly unterscheidet allein die temporäre Buildpfad-Kopfzeile; Maps zusätzlich temporäre LTO-Dateinamen. Die Caller-/DWARF-Beziehung für das gemeinsame Belegungsargument ist auf allen vier tatsächlichen Bildern gebunden, Record `bde9f9483a97ca106b4bf40a46419fa5a7a5a88e094919ad19ce7d981f7f722a`; vollständiger Binärvergleich `7b523a5b0a57d2034d99ad591b18efaf782468c0c4079eb8f2e68c88ca75e22b`.

Flash242150/249406/249366/244462 B, statische SRAM4382/4523/4543/4391 B in Boardreihenfolge RF1000/RF2000/RF2000v2/X44, beide Deltas0. Recovery-Padding256,36 Bootfälle je Board; bedingt freie SRAM2032/1801/1781/1938 B. Bedingte IRQ-/Stack-/Lease-/Foreground-Grenzen, Group1-Klassen, Endpunkte, Pathbudgets und CRT bleiben gleich2e9. Auch der gesondert erklärte X44-Witness bleibt31 Instruktionen/50 Clocks,1191 Analysezustände/2071 ganze Clocks. Diese Ableitungen sind keine physische Stackhochstands- oder globale WCET-Messung.

Frische CU02772:24 Capture-/48 Reportfälle mit unverändertem Treiber, alle vollständigen Ergebnis-Dictionaries gleich2e9; Record `cd3c9312b2bda3544719e10119524b38516734c7c35583587833bff6a310ce68`. Frische neun G1-Fälle: je96 Commands/ACKs, vollständige Ledgers und Drain bestanden, alle neun tatsächlichen Ausführungszeilen gleich2e9; Matrix `a8c17594f1a9b917069a4b055bdc0dadfed59ff14fe1c2c71433195c447ae1f9`. Vier aktuelle XE-Auswertungen mit36 Maxima,20 nominalen Perioden,12 Energie-Generationen,4 Same-Timer1-Joins und vier abgewiesenen Reportkontrollen: `877ec8a8965022e339908346506112726ef111ea367c1f39bc3a4213a9ec3e2a`. Alle20 DMS-Fälle behalten sämtliche96 committed RX-Reads im ersten tatsächlichen Hardwarefenster, FIFO≤2 und null Verlust.

**Selektive Aufbewahrung:** Kein redundanter neuer Voll-ZIP-Upload. Die notwendige identische Programmreferenz liegt bereits unter `Repetier-Firmware-Archive/new-evidence/Task0032/main-2772-2e9e7b05-artifact-16477873358.zip`, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`; Transfer48694340641/#30, Receipt16477438931,80952481 B Upload/Readback identisch. Neue Testquelle und kompakte exakte Lauf-/Belegidentitäten sind hier in Git erhalten. Root-Entscheidung `315d29546c2a6b130b65f0f996b7ccd2a24513a814759f09b76dd260bff4ae31`. Keine Gleichsetzung unterschiedlicher Source-/Report-/ZIP-Identitäten.

Vollständige private Abnahme `acceptance.json`, SHA256 `dc4326695ec47928ba1ea2a544794842cc842afe11282fa52ca850fed388d8aa`. Generierte Reports bleiben außerhalb Git und sind an die tatsächlichen Bild-/Quellhashes gebunden. Physische E-Flankenabstände, Arm→Deadline, Vollfall-/20k-/Hardware-/Releaseabnahme bleiben offen; RF1000 progressGrantDiagnostic=false und bestehende A73-/Native-Overflow-Voraussetzungen bleiben erhalten.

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
