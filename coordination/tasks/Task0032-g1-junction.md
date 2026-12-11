# Task0032: Vollständige nominale Perioden des festen XE-Falls

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Lassen sich die noch fehlenden16 X-Perioden je Board unabhängig herleiten und bis zum tatsächlich konsumierten Queue-Slot binden, einschließlich Präfixgeneration2, Terminal94 und asymmetrischer Übergänge? Zusammen mit dem bestehenden20er-Nachweis wären36/36 nominale Perioden erfasst. Energie bleibt bei den ursprünglichen zwölf Generationen; Arm-/Deadline und globale Druckkernabnahme bleiben offen.
2. **Qualifizierte Referenz:** tatsächlicher Main `2e9e7b0512919882cc2726b284339f30bd508017`, [vollständige technische und Nettoabnahme](Task0032-zero-distance.md). Der anschließende reine Testmerge `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f` erweitert36 Maxima/20 Perioden; seine exakte Main-Push-Abnahme läuft noch. Keine Produktionsänderung dieses Vorhabens.
3. **Gesicherte Vorbereitung / Prüfstand:** Helper-Checkpoints82131f2/808694db sind gepusht. Der vollständige Verifier und gezielte Hosttest sind fertig und unabhängig reviewed. Neuer Hosttest: vier synthetische24-X-Ketten, acht Fortsetzungsfälle und21 abgewiesene Kontrollen; alter Pacingtest einschließlich sechs Kontrollen bestanden. Auf allen vier unveränderten tatsächlichen2e9-Berichten: je36 nominale Perioden, elf Same-Timer1-Joins und unverändert zwölf Energie-Generationen PASS. Ohne expliziten Zusatzzeugen bleiben alle bisherigen20er-Resultobjekte exakt gleich. Vollständige Identitäten unten; keine neue Main-Push- oder Produktionsabnahme behauptet.
4. **Nächster Schritt:** Nach vollständiger Abnahme des laufendenbb7-Gates den gespeicherten kleinen Teststand seriell integrieren. Anschließend normale exakte Canonical-/Native-/Supplemental-Gates, tatsächliche Image-/Quellenbindung, bestehende CU02772/neun G1-Fälle und36er-Offlineabnahme mit dem neuen tatsächlichen CI-Root-Report abschließen. Beide Archividentitäten unverändert erhalten. Keine weiteren funktionalen Main-Änderungen vor dem aktuellen Gate; kein Flash/Release.


## Unabhängige mathematische und tatsächliche Voraussetzungen

Ein positiver X-Schritt bei der deklarierten Kalibrierung hat `RN(1/RN(152.38)) = 0x3bd70a95`; das gerundete Quadrat ist `0x3834a2c7`. Das Argument liegt streng zwischen den Quadraten der benachbarten binary32-Rundungsmittelpunkte. Damit ist die mathematisch korrekt gerundete Wurzel eindeutig0x3bd70a95, unabhängig vom beobachteten AVR-Ergebnis.

Der zusätzliche maintained Check ruft genau die tatsächliche libc-sqrt-Funktion mit diesem Argument auf. Er bindet sqrt/sqrtf, die eindeutige setSegmentGeometry-CALL-Stelle, ihren direkt aus Flashbytes dekodierten Zielwert, die Funktionsbytes und die vorhandenen ABI-/I-/Ausgangsprüfungen. Der bestehende622er-Sweep prüft weiterhin ausschließlich fastGeometryUpperRoot; er wird nicht als libc-sqrt-Nachweis umgedeutet. Aktueller Treiber SHA256 `25c4e0fdfce8a269e31cda6b7d1e8256c88b3b233302a4df71a6795d230a6d51`; keine gemeinsame Observerquelle geändert.

Die vorhandene obere Geometrieschranke und acht Nullbits liefern20 konservative Werte; die Quelle hat tatsächlich neun Nullbits und somit zehn. Identische Eingaben derselben reinen Funktion müssen denselben Wert liefern. Alle44 X/X-Paare der vier2e9-Berichte haben über diese konservative Menge eindeutig dieselben quantisierten Endpunkte und Perioden. Eine separate Fraction-Rechnung mit expliziter binary32-Rundung bestätigt dies; keine beobachtete Profilrate oder Geometrie wurde als Sollwert gewählt.

Unabhängige Vorprüfung SHA256 `2974b180e3b522f72a3043881f50afe87a7b89c1b0ae8eabea6e6926f971f64d` bestätigt96 X-Zustandsketten,44 echte Same-Timer1-Joins, das unveränderte feste Präfix-Ende0 sowie Terminal94 ohne vorherigen Queue-Leerlauf. Diese private Rechnung ersetzt noch nicht den maintained Verifier oder dessen Negativkontrollen. Die zusätzlichen16 Generationen sind2,6,10,14,18,22,26,30,35,70,74,78,82,86,90,94.

Der neue Zeuge wird über testedMerge, vollständigen tatsächlichen ELF-SHA, beidseitige ELF-/HEX-/Instruktionsauthentisierung und Treiberquelle mit dem jeweiligen G1-Bericht verbunden. Der kanonische Root-Report verwendet das frühere a73-input.zip; G1 verwendet das vollständige heruntergeladene Abschlussarchiv. Beide Archiv-SHAs bleiben getrennte Identitäten. Gleiche ZIP-Hashes werden nicht vorausgesetzt und nicht nachträglich ersetzt. Die Auswahl des niedrigen Geometriezweigs benötigt weiterhin den bereits geprüften früheren Occupancy-Lesezugriff und die Quellderivation des Arguments; der spätere Planner-Count ist kein Ersatz. Bei reduzierter tatsächlicher Fortsetzungsrate gilt nextNominal×oldActual/oldNominal mit der erklärten Ganzzahlrundung, kein pauschales Minimum.

Generierte Images und Reports bleiben außerhalb Git. Die notwendige kanonische2e9-Referenz ist bereits selektiv gesichert; keine erneute Übertragung für diese private Vorbereitung. Alle bestehenden20er-/12er-Bedingungen und Gegenkontrollen bleiben erhalten. Eine vollständig geprüfte nominale Periode ist noch kein zusätzlicher Energie-Snapshot oder gemessener Arm→Timer-Deadline-Übergang.

Im unabhängigen Review war zunächst ein reines Rechenbeispiel falsch beschrieben: floor(177×175/176)=175, nicht176. Der neue gezielte Hosttest bemerkte dies; als echtes Gegenbeispiel zu min gilt nun (next,old,actual)=(177,159,158)→175 statt158. Alle44 tatsächlichen Paar- und96 Zustandsketten waren davon unberührt. Alte hashgebundene Prosa/JSON/Skript sind als superseded exakt erhalten; aktive Reviewfassung oben.

## Maintained Umsetzung und gezielte Abnahme

Der bestehende `g1_period_scope.py` akzeptiert optional `--geometry-root-witness`. Nur ein explizit passender Zeuge erlaubt36 nominale Perioden. Ohne ihn bleibt der20er-Umfang; ein vorhandener falscher Zeuge, auch eine JSON-null-Datei, wird abgewiesen. Maxima, alte feste Blocks, Energie, E-Restperioden und Source-Reviews bleiben innerhalb der erweiterten Ergebnisse exakt erhalten.

Alle24 X-Generationen benötigen einen vollständigen, eindeutigen Census einschließlich Publikation, Aktivierung, Pointerauswahl, Retirement und konsumierter Periode. Die35 erwarteten Tailtransaktionen müssen exakt zur deklarierten Publikationsfolge gehören. Sämtliche erlaubten before/after-Änderungen,13/15-Joinflags, tatsächlichen Acquire-/Release-Counts und die rechtzeitige Fertigstellung vor Aktivierung werden geprüft. Elf X/X-Paare je Board haben den tatsächlichen Same-Timer1-Handoff; die umgebenden E-Slots bilden stationäre Barrieren. G2 bindet das feste unveränderte Präfix-Ende0, G94 das einzige terminale Count0 ohne folgende Publikation/Tailmutation.

Die unabhängige Zahlenrechnung benötigt keinen weiteren Rest-Cap-Solver. High/High verwendet den unveränderten676-Feasibility-Nachweis. Low/Mixed liegt mit beiden unabhängig berechneten Endraten innerhalb des bestehenden Restbereichs, sodass der unveränderte Frühreturn des allgemeinen Referenzvertrags greift. Unterschiedliche quantisierte Anschlussraten bleiben ausdrücklich erhalten.

| Vorbereiteter Beleg | SHA256 |
|---|---|
| Periodenprüfer |`4c0e339814cbd12f7187cc1c303861a547898c518368c6ab29baea33427291bf`|
| Gezielter Hosttest |`0864986778d2ea4a470c3017bddf01a8901783581ff1c7ac60f3c762cc3cd1f5`|
| Aktueller linked Root-Treiber |`25c4e0fdfce8a269e31cda6b7d1e8256c88b3b233302a4df71a6795d230a6d51`|
| Vier2e9-Reports/36er-Auswertung,164028B |`e572e66f8a824c58d03bb11f49c0d6ba809ec892da06623f0af32054ca386d24`|
| Dieselben Reports ohne Root-Zeugen,111035B |`3dee8c6c4600f0638d45c63a314e3a3360eca3110f8f05f4d3e03de7f9855492`|
| Explizite Root-/Image-Rebindung,7157B |`af59b6ac3c50c2682ca8067f84c10ac88e106c9c6d27e0d8484fe3e1f595637c`|
| Unabhängiger finaler Implementierungsreview,4179B |`cac23bed9d5ce04132fa011afb37d94bb91bbcf3acbe2a9837e8894959ca6fd6`|

Die ursprünglichen vier CPU-Aufrufe des unveränderten neuen Helpers wurden mit Dateiquelle3633d3c9 ausgeführt; Ergebnis5819B SHA256 `fbee5d4a78cc5a452873777b61380075567084f0ee6c10558589c7de1d061fc3`. Sieben Funktions-ASTs einschließlich Probe/measure sind nach Ergänzen der normalen CLI-Authentisierung exakt gleich. Die vier alten Ausführungen sind im neuen Record mit frischer statischer ZIP-Sicht-Authentisierung ausdrücklich wiederverwendet: null weitere CPU-Aufrufe. Der vollständige622er-Sweep wurde für diese private Vorbereitung nicht wiederholt; er bleibt unverändert Teil der kommenden regulären CI.

Der unabhängige Review bindet alle drei Codequellen und bestätigt die bisherigen Funktionen/Assertions im AST. Alle96 X-Endpunkt-/Periodergebnisse stimmen mit der separaten Fraction-RN32-Referenz überein;44 tatsächliche Joins und alle alten Teilresultate sind erhalten. Die21 neuen Kontrollen prüfen unter anderem kohärent falsche asymmetrische Endraten, falsche Fortsetzungsperioden, verspätete/unerlaubte Tailänderungen, Präfix-Ende/fixed-Flag, Terminal/Census, vorzeitigen Queue-Leerlauf und Commit-/ELF-/Quellen-/CALL-/Root-Zeugen. Unterschiedliche gültige ZIP-SHAs bei identischem authentisiertem Image sind zusätzlich ein positiver Fall.

Die neue Abdeckung betrifft ausschließlich die deklarierten36 nominal konsumierten Perioden je XE-Fall. Es gibt weiterhin nur zwölf beobachtete Energie-/Wurzelzustände. `fullCaseExactPeriodProof` und `armToTimerDeadlineBoundaryObserved` bleiben false; keine neue physische E-Abstands-, globale Timing-/Stack-/20k- oder Releaseaussage.
