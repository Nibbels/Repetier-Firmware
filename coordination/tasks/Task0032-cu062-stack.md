# Task0032 · CU062 und Stackbedarf

0032 hat [#276](https://github.com/Nibbels/Repetier-Firmware/pull/276) auf `ai-firmware-review` integriert und den exakten Main [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e) geprüft. Das [exklusive Fenster](../cleanup/CU-062-window.md) ist geschlossen. Die beiden Compileranweisungen aus [#275](https://github.com/Nibbels/Repetier-Firmware/pull/275) wurden anschließend auf dem integrierten CU062-Stand erneut geprüft und übernommen. R03 [#270](https://github.com/Nibbels/Repetier-Firmware/pull/270) und R05 [#272](https://github.com/Nibbels/Repetier-Firmware/pull/272) wurden [anschließend getrennt geprüft](Task0032-cu070-closeout.md). Keine Hardwareabnahme oder Freigabe zum Flashen.

## Wo die 624 Byte auf dem RF2000 anfallen

Verglichen wurden [Main nach X45](Task0032-cu057-x45.md) [a94360eb](https://github.com/Nibbels/Repetier-Firmware/commit/a94360eb8dba6958116c4516c1cb53ec85e8d73e) und [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e). Die ELF-Funktionsbereiche wachsen um 608 bis 624 Byte. Die Größen der Flash-Datenobjekte, des initialisierten Datensegments und der Recovery-Lücke bleiben gleich. Die Tabelle zählt jeden belegten Bereich einmal und fasst gleichnamige LTO-Klone zusammen. Einbettung und Auslagerung können Code zwischen Symbolen verschieben. Die Spalten messen daher die Änderung der gelinkten Funktionen. Auf dem RF2000 und dem RF2000v2 entfallen zusammen 444 der 624 zusätzlichen Byte auf Druckstopp und Z-Rückzug. Das sind rund 71 Prozent. Daraus lässt sich keine gleich große Einsparung ableiten.

| Board | Stop und TX | moveZ | Pause | Settings | Motoren | Queue | Service und Abschluss | Übrige netto | Summe |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | +296 | +148 | +70 | +50 | +42 | +4 | -108 | +106 | +608 |
| RF2000 | +296 | +148 | +70 | +50 | +42 | +4 | -104 | +118 | +624 |
| RF2000v2 | +296 | +148 | +70 | +50 | +42 | +4 | -104 | +118 | +624 |
| RF2000-X44 | +296 | +148 | +70 | +50 | +42 | +4 | -108 | +118 | +620 |

- `Printer::finishPrintStop` wächst von 600 auf 770 Byte. Der eingebettete Abbruchcursor übernimmt nur vollständig publizierte Zeilen. `NormalStop::tryWriteSpan` belegt weitere 126 Byte für die Zustandsabfragen und das begrenzte Warten auf Platz. Beide Pfade nutzen bereits `UsbSerial::tryWriteSpan` für die Publikation. Die Terminalmeldung muss ohne Warten zurückkehren. Die verschobenen Zeichenketten ergeben netto 0 Byte.
- `Calibration::moveZ` wächst von 1694 auf 1842 Byte. Darin liegt der eingebettete `runScanMove` mit der einmaligen Freigabe und dem Abschluss bei Rückkehr oder Widerruf. Die 148 Byte enthalten auch geänderte Sprünge, Registerbelegung und Positionsabfragen.
- Die übrigen Gruppen umfassen `PrintPause::discardPendingExtrusion`, `failSettings`, das Abschalten der Schrittmotoren und Extruder einschließlich `mayDisableMotors`, `MoveQueue::publish` mit `prepareQueueMove` sowie `servicePrintFeatures` mit `runCompletion`. Der Rest enthält unter anderem `main`, Scandispatch und weitere geänderte Aufrufer.

## Maschinenzustand, Host und Bewegung

[Übergänge](../cleanup/CU-062-implementation.md) und [Vorher-Fälle](../cleanup/CU-062-window.md) wurden mit dem [übergebenen Stand](https://github.com/Nibbels/Repetier-Firmware/pull/276) abgeglichen. CU062 ändert 32 Produktionsdateien und entfernt `blockAll` vollständig. Der zugehörige Firmwarebaum ist `8b0ca41294831337411fd29a4f707453fed49191`. Ein einziges Byte im PrintJob bestimmt die Maschinenrechte. Die Jobphase und der Schutz gegen Wiedereintritt in defekte Settings bleiben eigenständig.

0032 hat die drei CU062-Reihen lokal wiederholt. Alle 412 migrierten Fälle und 76 zusätzlichen Unterbrechungen stimmen auf dem Stand von #276 bytegenau mit dem CI-Protokoll überein. Je Board sind es 41 Aufrufpfade, 29 erzwungene Übernahmen, 33 TX-Füllstände und 19 weitere erzwungene Fälle. Hinzu kommen 5656 Zustandsfälle und 19 bzw. 5 verworfene Mutationen der beiden bestehenden Testreihen.

- Ein vollständiges Abbruchpaar je Vorgang auch bei Übernahme nach der ersten Zeile. Die Übernahme in den Sendepuffer bestätigt keinen Empfang beim Host.
- Bei 1280 Schritten/mm ungestört 6400 Pulse. Beim erzwungenen Settings-Widerruf nach dem ersten Puls endet dieser regulär. Die früheren 6399 zusätzlichen Anstiege und die verspätete Abschaltung entfallen. Kein regulärer Auslöser zu genau diesem Zeitpunkt belegt.
- Ein wartender Direct-Aufruf kehrt ohne zweite Störung zurück. Eine echte Thermalbestätigung übernimmt noch ausstehende Bereinigung. Timer1 publiziert keine neue Arbeit nach dem Widerruf.

## Speicher je integriertem Bild

Alle Werte in Byte. Die beiden Recovery-Grenzen werden unabhängig geprüft. Extra bezeichnet den Rest vor dem Bootloader nach Abzug der Mindestreserve von 256 Byte. Canonical und Native stimmen in Flash und statischem SRAM je Board überein. Paar zählt die vom Vergleich erklärten Byteunterschiede. Der A73-Vordergrundpfad über M3079, der getrennt ausgewertete M206-Pfad und die freie SRAM-Reserve sind bedingte Rechnungen auf den jeweiligen Bildern.

| Stand | Board | Flash | Lücke | Frei bis Bootloader | Extra | SRAM statisch | M3079 + IRQ | M206 | SRAM frei | Paar |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Main 276 | RF1000 | 245960 | 256 | 7992 | 7736 | 5456 | 1707 + 139 | 844 | 890 | 584 |
| Main 276 | RF2000 | 253122 | 256 | 830 | 574 | 5590 | 1718 + 140 | 851 | 744 | 426 |
| Main 276 | RF2000v2 | 253082 | 256 | 870 | 614 | 5610 | 1718 + 140 | 851 | 724 | 703 |
| Main 276 | RF2000-X44 | 248064 | 256 | 5888 | 5632 | 5456 | 1719 + 140 | 856 | 877 | 654 |
| Main 275 | RF1000 | 246092 | 256 | 7860 | 7604 | 5456 | 1667 + 139 | 936 | 930 | 736 |
| Main 275 | RF2000 | 253284 | 256 | 668 | 412 | 5590 | 1681 + 140 | 942 | 781 | 563 |
| Main 275 | RF2000v2 | 253244 | 256 | 708 | 452 | 5610 | 1681 + 140 | 942 | 761 | 658 |
| Main 275 | RF2000-X44 | 248228 | 256 | 5724 | 5468 | 5456 | 1679 + 140 | 948 | 917 | 570 |

## Stackoptimierung auf dem CU062-Stand

Die alte [Vergleichsreihe](https://github.com/Nibbels/Repetier-Firmware/pull/275) zeigte den Nachteil von `noinline` allein an `EEPROM::update`. G1 brauchte 102 Takte und 104 Byte mehr. Beide Compileranweisungen gemeinsam halten die M206-Puffer aus `dispatchMachine` heraus und den Bewegungsswitch in `executeGCode`. Gegenüber Main 276 ändern sich nur die Deklaration in `Eeprom.h` und die Einbettung in `GCodeCommands.cpp` mit Kommentaren.

| Board | dispatchMachine | Δ M3079 | Δ M206 | Δ Flash | G1 Takte X / XE | G1 Stack |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 144 → 104 | -40 | +92 | +132 | 19463 / 24294 | 297 |
| RF2000 | 141 → 104 | -37 | +91 | +162 | 19525 / 24548 | 310 |
| RF2000v2 | 141 → 104 | -37 | +91 | +162 | 19521 / 24282 | 310 |
| RF2000-X44 | 144 → 104 | -40 | +92 | +164 | 19463 / 24294 | 310 |

Auf RF2000 und v2 sinkt die Codegröße von `dispatchMachine` von 11026 auf 8624 Byte. Die separate Funktion `EEPROM::update` belegt 2564 Byte. Zusammen ergibt das 162 Byte mehr Flash. Nach der bereits in CU062 gemessenen Zunahme von 624 Byte liegt die Summe auf diesen beiden Boards 786 Byte über dem X45-Stand.

Pro Board wurden sechs G1-Replays aus den gelinkten Planerfällen in ASCII und Binary V2 mit X und XE geprüft. Je Fall folgten elf G21. Die 288 Ausführungen behalten Eingabe, Dekodierung, Vordergrundtakte und beobachteten Stack zwischen Main 276 und Main 275 bei. Die Beobachtung zählt abgeschlossene Stackpointer-Updates im Vordergrund. Der höhere Bedarf beim einzelnen EEPROM-Schreibbefehl bleibt auf jedem Board mindestens 731 Byte unter M3079. Auf RF2000 und v2 liegt der M3079-Pfad mit 1681 Byte nun 5 Byte unter dem Stand vor X45. CU062 selbst kostete gegenüber dem X45-Stand in diesen Fällen einen zusätzlichen Takt für X und zwei für XE. Der dabei beobachtete Stack sank um ein Byte. Keine Aussage über beliebige Befehlsfolgen.

## Zeitverhalten im AVR-Modell

Takte bei 16 MHz. VG bezeichnet geschlossene Vordergrundmaske und fortlaufende Heizantwort, Lease die Reaktion ab Compare-Gleichheit. T1 zeigt maskierten Körper und vollständigen Pfad mit Eintritt, T0A die eigene Ausführung mit Eintritt und T0B den eigenen Körper. E zählt vom sichtbaren wartenden Compare bis zur Auswahl und bis zur Wiederbewaffnung oder Abschaltung. RX und UDRE sind beobachtete Maxima. Z gibt den kleinsten Abstand steigender Flanken in 66 Kettenprofilen je Board an.

| Board | VG | Lease | T1 | T0A / T0B | E | RX / UDRE | Z |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 921 / 926 | 22920 | 2140 / 12819 | 265 / 1496 | 3627 / 3901 | 83 / 84 | 2856 |
| RF2000 | 1193 / 1198 | 23776 | 2146 / 13141 | 283 / 1783 | 4186 / 4478 | 83 / 84 | 2856 |
| RF2000v2 | 1193 / 1198 | 23776 | 2146 / 13141 | 283 / 1783 | 4186 / 4478 | 83 / 84 | 2856 |
| RF2000-X44 | 994 / 999 | 23163 | 2121 / 12771 | 262 / 1592 | 3787 / 4058 | 83 / 84 | 2856 |

Gegenüber dem X45-Stand sinkt T1 um 14 bzw. 127 Takte. Beide E-Werte steigen um 9 Takte. Die nächste unveränderte Gleichheit liegt bei 16320 Takten. Die Rechnung setzt normale zulässige Timer1-Eintritte, dauerhaft sichtbares freigegebenes OCF0A und die geprüfte Verschachtelung voraus. Für UART gelten 640 Takte je Byte und die Anteile 87 / 90 / 64 für RX, TX und leeren TX. Die [Transportfälle](Task0032-transport-cut.md) bleiben konkrete Beobachtungen. Die gemeinsame Last-, IRQ-, Stack- und Hardwarequalifikation bleibt offen.

Die Werte in der Tabelle, die geprüften IRQ-Stackwerte und die kumulative Vordergrundmaskenreihe bleiben mit #275 gleich.

## Geprüfte Revisionen

| Stand | Quelle | Geprüfte Revision | Canonical / Native / Supplemental |
|---|---|---|---|
| PR 276 | [da4e8cb2](https://github.com/Nibbels/Repetier-Firmware/commit/da4e8cb20acf95eab83ffbc4ccf74c8be584ac3c) | [8bb61eb5](https://github.com/Nibbels/Repetier-Firmware/commit/8bb61eb54d4d2806e5a27a467b7cc60633e04b9a) | [#2873](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791370) / [#1309](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791362) / [#1829](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365) |
| Main 276 | Push | [8d8683e7](https://github.com/Nibbels/Repetier-Firmware/commit/8d8683e7e962cebcfc627b4ab8adea984144ff2e) | [#2874](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308997) / [#1310](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308910) / [#1830](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043) |
| PR 275 mit CU062 | [e3d4bd77](https://github.com/Nibbels/Repetier-Firmware/commit/e3d4bd776ebfdadadb1ebdd6c34fe53d696cdef6) | [26222c5e](https://github.com/Nibbels/Repetier-Firmware/commit/26222c5e07a99b6be819323daa6f6335321122e8) | [#2875](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658164) / [#1311](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658075) / [#1831](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093) |
| Main 275 | Push | [f1895773](https://github.com/Nibbels/Repetier-Firmware/commit/f1895773b9d61255afc4535dc4945d5165905d59) | [#2876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202) / [#1312](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326189) / [#1832](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197) |

Je Integration stimmen alle 20 verglichenen Canonical-ELF- und Bilddateien mit dem entsprechenden Testmerge überein. Je Archiv wurden viermal 199 gebaute Quellen gegen Git, 148 Live-Quellen, 21 revisionsgebundene Berichte, 36 Bootfälle pro Board, Maps, Native-Objekte und der Paarbericht mit sechs negativen Kontrollen geprüft. Die 609 Temperaturfälle bleiben erhalten. Die Koordinationsänderungen nach dem letzten aufgeführten Push ändern keine Build- oder Testeingaben.

<details>
<summary>Jobs und Originalarchive</summary>

| Stand | Prüfung | Jobs | Archiv | Bytes | SHA-256 |
|---|---|---|---|---:|---|
| PR 276 | Canonical | [151085630076](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791370/job/151085630076) | [16679665406](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791370/artifacts/16679665406) | 83936289 | `0223a82e6f6bc9f69af6d6df103b76d1565d934f2d71e654587b19975fc5162c` |
| PR 276 | Native | [151085630188](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791362/job/151085630188) | [16679256701](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791362/artifacts/16679256701) | 31182548 | `eac94bac22b5bd64258b969086486fa849f0c042afeb22c4c8a65e78e4fe7f8b` |
| PR 276 | Phase | [151085630904](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/job/151085630904) / [151085631108](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/job/151085631108) | [16676812247](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/artifacts/16676812247) | 10549 | `98485b88b3693119e003299f544c4c6cab428683163f5c84604909765935259d` |
| PR 276 | Kosten | [151085630904](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/job/151085630904) / [151085631108](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/job/151085631108) | [16676537656](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49115791365/artifacts/16676537656) | 43436 | `2b5abfd9a49a20ca0cfac8639d146649f0c17e00675cfe840aea67757f82cac3` |
| Main 276 | Canonical | [151131601061](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308997/job/151131601061) | [16684339509](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308997/artifacts/16684339509) | 83936182 | `ca86d1be4643b38209538a54a9c0c98a0bbf381aa17b7f54fb12828f0a16b644` |
| Main 276 | Native | [151131600714](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308910/job/151131600714) | [16684244257](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130308910/artifacts/16684244257) | 31182379 | `7c27d1d11af690a2e7346415dbec8aa67d09d8f6bbc7a986a469a183ab9c8cf2` |
| Main 276 | Phase | [151131601361](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/job/151131601361) / [151131601741](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/job/151131601741) | [16683101241](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/artifacts/16683101241) | 10549 | `56fa0493be27c5bca2788c0905d61376a937909d17153cf8eebce1f7289a27cc` |
| Main 276 | Kosten | [151131601361](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/job/151131601361) / [151131601741](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/job/151131601741) | [16682593002](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130309043/artifacts/16682593002) | 43436 | `fe050288b3b4153b46b25b6425e869990a09cecff451084e547b7d7ebcf078c5` |
| PR 275 mit CU062 | Canonical | [151132712391](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658164/job/151132712391) | [16684144130](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658164/artifacts/16684144130) | 83946525 | `66c31ff7804797196d120bc7db802696f912aef7d927a06323ed07b12aa4db7b` |
| PR 275 mit CU062 | Native | [151132711901](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658075/job/151132711901) | [16684653768](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658075/artifacts/16684653768) | 31177409 | `0f0f1f21777b60473fbb7863400f7f6bd94737968ec20a3fd8591e5af79a5503` |
| PR 275 mit CU062 | Phase | [151132712651](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/job/151132712651) / [151132713342](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/job/151132713342) | [16683186120](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/artifacts/16683186120) | 10549 | `ea5577e0123c7ab426506b524af482b0bcf7a4c4ad10c475707a4ab6cd55f6fd` |
| PR 275 mit CU062 | Kosten | [151132712651](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/job/151132712651) / [151132713342](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/job/151132713342) | [16683176539](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49130658093/artifacts/16683176539) | 43436 | `2c1a539b471a96b4cb0ceb934cac4e90162c9bfed640c91bc552239276a42e10` |
| Main 275 | Canonical | [151147645645](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202/job/151147645645) | [16686468704](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326202/artifacts/16686468704) | 83946942 | `d8cab5820964926fd2a0ff032f888229384525f4b15fb7b35af10dc5f94f3077` |
| Main 275 | Native | [151147645637](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326189/job/151147645637) | [16687105842](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326189/artifacts/16687105842) | 31177508 | `03ed441a825c93e6e9704c7dc8759ec3f2a6f6b8aab584e6e12941e5a93fa5f7` |
| Main 275 | Phase | [151147646028](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/job/151147646028) / [151147646307](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/job/151147646307) | [16684139838](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/artifacts/16684139838) | 10549 | `f6c15ced1bc96e2cdf764ec66d3264238d16520c4751c5638507cf925d3ea21f` |
| Main 275 | Kosten | [151147646028](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/job/151147646028) / [151147646307](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/job/151147646307) | [16685097028](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49135326197/artifacts/16685097028) | 43436 | `5f5474cb03b6f875aeac84199309ce6687f9f9517c70a98bc3a897012a694e45` |

</details>
