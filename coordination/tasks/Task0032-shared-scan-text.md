# Task0032 · Identische Meldungen im Flash

Die [Vorgaben zur Flash-Reserve](Task0032-flash-policy.md) und die [Textdokumentation für Task0040](Task0032-Task0040-flash-text.md) gelten weiter. Keine Kürzung oder Übersetzung. Sämtliche unten aufgeführten Texte sind vorher und nachher identisch. Bei einer Rücknahme den ursprünglichen Speicherort aus dem Elternstand wiederherstellen und die zugehörigen Quellausschnitte der Hosttests gemeinsam zurücknehmen.

## Auswahl

Auf #305 enthalten die RF2000-Bilder 63 Gruppen mehrfach abgelegter ASCII-Texte mit 1.030 zusätzlichen Bytes. Das ist der Inhalt der überzähligen Kopien, einschließlich der abschließenden Nullbytes. Das gemeinsame Ablegen kann zusätzliche Zeiger, Aufrufe oder andere Änderungen beim Linken verursachen. Die tatsächliche Größe folgt aus dem vollständigen Programm.

Der [Textvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/ec80be4077225ada07e7511d54677ca06c355271/tools/task0032-scan-text.py) liest Symboladressen und die zugehörigen Bytes aus den geprüften HEX-Dateien. Er zählt je belegter Adresse einmal und berücksichtigt benannte, nullterminierte, vollständig lesbare ASCII-Texte im unteren 64-KiB-Bereich. Nicht enthalten sind unter anderem unbenannte Daten und Texte mit speziellen LCD-Zeichen. Die Vergleichsgruppe umfasst genau sieben Meldungen. Bei der Scanbezeichnung und beim Hinweis auf Drift gibt es weiterhin unabhängige Verbraucher in Menü und Fehlerliste.

| Alter und neuer Wortlaut | Kopien vorher → nachher | Entfallende Bytes | Gemeinsamer Ort |
|---|---:|---:|---|
| `Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.` | 2 → 1 | 88 | [ScanProbe.cpp](../../Repetier/ScanProbe.cpp) |
| `profile unavailable. Select a valid profile or scan a new mesh.` | 2 → 1 | 64 | [BedMeshStorage.h](../../Repetier/BedMeshStorage.h) |
| `Z-offset edit rejected` | 4 → 1 | 69 | [Communication.cpp](../../Repetier/Communication.cpp) |
| `Z-Offset-Scan` | 5 → 2 | 42 | [ZOffsetScan.cpp](../../Repetier/ZOffsetScan.cpp) |
| `Relax or wait` | 3 → 2 | 14 | ScanProbe.cpp |
| `Checking DMS` | 2 → 1 | 13 | ScanProbe.cpp |
| `G92: invalid position` | 2 → 1 | 22 | [GCodeMotion.cpp](../../Repetier/GCodeMotion.cpp) |

Die Drucksensoranzeige und der gemeinsame Hinweis zum Entlasten des Hotends bleiben an den bisherigen Stellen beider Scanabläufe. Die Scan-Tests prüfen die Reihenfolge einschließlich der abgeschalteten Extrudermotoren. Der Abbruchtest verwendet die gemeinsame Titelfunktion. Die Druckermeldung zu einer abgewiesenen Z-Korrektur ist für beide Tasten, Einstellmenü und Host dieselbe. Die eigene Meldung für den EEPROM-Zugriff bleibt erhalten. Beide G92-Fehlerpfade verwerfen die unzulässige Eingabe vor der Änderung der Koordinaten.

## Platz im fertigen Programm

Gegenüber [#306](Task0032-paired-g1.md) sparen alle vier Varianten vor dem Auffüllen 600 Byte. Davon entfallen 312 Byte auf die sieben Texte. Der Symbolvergleich erklärt die übrigen 288 Byte. `dispatchScanWork` wird um 292 Byte kleiner, `executeCommandAction` um zwölf und `executeGCode` um sechs. Die neue Funktion `showPressureStatus` belegt 22 Byte. Beim RF2000v2 schrumpft zusätzlich die Auffüllung von 258 auf 256 Byte. Die Zahlen gelten für beide Buildwege.

| Board | Ohne Auffüllung | Auffüllung | Flash gesamt | Gewinn | Frei bis 253.952 | Davon über 256 Reserve | Statisches SRAM | Bedingt frei nach Stapelansatz |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| RF1000 | 245.764 | 256 | 246.020 | 600 | 7.932 | 7.676 | 5.590 | 787 |
| RF2000 | 252.770 | 256 | 253.026 | 600 | 926 | 670 | 5.722 | 640 |
| RF2000v2 | 252.730 | 256 | 252.986 | 602 | 966 | 710 | 5.742 | 620 |
| RF2000-X44 | 247.566 | 256 | 247.822 | 600 | 6.130 | 5.874 | 5.590 | 774 |

Alle Werte in Byte. Die Auffüllung im Bild und die freie Reserve oberhalb des Bilds sind getrennte Größen. Der Spielraum künftiger Änderungen hängt auch von der Lage des Wiederanlaufcodes ab. Statisches SRAM und bedingte Restwerte bleiben unverändert. Der vollständige Stapelnachweis steht aus.

## Scanablauf und Register

Der [Bildvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/599949449cbb3a3f500ddf1a5f17af958c2a72e9/tools/task0032-junction-images.py) prüft 200 Übersetzungseingaben je Board. Nur für die zehn zusätzlichen Dateien aus #307 lässt er die festgelegten Änderungen gegenüber #306 zu. Die 135 Ergebnisse an Bewegungsübergängen und die 117 direkten Register-Schreibstellen ohne SREG je Board stimmen mit #303 überein. Für die Funktionsnamen berücksichtigt er ausschließlich die überprüfte LTO-Nummerierung von `cutMachineOutputsForReset` und `failHeaterLease`. Das deckt indirekte Schreibzugriffe über Zeiger nicht ab.

Bei elf der 13 Sprungtabellen sind alle relativen Abstände gleich geblieben. Die beiden Tabellen in `dispatchScanWork` haben weiterhin zehn und 21 Ziele. Der Vergleich leitet den erwarteten Fingerabdruck aus der Referenz mit den beiden einzeln geprüften neuen Versatzlisten ab. Er prüft sämtliche Bereichsgrenzen, Standardzweige und 269 Einträge. Je 295 einzelne Änderungen eines Versatzes um zwei Byte ergeben einen abweichenden Fingerabdruck.

Der direkte Vergleich der HEX-Dateien vor und nach #307 ergibt je Bild 31 voneinander verschiedene Ziele innerhalb der Scanfunktion. Auf dem RF1000 führt der Aufruf jetzt über eine zusätzliche Sprunganweisung. Auf dem RF2000v2 und X44 entfällt dieser Umweg. Auf dem RF2000 bleiben die Ziele direkt erreichbar. Die beiden Standardzweige führen jeweils zum selben 52 Byte langen, bytegleichen Funktionsende bis einschließlich RET. Die Strukturprüfung ergänzt die Ablaufprüfungen im Hosttest. Sie belegt keine allgemeine Gleichheit aller Laufzeiten.

Die regulären Hosttests einschließlich TWI sind in der CI unverändert durchgelaufen. Bei der lokalen Wiederholung des TWI-Tests unter Prozessüberwachung war die Lecksuche des Sanitizers deaktiviert. Alle übrigen lokalen TWI-Prüfungen blieben aktiv.

## Einfluss auf den Druckfluss

Die [17 Native-Versuche auf dem RF1000](Task0032-paired-g1.md#gelinkter-rf1000) liefern dieselben Messwerte wie #306. Die zwölf Zweierfolgen ergeben insgesamt 110 vorzeitige Leerstände, davon 47 beim längsten Zusatzabstand von 250 ms. Der [Vergleich zu #305](Task0032-refill-window.md#zweiergruppen-mit-langer-pause) zeigt, wie stark die Dauer der Pause das Ergebnis beeinflusst.

Auch die [zwölf V2-Fahrten unter Heizlast](Task0032-paired-g1.md#gesamtsystem-und-druckfluss) stimmen bei Bewegung, Extrusion, Quittungen und Rechenzeit jeweils mit #306 überein. Alle 3.072 Quittungen bei 67.584 Bytes kommen in der richtigen Reihenfolge. Keine vorzeitige Leerung in diesen Fahrten. Die zusätzliche Reihenfolge bei gleichzeitigem Senden und Schreiben auf X44 wurde getrennt geprüft. Der offene E-Saldo bleibt zwischen −2 und +2. Alle 13 Abläufe erfüllen die geprüften Periodengrenzen. Die geringste beobachtete UART-Reserve beträgt 137 Takte.

Von #303 zu #307 fällt die mittlere relative Streuung der Geschwindigkeit über acht G1 von 6,865 % auf 5,105 %. Sie sinkt in sieben der zwölf Fahrten. Der größte relative Anstieg in einer einzelnen Fahrt beträgt 3,84 %. Die mittlere X-Geschwindigkeit steigt von 21,868 auf 22,281 mm/s. Die Ergebnisse setzen die untersuchten Datenströme und den simulierten Host voraus.

### Was hinter dem Mittelwert steckt

Vier Boards je Zeile, gleich gewichtet. Die Streuung ist der Variationskoeffizient der X-Geschwindigkeiten über je acht aufeinanderfolgende G1. Der Bereich N17 bis N269 erfasst auch den Übergang in die gleichmäßige Fahrt und den Auslauf. Das engere Fenster N79 bis N206 trennt davon den mittleren Abschnitt. Alle Spalten vergleichen #303 mit #307.

| Weg je G1 und angeforderte Geschwindigkeit | X in mm/s N17–269 | Streuung N17–269 | Streuung N79–206 |
|---|---:|---:|---:|
| 0,0625 mm bei 75 mm/s | 13,707 → 13,757 | 5,268 → 5,327 % | 1,513 → 1,561 % |
| 0,11 mm bei 100 mm/s | 21,296 → 21,355 | 6,130 → 6,135 % | 0,896 → 0,942 % |
| 0,20 mm bei 100 mm/s | 30,601 → 31,730 | 9,197 → 3,853 % | 10,549 → 0,194 % |

Der Gewinn an Gleichmäßigkeit kommt in dieser Gruppe von den Wegen mit 0,20 mm. Für die zwei kürzeren Weglängen steigt die mittlere Streuung leicht. Auf #307 bleiben im mittleren Abschnitt dieser acht Fahrten durchgehend mindestens 36 von 40 Plätzen belegt. Bei 0,20 mm sind es mindestens 32. Auf allen vier Boards bleibt die geplante Obergrenze dort bei 0,20 mm während der mittleren 128 Befehle konstant. Kleinere Schwankungen der tatsächlichen Schritte bleiben messbar.

Für den nächsten Vergleich die volle Queue gesondert untersuchen. Bei hoher Belegung die vorbereitete Obergrenze, die geplanten Schrittzeiten und die ausgegebenen Flanken zeitlich zuordnen. Damit lassen sich Änderungen der Planung von Verzögerungen in der Ausführung trennen. Bei knapper Belegung die [Restfahrzeit und den Nachschub](Task0032-paired-g1.md#annahmen-zur-gleichmäßigkeit) vergleichen. Eine globale stärkere Verlangsamung würde beide Fälle vermischen.

Das ist ein Entwicklungsstand. Die übergreifende P0-Prüfung bleibt bei 19 von 48. Unter anderem sind das Alter einzelner ausstehender E-Schritte, indirekte Registerzugriffe und der allgemeine Echtzeitnachweis offen. Es gab keinen Hardwarelauf und keine Freigabe.

## Prüfstand und Herkunft

| Ereignis | Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|---|
| [PR #307](https://github.com/Nibbels/Repetier-Firmware/pull/307), Kopf [52d0e479](https://github.com/Nibbels/Repetier-Firmware/commit/52d0e47993e2f66b64ea586acb2d00b66f14991c) | [56316eeb](https://github.com/Nibbels/Repetier-Firmware/commit/56316eebbcfea213f2c2eee06e44e53e088718b7) | [#2973](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611507/job/156378850236) | [#1409](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611533/job/156378850389) | [#1929](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611534/job/156378850786) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611534/job/156378851037) |
| Push ai-firmware-review | [01e2a549](https://github.com/Nibbels/Repetier-Firmware/commit/01e2a5490fc7a046dbe399edbfd8e7cf39e33793) | [#2974](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707899/job/156401183600) | [#1410](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707881/job/156401183343) | [#1930](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707907/job/156401183427) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707907/job/156401183701) |

Beide Ereignisse sind grün. Eltern `792c1a92e7dab48e4b44c8278dfbae279cb2fb34` und `52d0e47993e2f66b64ea586acb2d00b66f14991c`, Baum `4144ea4d580f82f376affc92bd24e7fe700d93f7`. Die aktiven Zusatzprüfungen decken archivierte Kosten und den Taktvergleich ab. Die Kennung in beiden Archivberichten und der Canonical-Digest im Paarvergleich stimmen je Ereignis. Die Bewegungsmessungen auf dem Testmerge gelten für dieselben acht Programme auf der Integration. Alle 16 ELF- und HEX-Prüfsummen wurden einzeln verglichen.

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `98930ca90e34483c3dde176f0997e5485cebc15bf0d60cf8b3f4fb8da99d610d` | `b423e044c0f2c0c8080b641b9dc9bb33ef8faa1cb650792cbcf050623cc99d4a` |
| RF1000 Repetier.ino.hex | `f4612751692966a2797a0d5fa8404acdd3303fa1db30a98fe19abb6ca6f288e4` | `ad5c614e4a6f5ba25f2735fceae1f6cc581393ecc506e3c413a2d6419aef93fb` |
| RF2000 Repetier.ino.elf | `5bdb81fe97d6daf4399f9bcbdcceaf2a9db8ac2bc1298953b442dc0a49570da5` | `cd5c5a25a24e00456ca926c8b29b23c22e747d5fdce1e32585e7ea326e8c12a6` |
| RF2000 Repetier.ino.hex | `c3e96c68470a27790d791ebacb35b1d70fa2d7c19c46fd5c68c1ee67604164ab` | `079b84216efafeb7a6b5b7f3a2e8c160a761d623c918616020c7e680def51909` |
| RF2000v2 Repetier.ino.elf | `76a39443ecfecc7940e561c37d0ef2e5d35d70f3a2017ac9e215adc7cf187a4c` | `eaedbdc3514bec0a913fe9623d86246e0b2319433f790d6f80f7b77d5d720ece` |
| RF2000v2 Repetier.ino.hex | `8d810416ad2631f0b3b4ca7af6ab9e21ec8da72519bfae681be762f5b6731836` | `a3c232e39d50d6ecb21b3024f0ddb33c9c86a74c268ebab3b93972e67430aa59` |
| RF2000-X44 Repetier.ino.elf | `c3f40aa8dbb28480ab68f252e5a4c93fca7585018452fc099f5d3cfe40020ff1` | `aea679d54cb26bafa247c5596c40bdc90078aa4d2f217548da0afdc237950d06` |
| RF2000-X44 Repetier.ino.hex | `c6e19b80e6c70f162e075979e5930b00dd72b61ea366c91d285e916216bbe7d3` | `4232a4a6928e8d422233230d20d75f33d40fa3027ba3c93f2a55df2dc563e3b0` |

Nur die Integrationsarchive liegen unter `Repetier-Firmware-Archive/new-evidence/Task0032/`. Die Rücklesung bestätigt jeweils Bytezahl und SHA-256. Die Testmerge-Archive sind nur über ihre Herkunft dokumentiert.

| Ereignis und Datei | Bytes | SHA-256 | Rücklesung |
|---|---:|---|---|
| [PR #2973 · 17389775043](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611507/artifacts/17389775043) | 92209452 | `ab631c1472d268a84903b705282df37b5b1b92fa25100d3a34b96e50c83a1ef8` | – |
| [PR #1409 · 17389725266](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50678611533/artifacts/17389725266) | 31452048 | `12e7ef1c6edfcd8adfc6f4cd8e2a609090381dedb6f22a82f7939585ef58ffa7` | – |
| [canonical-2974-01e2a549-artifact-17392285682.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707899/artifacts/17392285682) | 92209273 | `c38da63bb9717aba214872cd30b24a264cab1c087e91cf205e5f5644744fbd79` | 50690822051 |
| [native-1410-01e2a549-artifact-17392475854.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50685707881/artifacts/17392475854) | 31452071 | `e8463074843d4169fdb046f8c5f366079f3d1413b800703e2141c55a8697c818` | 50690911139 |
