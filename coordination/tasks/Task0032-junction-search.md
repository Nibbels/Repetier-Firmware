# Task0032 · Rechenzeit an G1-Übergängen

[PR #304](https://github.com/Nibbels/Repetier-Firmware/pull/304) ändert in der Firmware nur die [Suche nach der erreichbaren Geschwindigkeit](../../Repetier/MotionNumericDomain.h). Die [Nachschubregel von #302](Task0032-print-flow.md), der Hostdialog, die Achsgrenzen und die Interrupts bleiben unverändert.

## Warum das Ergebnis gleich bleibt

Für jeden begrenzten Übergang ist die verfügbare Energie kleiner als das Quadrat der ganzzahligen Rate. Daher liegt die abgerundete Wurzel höchstens bei 65.534. Der nächste ganzzahlige Wert passt garantiert in 16 Bit. Die vier benachbarten Prüfungen und die anschließende Halbierung verwenden nun dieselbe Vergleichsstelle. Die beiden binären Rundungen vor dem Vergleich bleiben getrennt. Für nichtnegative Werte liefert die Bitreihenfolge dieselbe Entscheidung wie der Gleitkommavergleich. Die allgemeine Projektion bei subnormalem Ergebnis bleibt erhalten.

Der Vergleich umfasst 345.318 lokale Grenzfälle, die regulären 655.340 Begrenzungen einschließlich 263.158 subnormaler Ergebnisse, 20.000 Paarplanungen und die Tests zur verzögerten Zulassung. Der identische [Hosttreiber](https://github.com/Nibbels/Repetier-Firmware/blob/0efef3dcda5b6d3a9b2ae3ac38855a4c669b5fd0/tools/task0032-print-sweep.py) liefert bei gleicher idealisierter Bedienung exakt die 2.017 Vergleichszeilen von #303 (SHA-256 der Ausgabe mit LF `7283d1893b883be1d49fc6bb210a702810f49f48e4eabba071ad49e30b053271`). Die tatsächliche Laufzeit beeinflusst weiterhin die Zeitpunkte der nächsten Befehle.

## Gelinkter Vergleich

[Auswertung mit Referenz #2962](https://github.com/Nibbels/Repetier-Firmware/blob/2fe5c3195c054b72a08e916922ff5cfc4dd83c37/tools/task0032-junction-images.py) über alle vier Boards. Jeweils stimmen die Resultatbits und ganzzahligen Raten aller 135 Fälle überein. Die Funktion schrumpft von 640 auf 566 Byte. Der größte gemessene Stapelbedarf der Funktion fällt von 61 auf 57 Byte. Die längste gemessene Interruptsperre dort bleibt bei zwei Takten. Die bedingte Reserve im Gesamtprogramm bleibt unverändert.

| Aufrufe je Board | Takte gesamt vorher → nachher | Median | Maximum |
|---|---:|---:|---:|
| 89 ohne Begrenzung | 78.089 → 78.089 | 934 → 934 | 998 → 998 |
| 46 mit Begrenzung | 138.514 → 127.535 | 2.982,5 → 2.754 | 3.443 → 3.166 |

| Board | Flash in Byte | Frei bis 253.952 | Statisches SRAM | Bedingt frei nach Stapelansatz |
|---|---:|---:|---:|---:|
| RF1000 | 246.610 | 7.342 | 5.590 | 787 |
| RF2000 | 253.622 | 330 | 5.722 | 640 |
| RF2000v2 | 253.582 | 370 | 5.742 | 620 |
| RF2000-X44 | 248.412 | 5.540 | 5.590 | 774 |

**Native RF1000.** Bei 1.000 Befehlen steigt der Mittelwert auf der Geraden von 15,273 auf 15,371 mm/s und im gemischten Profil von 18,690 auf 18,721 mm/s. Die lange Diagonale bleibt gerundet bei 14,222 mm/s. Keine Nullwerte im Messfenster, 18/28/790 Täler nach 17/29/790. Nettoschritte E 512/668/512 und Rückpulse 3/3/17 bleiben gleich. Die Wartetakte im gemischten Profil fallen von 1.922.477 auf 1.809.246. Auf der Diagonalen steigen sie von 10.200.609 auf 10.576.377.

**Register und Dienstzeiten.** Je Board stimmen die 117 direkten Systemregister-Schreibstellen ohne SREG nach Verschiebung in Eigentümer, Funktionsoffset, Ziel, Instruktion, Befehlsbytes und Zuordnung zum Laufzeitbericht überein. Ausschließlich die lokalen Nummern von cutMachineOutputsForReset und failHeaterLease werden zugeordnet. Auf RF1000 wechseln 1203/1204 zurück zu 1196/1197 und auf X44 werden 1213/1214 zu 1206/1207. Je sechs manipulierte Zuordnungen werden zurückgewiesen. Indirekte Zugriffe über Zeiger bleiben gesondert zu prüfen. Die Pfaduntergrenzen für einen X-Aufruf (673 bzw. 670 Takte), die [bedingten COMPA-Zeiten](Task0032-print-flow.md#scanprüfung-und-extrusion-auf-303) und die Grenzen für den E-Saldo ändern sich nicht. P0 bleibt bei 19/48. H1 bis H4 sind offen.

## Heizlast und serieller Betrieb

[Messung](https://github.com/Nibbels/Repetier-Firmware/blob/100d9f308cb71a473fc92622ab318ebcf920c624/tools/task0032-junction-flow.py) und [paarweiser Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/100d9f308cb71a473fc92622ab318ebcf920c624/tools/task0032-compare-flow.py) auf den zwölf [V2-Eingaben](Task0032-print-flow.md#volle-queue-empfang-und-wiederholung) mit 0,0625, 0,11 und 0,2 mm je G1. Die Leitung überträgt ein Byte in 640 Takten, solange der Host dafür freien Kredit hat. Die zwölf Vergleiche zählen jede Eingabe einmal. Bei einem Gleichstand verwenden die Summen die Reihenfolge mit Sendeschluss zuerst. Der Zeitvergleich der G1-Aufrufe umfasst N79 bis N206. Die X-Auswertung umfasst N17 bis N269. Jede Zeile enthält den Mittelwert der zwölf Ergebnisse, außer bei der Summe der Rückpulse.

| Merkmal | #303 | #304 |
|---|---:|---:|
| G1 ohne Wartefunktion, Takte für 128 Befehle | 3.865.611 | 3.826.373 |
| Davon Lookahead, Takte | 1.030.781 | 991.424 |
| Verstrichene Takte im CPU-Fenster | 10.824.299 | 10.787.827 |
| X-Geschwindigkeit in mm/s | 21,868 | 21,962 |
| Langsamste acht Befehle in mm/s | 14,558 | 14,559 |
| Variationskoeffizient über acht Befehle | 6,865 % | 6,741 % |
| Variationskoeffizient der X-Flankenabstände | 13,946 % | 13,966 % |
| Maximale X-Abstände in µs | 713,48 | 713,76 |
| Summe E-Rückpulse mit Anfang und Ende | 77 | 75 |

Die G1-Arbeit ohne Wartefunktion sinkt in allen zwölf Messungen um 0,75 bis 1,39 %. Auf RF2000 bei 0,0625 mm je Befehl bleiben 3.839.272 Takte für 128 G1. Die rechnerischen 1.706.666 Takte für 75 mm/s reichen dafür weiterhin nicht aus. Drei der zwölf mittleren X-Geschwindigkeiten sinken leicht, bis zu 0,23 %. Im ungünstigsten Einzelfall steigt der maximale Abstand zweier X-Flanken um 5,05 %. Alle Wege, E-Reste und Endsalden stimmen. Keine verfrühte X-Flanke und kein Leerstand vor dem Auslauf.

**Queue und Empfang.** Alle 3.072 Quittungen bei 67.584 empfangenen Bytes halten die Reihenfolge ein. In den acht kürzeren Tests warten 646 von 2.048 Aufrufen auf einen freien Platz. Längstes Warten 496.647 Takte (31,04 ms). Die Quittung des wartenden Befehls war zuvor veröffentlicht. Die nächste folgte erst nach Rückkehr. Größter ACK-Abstand in diesen Tests 36,048 ms. Der längste Abstand vom Ende eines Frames bis zur eigenen Quittung beträgt über alle zwölf Fälle 116,53 ms. Der Host hat höchstens 110 von 127 Bytes ausstehend. Die geringste beobachtete Reserve bis zum übernächsten Byte steigt von 132 auf 136 Takte. Längste beobachtete zusammenhängende Interruptsperre im Vordergrund 689 Takte. Keine allgemeine Laufzeitgarantie.

**E-Dienst.** Der Saldo liegt in allen Fällen zwischen −2 und +2. Mindestens zwei Schritte gleichen Vorzeichens liegen höchstens 5.847 Takte am Stück an, genau einer bis zu 3.647.995 Takte. Spitzenvorlauf 17. Alle 3.072 Segmente und die alternative Sendereihenfolge halten die beiden unten beschriebenen hinreichenden Bedingungen mit den aufgezeichneten Vergleichsperioden ein.

**Gleichzeitige Sendefertigstellung auf dem RF2000v2.** Bei 0,0625 mm ist im Fall mit Schreiben zuerst eine Quittung (91. Frame, intern N105) und der Sendestart des 96. Frames jeweils 64 Takte früher. Alle anderen Quittungs- und Sendezeiten stimmen überein. Alle 8.564 steigenden und fallenden X-Flanken sowie 264 E-Pulse haben dieselben Zeitstempel und Vorzeichen. Der zusätzliche Lauf ab Reset reproduzierte beide Ergebniszeilen exakt.

## Wiederholung

Die für den Vergleich verwendeten [Programme](https://github.com/Nibbels/Repetier-Firmware/tree/100d9f308cb71a473fc92622ab318ebcf920c624/tools) liegen auf dem Diagnosezweig. Das Archiv mit der exakten SHA und dem ZIP-Digest wie in der jeweiligen Tabelle verwenden. Für den Bildvergleich dienen #2962, das Vergleichsarchiv, die getestete Commit-ID und sein SHA-256 als Eingaben. Die X-Untergrenze benötigt zusätzlich den jeweiligen Produktionsbaum und den X-Budget-Prüfer. Die E-Prüfung liest Archiv, Commit-ID und Digest sowie optional die Messprotokolle.

Der Drahttest erwartet den entpackten Belegordner, das Originalarchiv, das Board und den Fall v2-75, v2-20k oder v2-100. TARGET_SHA und ZIP_SHA setzen die Identität. Die drei Fälle unterscheiden sich in Geometrie und Vorschub. In allen drei Fällen gilt auf der Leitung bei freiem Kredit dieselbe Bytezeit. Für die Zusammenfassung liegen je Verzeichnis zwölf Protokolle mit dem Namen BOARD-FALL. Der Vergleich liest im Modus wire je ein Verzeichnis pro Stand. Die Mittelwerte beziehen sich auf das gewählte Testfeld.

## Gemischte Extrusionsfolgen

[Prüfer und Gegenproben](https://github.com/Nibbels/Repetier-Firmware/blob/0efef3dcda5b6d3a9b2ae3ac38855a4c669b5fd0/tools/task0032-point5/queue_e_mixed.py) auf #2962. Vorausgesetzt sind die [Dienstbedingungen aus Punkt 5](Task0032-point5.md#e-dienst-bei-beliebig-langen-folgen-von-warteschlangensegmenten), anfangs leerer Saldo und Vorlauf, ein Slot pro Timer1-Aufruf und vollständige gewöhnliche Segmente mit unveränderter Kalibrierung ohne Eingriff in die Zähler. Wiederholungen zählen einzeln. Der E-Rest läuft lückenlos weiter. Eine Änderung dieses Restes durch ausgelassene Nullbewegungen ist hier nicht abgedeckt. Kein Abbruch, keine Sperre, kein verlorener Vergleich und keine Überschneidung mit Direktfahrten.

Pro Segment seien n die Zahl der Primärschritte, e die signierten ganzen E-Basisschritte und Δ der neue minus alte E-Planerrest in Schritten. T ist eine Untergrenze der angeforderten Perioden **zwischen** den Slots des Segments. Die erste Periode bleibt unberechnet. Für D = 8.000 Takte bei höchstens 419.431 Q23-Einheiten bzw. D = 15.000 bei voller ECMP-Spanne genügt

    max(|e + Δ|, |Δ|) ≤ (n − 1) · min(1/4, T/D).

Das ist eine hinreichende Prüfvoraussetzung. Sie begrenzt keine Einstellung des Druckers. Der zweite Term ist wesentlich. Bei zwei Slots zu je 1.000 Takten und einem Restwechsel von +127/256 auf −127/256 mit e = +1 sowie der Gegenbewegung sieht der erste Term jeweils nur 1/128. Volle ECMP in positiver Richtung und null in negativer ergeben nach 16 Paaren trotzdem 16 zusätzliche Nettoschritte. Damit wäre die folgende Grenze ohne den zweiten Term verletzt.

Für jedes Vorzeichen s ist die zu veranschlagende Menge max(s·e,0) + s·Δ. Über Teilsegmente interpoliert der Rest linear. Die Differenz an den beiden Fensterrändern ist kleiner als ein Schritt. Die aufgerundete Bresenham-Folge verursacht am Ende weniger als einen weiteren Schritt, am Anfang wird der entsprechende Präfix abgezogen. Vollständige Segmente verbrauchen höchstens n − 1 Gewichte. Beim angeschnittenen ersten Segment kann der letzte Slot ein zusätzliches Gewicht kosten. Die beiden äußeren Vergleichsintervalle müssen nicht vollständig in die Zeit t passen. Alle drei Gewichte sind je höchstens 1/4. Die einseitige Basismenge ist damit höchstens 11/4 + t/D. Die Q23-Korrektur multipliziert diese Schranke mit 1 + r und kostet bei der kleinen Rate höchstens eine zusätzliche Einheit für den fortgeführten Rest. Bei voller Spanne genügen zwei Pulse pro gleichgerichtetem Basisschritt.

Die bisherige Dienstrechnung ergibt bei maximalem Vorlauf L höchstens **L + 7** offene Schritte im ersten und **L + 9** im zweiten Fall. Auf RF1000 und X44 reichen im zweiten Fall L + 8. Das Alter eines einzeln gehaltenen Gegenimpulses folgt daraus nicht. Eine mechanische Toleranz ist damit ebenfalls nicht belegt.

Der unabhängige Hostlauf mit den Originalquellen für Planer, Rundung und ECMP prüfte unter UBSan 65.536 Segmente und 1.233.632 Slots bei 256 und 280 Schritten/mm einschließlich Richtungswechsel, wechselndem Fluss und Nullschritten. Präfixminima prüfen beide Vorzeichen über alle zusammenhängenden Ausschnitte der vier Testfolgen. Die Zeiten dieses Hosttests sind gesetzte Prämissen. Dagegen stammen die Perioden der zwölf beheizten V2-Läufe auf #2962 aus dem gelinkten Programm. Alle 3.072 Segmente einschließlich Anfahrt erfüllen dort beide Ungleichungen, ebenso die zweite Reihenfolge beim zeitgleichen Sendeereignis auf RF1000. Das ist keine Aussage über beliebige höhere Sollgeschwindigkeiten oder geänderte Timer.

## Prüfstand und Herkunft

| Ereignis | Geprüfter Commit | Canonical | Native/CMake | Simulation |
|---|---|---|---|---|
| [PR #304](https://github.com/Nibbels/Repetier-Firmware/pull/304), Kopf [9f99b7ae](https://github.com/Nibbels/Repetier-Firmware/commit/9f99b7aea4a9c9bc810308bf10dda1d4ecad3e9e) | [64d550f1](https://github.com/Nibbels/Repetier-Firmware/commit/64d550f107d5b18dbac521a303d33ff234848ae8) | [#2963](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391595/job/156262150423) | [#1399](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391594/job/156262150244) | [#1919](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391611/job/156262150669) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391611/job/156262150956) |
| Push ai-firmware-review | [1fa3f5aa](https://github.com/Nibbels/Repetier-Firmware/commit/1fa3f5aab97491c408dea578ddb31a28df020e7a) | [#2964](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177466/job/156292856925) | [#1400](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177513/job/156292856934) | [#1920](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177459/job/156292857477) · [Phase](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177459/job/156292857775) |

Beide Ereignisse sind grün. Eltern `bb7bf31f629645a752e0a67f99726b961bd50e9e` und `9f99b7aea4a9c9bc810308bf10dda1d4ecad3e9e`, Baum `ae1f1fa83f473d9ebd3cbf8dba026fdf79c9432f`. Die aktiven Zusatzprüfungen decken archivierte Kosten und den Taktvergleich ab. Die Kennung in beiden Archivberichten und der Canonical-Digest im Paarvergleich stimmen je Ereignis. Die Bewegungsmessungen auf dem Testmerge gelten für dieselben acht Programme auf der Integration. Alle 16 ELF- und HEX-Prüfsummen wurden einzeln verglichen.

| Board und Programm | Canonical SHA-256 | Native SHA-256 |
|---|---|---|
| RF1000 Repetier.ino.elf | `63a3cb735ccfc79993f69bcdf7e3d82c27e5766fc29b7343c81a125a35f01392` | `902eab27d4bf7511a55ae1f6954079a2e088228f9c0bd07a885f0242b3b7ea46` |
| RF1000 Repetier.ino.hex | `7981c7551eef250f9cecb023b401616c5d16c14e2516332660d04f746e92860f` | `ef88d10a98f96229d67af86f6291b4a7c924395c1db5b17d835edf6145c22feb` |
| RF2000 Repetier.ino.elf | `adc4bf4031fc5334e8b6a2b27741dae76f1d676819f93522390cf5556c7072d6` | `0e69ae38ca280768a33dd2fc776e84ec909ed6ee9ca74e6900e9b0146e2e7e3e` |
| RF2000 Repetier.ino.hex | `2685ed9ffaa99305aa96865799ef58177ddbe560359a8021cac6e0916d975627` | `b752ed4f8c59e841de6997d49b2d9d54fbc79ea127c5625ec8c1d483a2513a88` |
| RF2000v2 Repetier.ino.elf | `c387b504f6bd4f10bffeac81aaf53151bb15f8a3b40a3c69845e249a2179e466` | `ce5d9ce02e085104e4bbea3e8ddc70a1b8241a0cd8e8c36ed565c4f61a66d53e` |
| RF2000v2 Repetier.ino.hex | `d69b87840159f5f4ae4f2946f7a11fcfa7e50d984d0dfd4230c7f9be53fddf4d` | `a4abc294bba52ead4daac0d288ae00c9765271f8e796866fcd89770bda73ff71` |
| RF2000-X44 Repetier.ino.elf | `fda549e890ac43e0e1cfab22dbf77b638a037155acf76d665efd5c6256007d5a` | `99b413745b4673b1b5867da2e84e488bf5bb7f0dbe1f422ced02ab03aa691d4c` |
| RF2000-X44 Repetier.ino.hex | `0f03923aefff0c8e75d4b2477499c5d35187d1d30edc072c1c6166015961baf2` | `3898895b6f9fe6d2d2ad0ded6763eed846432233631597224f800e280c5f2edf` |

Nur die Integrationsarchive liegen unter `Repetier-Firmware-Archive/new-evidence/Task0032/`. Die Rücklesung bestätigt jeweils Bytezahl und SHA-256. Die Testmerge-Archive sind nur über ihre Herkunft dokumentiert.

| Ereignis und Datei | Bytes | SHA-256 | Rücklesung |
|---|---:|---|---|
| [PR #2963 · 17374412992](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391595/artifacts/17374412992) | 90701985 | `1870e06a421705706494013dda9fcea285779b725785cfd26596410b17251abf` | – |
| [PR #1399 · 17375516235](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50641391594/artifacts/17375516235) | 31442458 | `d66fa8c97a847295def8303ebd7e4d6db18dd267157cb009db065a1431b6a8ad` | – |
| [canonical-2964-1fa3f5aa-artifact-17377618006.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177466/artifacts/17377618006) | 90702363 | `a6ba9888cad202be1dd32e84d2c140fb458b43e9eae1f736c84b14ebe1ed6b32` | 50655145837 |
| [native-1400-1fa3f5aa-artifact-17377991732.zip](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50651177513/artifacts/17377991732) | 31442470 | `d58aa89f34ca62b9bb2c7b2186aaf740a1d93a1f2596d502b32e177b67cd6eb4` | 50655221021 |
