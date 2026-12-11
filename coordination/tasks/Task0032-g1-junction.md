# Task0032: Vollständige nominale Perioden des festen XE-Falls

## Wiedereinstieg — 2026-12-11

1. **Ziel / Abnahmefrage:** Alle 36 unabhängig hergeleiteten nominalen Perioden je deklariertem XE-Fall an die tatsächlich konsumierten Queue-Slots binden, einschließlich G2, G94 und asymmetrischer Übergänge. Die gemeinsame neue Main-Integration ergänzt zusätzlich alle 36 passiven Energiezustände; Arm/Deadline und globale Druckkernabnahme bleiben offen.
2. **Letzter qualifizierter Main:** `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f`, [vollständige Abnahme](Task0032-g1-pacing.md#exakter-main-bb7--abgenommen), Canonical2774/Native1210/Supplemental1730 SUCCESS, frische CU02772 und neun G1-Fälle. Alle tatsächlichen kanonischen Programmbilder sind gleich der gesicherten 2e9-Referenz. Die neue Welle ändert keine Produktion.
3. **Gesicherte Vorbereitung / Prüfstand:** Nominalvorbereitung f7d5aa86 und anschließende Energievorbereitung sind gemeinsam in [beb8a026](https://github.com/Nibbels/Repetier-Firmware/commit/beb8a026bce88c8addd1e6bcfe0ebed104378825) gesichert und unabhängig reviewed. Die ursprüngliche f7-Abnahme unten bewahrt alle 20er-/12er-Resultate und 21 neue Kontrollen. Vier neue Aufzeichnungen auf denselben 2e9-Images liefern zusätzlich 36 Initialarme/Konsums und elf Übergänge je Board, vollständige alte Reportbytes und unabhängige 144-Zustandsprüfung; [vollständiger Energiebeleg](Task0032-g1-energy36.md). Finale gemeinsame Auswertung SHA256 `798b989f226bf871febe796bc49d2cf6f1488609fcff689d1b5f5c2876f2b366`.
4. **Nächster Schritt:** Diese gemeinsame Main-Integration ist vorbereitet und übernimmt exakt die geprüften Code-Postimages. Ihre exakte Canonical-/Native-/Supplemental-CI, tatsächliche Image-/Quellenbindung, CU02772/neun G1-Fälle und vollständige Offlineabnahme mit dem tatsächlichen neuen CI-Root-Report stehen aus. Beide Archividentitäten getrennt erhalten; keine vorgezogene Main-Abnahme, kein Flash/Release.

## Unabhängige mathematische und tatsächliche Voraussetzungen der f7-Vorbereitung

Ein positiver X-Schritt bei der deklarierten Kalibrierung hat `RN(1/RN(152.38)) = 0x3bd70a95`; das gerundete Quadrat ist `0x3834a2c7`. Das Argument liegt streng zwischen den Quadraten der benachbarten binary32-Rundungsmittelpunkte. Damit ist die mathematisch korrekt gerundete Wurzel eindeutig0x3bd70a95, unabhängig vom beobachteten AVR-Ergebnis.

Der zusätzliche maintained Check ruft genau die tatsächliche libc-sqrt-Funktion mit diesem Argument auf. Er bindet sqrt/sqrtf, die eindeutige setSegmentGeometry-CALL-Stelle, ihren direkt aus Flashbytes dekodierten Zielwert, die Funktionsbytes und die vorhandenen ABI-/I-/Ausgangsprüfungen. Der bestehende622er-Sweep prüft weiterhin ausschließlich fastGeometryUpperRoot; er wird nicht als libc-sqrt-Nachweis umgedeutet. Aktueller Treiber SHA256 `25c4e0fdfce8a269e31cda6b7d1e8256c88b3b233302a4df71a6795d230a6d51`; keine gemeinsame Observerquelle geändert.

Die vorhandene obere Geometrieschranke und acht Nullbits liefern20 konservative Werte; die Quelle hat tatsächlich neun Nullbits und somit zehn. Identische Eingaben derselben reinen Funktion müssen denselben Wert liefern. Alle44 X/X-Paare der vier2e9-Berichte haben über diese konservative Menge eindeutig dieselben quantisierten Endpunkte und Perioden. Eine separate Fraction-Rechnung mit expliziter binary32-Rundung bestätigt dies; keine beobachtete Profilrate oder Geometrie wurde als Sollwert gewählt.

Unabhängige Vorprüfung SHA256 `2974b180e3b522f72a3043881f50afe87a7b89c1b0ae8eabea6e6926f971f64d` bestätigt96 X-Zustandsketten,44 echte Same-Timer1-Joins, das unveränderte feste Präfix-Ende0 sowie Terminal94 ohne vorherigen Queue-Leerlauf. Diese private Rechnung ersetzt noch nicht den maintained Verifier oder dessen Negativkontrollen. Die zusätzlichen16 Generationen sind2,6,10,14,18,22,26,30,35,70,74,78,82,86,90,94.

Der neue Zeuge wird über testedMerge, vollständigen tatsächlichen ELF-SHA, beidseitige ELF-/HEX-/Instruktionsauthentisierung und Treiberquelle mit dem jeweiligen G1-Bericht verbunden. Der kanonische Root-Report verwendet das frühere a73-input.zip; G1 verwendet das vollständige heruntergeladene Abschlussarchiv. Beide Archiv-SHAs bleiben getrennte Identitäten. Gleiche ZIP-Hashes werden nicht vorausgesetzt und nicht nachträglich ersetzt. Die Auswahl des niedrigen Geometriezweigs benötigt weiterhin den bereits geprüften früheren Occupancy-Lesezugriff und die Quellderivation des Arguments; der spätere Planner-Count ist kein Ersatz. Bei reduzierter tatsächlicher Fortsetzungsrate gilt nextNominal×oldActual/oldNominal mit der erklärten Ganzzahlrundung, kein pauschales Minimum.

Generierte Images und Reports bleiben außerhalb Git. Die notwendige kanonische2e9-Referenz ist bereits selektiv gesichert; keine erneute Übertragung für diese private Vorbereitung. Alle bestehenden20er-/12er-Bedingungen und Gegenkontrollen bleiben erhalten. Eine vollständig geprüfte nominale Periode ist noch kein zusätzlicher Energie-Snapshot oder gemessener Arm→Timer-Deadline-Übergang.

Im unabhängigen Review war zunächst ein reines Rechenbeispiel falsch beschrieben: floor(177×175/176)=175, nicht176. Der neue gezielte Hosttest bemerkte dies; als echtes Gegenbeispiel zu min gilt nun (next,old,actual)=(177,159,158)→175 statt158. Alle44 tatsächlichen Paar- und96 Zustandsketten waren davon unberührt. Alte hashgebundene Prosa/JSON/Skript sind als superseded exakt erhalten; aktive Reviewfassung oben.

## Maintained Umsetzung und gezielte Abnahme

Der bestehende `g1_period_scope.py` akzeptiert optional `--geometry-root-witness`. Nur ein explizit passender Zeuge erlaubt36 nominale Perioden. Bei historischen selected12-Berichten ohne ihn bleibt der20er-Umfang; ein vorhandener falscher Zeuge, auch eine JSON-null-Datei, wird abgewiesen. Die anschließende Energy36-Erweiterung verlangt für neue selected36-Berichte zwingend den passenden Wurzelzeugen und die vollständige Nominalherleitung. Maxima, alte feste Blocks, Energie, E-Restperioden und Source-Reviews bleiben innerhalb der erweiterten Ergebnisse exakt erhalten.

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

Die ursprüngliche f7-Abdeckung betrifft die deklarierten36 nominal konsumierten Perioden je XE-Fall bei zwölf Energie-/Wurzelzuständen. Die gemeinsame Folgewelle erweitert diese auf36 gemäß der separat dokumentierten passiven Energieabnahme. `fullCaseExactPeriodProof` und `armToTimerDeadlineBoundaryObserved` bleiben false; keine neue physische E-Abstands-, globale Timing-/Stack-/20k- oder Releaseaussage.
