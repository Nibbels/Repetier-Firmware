# Task0032: heterogene Mehrschrittkadenz

## Aktueller Wiedereinstieg — 13.12.2026

Die unveränderte 64/128/256-Schritt-X+F-Referenz wurde nach Task0044 erstmals mit dem ausdrücklich ausgewählten Grid-Energievertrag auf **allen vier** Originalimages von Main64c erneut vollständig erfasst und unabhängig verifiziert. Detachierter Prüfcode 2e7cae4f, aktueller Testcheckpoint26059acc; 448 Perioden, 447 physische Zielabstände, beide Grid-Übergänge, 70 Periodenstores/378 Wiederverwendungen je Board. Beide quantisierten Paar-Endpunkte werden weiterhin unabhängig geprüft; Grid übergibt die tatsächliche Energie (beide 2.808.976) statt der gerundeten Paar-Rate. [Exakte Quellen, Capture-Digests, Originalarchiv, Negativkontrollen und Grenzen](Task0032-0044-integration.md#independent-four-board-heterogeneous-grid-scope--13-december-2026). Alte 71/377-Nachweise unten bleiben historische Paar-Referenzen. Neu kein globaler Timing-/Freigabenachweis: keine Repeat-Hälften, Reduktion, kurze Hump-Profile oder positive CMP; gemeinsame E/DMS/IRQ-Abnahme und neuer UI-Stand f602 offen. Mindestüberschuss weiterhin 459 Takte, keine Kürzung freigegeben.

## Historischer Wiedereinstieg — 12.12.2026

1. **Tatsächliche Vier-Board-Abnahme auf neuem Main erneuert:** Die feste X+F-Kette mit 64/128/256 Schritten wurde nach den akzeptierten Referenzen `769412d1fc192bc628e712fe0a978bb6aa86c4bd` und `5ce2dcd4bb47d3b40bd28add8c94e05725445b3d` jetzt erneut auf allen vier Images von `7b7110fd4ab08449385cd429d1f0bc191e2d6585` ausgeführt. Pro Board werden wieder alle 448 logischen Schritte, 447 physischen Zielabstände, beide ungleichen Übergänge und 71 Periodenstores/377 Wiederverwendungen unabhängig geprüft. Der neue Consumer verlangt das zur geänderten Produktion passende `pair-snapshot-commit-v1`-Protokoll; alte Ein-Guard-Nachweise sind keine aktuelle Abnahme. [Neue vollständige Messwerte, Bindungen und Nachweisgrenzen](Task0032-cu070-selective-integration.md#fresh-actual-image-g1-acceptance).
2. **Exakte Grundlagen:** Aktueller 7b: Canonical #2823/Native #1259/Supplemental #1779 SUCCESS/Attempt1, finale Originalarchive/CMake/Paar und eigene neue Captures abgenommen. [Vollständige Abnahme und gesicherte Referenz](Task0032-cu070-selective-integration.md). Die unten dokumentierte [769-Abnahme](Task0032-thermal-repeat-target.md) bindet weiterhin #2816/#1252/#1772; die [5ce-Abnahme](Task0032-cu070-integration.md) weiterhin #2817/#1253/#1773. Jede Capturegruppe verwendet ihre eigenen passenden Images und Quellen; keine Imagegleichheit zwischen diesen drei Ständen wird behauptet.
3. **Keine alte Messung umetikettiert:** Die unveränderte [detaillierte Vorbereitungs- und Reuseakte](https://github.com/Nibbels/Repetier-Firmware/blob/5ce2dcd4bb47d3b40bd28add8c94e05725445b3d/coordination/tasks/Task0032-heterogeneous-cadence.md) bewahrt F-Vertrag, unabhängige Orakel, Kernel-/Negativkontrollen und die ursprünglichen 6745/1418-Referenzen. Der damalige Weg über 203 Produktionsblobs und 20 identische Images gilt für die veränderten 769-/5ce-Programme nicht. Die alten neun X/XE/Slow-Berichte behalten ausschließlich ihre ursprünglichen Commit-/Image-/Produceridentitäten. Die neue heterogene Kette wird vollständig aus ihren eigenen vier Images geprüft; sie ist keine Übertragung oder erneute Ausführung jener neun Fälle.
4. **Nächster Schritt:** Die Vier-Board-Wiederholung auf 7b ist abgeschlossen; Fall, Drahtbytes, Profile, Ankunftsphase und Auswahl der TX-Reihenfolge wurden nach Sichtung der Ergebnisse nicht angepasst. Die untenstehenden Detailtabellen behalten ausdrücklich ihre 769-/5ce-Bezüge; aktuelle 7b-Zahlen stehen in der verlinkten neuen Abnahme. Das Parallelprojekt Task0044 bleibt bei seinem Owner. Eine spätere Queue-/Compare-Phasenänderung braucht eine begründete eigene Eintritts-/Deadlinegrenze für die betroffenen realen Pfade und neue passende Imagebindungen. Die auch auf 7b beobachteten 459 zusätzlichen Takte sind keine pauschale Freigabe zum Kürzen der Periode; E-/CMP-/Retry-/Wrap-/Kaltstart- und allgemeine Durchsatzpflichten bleiben getrennt.

## Unveränderter Fall und unabhängiges Soll

Der gepflegte Fall heißt `x-heterogeneous-64-128-256`. Er enthält genau drei nummerierte Binary-V2-X+F-Kommandos mit je 18 Bytes, insgesamt 54 Bytes. Draht-SHA256: `2eb1e6f7aaf8a7550b153602edb2267731fedea608b7482ad862da22a95bcab3`. Die GCode-Dekodierung bindet F ausdrücklich an Bit0x0100 und an den tatsächlichen Offset26 im 45-Byte-Objekt; XYZ/E bleiben die vier Geometrieachsen.

| Generation | X absolut, Binary32-Bits | Primärschritte | F mm/min | unabhängiges Maximum | Plateauperiode, Takte |
|---|---|---:|---:|---:|---:|
| 1 | 0x411d14bb | 64 | 1200 | 3047 | 5252 |
| 2 | 0x412a8564 | 128 | 660 | 1676 | 9547 |
| 3 | 0x414566b7 | 256 | 900 | 2285 | 7003 |

Die deklarierte warme Vorgeschichte besteht aus drei vorbereiteten X-Profilen mit je 144 Schritten, Maximum 5000, Beschleunigung 228570, Endpunkten 0/1000/1000/0 und Joinflags 7. Anfang XYZ=(1000,1000,1000), Prefix-Endpunkt=(1432,1000,1000); Zielendpunkte 1496/1624/1880. Initialer Feed 10 mm/s, danach 20/11/15 mm/s; stabile absolute Modes, Multiplier 100, keine E-/CMP-Anforderung. Credit 127, Wirebeginn 65536, Frameperiode 14400 Takte, RX-Delay 640, Drainhorizont 620 ms, Scope 690 ms, sechs Thermalabschlüsse. Normale vierzeilige LCD- und warme Peripheriearbeit bleiben aktiv.

Die unabhängigen Binary32-/Fraction-Rechnungen liefern die Geometrie-Wurzelargumente 0x3e34a2c7/0x3f34a2c7/0x4034a2c7 und eindeutig gerundete Ergebnisse 0x3ed70a95/0x3f570a95/0x3fd70a95. Alle drei Segmentzeiten liegen über 250000 Takten; Short-Queue-Pacing ist in diesem Fall inaktiv. Das Orakel leitet sämtliche vier Admissionkombinationen vor Betrachtung einer Spur ab. Mindestens ein tatsächlich zugelassener ungleicher Übergang ist erforderlich; zwei geschützte Übergänge erfüllen die Abdeckung nicht.

## Tatsächliche Abnahme auf769

Alle vier Captures haben genau eine vollständige Spur; kein günstiger Zweig aus mehreren TX-Reihenfolgen wurde ausgewählt. Beide ungleichen Übergänge 1676→1675 und1675→1676 sind überall zugelassen. Alle drei Publikationen und beide vollständigen Tailtransaktionen liegen vor der ersten Zielaktivierung. Es gibt in diesen Captures keinen geschützten Zwischenübergang; eine neue tatsächliche Protected-Abdeckung wird nicht behauptet.

| Profil | Slots | Periodenstores | Arme ohne neuen Store |
|---|---:|---:|---:|
| 1 | 64 | 43 | 21 |
| 2 | 128 | 9 | 119 |
| 3 | 256 | 19 | 237 |
| **Je Board** | **448** | **71** | **377** |

Die Wiederverwendung wird über Generation/Ordinal, tatsächlichen Energiezustand, Owner, Clock und Restschritte geprüft, nicht nur über gleiche Periodenbytes. Vollständig gebunden sind je Board 449 Timer1-Boundaries, 448 Verbräuche, 897 rohe TCNT-Low/High-Paare, 449 Queue-Rückgaben und 448 Correction-Rückgaben. Die Zielbewegung besitzt 896 X-Flanken, genau 448 steigende und 448 fallende. Die 447 Abstände zerfallen vollständig in 63+127+255 Profilabstände und zwei Übergänge. Kein erfasster Abstand unterschreitet seine unabhängig bestimmte Sollperiode.

### Tatsächliche physische Abstände

Alle folgenden Werte sind CPU-Takte bei 16 MHz und ausschließlich endliche Beobachtungen dieses Falls. Die kleinsten inneren Abstände sind auf jedem Board 5711/10006/7462 für Profil 1/2/3. Der kleinste Mehrabstand gegenüber der jeweils zugehörigen Sollperiode ist 459 Takte, etwa 28,7 µs. Die tatsächliche Cruise-Geschwindigkeit liegt damit in dieser Simulation unter der nominalen Anforderung; das ist keine Erklärung durch Lookahead und noch kein freigegebener Kompensationswert.

| Board | Größter Mehrabstand Profil 1 / 2 / 3 | Übergangsabstand 1→2 / 2→3 | Maximale Guardverlängerung |
|---|---:|---:|---:|
| RF1000 | 853 / 803 / 1026 | 10009 / 9648 | 195 |
| RF2000 | 918 / 812 / 1097 | 10010 / 9648 | 192 |
| RF2000v2 | 916 / 811 / 1097 | 10010 / 9647 | 196 |
| RF2000-X44 | 913 / 819 / 1102 | 10010 / 9647 | 193 |

Die Sollperioden der beiden Übergänge sind 9550/9188. Je Board wurde eine Guardverlängerung beobachtet, höchstens 112 Takte vom Guardlesen bis zur Rückkehr und mindestens 38 Takte Compare-Headroom. Die anschließende [RF1000-Quellen-/Timeranalyse](Task0032-queue-phase-overhead.md) ordnet den ruhigen Anteil exakt als 28 Takte Flanke→Anker + 1 CTC-Takt + 430 Takte nächster Eintritt→Flanke zu und trennt die tatsächliche IRQ-Streuung. Diese endliche Ursachenklärung autorisiert keine pauschale Timer-/Periodenkürzung.

## Quellen- und Imagebindung

Original-Canonical-Artefakt 16589599564, 81050186 Bytes, SHA256 `4d5459b14bcddad2ab506979f88d32024d555d91aa1f67bb72e1fe9e254795c2`. Der saubere, isolierte Quellenroot stand während aller Aufzeichnungen und der Auswertung exakt auf 769412d1. Die zwölf vollständigen Producerpins und vier Consumer-/Orakelpins wurden gegen diesen Root geprüft. Je Board wurden elf deklarierte Produktionsquellen und vier Timerquellen mit den tatsächlichen gestagten Archivquellen abgeglichen; 60 Bindungen ohne Abweichung. Vier unterschiedliche tatsächliche ELF-/HEX-Identitäten stimmen mit Summary, Captures und Consumer überein. Quellen-/Imagebindung entfernt ausschließlich die vorgesehenen Arduino-#line-Direktiven.

| Capture | Bytes | SHA256 |
|---|---:|---|
| RF1000 | 23705454 | `cda1df9a3520d3d5ea1f1f6f09d670389e9bafdd4c73d1d26330531f9b382ee4` |
| RF2000 | 23406519 | `6db3220a670f0514c44be8dbcbd50ae1cd65c3e9c322b44b15b4d38fc99eca92` |
| RF2000v2 | 23391449 | `9cf941c29c2e7ff8a67c1eb6f8b40d0a3a572960164c7db4bf8a5bfdddbff6e8` |
| RF2000-X44 | 23477783 | `6ae52ba823c1e811be351ad5fd65f0a2a8f896334303d685c47b08a524b6e1e7` |

Vollständiger unabhängiger Consumerbericht: 1157739 Bytes, SHA256 `e9a2c2fbf6a4c9bf9db5cd4fe9e782897406365cfd0758d228b851bd84d3b99b`; Laufzeit 25,795 s. Die vier tatsächlichen Capturelaufzeiten sind 46,697/49,846/48,917/47,863 s; beobachtete maximale Kindprozess-RSS 262584 KiB. Das sind Messwerte der verwendeten Umgebung, keine Runtime-/Speicherobergrenzen für andere Fälle.

Reproduktion verwendet die unveränderten gepflegten Werkzeuge `g1_stream_linked.py` mit dem genannten Fall, je Board und explizitem `cancel-old-match`, anschließend `g1_heterogeneous_scope.py` mit allen vier Originalberichten, eigenem exaktem Quellenroot und dem vollständigen Original-Canonical-ZIP. Das frühe a73-input.zip genügt nicht. Die konkrete Argumentfolge, Exitcodes, Laufzeiten und Quellen-/Report-/Logdigests sind zusätzlich in den privaten Capturemanifesten gebunden. Die notwendige Original-Canonical-Referenz ist mit bytegleichem Readback selektiv gesichert; [Transfer und Reproduktionsgrund](Task0032-thermal-repeat-target.md#selective-reference-retention). Kein neuer Hook, keine Änderung der Firmwarequellen während der Messung und keine erneut erzeugte Rohdatenkopie in Git.

## Frische Wiederholung auf 5ce und Vergleich

Die vier neuen Aufzeichnungen und der vollständige eigene Consumer sind mit Exit 0 abgeschlossen. Alle zuvor erklärten 448 Slots, 447 Abstände, 896 Ziel-X-Flanken, 71 Periodenstores/377 Wiederverwendungen, 449 Timergrenzen, 897 TCNT-Paare sowie 449 Queue-/448 Correction-Rückgaben sind auf jedem Board erneut geprüft. Die gesamten unabhängig bestimmten Sollperiodenfolgen sind gegenüber 769 identisch. Auch beide ungleichen Joins sind wieder zugelassen; kein Abstand liegt unter seiner zugehörigen Sollperiode.

Die minimalen inneren physischen Abstände bleiben auf allen vier Boards 5711/10006/7462 Takte; der minimale Überschuss bleibt 459. Die vollständige Ursachenzerlegung 28+1+430 wurde ausschließlich für den beschriebenen 769-RF1000-Pfad durchgeführt. Der gleiche beobachtete Mindestüberschuss auf 5ce allein erweitert diese Ursachenprüfung nicht auf jede neue Instruktionsspur.

| Board | Größter Sollperiodenüberschuss 5ce, Profil 1/2/3 | Änderung gegen 769 | Joinabstände 5ce, 1→2/2→3 | Maximale Guardverlängerung 769→5ce |
|---|---:|---:|---:|---:|
| RF1000 | 853/801/1025 | 0/−2/−1 | 10012/9647 | 195→196 |
| RF2000 | 922/814/1098 | +4/+2/+1 | 10009/9647 | 192→194 |
| RF2000v2 | 914/814/1096 | −2/+3/−1 | 10012/9650 | 196→192 |
| RF2000-X44 | 911/819/1102 | −2/0/0 | 10010/9647 | 193→192 |

Die größten tatsächlichen Profilabstände sind auf 5ce 20069/10348/47798, 20067/10361/47799, 20067/10361/47797 und 20067/10366/47797 Takte in Boardreihenfolge. Sie enthalten die vorgesehenen Beschleunigungs-/Bremsphasen und sind von den oben gezeigten zusätzlichen Taktüberschüssen zu unterscheiden. Rohflanken und tatsächlich verbrauchte Perioden wurden hierfür unabhängig nachgerechnet. Die Join-Sollperioden bleiben 9550/9188; ihre tatsächlichen Überschüsse sind 462/459, 459/459, 462/462 und 460/459. Je Board weiterhin genau ein Guard-Eingriff, maximal 112 Takte Guardlesen→Rückkehr und mindestens 38 Takte Compare-Headroom. Kleine phasenabhängige Änderungen werden nicht als allgemeine Verbesserung oder Gleichheit aller Laufzeiten ausgegeben.

### Neue Bindungen und Reproduktion

Original-Canonical-Artefakt 16592956939: 80475171 Byte, SHA256 `62542d68eea5e71785bc489c44fdfe5fff1c11c1c2c54175f4cc15a9f873fe70`. Der eigene isolierte Quellenroot ist sauber auf 5ce. Alle zwölf Producerpins, vier Consumerpins und je elf deklarierte Produktions- plus vier Timerquellen wurden neu gegen diesen Stand bzw. die tatsächlichen Stagingdateien geprüft: 60 Bindungen. Alle vier unterschiedlichen ELFs passen zu ZIP, Summary, Capture und Consumer; die tatsächlichen ELF-Textbytes wurden zusätzlich gegen die jeweiligen HEX-Bytes geprüft.

Hauptconsumer, Orakel und Energy-Verifier sind bytegleich zur 769-Referenz. Der PeriodScope-Verifier hat jetzt SHA256 `d765827003e44a16384936ebc1cba2e5bd24e8d0d9828934d553b11fe0b414f5`; der gelesene Diff enthält ausschließlich den CU070-Kommentar und die Motion.cpp-/MoveQueue.h-Quellenpins, keine Änderung von Berechnungen oder Assertions. Unter den zwölf Producerdateien ändern sich `g1_stream_linked.py`, `g1_activity_witness.py` und `command_foreground.py`; die vier neuen Aufzeichnungen binden ausdrücklich deren aktuelle eigene Quellen und den neuen Empfangsobjektumfang. Keine pauschale Werkzeugbytegleichheit behauptet.

| Neuer Capture | Bytes | SHA256 |
|---|---:|---|
| RF1000 | 23761126 | `6f1501cb19a88d026e848999118eeedb4ed050994de76f9146c04ba858c27698` |
| RF2000 | 23424769 | `a336420bf789d5a02dc4a58a7cbc87fef1cbe084b82db7ac830b5ffe50afea42` |
| RF2000v2 | 23404884 | `8dd282561fe8c8928fcd974b38fbc68ae70eb9d41f5f6497d8933ca015dc29f3` |
| RF2000-X44 | 23486654 | `563fe2eb9ba34cd75d50460e490043b01568bf9f460d6e3a1d40aa268d6eaba1` |

Neuer vollständiger Consumerbericht: 1157750 Byte, SHA256 `db2329e06e4eb6122eed270e0f6c4196982007557302df34ce73200c1a5ac361`; 22,361 s. Die vier Capturelaufzeiten sind 47,280/46,036/47,364/45,088 s, größte beobachtete Kindprozess-RSS 262616 KiB. Der unveränderte Reproduktionsaufruf nutzt denselben oben deklarierten Fall mit `cancel-old-match`, dann alle vier Berichte, den eigenen exakten Root und das vollständige Original-ZIP. Exakte Argumentfolgen, Exitcodes, Zeitwerte und Digests sind in den privaten Capturemanifesten gebunden. Die unabhängige reine Ergebnis-/Bindungsreview ist 17876 Byte, SHA256 `866a72d5751709e49513e9e4285636b75c5a6a61f7464572058f5fdd9475f02d`; sie führt Firmware oder Consumer nicht erneut aus.

Die aktuelle Canonical-Referenz ist separat mit tatsächlichem byte-/hashgleichem Readback gesichert: [genauer Transfer und Reproduktionsgrund](Task0032-cu070-integration.md#selective-reference-retention). Die vorherige 769-Referenz bleibt erhalten. Keine Capture-/Archivpayloads in Git. Beide Stände behalten dieselben unten genannten engen Nachweisgrenzen.

## Nachweisgrenze und erhaltene Folgepflichten

Der Consumer führt selbst null Firmwareinstruktionen aus; er prüft die vier zuvor tatsächlich erzeugten vollständigen Captures. `heterogeneousCadenceScopeVerified=true` bei weiterhin `armToTimerDeadlineBoundaryObserved=false`, `fullCaseExactPeriodProof=false` und `releaseProof=false`.

Dies ist eine feste reine X-Kette mit deklarierter warmer Vorgeschichte und sechs Thermalabschlüssen. Keine positive CMP-Korrektur, kein pending/sticky Compare, Timerwrap, erschöpfter E-Retry oder Kaltstart. Bestehende Guard-/Wrap-/Numerik-/Passivitäts-/Protected-Kontrollen behalten ihre eigenen ursprünglichen Umfänge. Allgemeine Deadline-, sustained 20k-, Heater-/Stack-, E-Suffix-, physische Hardware- und Releasepflichten bleiben offen. Die konkreten Compare-Tail-Teilgrenzen dürfen nicht als Gesamt-ISR-/Nested-WCET verwendet werden.

Die ausführliche ursprüngliche F-/Kernel-/Legacy-Reuse-Entwicklung ist über den unveränderten historischen Link oben erhalten. Deren bedingte Imagegleichheit wird für neue Produktionsstände nicht vorausgesetzt oder behauptet. Für einen weiteren aktuellen Legacy-/E-/Throughputvergleich sind die jeweils erforderlichen frischen oder tatsächlich gleichwertigen Eingänge separat nachzuweisen.
