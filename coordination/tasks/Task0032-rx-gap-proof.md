# Task0032 · Nachweis zum Empfang während der Temperaturregelung

Die [Änderungen und Vorversuche](Task0032-rx-thermal-gap.md) werden gegen die [Testprogramme aus #281](Task0032-rx-calibration.md#nachweis) geprüft. Die Messungen beruhen auf den gelinkten AVR-Programmen bei 16 MHz und genau den angegebenen Lastfällen. Sie sind keine allgemeine Laufzeitgrenze.

## Programme und Speicher

[PR #282](https://github.com/Nibbels/Repetier-Firmware/pull/282) mit Head `3a3b08903fe07a57b1eb69321e2a46b70a7b1a7a`, Basis `50e04d8075a2dc45c86fa7331dfe88932e0ca9ff` und Testmerge `21829f32fed1340932aa39daf84830a968c50d51`. [Canonical #2896](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49411808328), [Native #1332](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49411808262) und [Simulation #1852](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49411808226) bestanden. Die 148 Dateien des eingebetteten Quellarchivs stimmen mit dem Prüfstand überein.

Das GitHub-Original `16821977520` mit 85.651.780 Bytes und SHA-256 `6e2b9c66a746dd73076171c6ce96de932b5583e6aaa223c1b7dd254937b63562` liegt in Nextcloud unter `Repetier-Firmware-Archive/new-evidence/Task0032/pr282-2896-21829f32-artifact-16821977520.zip`. [Schreib- und Rückleseprüfung](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49419145385/job/152114624592) stimmen nach Länge und Prüfsumme überein. Für die Referenz gilt [Canonical #2893](Task0032-rx-calibration.md#nachweis) mit ZIP `16801976824`.

| Board | Flash in Bytes | Änderung | Projektreserve | Statisches SRAM | Bedingt frei |
|---|---:|---:|---:|---:|---:|
| RF1000 | 246.406 | +94 | 7.290 | 5.460 | 921 |
| RF2000 | 253.352 | +122 | 344 | 5.594 | 772 |
| RF2000v2 | 253.312 | +122 | 384 | 5.614 | 752 |
| X44 | 248.276 | +118 | 5.420 | 5.460 | 908 |

Die Projektreserve berücksichtigt den Recovery-Bereich und den Projektpuffer. Statisches SRAM, die Vordergrund-Stackdiagnose von 1.668 / 1.682 / 1.682 / 1.680 Bytes, die bedingte Timer1-Stackgrenze von 103 Bytes einschließlich Rücksprungadresse und die berechneten Timer1-Pfadgrenzen bleiben unverändert. Für RX und UDRE gelten weiterhin 83 und 84 Takte im geprüften Modell.

## Integration auf ai-firmware-review

Der Push auf [1484204484b0fc3e7d31f657fb4f2e3ea0340c7f](https://github.com/Nibbels/Repetier-Firmware/commit/1484204484b0fc3e7d31f657fb4f2e3ea0340c7f) besteht [Canonical #2897](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49428731575), [Native #1333](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49428731604) und [Simulation #1853](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49428731598). Der Git-Baum entspricht dem PR-Head. Die 148 eingebetteten Quelldateien von #2896 und #2897 stimmen untereinander und mit Git überein.

| Originalarchiv des Pushs | ID | Bytes | SHA-256 |
|---|---:|---:|---|
| Canonical | 16829634358 | 85.651.989 | `a201d488cc11495b3200e82684ecf89984c38b19cc9a4a06d347231a9784ecd8` |
| Native | 16830332790 | 31.208.612 | `ec2186a6f9d4cfbdf3b13660d73fe035a83915fe69771c97952744e7817f6026` |

**PR und Push unterscheiden sich im M115-Datum.** In jedem der vier ELF und acht BIN steht genau ein geändertes Byte im Text `COMPILED:Dec 14 2026` → `COMPILED:Dec 15 2026`. Der Versatz im Flash ist 0x0F92, 0x1077, 0x1077 bzw. 0x1030 in Tabellenreihenfolge. Alle acht HEX enthalten je die Änderung 0x34 → 0x35 und die angepasste Intel-HEX-Prüfsumme. Satzlängen, Adressen und Prüfsummen wurden geprüft. Keine weitere Differenz in den 20 Dateien. Die Zusatzmessungen dieses Dokuments gehören zum Testmerge 21829f32. Der separate Vergleich der beiden Bauverfahren auf dem Push erklärt alle 657 / 668 / 587 / 457 abweichenden Bytes. Die Ressourcen entsprechen der Tabelle. Für die Wiederholung der Messungen genügt das archivierte #2896.

## Fehlerreaktion bei EEPROM-Zugriff

Die Zahlen zeigen #281 → #282. Ein Rahmenfehler zählt ab dauerhaft gesetztem Verlustbit bis zur Maschinensperre, M112 ab vollständig eingetroffenem Befehl bis zur Annahme. Alle Angaben in Takten.

| Board | Rahmenfehler | Unter Heizlast | M112 | M112 unter Heizlast |
|---|---:|---:|---:|---:|
| RF1000 | 42.182 → 27.971 | 3.022 → 3.029 | 6.403 → 6.493 | 6.192 → 6.188 |
| RF2000 | 60.633 → 58.573 | 2.628 → 2.579 | 21.170 → 19.979 | 5.823 → 6.065 |
| RF2000v2 | 41.245 → 44.146 | 2.575 → 2.554 | 22.597 → 19.733 | 5.749 → 5.654 |
| X44 | 42.198 → 42.182 | 3.062 → 3.102 | 11.563 → 10.846 | 5.937 → 5.952 |

Beim RF2000v2 unter Heizlast endet das fehlerhafte Byte jeweils bei Takt 1.712.616. Das Verlustbit folgt bei 1.712.869 → 1.712.881. Die Sperre folgt bei 1.715.444 → 1.715.435. Der Heizerausgang 0 geht jeweils weitere 230 Takte später auf LOW. Ab Verlustbit sind das 2.805 → 2.784 Takte, ab Drahtende 3.058 → 3.049. Vor der Sperre tritt je eine steigende X- und E0-Flanke auf. Das EEPROM programmiert noch, fünf → sechs Bereitschaftsabfragen bleiben ohne Bestätigung. Bis zur ersten Timer1-Rückkehr bleiben die RAM-Offsets unverändert. Der Zustand nach Abschluss der Programmierung ist nicht Gegenstand dieses Ausschnitts.

## Überfüllung trotz Host-Kredit

| Board | Erste Zeile über Kredit | Erste verlorene Byte-ID | Takte bis Sperre | X/E0 vor Sperre | Takte bis erste Timer1-Rückkehr |
|---|---:|---:|---:|---:|---:|
| RF1000 | 21 → 22 | 217 → 227 | 1.868 → 798 | 0/1 → 0/0 | 2.645 → 2.442 |
| RF2000 | 17 → 21 | 167 → 217 | 5.047 → 2.416 | 1/2 → 1/1 | 6.110 → 4.825 |
| RF2000v2 | 21 → 17 | 217 → 167 | 692 → 2.015 | 0/0 → 1/1 | 1.888 → 3.617 |
| X44 | 18 → 18 | 178 → 187 | 1.521 → 500 | 0/0 → 0/0 | 2.295 → 1.274 |

Beide Dauern beginnen am Verlustbit. Der RF2000v2 verschlechtert sich. Die Zeit bis zur Sperre steigt um 1.323 Takte. Davon entfallen in der neuen Messung 1.923 der 2.015 Takte auf Unterbrechungen. Die Verschiebung des ersten Verlusts hängt auch von der Quittungsfolge ab. Es wird kein Befehl mehr angenommen. Vom Sperrzeitpunkt bis zur ersten folgenden Timer1-Rückkehr gibt es auf keinem Board weitere Schrittflanken. Die Überfüllung verletzt absichtlich die Kreditregel und belegt keine allgemeine Empfangsleistung.

**Kontrollierter Empfang während der Speicherung.** Die 32 positiven und sechs nicht überlappenden Referenzfälle werden erneut geprüft. Auf dem neuen Stand liegen in allen 36 gemessenen Abläufen Zeichenlesungen innerhalb des Speichervorgangs. Die beiden bisherigen Doppelfälle zur Reihenfolge gleichzeitiger Ereignisse entstehen hier nicht. Der Prüfer rekonstruiert für jede Aufnahme die Byte-IDs im offenen Intervall von Beginn bis Veröffentlichung. Die kleinste verbleibende Bewegungsreserve nach beobachtetem Dienst beträgt 1.065.970 Takte. Der höchste Ringstand ist durch 120 Bytes begrenzt. Programmierung, Rücklesen und Veröffentlichung bleiben geordnet.

**Wiederholung.** Der [Transportprüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/784d27de3e50ea1e720d81a0598e2e3533cda8fc/tests) enthält die folgenden Prüfungen. `task0032-mesh-admissions.py` erhält beide Originalarchive in zeitlicher Reihenfolge. `task0032-transport-cut.py` wird pro Archiv mit dessen SHA-256 und Testmerge für `overcredit` auf allen Boards und zusätzlich für `powered` auf RF2000v2 ausgeführt. `task0032-transport-pair.py` erhält die RF2000v2-Verzeichnisse erst für Überfüllung, danach für den Rahmenfehler, jeweils alt und neu. `task0032-board-credit.py` erhält pro weiterem Board dessen Namen und beide Verzeichnisse. Die Vergleiche verwerfen 32 und dreimal 14 gezielt veränderte Ergebnisse.

## Temperaturverlauf und Empfang

Der RF2000 erhält nach sechs Bewegungsbefehlen 10.000 Kommentarbytes mit 20.000 B/s. Die vier Spalten stehen für den Startversatz in Takten. Die Tiefe zählt ab dem Lesen des UART-Datenregisters bis zur Freigabe durch den Verbraucher. 128 bezeichnet den ersten Verlust. 127 lässt keinen weiteren freien Platz.

| Solltempo und Eingang | 0 | 640 | 4.096 | 16.000 |
|---|---:|---:|---:|---:|
| 60 ohne Advance, fest, vorher | 128 | 128 | 128 | 128 |
| 60 ohne Advance, fest, jetzt | 123 | 120 | 122 | 121 |
| 44 mit Advance, veränderlich, vorher | 125 | 128 | 124 | 124 |
| 44 mit Advance, veränderlich, jetzt | 121 | 123 | 121 | 125 |
| 60 ohne Advance, veränderlich, beide | 128 | 128 | 128 | 128 |

Die Gegenprobe verändert ausschließlich den externen ADC-Eingang. Der Wert beginnt bei 512 und sinkt erstmals nach 50 ms und anschließend alle 100 ms um eins. Bei 60 ohne Advance wird dadurch die bestehende Steigung des Filters relevant. Der erste Verlust verschiebt sich von 5.715 / 5.724 / 5.811 / 5.692 auf 5.708 / 5.700 / 5.703 / 5.725 angebotene Kommentarbytes. Drei Phasen verschlechtern sich. Die feste Eingangsfolge belegt deshalb keine tragfähige Rate unter wechselnder Heizlast.

Die getrennten Prüfer für [#281](https://github.com/Nibbels/Repetier-Firmware/tree/86e7c6e5ce05b4a28312064250ed664060120cb1/tools/task0032) und [#282](https://github.com/Nibbels/Repetier-Firmware/tree/750d6d9ee3b77f67d48292c9177e7f4faf3f8d08/tools/task0032) verwenden je das angegebene Originalarchiv mit `g1_rx_high.py --archive ... --work ...`. Der [Paarvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/750d6d9ee3b77f67d48292c9177e7f4faf3f8d08/tools/task0032/g1_rx_ramp_pair.py) erhält die beiden Ergebnisverzeichnisse in dieser Reihenfolge. Er prüft beide Archive, identische Nutzdaten, die vollständige Phasenmenge, die Rückstände und die Verlustpositionen.

## Kosten der Befehle

Für 64 kurze G1 mit zusammen 1.152 Bytes steigt der Durchsatz bis zur Übergabe an die Ausführung in allen acht Paaren um 0,36 bis 2,65 Prozent. Der RF2000 mit Advance erreicht 4.488 → 4.607 B/s bis zur Übergabe und 4.536 → 4.663 B/s bis zur Hostquittung. Die reine Ausführung aller Aufrufe zur Befehlsverarbeitung beansprucht 2.043.406 bis 2.059.107 Vordergrundtakte. Bei 20.000 B/s stünden für den ganzen Strom nur 921.600 Takte zur Verfügung. Ein größerer Ring könnte diesen dauerhaften Unterschied nicht ausgleichen.

Bei den langen Kommentarfolgen sinkt der gemessene Abstand zwischen den Lesevorgängen innerhalb eines Besuchs im Kommentartext von 141–143 auf 62–64 Vordergrundtakte. Der erste und der zweite Abstand im Block kosten weiterhin mehr. Ein Bytewert mit NUL, CR oder LF durchläuft die vollständige Abschlusslogik. Die Hosttests prüfen die 256 Bytewerte vor und nach dem Semikolon sowie 127 Unterbrechungen durch Rahmenfehler. Der [ergänzende Hosttest](https://github.com/Nibbels/Repetier-Firmware/commit/b32490559fef0e48cd0899996af71090fe1fa478) prüft 832 Sendepufferbelegungen nach dem Temperaturdienst und 28 Grenzfälle davor.

## Bewegung und Überwachung

In den zwölf RF2000-Starts bei 150 mm/s Solltempo mit Advance bleiben 3.072 X-Schritte, netto 384 E-Schritte, sieben Rückpulse und null Zwischenstopps erhalten. Die X-Rate im mittleren Abschnitt liegt bei 7.812 bis 7.818 Schritten/s. Paarweise ändert sie sich um −0,0482 bis +0,0332 Prozent. Der Anteil der Hauptschleife beträgt 3,437 bis 3,497 Prozent.

Über alle vollständigen Läufe sinkt die längste gemessene Dauer eines Temperaturdienstes einschließlich Unterbrechungen von 42,835 auf 35,021 ms. Die kleinste beobachtete Fortschrittsreserve steigt von 50,727 auf 57,500 ms, die verbleibende Heizfreigabe von 4.625 auf 4.716 Ticks. In allen acht provozierten Stillständen fällt der Heizerausgang ab. Die größte gemessene Verzögerung zwischen Fristablauf und LOW beträgt 32,653 ms auf X44 bei 75. Die PWM-Phase bleibt in der Hardwareabnahme zu prüfen.

## Temperaturwerte und Filterzustand

Für jedes Board vergleicht [sensor_curve_pair.py](https://github.com/Nibbels/Repetier-Firmware/blob/f3dec4168f43771508c0b83426ef2e33587c185f/tools/task0032/sensor_curve_pair.py) die beiden gelinkten Programme für 4.096 Eingangscodes in je 14 Fällen. Alle 229.376 Ergebnispaare stimmen Bit für Bit überein. Der RF1000 ohne Korrektur bleibt bei maximal 1.408 Takten. Für RF2000, RF2000v2 und X44 stimmen die Ergebnisse an jeweils 18 separat geprüften Stützstellen ebenfalls überein. Die Korrektur spart je nach Eingang 80 bis 218 Takte, das gemessene Maximum sinkt von 2.783 auf 2.565 Takte. Gemessen werden die Hilfsfunktionen ab Eintritt einschließlich Rückkehr, ohne äußeren Aufruf, ADC-Zugriff, Regelung und Unterbrechungen.

Das Skript erhält Referenzarchiv, Kandidatenarchiv, Testmerge des Kandidaten, dessen ZIP-Prüfsumme und Board. Die Bindung der Referenz erfolgt über den SHA des Testmerges a3012ab6 und den Digest des Originalarchivs. Zusätzlich bestätigen die Hosttests je 1.048.576 Umrechnungen pro Lesepfad auf RF1000 und RF2000 sowie 612 Regelfälle. Dazu gehören eine konstante Temperatur nach vorheriger Steigung, ein unveränderter Messwert mit Ableitung null, ausgeschaltete Heizer, ungültige Zeitabstände und Zeitüberlauf.

## Gepaarte Bewegungen und Anzeige

Von 108 gemeinsamen Lastfällen enden 104 → 105 regulär. Alle 104 bisherigen Erfolge bleiben erhalten. Der neue vollständige Lauf ist 60 ohne Advance auf RF2000. Bei 60 mit Advance sowie bei 75 mit und ohne Advance bleibt ein protokollierter Überlauf. Die Prüfung zählt 265.786 innere Schrittintervalle, 739 verworfene Änderungen an den Aufnahmen und 630 weitere an den inneren Schritten. Kein regulärer Lauf löst die Fortschrittsüberwachung aus.

Der [Bewegungsvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/f3dec4168f43771508c0b83426ef2e33587c185f/tools/task0032/g1_service_pair.py) prüft die 104 vollständigen Paare. Geometrie, Schrittzahl, Generation, Hauptachse, Beschleunigung, geplanter Druckvorlauf, Rückpulse, Zwischenstopps und Endzustände bleiben erhalten. Von 263.904 Schritten haben 236.954 dieselbe Periode, 236.904 stimmen auch in den übrigen geprüften Feldern überein. In 54 Paaren bleiben Planung und Schrittfolge gleich. In acht Kurzbefehlsfällen verändert sich die Planung mit der Ankunft der Befehle. Bei 42 weiteren Paaren ändert sich der Verlauf der Skalierung.

Bei 64 kurzen G1 mit Advance auf RF1000 und RF2000 wächst der tatsächlich erreichte maximale E-Vorlauf von 10 auf 11 Schritte. RF2000v2 und X44 hatten bereits 11. Die jeweils neun Rückpulse und der abschließende Vorlauf von null bleiben erhalten. Über alle vollständigen Fälle bleibt das höchste Maximum bei 56.

Der [Displayvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/f3dec4168f43771508c0b83426ef2e33587c185f/tools/task0032/g1_lcd_pair.py) prüft Registerzugriffe, Reihenfolge der Halbbytes, Zeilenadressen, mindestens 5.120 Takte zwischen Übertragungen und höchstens ein Byte pro Besuch. Die erste vollständige Seite endet in 98 von 104 Paaren später. Über alle Paare beträgt die Verschiebung im Median +4,089 ms. Auf RF1000 ohne Advance unter kurzen G1 steigt sie von 222,933 auf 238,177 ms. Der jeweils längste Aufbau sinkt von 266,229 ms auf RF2000 auf 260,752 ms auf RF2000v2. Beim RF2000 mit Advance sinkt die Zeit auf 260,714 ms. Das 100-ms-Ziel wird unter Last weiterhin verfehlt. Die Controllerwerte stimmen bei ADC-Summe 2.048 überein. Die längste Eigenzeit des Temperaturdienstes sinkt von 22.233 auf 18.365 Takte.

## Wo der Rückstand entsteht

Die Auswertung von 18 Fenstern prüft zuerst den Höchststand über alle Bytes und anschließend den ersten Höchststand innerhalb der Kommentarfolge. Die sechs Bewegungsbefehle vor dieser Folge erzeugen bereits einen Rückstand von 72 Bytes. Bei 50 ohne Advance sinkt der Höchststand in der Kommentarfolge auf 69. Die frühere Gleichsetzung der beiden Höchststände hätte diesen verbesserten Fall verworfen.

| RF2000 ab letzter Leerung, Versatz null | Empfangen | Freigegeben | Rückstand | Eigene Takte des Temperaturdienstes im Fenster | Längste Lesepause, Anfang → Ende in Bytes |
|---|---:|---:|---:|---:|---:|
| 60 ohne Advance | 250 | 127 | 123 | 18.323 | 3 → 116 |
| 60 mit Advance | 255 | 127 | 128 | 15.849 | 5 → 128 |
| 75 ohne Advance | 382 | 254 | 128 | 0 | 72 → 128 |
| 75 mit Advance | 382 | 254 | 128 | 0 | 5 → 66 |

Bei 60 ohne Advance kamen vorher 128 Bytes ohne einen einzigen Leseabschluss an. Mit Advance endet das neue Fenster mitten im Temperaturdienst. Bei 75 liegen in beiden Fällen bereits zwei vollständige Lesebudgets im Fenster. Ohne Advance fällt der Verlust in eine Lücke zwischen Aufrufen, mit Advance beansprucht allein der DMS-Dienst während der längsten Lücke 2.110 Vordergrundtakte. Das Minimum von 62 gemessenen Takten pro weiterem Kommentarzeichen berücksichtigt weder alle Zeichen eines Blocks noch den Aufwand zwischen zwei Besuchen. Es bildet keine allgemeine Kapazitätsgrenze.

## Wiederholung des Bewegungsvergleichs

1. Die [Referenz zu #2893](Task0032-rx-calibration.md#nachweis) verwendet den [bisherigen Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/bd941b0609cc392bb42cc3a8d4c2c1a0fc00a882/tools/task0032). Der [neue Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/f3dec4168f43771508c0b83426ef2e33587c185f/tools/task0032) bindet #2896. Für jedes Originalarchiv erzeugen `g1_combined_matrix.py`, `g1_rx_phases.py` und `g1_ratio_matrix.py` je ein separates Arbeitsverzeichnis über `--archive` und `--work`. Die Eingaben dürfen nicht im Quellbaum liegen.
2. `g1_rx_window.py` des neuen Prüfstands liest das Hauptverzeichnis und Originalarchiv von #2896. Neun manipulierte Fenster werden verworfen. Die Prüfer `g1_service_pair.py`, `g1_lcd_pair.py` und `g1_rx_cost.py` erhalten beide Hauptverzeichnisse als `--reference` und `--current`. Für `g1_rx_compare.py` und `g1_rx_uart.py` kommen die beiden Phasenverzeichnisse mit `--reference-extra` und `--current-extra` hinzu. `g1_rx_ratios.py` erhält die Verzeichnisse der Mischläufe.
3. Im neuen Prüfstand erhält `g1_rx_high.py` je Version das passende Stammverzeichnis über `--bench` sowie das Originalarchiv und ein eigenes Arbeitsverzeichnis. `g1_rx_high_pair.py` erhält die beiden Verzeichnisse in zeitlicher Reihenfolge. Die veränderlichen ADC-Verläufe verwenden die weiter oben angegebenen getrennten Prüfstände.

## RF2000 bei festem ADC-Eingang

Die Grundreihe enthält 66 verschiedene Kombinationen aus Solltempo, Startzeitpunkt und Advance. Hinzu kommen zwölf Startzeitpunkte bei 60 und 75 mm/s. Alle bisherigen Erfolge bleiben erhalten. In der Grundreihe steigen die vollständigen Übertragungen von 62 auf 63, in den Zusatzfällen von null auf drei. Die 36 zusätzlichen Phasen der Grundreihe gehören bereits zu den 66 und dürfen nicht noch einmal gezählt werden.

| Solltempo mit Advance | Vorher bei 0 / 640 / 4.096 / 16.000 Takten | Jetzt in derselben Reihenfolge |
|---|---:|---:|
| 42, höchster Rückstand in Bytes | 115 / 115 / 109 / 111 | 92 / 94 / 97 / 98 |
| 44, höchster Rückstand in Bytes | 122 / 121 / 123 / 123 | 98 / 100 / 98 / 100 |

Die zwölf verbleibenden Softwareverluste treten alle später auf. Bei 60 mit Advance und Versatz null rückt der erste Verlust um 6.031.776 Takte nach hinten. Die Verschiebung bei 75 beträgt ohne Advance 119.217 und mit Advance 114.561 Takte. Für die zusätzlich untersuchten Phasen von 60 mit Advance werden 7.726 / 7.721 / 7.797 Kommentarbytes bis zum ersten Verlust angeboten. Zuvor waren es 255 / 1.017 / 255.

Die Hardware-FIFO wird unabhängig vom Softwarering bewertet. In den geprüften Präfixen bleibt der Leseabschluss des Datenregisters vor dem übernächsten vollständigen Zeichen. Der kleinste gemessene Abstand in Hauptläufen und Phasenergänzung liegt bei 119 → 184 Takten. In den zwölf Zusatzfällen sinkt er von 330 auf 125 und bei den acht veränderlichen Eingängen von 302 auf 190. Diese Beobachtungen begründen keine allgemeine Interruptgrenze.

## Gemischte Extrusion

Alle 16 Paare mit wechselndem Extrusionsanteil und gebündelter Ankunft bestehen. Die Tests verwerfen 384 veränderte Resultate. Stopps, Rückpulse, maximale Zahl noch ausstehender E-Schritte und Queue-Stand am Prüfpunkt stimmen pro Paar überein. Die kürzeste gemessene HIGH-Dauer am E-Schrittpin beträgt 31 Takte. Das Quittungsfenster verkürzt sich in allen 16 Fällen um 192 bis 13.312 Takte.
