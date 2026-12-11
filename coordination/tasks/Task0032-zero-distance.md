# Task0032: Distanzberechnung bei bereits quantisierten Nullschritten

## Wiedereinstieg — 2026-12-11

1. **Frage / Entscheidung:** Die lokale Nullschritt-Auswahl spart unter den neun festgelegten G1-Spuren netto eigene Vorbereitungszeit. Alle vollständigen Push-/Imagegates, frische CU02772 und die ursprüngliche Energie-/Periodenteilmenge bestehen. **KEEP** für diesen Entwicklungsstand; keine allgemeine Druckzeit- oder20k-Zusage.
2. **Letzter qualifizierter Stand:** exakt `2e9e7b0512919882cc2726b284339f30bd508017`, Tree `7c5368fd624540e4ad2e9f82209a77697657dcb4`. [Canonical2772](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48689094679), [Native1208](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48689094769), [Supplemental1728](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48689094789) SUCCESS/Attempt1. Tatsächliche Quellen/Images, Ressourcen/Timing, Native/CMake/Paar und Negativkontrollen geprüft. Vollständiger technischer Record104622B, SHA256 `50b3e324d27b6815d1ba2a99fdcf3998e648384674da7e85bd6324d5e11edcf2`.
3. **Gesicherter Nutzen / Gegenkosten:** alle600 NoMotion-Aufrufe sparen380 eigene Takte nach dem tatsächlichen Queue-Wait;239 von264 Published-Aufrufen sparen277 Takte. Alle acht normalen ACK-Raten steigen0,56…0,88%. Drei ganze Published-Aufrufe werden durch geänderte Plannerphasen teurer; Fullqueue und X44-X haben die unten ausgewiesenen späteren Bewegungsgrenzen. Flash +14/16/16/14B, SRAM unverändert. Unabhängige Nettoentscheidung18405B, SHA256 `224217d6b65e2855461b1ce12bc7fdcacaf55f7ba992ace706d60ca82038108a`.
4. **Fortsetzung:** Die technische und lokale Nettoabnahme ist abgeschlossen. Selektive kanonische Referenz erfolgreich gesichert, siehe unten. Nächster Schritt ist die separat gesicherte Testvorbereitung53ac7fa8 für36 Maximalraten/20 nominale Perioden je XE-Fall mit eigener Main-Push-Abnahme. Globale E-/Timing-/Stack-/Host-/Hardware-/Releasepflichten bleiben offen.

## Enger Produktions- und Quellenvertrag

In `PrintLine::prepareQueueMove` wird ausschließlich der Distanzwert für `steps == 0` direkt als `0.0f` gewählt; sonst bleibt `steps * scale` wörtlich erhalten. Der vorherige unbedingte `positive(scale)`-Guard und die anschließenden `finite(distanceMM)`, `fabs` und `setAxisSteps` bleiben unverändert. Der Guard akzeptiert nur positive endliche binary32-Skalen einschließlich positiver Subnormals; ganzzahliges Null mal eine solche Skala ergibt exakt +0. Negative/positive Nichtnullschritte sowie Produktüberlauf und Unterlauf laufen durch denselben ursprünglichen Ausdruck.

Kein ganzer Achsenschritt wird ausgelassen: XYZ-/Direct-/Jog-/Wobble-Preflight und E-`prepareSteps`, angeforderte E-Schritte, Rundung und Restakkumulator bleiben erforderlich. Das spätere Cartesian-/Wobble-/E-Commit und logische Fortschreiben bei gültigem NoMotion bleiben erhalten. Kein neuer Cache, Helfer oder Zustand.

Motion.cpp vorher SHA256 `a3c4f6c6d530477dfeea52f27f4e037d3f99b08e0992fedae22cfccfda47a7fe`, nach genau dieser Substitution `ab2da97e0a0e8e78413e8642976de24a0c3ec4828bf5f7a102b6e248f59a8167`. Die zwölf übrigen Refill-Quellenpins bleiben gleich. Das erhält nur das Arrival-Lemma für bereits akzeptierte Manifeste und die Quellsemantik bei gleichem Preflight-Zustand. Kürzere Foreground-Ausführung kann den später gelesenen Queue-Count und reale Pacing-/Junction-Phasen verändern; Profile und alte Timingwerte werden nicht übertragen.

Die vorbereiteten 68 Actual-source-Fälle umfassen 25 gültige endliche NoMotion-Zustände, drei XYZ-FLT_MAX-Endstopüberläufe und 40 ungültige inverse Skalen über alle vier Achsen. Die unveränderte E-Vorprüfung und der nachfolgende Skalen-Guard sind separat relevant. Ein vorheriger gezielter Kontrollmutant ohne letzteren wurde bei E/+0 abgewiesen; er wird nicht für denselben unveränderten Test wiederholt. [Vorbereitung, ursprünglicher Testentwurf und genauer Regressionserhalt](Task0032-g1-energy.md#getrennte-vorbereitung-nullschritt-kalibrierungsgrenzen).

## Vorherige Hypothese und Aussagegrenzen

Die bestehende passive Helferbeobachtung fand pro Nullachse 25 Clocks int→float und 75 Clocks Floatmultiplikation. Für den festen X-Strom sind damit 400 vermiedene Helferclocks je NoMotion und 300 je Published nur eine Bruttohypothese. Branch-/Register-/Layoutkosten und andere Servicephasen müssen im tatsächlichen neuen Programm mitgezählt werden. Keine 20k-Zusage oder allgemeine Beschleunigungsbehauptung.

Primärvergleich: dieselben neun Fälle mit denselben sieben Observerquellen, identischen Eingaben und vollständigen logischen/physisch emulierten Ledgers. Gesamt-ACKfenster und Rate, eigene Vorbereitungskosten nach Wartephasen, RX-/FIFO-/Thermal-/IRQ-Bedingungen und Vollqueue-Verhalten getrennt bewerten. Die zwölf festen XE-Generationen pro Board behalten den unabhängigen Energie-/Periodennachweis; übrige 24 Generationen und Arm→Timer-Deadline bleiben außerhalb dieser Teilabnahme. Globale gemeinsame WCET/Stack-/E-/Host-/Hardware-/Releaseverpflichtungen bleiben offen.

## Vollständige technische Abnahme auf dem tatsächlichen Image

Canonical-Artefakt **16477873358**,80952481B, SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`; Native-Artefakt **16477577632**,30166606B, `e32f79a6f30bb0e81e38b35ade348b9b1867ffdfdfdc498851067d9fd1298063`. Beide ZIPs tatsächlich geladen und CRC/geprüfte Commitbindung bestätigt. Supplemental-Phase16476460917: `a44da8e67143b00cba7ff8ff3a4a767f1778e07d466b1a2fb916a975a2b5e081`; linked16475212910: `5d0e8af6bf3cb09e47ca46b08f730add7a9bb8dba8692fc30adbd526646b1cb1`.

Geprüft:143 Runtimequellen,792 gestagte Firmwarequellen,780 Native-Abhängigkeiten,204 Objekte, vier Inputaudits,14 Supplemental-Quellen,77 rekonstruierte Git-Trees;40 ELF-/Map-/Image-Hashes,28 A73-Hashes,22 verpflichtende Reports mit160 weiteren Imagebindungen. Vier tatsächliche CMake-Identitäten und unabhängiger Paarvergleich mit sechs Negativkontrollen bestanden. Die711/591/752/766 unterschiedlichen Application-Bytes der kanonischen/native Paare sind vollständig aufgelöst. Finales Native-ZIP und CI-Zwischenarchiv bleiben getrennte Identitäten.

| Board | Flash B | Delta zu336a | SRAM B | Bootloader-Lücke B | Bedingt frei B | FG-/IRQ-Stack B | Bedingte Lease / FG-Heater Clocks |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 |242150|+14|4382|11802|2032|1642 /136|22868 /924|
| RF2000 |249406|+16|4523|4546|1801|1731 /137|23725 /1197|
| RF2000v2 |249366|+16|4543|4586|1781|1731 /137|23725 /1197|
| RF2000-X44 |244462|+14|4391|9490|1938|1726 /137|23112 /998|

Recovery-Padding256B und36 Recovery-Bootfälle je Board bestanden. SRAM, bedingte Stack-/Lease-/Foreground-Antwortgrenzen, CRT-Konstruktorzahlen und Pre-main-Stack5 bleiben gegenüber336a gleich. Alle5820 Group1-Klassenwerte,192 Endpunktwerte,5823 Pfadbudgetwerte und64 benannten Loop-Komponenten je Board bleiben numerisch gleich. Die Maskierungsverträge und249/254/254/250 Kostenzeilen sind nach ausdrücklich geprüfter Reihenfolge-/Clone-ID-Normalisierung gleich. Raw-Reports sind **nicht** bytegleich: X44s byteidentische144B-Funktion `ZMotion::correctionLimited` hat einen anderen gleichteuren CFG-Zeugen27→31 Instruktionen, weiterhin50 Clocks; Gesamtgrenze2071, Suchzustände1187→1191. Adress-/Bytebindungen separat geprüft.

Alle20 frischen linked DMS-Fälle enthalten je96 tatsächlich committed RX-Reads im ersten wirklichen Hardwarefenster, keine Verluste und FIFO≤2; X-/E-Ränder geprüft. Fester Stimulusstart1936000, Byteperiode640, Frameabschluss616 Clocks; kleinste beobachtete Start-/Endreserven4928/3660. Keine neue globale Scheduleraussage.

**CU02772:**24 Capture- und48 Reportfälle bestanden. Unveränderter archivierter17161B-Treiber SHA256 `f1e22837936cf02fa9250fa73554be23a21fe46defbdf541fb9a48efa6a57f4e`; neue Resultate69385B, `934e0a84160cf73dfd7a2e9a474fbea0731acd0c1aa8a5edfc98ce26f7c273f9`. Vollständige Dictionaries exakt wie336a. Zusätzlicher Stack43/51, Mask9, RX-Prefix98 im erklärten Umfang.127 RX-Bytes sind erst nach vollständigem Drain beurteilt; nicht jeder Reportaufruf endet nach dem letzten Byte. Kein physischer Scanbeleg.

## Neun G1-Spuren und Nettoentscheidung

Die9/9 Fälle bestehen mit je96 logischen Commits und ACKs, unveränderten Manifesten, nominalen/physisch emulierten Schrittledgers sowie vollständigem Queue-/RX-/TX-Drain. Matrix4383B SHA256 `92e4f7540716a6e4b49981964b0ed1af9fa3e0ae952c1b3282543308fc5a27fc`. Baseline336a mit identischem additivem Observera630, sieben Streamquellen bytegleich; tatsächliche ZIPs und alle vier ELF-/HEX-Paare beider Stände, neun Reportdigests und Git-Blobs unabhängig gebunden. Einzige Produktionsdifferenz ist die oben erklärte Motion-Zeile.

| Board | X ACK B/s nachher | X Gewinn | XE ACK B/s nachher | XE Gewinn | NoMotion eigene Takte |
|---|---:|---:|---:|---:|---:|
| RF1000 |5125,858124|+0,817696%|4289,714615|+0,618632%|−380|
| RF2000 |4979,991107|+0,858159%|4171,253114|+0,796593%|−380|
| RF2000v2 |4977,114163|+0,875439%|5252,279635|+0,747720%|−380|
| RF2000-X44 |4999,776796|+0,874961%|4191,163630|+0,564643%|−380|

Alle600 NoMotion-Aufrufe sparen exakt380 eigene Foreground-Clocks nach Abzug des tatsächlichen Waits,23,75µs bei16MHz. XYZ-Zielvorbereitung, E-Quantisierung, Modalstaging und äußeres G1 bleiben in allen864 Befehlen einzeln kostengleich; nur der Queue-Vorbereitungsrest sinkt.239/264 Published-Aufrufe sparen277 Takte;25 besitzen separat festgehaltene Phasendifferenzen. Drei vollständige Published-Aufrufe werden teurer: RF1000-X/Befehl86 +2899, X44-X/Befehl82 +2890, RF1000-XE/Befehl82 +2816 Clocks, jeweils Belegung2→3 mit positiver statt null Startgeschwindigkeit. Profile wurden nicht auf Gleichheit normalisiert.

**Gegenkosten:** RF1000 Fullqueue bleibt bewegungsbegrenzt:2852,631043B/s, ACK-Fenster +64Clocks=4µs; letztes Retirement und letzter X-Pulsfall je+22Clocks. Bei X44-X erfolgt das letzte Retirement+6975Clocks=0,4359375ms, der letzte X-Pulsfall+6619Clocks später, obwohl ACK und letzter Dispatch früher liegen. `motionDrain` ist max(letztes Retirement, letzter beobachteter XYZ-STEP-Rand/E-Pulsfall), nicht `elapsedCycles`. Separate Replayenden ändern sich +3406 beziehungsweise−204Clocks; daraus keine allgemeine Druckdauer ableiten. Einige RX-Maxima steigen, etwa RF2000-X656→710, v2-XE738→762 und Fullqueue560→598Clocks. Alle FIFO2-Zertifikate bestehen, sämtliche Bytes werden konsumiert, DOR/Loss bleiben null; größte beobachtete Foreground-I-clear-Spanne624Clocks unverändert. Alle vier XE-Fälle behalten zwölf nominale/physische positive E-Pulse und final pending=lead=0; Servicepublikationen können sich phasenbedingt ändern.

Die feste12/36-Energie-/Periodenteilmenge besteht auf allen vier neuen Images mit je20 Grenzen/12 Initialarmen/12 Prä-Verbrauchszuständen/vier Joins. Numeric-Record34999B SHA256 `074b6739824409f61099a17d81eb9ef711e48b6f54ee2171ddb97f4e39fe20ae`; seine17 Quellenpins, unveränderte unabhängige Herleitung und tatsächliche Report-/Imagebindungen separat geprüft. Fullcase- und Arm→Timer-Deadline-Flags bleiben false.

**Entscheidung KEEP:** lokaler zustandsloser Ausdruck, nachgewiesene eigene CPU-Ersparnis und alle acht normalen ACK-Fenster besser, geringes Flashdelta und unverändertes SRAM sowie geprüfte bedingte Sicherheits-/Timinggrenzen. Gegenkosten bleiben ausdrücklich Teil der Entscheidung. Kein erfundener Durchschnitt, keine Behauptung allgemeiner20k-Leistung oder durchgehend sinkender Latenzen.

Reproduzierbare Detailbindungen: Vergleich SHA256 `327ea13a798ab877ce9784746fc21d4727b7e7e28e37484b6421916b25026ef6`; Archive/Images/Quellen `e8770c248e69f3472089062b567a017b7d72679863afaf3edfc9e0a81395740e`; Energie-Resultatbindung `41bba57670fc9b3f43d9671170108f274270316e0c1a73bdeb4847ed45e4d8c8`. Die maintained Testquellen und selektiv erhaltenen Referenzimages erlauben Wiederholung; generierte Reports bleiben außerhalb Git.

## Selektive Aufbewahrung

Nur das notwendige kanonische2e9-Archiv wird als neue Image-/Pacing-/Nettovergleichsreferenz erhalten; kein redundanter Native-Upload. Request `09bcd0e12462c9966db4ab0674af1427ef4d7e44`, [Transfer48694340641 / Nr.30](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/48694340641) SUCCESS/Attempt1. Pfad `Repetier-Firmware-Archive/new-evidence/Task0032/main-2772-2e9e7b05-artifact-16477873358.zip`. Tatsächliches Receipt-Artefakt16477438931,740B, SHA256 `dcd4f2d9e4dfcf469a880c1737a8c148c29dbdc9af7aa23656544595ac96701b`; CRC und exakter Request-/Run-/Artefakt-/Pfadbezug geprüft. PUT201, Upload und Readback je80952481B und derselbe kanonische SHA256 `2b28b85fe4d22bf29f1eb842ceaa944ca6cd51e47fd6f5763844e2d95d89a545`. Eigenständige zweite Receipt-/API-Prüfung bestanden. Keine Payloads oder Zugangsdaten in Git.
