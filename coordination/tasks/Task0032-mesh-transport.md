# Task0032 · Transportfehler beim Speichern des Z-Offsets

[Fortsetzung mit PR #281](Task0032-rx-calibration.md) prüft den kompakten Empfangsrahmen und die kürzere Sensorumrechnung ohne weiteren Empfang vor der Temperaturregelung.

[PR #280](https://github.com/Nibbels/Repetier-Firmware/pull/280) verkürzt im beheizten RF2000v2-Versuch die Zeit vom gesetzten UART-Rahmenfehler bis LOW an Hotend 0 von **9,088 auf 0,151 ms**. Der AVR übernimmt den Fehler bei freiem EEPROM-Bus, noch während der Chip die bereits gesendete Seite intern programmiert. Im separaten Überkreditversuch dauert es bis zur Fehlersperre **19 µs länger**. Entwicklung auf `ai-firmware-review`, keine Hardwareabnahme oder Freigabe.

Alle nachfolgend gemessenen Zeiten stammen aus dem Modell der gelinkten AVR-Programme bei 16 MHz, jeweils mit den aufgeführten Eingaben und Startphasen. Die Tabellen nennen CPU-Takte. Die Zeitwerte sind keine garantierten Maxima.

## Fehlerreaktion auf dem RF2000v2

Der Heizlastversuch beginnt in beiden Programmen mit demselben Drahtfehler bei Takt 1.712.000. Das Zeichen endet bei 1.712.616. Die ISR setzt das dauerhafte Fehlerflag bei 1.713.062. Ab diesem Schreibzugriff wird gemessen.

| Bis zum jeweiligen Ereignis | [#279](Task0032-lcd-service.md) | #280 |
|---|---:|---:|
| Fehlersperre, Vordergrund | 69.034 | 1.017 |
| Fehlersperre, Interrupts | 76.150 | 1.174 |
| Fehlersperre, gesamt | 145.184 | 2.191 |
| Hotend 0 LOW | 145.414 | 2.421 |
| Steigende X- und E0-Flanken bis zur Sperre | 36 / 49 | 1 / 0 |
| Von der Sperre bis zur Wiederherstellung der Interruptfreigabe | 729 | 729 |

- **Vorher** lag die beobachtete erste Rückkehr bei +2.042 Takten. Die Firmware führte noch 13 Notfallvorschauen aus, las den Profilkopf zurück und begann bei +140.640 mit der Veröffentlichung des Offsets. Erst der äußere Dienst übernahm den Transportfehler.
- **Jetzt** erreicht die Firmware nach 2.104 Takten wieder den eingeschränkten EEPROM-Dienst, prüft den Transport ab +2.111 und übernimmt nach der Freigabeprüfung den Fehler. Kein weiterer Adressversuch, kein Readback und kein Schreiben des Offsets ins RAM bis zur Sperre. Von der Sperre bis LOW vergehen in beiden Ständen 230 Takte.
- **Überkredit ohne Heizanforderung** erzeugt bei Byte-ID 207 nach acht ACKs einen Software-Ringverlust. Die Sperre folgt nach 3.314 → 3.618 Takten (0,207 → 0,226 ms). Davon entfallen 917 → 1.219 auf den Vordergrund und 2.397 → 2.399 auf Interrupts. Je eine weitere steigende X- und E0-Flanke vor der Sperre, danach 717 Takte bis zur Wiederherstellung der Interruptfreigabe.
- In beiden Versuchspaaren erfolgt nach dem gesetzten Fehlerflag keine weitere Veröffentlichung des RX-Lesepunkts. Ab der Sperre bis einschließlich Rückkehr des nächsten tatsächlich ausgeführten Timer1-Interrupts bleibt jede weitere STEP-Flanke aus. Der unabhängige Beobachter prüft je Lauf 148 Quellbindungen vor und nach dem Versuch, die bytegleiche Übernahme der ursprünglichen Messung sowie die geschützte Abschaltfolge. Der Paarvergleich weist 28 gezielt veränderte Ergebnisse zurück.

## EEPROM und Priorität

`EEPROM::serviceMeshIO` führt zuerst die vorhandene eingeschränkte Wartung aus. Liegt anschließend an einer Zugriffsgrenze ein Transportfehler vor und gibt `settingsReady()` den Betrieb frei, ruft die Firmware den vorhandenen vollständigen Transportstopp auf. Der verschachtelte Aufruf in `waitBounded` kennzeichnet einen laufenden EEPROM-Zugriff. Ein UART-Verlust allein reißt diesen Zugriff einschließlich STOP nicht ab. M112, Temperaturregelung, bestehende Fehler und Busfristen gelten weiter. Ein bereits anstehender Bewegungs-, Temperatur- oder Konfigurationsfehler behält seine Zuständigkeit. Der abgebrochene Profilzugriff löst keinen zweiten Konfigurationsfehler aus.

Im RF2000v2-Heizversuch endet das Schreiben des 18-Byte-Kopfs mit +5 µm an Adresse `0x4000` bei 1.673.534. Fünf abgewiesene Adressabfragen folgen. Das letzte STOP endet bei 1.706.342, der zugehörige Softwareabschluss bei 1.710.802. Bei Übernahme des Fehlers sind Bus, Übertragungsobjekt und zugehöriger Puffer frei. Bis zur Timer1-Rückkehr bei 1.716.768 bleibt die Programmierung offen. Das Modell beendet sie erst bei 1.753.534. Eine unabhängig fortgeschriebene Kopie prüft alle 32.768 Bytes und ausschließlich den erwarteten neuen Kopf. Das laufende Modell wird dabei nicht vorgezogen.

Ein Abbruch kann also beim nächsten Start den bereits vollständig programmierten neuen Wert hinterlassen. Die Firmware meldet den abgebrochenen Vorgang nicht als bestätigt und wiederholt ihn nicht blind. Der Hosttest prüft alle 16 Unterbrechungspunkte einer Änderung von 25 auf 30 µm mit flachem und gemessenem Profil. Vor dem Schreiben ist nach Neustart der alte Wert lesbar, nach dem modellierten vollständigen Schreiben der neue. Die getrennten 1.449 unterbrochenen Seiten-, Kopf- und Selektorschreibvorgänge sowie 248 Unterbrechungen beim Übertragen der Korrektur bleiben abgedeckt. Das ersetzt keine Messung bei realem Spannungsausfall.

Die 32 zusätzlichen Fälle in [CU062](../../tests/cu062-machine-fault.cpp) prüfen je Board acht Varianten einschließlich eines während der Wartung eintreffenden Fehlers, laufender Übertragung, gesperrter Freigabe und konkurrierender Fehler. Drei lokale Gegenproben mit fehlender Übernahme, Abbruch mitten im Zugriff und fehlender Prioritätsprüfung scheitern jeweils an der vorgesehenen Prüfung.

## Vier Boards

Gemessen wird bei FE ab dem dauerhaft gesetzten Rahmenfehler bis zur Fehlersperre, bei M112 vom vollständigen Drahtbefehl bis zur Übernahme. Beim Überkredit bezeichnet die letzte Spalte die Zeit ab Software-Ringverlust. Beim RF2000 verschiebt sich dessen Byte-ID von 167 auf 166. Ein kürzerer Rest ab dem Verlust gleicht den früheren Verlust nicht aus.

| Board | FE ohne Heizlast | FE unter Heizlast | M112 ohne Heizlast | M112 unter Heizlast | Überkredit |
|---|---:|---:|---:|---:|---:|
| RF1000 | 179.976 → 42.018 | 133.131 → 3.042 | 7.002 → 7.051 | 6.306 → 6.310 | 1.033 → 2.907 |
| RF2000 | 197.456 → 60.639 | 144.256 → 2.640 | 27.484 → 27.559 | 6.004 → 5.984 | 1.169 → 917 |
| RF2000v2 | 196.434 → 60.552 | 145.184 → 2.191 | 27.170 → 27.151 | 6.120 → 6.124 | 3.314 → 3.618 |
| RF2000-X44 | 187.756 → 42.202 | 129.879 → 3.114 | 15.417 → 15.466 | 6.075 → 6.001 | 517 → 1.603 |

Alle acht FE-Fälle enden nach einem vollständig abgeschlossenen STOP bei noch laufender interner Programmierung ohne Veröffentlichung des angeforderten Offsets. Die acht M112-Versuche bleiben getrennt. Ihre größte gemessene Verlängerung beträgt 75 Takte. Für andere Ankunftsphasen, gleichzeitig laufende Sensordienste oder eine blockierte Busübertragung steht die allgemeine Obergrenze noch aus.

Die normalen Speichervorgänge prüfen vollständige Kopfdaten, abgeschlossene Programmierung, übereinstimmendes Zurücklesen vor der RAM-Veröffentlichung und eine positive Bewegungsreserve. In 36 Verläufen mit überlappendem Empfang liegt die größte beobachtete Ringobergrenze bei 120 Bytes. Der kleinste berechnete Rest nach den beobachteten Diensten beträgt 1.068.179 Takte auf dem RF2000v2. Vier Kontrollfälle ohne Empfangsüberlappung zählen separat. Die vier zusätzlichen Verläufe gegenüber #279 stammen aus zeitgleichen Ereignissen auf dem RF2000. Bei Takt 1.674.799 sind beide Lesereihenfolgen für TWCR geprüft. Für das gemessene Profil sind bei 1.674.758 beide TWCR-Reihenfolgen mit beiden TX-Reihenfolgen bei 1.987.328 kombiniert.

## Kosten

| Board | Flash | Änderung | Zusätzliche Flashreserve | Statisches SRAM | Bedingt freies SRAM |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246.476 | +48 | 7.220 | 5.460 | 921 |
| RF2000 | 253.432 | +46 | 264 | 5.594 | 772 |
| RF2000v2 | 253.392 | +48 | 304 | 5.614 | 752 |
| RF2000-X44 | 248.358 | +48 | 5.338 | 5.460 | 908 |

Alle Speicherwerte in Bytes. Die zusätzliche Reserve berücksichtigt Recovery-Bereich und Projektpuffer. Im Symbolvergleich wächst `serviceMeshIO` von 16 auf 48 Bytes. An den Aufrufstellen und im übrigen Programm ergeben sich netto weitere 14 bis 16 Bytes. Je Board wächst die statische Vordergrund-Stackdiagnose um ein Byte auf 1.668 / 1.682 / 1.682 / 1.680. Die bedingte Stackgrenze für Timer1 einschließlich Rücksprungadresse bleibt bei 103 Bytes.

Die hergeleiteten vollständigen Timer1-Pfade einschließlich Eintritt bleiben in Tabellenreihenfolge bei 12.850 / 13.172 / 13.172 / 12.802 Takten, die bedingte Reaktion der Heizfreigabe ab Compare-Gleichheit bei 22.940 / 23.796 / 23.796 / 23.183 Takten. Die jeweiligen Analysevoraussetzungen gelten unverändert. RX und UDRE bleiben bei 83 und 84 Takten. Beide Schutzfristen von 200 ms, das Leselimit von 127 Bytes und der Ring mit 127 nutzbaren Plätzen bleiben bestehen.


## Gekoppelte Last außerhalb des Speicherns

Im Vergleich mit #279 bleiben alle geprüften Lastwerte dieser Reihen gleich. Die einzelnen Programme sind unterschiedlich. Die Prüfung bindet jedes Ergebnis an sein eigenes Archiv und ELF.

- **108 Hauptfälle und 36 weitere Startphasen.** Die Hauptreihe enthält 102 vollständige Verläufe und sechs reproduzierte RX-Verluste. Kein unerwarteter Fortschrittsfehler. Alle acht unabhängig erzwungenen Stillstände führen zur Abschaltung. Die Hauptprüfung deckt 256.588 Timer-Programmiervorgänge und die zusätzlichen TX-Reihenfolgen ab. 730 veränderte Hauptfälle, 612 Änderungen der Timer-Programmierung, 13 Änderungen am alternativen Ablauf und 56 Änderungen an den Stillstandsfällen werden zurückgewiesen.
- **Empfang.** Bei 20.000 Kommentarbytes/s beendet der RF2000 weiterhin 54 von 66 Verläufen. Die zwölf Verluste betreffen den Softwarepuffer. Alle 18 separat aufgeschlüsselten Empfangsfenster stimmen überein. In allen 144 Verläufen einschließlich der Verlustpräfixe bleiben die gemessenen Abstände zwischen dem Ende der Registerlesung und dem übernächsten tatsächlich beobachteten Zeichen gleich. Kleinster Abstand 183 Takte, RF2000 bei 40 mm/s mit Advance und 16.000 Takten Startversatz. Bei 42 und 44 mm/s mit Advance bleiben alle vier Startphasen offen. Auch 60 und 75 scheitern mit und ohne Advance.
- **Anzeige und Temperatur.** In allen 102 vollständigen Verläufen stimmen die geprüften LCD-Übertragungen, Seitenzeiten, Abstände und Temperaturdienstzeiten überein. Die erste Seite braucht bei 64 kurzen G1 auf dem RF2000 mit Advance weiter rund 269 ms. In diesem Versuch werden bis zum letzten ACK 4.483,3 Byte/s bestätigt.
- **16 gemischte Extrusionsfälle.** Je 128 ACKs, 2.304 Bytes, 288 E-Nettoschritte und am Ende kein offener E-Schritt oder Vorlauf. Für jeden Lauf werden der eigenständige Leser und 24 Gegenproben geprüft. Der einzige Unterschied in den ausgewerteten Ressourcen ist die absolute Programmadresse beim tiefsten Stackstand. Der Vergleich bindet die Stelle in beiden ELFs an `__vector_22` bei Offset 64 auf RF1000 bzw. 66 auf den drei anderen Boards und prüft dort zwei PUSH-Befehle und beide Stackpointer-Lesebefehle. Eine um zwei Bytes verschobene Beobachtung wird auf beiden Ständen abgewiesen.

Die [anschließenden RX-Versuche](Task0032-rx-layout.md) trennen das Leselimit, die Feldanordnung und einen zusätzlichen Empfang vor der Temperaturregelung. Sie ändern den hier geprüften Firmwarestand nicht.

## Nachweis

- Ausgangspunkt [#279 mit Canonical #2889](Task0032-lcd-service.md#nachweis), nach der Main-Integration von #279 nur Koordination bis [6bf2ea78](https://github.com/Nibbels/Repetier-Firmware/commit/6bf2ea78a29734704159f4cf1c1eb8daf246191b).
- [#280](https://github.com/Nibbels/Repetier-Firmware/pull/280) mit Head `a78e1c75a3ea01456edf904c7a89c3b9566c7889`, getesteter Merge `2155e96f95d84534af25153c3cd73039a177f984`. PR-Prüfungen [Canonical #2891](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49333153400/job/151807590309), [Native #1327](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49333153332/job/151807589809) und [Simulation #1847](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49333153407) bestanden. [Artefakt 16783812674](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49333153400/artifacts/16783812674), 85.622.733 Bytes, SHA-256 `9148853604f161b6aff1a06ed261e1b0e80f0c1a0a187446576f2ad1bcbdc579`.
- Das unveränderte Archiv aus `Nibbels/Repetier-Firmware` dient als Referenz für die offenen RX-Vergleiche und die Abschaltung bei noch laufender Programmierung. [Schreiben und vollständiges Zurücklesen](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49343224053/job/151843943753) bestätigen Länge und SHA-256 unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr280-2891-2155e96f-artifact-16783812674.zip`.
- Integration [401df996](https://github.com/Nibbels/Repetier-Firmware/commit/401df99661b5dcaff92af9d9d1d90ccb4fcb33bd) mit identischem Git-Baum. Auf diesem Merge-Commit bestanden die Push-Prüfungen [Canonical #2892](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49350656063/job/151870711414), [Native #1328](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49350655647/job/151870710325) und [Simulation #1848](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49350655895). Das [Main-Artefakt 16792679820](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49350656063/artifacts/16792679820) umfasst 85.622.650 Bytes, SHA-256 `3100aa2386ea12d16eedc5c3b0f7694ead2d086ff6601c1eec343711c9e7e3f5`. Alle 20 Dateien aus ELF, HEX, EEP und den beiden Bootloader-Images je Board stimmen bytegenau mit dem Testmerge überein. Alle 148 Dateien beider eingebetteten Quellpakete stimmen mit dem Checkout überein. Die jeweiligen Hashes und Commit-Bindungen der Manifeste sind geprüft. Die Speicherwerte und die oben genannten Timer-, RX- und UDRE-Werte sind identisch. Damit gelten die ergänzenden Prüfungen der Images auch für diesen Merge. Das bereits gesicherte PR-Archiv genügt als externe Referenz. Die anschließenden Aktualisierungen betreffen ausschließlich die Koordination.

## Reproduktion

1. Beide Originalarchive mit aktiven Python-Assertions und passenden AVR-Werkzeugen verwenden. Für die [Abschaltprüfungen](https://github.com/Nibbels/Repetier-Firmware/tree/0555a479aa096649e40c27017ca9ef7dd7499eb5/tests) liest `task0032-mesh-admissions.py` die ZIPs von #2889 und #2891 in dieser Reihenfolge. `task0032-transport-cut.py` benötigt je Archiv Hash, Testmerge und je ein separates Ausgabeverzeichnis für `overcredit` und `powered`. `task0032-transport-pair.py` erwartet zuerst die beiden Überkreditverzeichnisse alt/neu, danach die beiden Heizlastverzeichnisse alt/neu.
2. Jeweils die Prüfstände für [#2889](https://github.com/Nibbels/Repetier-Firmware/tree/b10be9ef89a828c6cdff197f5f68dfc79079aa2e/tools/task0032) und [#2891](https://github.com/Nibbels/Repetier-Firmware/tree/e1de09c10f1f19d21209aab3db52e3b2f85cf910/tools/task0032) mit getrennten Arbeitsverzeichnissen außerhalb des Checkouts verwenden. Die [bereits dokumentierten Abläufe](Task0032-lcd-service.md#wiederholung) für Hauptmatrix, Phasen, Empfangsfenster und gemischte Extrusion beibehalten. Die Vergleiche `g1_lcd_pair.py`, `g1_rx_compare.py`, `g1_rx_uart.py` und `g1_rx_ratios.py` stammen aus dem neuen Prüfstand.
3. `g1_mesh_pair.py` erhält je Stand Hauptverzeichnis, Phasenverzeichnis, Verzeichnis der Mischfälle und Empfangsfenster-JSON, jeweils die Referenzgruppe zuerst. Unter `--archives` folgen beide Originalarchive in derselben Reihenfolge. Der Prüfer verifiziert die Aufnahmebindungen vor dem Vergleich der Messwerte.
