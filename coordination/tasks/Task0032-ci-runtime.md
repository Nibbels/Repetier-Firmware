# Task0032 · Parallele Replays und offene Freigabe

## Integration auf #2978

Die drei Änderungen auf `ai-firmware-review` teilen sich einen Push ab `0e99ac9a`. Die Firmwarequellen bleiben gegenüber [#2977](Task0032-filter.md) unverändert.

- [5946092f](https://github.com/Nibbels/Repetier-Firmware/commit/5946092ff51ae548e3987e6b45992afb234fae67) prüft die Freigabe einzelner E-Pulse im tatsächlichen C++-Treiber an 64 Timerphasen. Die 5.376 Kombinationen decken auch vorübergehende Freigaben ab, die vor der Ausrichtung wieder verschwinden. [Annahmen und Grenzen](Task0032-service-checks.md).
- [c9af2301](https://github.com/Nibbels/Repetier-Firmware/commit/c9af23014d9d17c86687900feec3b08fe6f8f29a) plant weitere Frames im simulierten Host beim Start und nach zurückgegebenem Kredit ein. Dazwischen kann kein zusätzlicher Frame in das Fenster passen. Die Gegenproben vergleichen einzelne und gemeinsam verarbeitete Bestätigungen bei 63 und 127 Byte. Ein lokaler Vergleich mit dem Vorgänger ergab für 256 Fälle an 14.416 Messpunkten identische Zustände und Endberichte.
- [eaace79a](https://github.com/Nibbels/Repetier-Firmware/commit/eaace79abba59dc0281380fc203ca679cde49797) löst im AVR-Simulator feste Symboladressen einmal je Bild auf. Die Werte werden weiter aktuell aus dem Speicher gelesen. Die Fortschreibung behält die Reihenfolge Timer0, Timer3, Timer5, ADC bei. Die Entscheidung über fällige Interrupts bleibt an derselben Befehlsgrenze.

### Laufzeit und Abdeckung

Die regulären Prüfungen [#2978](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50771137277/job/156673849990), [#1414](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50771137282/job/156673849991) und [#1934](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50771137261/job/156673850559) bestanden auf `eaace79abba59dc0281380fc203ca679cde49797`. Zehn lokale Testprogramme bestanden ebenfalls. Für acht paarweise verglichene Gruppen mit BedMesh und 127 Byte Kredit oder absichtlich überschrittenem Kredit sank die lokale CPU-Zeit von 149,596 auf 141,698 s, um 5,28 %. Zwei der vier Versuche mit überschrittenem Kredit liefen etwas länger. Die acht JSON-Ergebnisse stimmen mit der Referenz überein.

| Abschnitt des Hauptjobs | [#2977](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50758934700/job/156633220584) | #2978 |
|---|---:|---:|
| Host einschließlich der vier Builds | ca. 564 s | ca. 488 s |
| Advance mit vier parallelen Boards | 1.078,793 s | 828,455 s |
| Erste bis letzte Protokollzeile | 35 min 58 s | 28 min 18 s |

Die beiden Jobs liegen 7 min 40 s auseinander. Schon die Phasen vor der Advance-Prüfung waren unterschiedlich schnell. Der Vergleich lässt offen, wie viel sich bei anderen Runnern wiederholen lässt. Der native Job wartet auf das erste Archiv und läuft teilweise parallel.

Die 258 Hostbefehle und die Namen der 259 Hostprotokolle stimmen überein. Dazu gehören die volle Bewegungs- und Befehlsqueue, geordnete Wiederholung, UART-Überlauf, M112, 328 Fälle für Übergabe und Ringumlauf sowie 144 Notfallfälle in ASCII, V1 und V2. Beide neuen Prüfausgaben stehen im Archiv. Die vier Boards bestehen je 48 Advance-Fälle. Für den Vergleich des vollständigen `linked-advance-debt.json` mit 778.822.680 Byte wurden genau fünf Felder angeglichen. Der Commit und vier neu berechnete SHA-256-Werte der Disassemblierungen unterscheiden sich. In jeder Disassemblierung unterscheidet sich nur der temporäre Pfad der ELF-Datei in der zweiten Zeile. Alle übrigen Bytes im Bericht stimmen überein. SHA-256 vor dem Abgleich für #2977 ist `df713cab9ccb7daee32b6bcbe162d7db16ff29d1012cbc7ece32176aefe701e9`, für #2978 `9913d198a9fd8f0b43201f3313815043f10af03e59e8607ab36ef372f745a742`.

### Herkunft der Programme

Beide ZIP-Dateien wurden heruntergeladen und gegen Größe, SHA-256 und Commit geprüft. Der native Vergleich verweist auf den Digest des ersten Archivs.

- [#2978 · 17427051378](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50771137277/artifacts/17427051378) · 92.171.371 Byte · `b9b56d1bb39769059271a2687595ed6d6f4129e4454e14165d7efee6276c4c58`
- [#1414 · 17427197108](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50771137282/artifacts/17427197108) · 31.412.598 Byte · `e07451346f42833e132636194c1f26d733c077f9495f87472add29cacde3d928`

Die je 200 Quelleinträge, Größen, sechs Negativkontrollen und fünf nativen Fahrberichte stimmen mit dem Vorgänger überein. Für alle acht ELF-/HEX-Paare gelten die [bereits gesicherten Einzelprüfsummen und Archivpfade](Task0032-filter.md#gesicherte-referenzen). Damit bleiben die gesicherten Bilder von #2977 und #1413 die Langzeitreferenz. Es gibt keine zweite Archivkopie der neuen CI-Pakete.

Auf dem nativen RF1000 von #1414 wurden [die 24 Vorschubfälle und die unveränderte Folge bei F600 mit 38 X-Schritten](Task0032-low-depth.md) sowie [das Schubprofil ab Angebot mit Advance 20](Task0032-restart.md) erneut ausgeführt. Alle Ergebniszeilen nach dem Herkunftskopf sind identisch zu #1413. Die [gemeinsame Freigabe](Task0032-point5.md) bleibt offen. P0 bleibt bei 20 von 48 und `releaseProof=false`.

## Integration auf #2977

[Der gemeinsame Lauf mit dem neuen Nachschubfilter](Task0032-filter.md#laufzeit-auf-github) hat die Simulatoränderung übernommen. Die Advance-Prüfung dauerte rund 133 s weniger. Der Hauptjob war in dieser Stichprobe 31 s länger. Die folgenden Abschnitte halten den früheren Vergleich und die damalige Planung fest.

## Stand auf #2976

Drei kleine Änderungen gingen gemeinsam als Fast-forward von [9fba4849](https://github.com/Nibbels/Repetier-Firmware/commit/9fba48490a9ada8f161c5f97c778fcebc15a611c) auf [4e487094](https://github.com/Nibbels/Repetier-Firmware/commit/4e4870942e02e6897d69dd43316d119885a1c26c). Ein Push auf `ai-firmware-review` löste die drei regulären Prüfgruppen aus. Direkter Elternstand af2322448da8d17cd766dcbfc078f059f225465a, Baum ce811ebadb99fe765951a911118f4aa494856c59. Die Firmwarequellen bleiben unverändert.

- [b56dc01b](https://github.com/Nibbels/Repetier-Firmware/commit/b56dc01b45d0f62c9bd61825b6768301c16d7bf8) verteilt elf voneinander unabhängige AVR-Prüfungen auf vier Gruppen. Sie lesen dieselben Bilder und schreiben getrennte Berichte. Vor dem Vier-Board-Lauf für Advance müssen alle Gruppen erfolgreich beendet sein. Fehler wurden lokal in jeden der elf Befehle einzeln eingespeist. Auch bei Umleitung oder Pipeline schlugen alle elf Versuche wie erwartet fehl. Auf den Bildern von #2975 benötigten die Gruppen lokal 153 s gegenüber 365 s seriell. Alle 20 Ausgaben stimmen nach JSON-Vergleich und Ausklammern der Laufzeitzeile im Tool-Motion-Protokoll überein.
- [af232244](https://github.com/Nibbels/Repetier-Firmware/commit/af2322448da8d17cd766dcbfc078f059f225465a) führt die unabhängigen Python-Tests auf bis zu vier verfügbaren CPUs aus. Nur der Hauptprozess schreibt die Befehlsliste und sammelt Fehler in Entdeckungsreihenfolge. Der Versionsaufruf und die zwei C++-Paare aus Übersetzen und Ausführen bleiben seriell. Unter absichtlich vertauschten Abschlüssen bleiben Protokolle und Fehlermeldungen zugeordnet. Lokale Läufe nutzten die verfügbare NetworkX-Installation und wegen der lokalen Laufzeitumgebung ASan ohne Lecksuche. Die Einstellungen auf GitHub bleiben erhalten.
- [4e487094](https://github.com/Nibbels/Repetier-Firmware/commit/4e4870942e02e6897d69dd43316d119885a1c26c) bindet das Hostinventar an die tatsächlichen Befehle. Die Freigabeprüfung läuft unabhängig von der Reihenfolge der parallelen Prozesse.

## Laufzeit auf GitHub

| Abschnitt im Hauptjob | [#2975](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50693541886/job/156426047636) | [#2976](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187363/job/156447011829) |
|---|---:|---:|
| Host bis zur Versionsabfrage der Arduino CLI | ca. 687 s | ca. 423 s |
| Host einschließlich der vier Builds | ca. 758 s | ca. 495 s |
| Elf unabhängige Prüfungen der AVR-Bilder | ca. 285 s | ca. 142 s |
| Advance mit vier parallelen Boards | 1.219,765 s | 1.211,995 s |
| Erste bis letzte Protokollzeile | 42 min 12 s | 35 min 27 s |

Der Hauptjob war in diesem Vergleich 6 min 45 s kürzer, rund 16 %. Die erste Zeile ist in der zweiten enthalten. Alle 258 Befehle in derselben Reihenfolge und alle 259 Protokollnamen stimmen zwischen den beiden Läufen überein. Das längste verbleibende Stück ist die gemeinsame Simulation der Schrittanforderungen und ihrer Bedienung für Advance.

Die beiden Läufe sind Stichproben auf verschiedenen Runnern. Zeiten verstehen sich ohne Wartezeit vor dem Start des jeweiligen Jobs. Das native Vergleichsergebnis setzt die Verfügbarkeit des kanonischen Archivs voraus. Deshalb lassen sich die Zeiten beider Jobs nicht addieren.

## Stand der Freigabe

Das alte Inventar mit 87 Textprotokollen gilt ausschließlich für die beiden bereits bestätigten Testmerges 69fe79d7fe2a34242281a9f8d64bd1a331e0a6c1 und ad56ada4251411d0af5eeadd418c93470cf05605. Deren damalige Dateinamen wurden aus Git rekonstruiert. Die historischen Archive wurden für diese Änderung nicht erneut ausgeführt.

Heute liefern 253 Python-Prüfungen, die Compilerabfrage und die beiden C++-Paare 258 Befehle und mit `commands.txt` genau 259 Protokolle. 85 Namen bleiben, 174 kommen hinzu. Bed-Matrix wurde zu Bed-Mesh. Der alte RAM-Gap-Test bezog sich auf das entfernte `HAL::getFreeRam`. Die Namen dienen zur Identifikation. Auch die Inhalte vieler beibehaltener Tests haben sich geändert. Die Prüfung erwartet den SHA-256-Wert `81ff2f310a302efc04d3e3c956f7d44df3f550c1a5b18a9d424d878494517767` der sortierten Protokollnamen mit LF zwischen den Einträgen und zusätzlich die vollständigen Produktionsbefehle. Neun Gegenproben betreffen fehlende, doppelte oder fremde Protokolle, vertauschte Herkunft, Interpreter, Compileroption, Python-Pfad und ausführbare Datei. Die Indexprüfung erteilt keine eigene Maschinenfreigabe.

Auf #2976 stehen alle vier gemeinsamen Bedingungen auf wahr. Nur `reviewedHostInventory` hat gegenüber #2975 seinen Wert geändert. Alle 44 Einzelwerte der Boards sind identisch, je vier von elf erfüllt. Insgesamt sind damit **20 von 48** statt 19 von 48 erfüllt. Die [sieben offenen Bedingungen je Board](Task0032-point5.md#heizfreigabe-und-unabhängige-gegenprüfung) bleiben bestehen. `releaseProof=false`. H1 bis H4 bleiben offen.

Die [Prüfung der Treiberauswahl](https://github.com/Nibbels/Repetier-Firmware/blob/0a7b496b8480b33ca5b63d3f40b15013fee0c78c/tools/task0032-drv-broadcast.py) rekonstruiert die Befehle von `broadcastRegister` aus dem Pinvertrag. Sie prüft fünf Aufrufstellen aus main, das Ziel und die Bytes des TX-Helfers, die Ein- und Ausgänge sowie SREG-Sicherung, CLI und Wiederherstellung je Schreibstelle. Auf RF1000 gehen zehn indirekte Schreibstellen an PORTJ und PORTL. Auf RF2000, RF2000v2 und X44 sind es jeweils acht, hinzu kommen je zwei direkte Schreibbefehle an PORTB. Insgesamt 34 indirekte Stellen und 420 abgewiesene Mutationen einschließlich fremder Einstiege. Es gelten weiterhin die Voraussetzungen zu CRT, Sprungtabellen, Registererhaltung, gültigen Rückkehradressen und Reset. Andere Zeigerzugriffe und die unabhängige Stackprüfung bleiben offen.

## Nächster gebündelter Lauf

[4deca21a](https://github.com/Nibbels/Repetier-Firmware/commit/4deca21a8d4e7b84b7df0e93130bb613e84ecae4) liegt separat auf `task/Task0032-ci-replay-time`. Der Diagnosecode vermeidet doppelte Zeitabfragen an derselben Instruktionsgrenze sowie unnötige Suche bei inaktivem TWI, UART und Timer0. Der Zeitpunkt nach dem Dispatch wird weiter neu gelesen. Die Prüfung der Gleichstände im Empfang und der Interruptreihenfolge umfasst 49.131 RX-Fortschritte, darunter 1.311 Gleichstände, sowie 65.536 Flag- und Maskenkombinationen.

Die lokale Wiederholung von `advance-debt-linked.py --jobs 4` auf #2975 lieferte auf allen vier Boards exakt den ursprünglichen Bericht mit 778.827.235 Bytes und SHA-256 `47de49a694f0c26e7b834696bbbcf8da1eca044b9784a9d3b4ee1c329865885b`. Im engen CPU-Vergleich auf #307 für den frühen Mesh-Überlastfall sank die Zeit auf RF1000 von 9,57 auf 7,96 s und auf X44 von 9,07 auf 8,00 s. Auf dem separaten Commit liefen auch die 258 lokalen Hostbefehle in 215,94 s erfolgreich durch. Es galten dieselben lokalen Einschränkungen bei NetworkX und ASan wie oben. Für eine Aussage über die Gesamtlaufzeit ist eine gemeinsame künftige CI erforderlich. Den Commit beim nächsten passenden Vorhaben auf den aktuellen Entwicklungsstand übernehmen und die regulären Prüfgruppen genau einmal gemeinsam ausführen.

## Belege

Geprüfter Push `4e4870942e02e6897d69dd43316d119885a1c26c`. Alle drei Prüfgruppen bestanden. [Hauptlauf #2976](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187363/job/156447011829), [Native #1412](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187316/job/156447012544) sowie #1932 mit [Kosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187307/job/156447013136) und [Phasenvergleich](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187307/job/156447013449). Beide ZIP-Dateien wurden heruntergeladen und gegen Größe, Commit und SHA-256 geprüft.

- [#2976 · 17397184612](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187363/artifacts/17397184612) · 92.161.529 Byte · `8fc55adba0b83ab750886f2895a91be606c6b91410389e8cff8be48643e4ab13`
- [#1412 · 17397238373](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50700187316/artifacts/17397238373) · 31.409.191 Byte · `55f237f80ad3c8b1db0b81ea9c7391127831db4b241d90a16e6a20b80dcbadd7`

Beim Vergleich der beiden Bauwege für diesen Push sind alle Unterschiede für jedes Board geklärt. Gegenüber #2975 sind die 200 kanonischen Sketch-Eingaben je Board nach Entfernen der erzeugten ersten Zeile identisch. Flash vor und nach Auffüllung und statisches SRAM blieben in beiden Bauwegen gleich. Auf RF2000 bleiben 926 Byte bis zur Anwendungsgrenze, davon 670 über der Reserve. `PrintLine::queue` belegt in allen Bildern 2.605 Byte.

Der zusätzliche Vergleich **zwischen den Tagen** mit dem [regulären Prüfer](../../tools/task0039-compare-builds.py) brach beim ersten RF1000-Vergleich an Adresse `0x1483` wegen eines unbekannten Bytes ab. Eine getrennte Prüfung mit `board_image` hat alle acht Paare aus #2975/#1411 und #2976/#1412 adressweise verglichen. Identische Adressmengen, EEPROM-Daten und Sprungstubs. In jedem Programmbild änderte sich genau ein Byte im [Firmwaredatum](../../Repetier/Communication.cpp#L25) von `Dec 20 2026` auf `Dec 21 2026`. Die Adresse ist `0x1483` auf RF1000, `0x15a6` auf RF2000 und RF2000v2 und `0x1527` auf X44. Die Prüfsummen der Dateien unterscheiden sich. Die Vergleichsregeln bleiben unverändert.

Der [Ortsvergleich der E-Schritte](Task0032-horizon.md) mit #1412 reproduzierte die sechs Ergebnisse von #1411 nach der Herkunftszeile exakt. Eingaben, ELF und HEX wurden vor dem Lauf geprüft.

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `2a93ce807c5b0ef5bfdbfb012ef64c4cee3a5784b22520f4c69aaf539574c6f7` | `bd4e21809fa8c0eb6f022d301c6550dd83c48dc803713218fe920043041a5811` |
| RF1000 Repetier.ino.hex | `4b028c7ae087760f4983d380ec7476263d84c3ca33a09c8d8d4a3852a59c50eb` | `550137acd598061ff866ee742c91984bb149a3dba9828c331db17e92df02e299` |
| RF2000 Repetier.ino.elf | `897693a9079f4dfc230cf29401c2368aece1c62a0c00fc37f23fe29a30240439` | `a7bb1899e346b736e190a44c0680caa6ac8cb0f7ab0e6d2023721d94aee57910` |
| RF2000 Repetier.ino.hex | `dbf5676d2d7ad7294f252d96480b131555b0ad44c641d0a333c51883947cf5af` | `b3e752b5c6e40e78d2d762ae8c16ad9d265455f93c88ef0137bf75638cce36c6` |
| RF2000v2 Repetier.ino.elf | `d5770d28e50a0c83ad953ece8df5c7188bade49b52630640c9296fe6bb6c544e` | `66ab09f81821839cc68ada0278c19c8b436ce610edce4ff7905ec5bd9451f25d` |
| RF2000v2 Repetier.ino.hex | `5933be2cd5219532db4e2185fc92f0ad86710a5bddbb6f08a61003dcd7d231e0` | `2de67a47df6e590cc71ec1d0b5c98df5d79fb8036374a33abcc689d0d9d9ef43` |
| RF2000-X44 Repetier.ino.elf | `3efb06742729448d89214af9f53e9cc56c41265a3d3a0bb9df165a615d14d940` | `737d78a64fd000f758a5244cc01a2432188df30013e49b66b2f14d6d0ae704a3` |
| RF2000-X44 Repetier.ino.hex | `83f14a47c3acb5f870b6ea5e9dd125de40bcee18c363f0317f304661ebfbd156` | `ab504134871ee338058e39f38eee94878b1f61552f2fae6e1a6103d88d1c930a` |

Die [archivierte Referenz #307](Task0032-shared-scan-text.md) reicht für die Wiederholung der Druckversuche aus. Die [Aufräumänderung an der Queue](Task0032.md#queue-duration-reference) erklärt die bereits einzeln geprüften Änderungen der Sprungtabellen gegenüber #307. Keine weitere Kopie der unveränderten Firmware nötig. Die Treiberprüfung verwendet den vollständigen getesteten Commit, den SHA-256-Wert des kanonischen Archivs und den Archivpfad als Positionsargumente in dieser Reihenfolge. Die [Queue- und E-Versuche](Task0032-horizon.md) und die [Analyse der Schrittzeiten](Task0032-step-times.md) nennen die jeweiligen Reproduktionsbefehle.
