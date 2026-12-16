# Task0032/0039/0044 – Freigabe und Diagonalverhalten

1. **Frage.** Kann die kürzere Freigabe gemeinsam mit der schnelleren Planung die bisherige Empfangsreserve und das Extrusionsverhalten halten?
2. **Referenz.** [Main 68265bd8 und #289](https://github.com/Nibbels/Repetier-Firmware/blob/b4b14f2928d380cada12c73cc06bf72578991c6c/coordination/tasks/Task0032-rx-g1.md#integration-von-289), Entwicklung, keine Hardwarefreigabe.
3. **Befunde.** [20](#auswertung-20) auf [#294](https://github.com/Nibbels/Repetier-Firmware/pull/294) besteht die 108+16+8 Lastfälle, [21](#empfangsreserve-auf-v2) bestätigt die v2-Reserve in beiden 20er-Reihen. [Über die ganze Strecke](#geschwindigkeit-und-gerundeter-vorhalt) ist RF2000/96 in allen sechs Starts unruhiger und führt den ganzzahligen Vorhalt im Mittel schlechter nach. Keine Übernahme allein aufgrund grüner CI.
4. **Weiter.** [Gedämpfte Erstschätzung](#erstmalige-nachschubsenkung) nach 137 Rückpulsregressionen verwerfen. Auf [0f8ac32c](https://github.com/Nibbels/Repetier-Firmware/commit/0f8ac32cd52b52998bd0e13bfa983a2b27639865) nur identische Komponentenprodukte zusammenfassen. 8-ms-Regel, Nachschubfilter und Vorhalt unverändert. Die 21 Kreditfahrten gegen #289 mit der erweiterten Auswertung prüfen, insbesondere RF2000/96 und die vier kurzen X8-Fahrten.

## Warum viermal dieselbe Diagonale geprüft wurde

RF1000, 1.000 G1, 20 Einträge vorgefüllt, L30, ohne zusätzliche UART- oder Heizdienste. Die rein mechanische Geometrie und alle 1.000 Advance-Verstärkungen stimmen überein. In der alten Fassung von #291 und bei 36370aec allein steigen die E-Rückpulse von sieben auf 17. Die reine Heizänderung und die zusätzliche Timer1-Öffnung ohne neuen Planer ergeben jeweils sieben. Das neue Limit gilt nur für diesen Fall.

Der Vergleich von #1348 mit #1353 reproduziert die nativen Messprotokolle auf beiden gelinkten Bildern. Bei beiden endet die erste Nachschubregelung an G1 40. Bei #289 beginnt die zweite an G1 465. Die unbeschränkte gemeinsame Projektion füllt die Warteschlange so stark, dass diese zweite Phase ausbleibt. Bei G1 501 bis 503 betragen die Maxima 1.762, 1.762, 1.615 gegen jeweils 6.464 Schritte/s. Im Versuch fällt der Vorhalt von sechs auf fünf und vier. Der negative Saldo erreicht zwei Schritte. An G1 503, 544, 712, 753 und 962 entstehen je zwei zusätzliche Rückpulse. Die Zahl physischer E-Richtungswechsel nach der Erstausrichtung steigt von drei auf 13. Am Ende stehen in beiden Fällen 512 E netto.

Die Begrenzung auf eine Raumachse bringt die zweite Regelung ab Zeile 426 zurück. Gegen #289 gleiche Ausrichtung bei G1 3/X12, dieselben Wechsel bei G1 87/X463, 88/X470 und 1.000/X5.385. Alle sieben Rückpulse mit gleichem auslösendem Auftrag und gleichem X. Vorzeichen aller 526 physischen Pulse gleich. 470 liegen bei identischem X, 36 Vorwärtspulse um einen X-Schritt und 20 um vier bis zwölf X-Schritte versetzt. Damit an gleicher X-Position maximal ein Schritt Differenz der kumulierten E-Ausgabe. Keine Behauptung zeitgleicher Vorwärtspulse. Lokaler RF1000-ELF 9b4a8c237c898e39d3a7e969dd964fea4f470aa1102a5df3ee499cd0a0d14140, Repetier-Baum 3b8187123c5851084856e3159c45cb94dc803743.

Zum Wiederholen im Messzweig mit den Quellen aus [6fec1dd5](https://github.com/Nibbels/Repetier-Firmware/commit/6fec1dd52e0e3131100502e8aa64f8198190ffa6) je Archiv `python3 -B tools/task0044/task0044-diagonal-attribution.py --tools /pfad/zu/6fec1dd5/tools/task0044 --artifacts DIR --events OUT` ausführen. Bei reinem AVR-Bau das separat erzeugte Langprotokoll über `--expected LOG` mitgeben. Anschließend `--compare ALT NEU --same-directions`. Der Vergleich weist #1353 zurück und lässt das eingeschränkte Bild zu.

## Erhaltener Gegenfall

[Native #1353](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49669573343), PR-Kopf 68388386bec87c8d1757f19f49018beaba61a43d, Testmerge 2bfed7b5bbaabf7c8bb8f7061baa2780c7e5282c, Artefakt 16941600659. Der getrennte Fehler des statischen Sprungprüfers macht diesen Lauf rot. Die erfolgreiche Messung der langen Diagonale und das konkrete ELF sind zur Prüfung neuer Planervarianten gegen die fünf zusätzlichen Rückpulspaare nötig. [Transfer 49674176899](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49674176899), Job 153006039822. Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/pr291-native1353-2bfed7b5-artifact-16941600659.zip`. Upload und Rücklesen je 31.103.575 Byte und SHA-256 14f426a55de9d736727e9a6126aab0dd74f2d96f1f05faf22beed18c38ac8ca5, PASS.

## 40 lokale Starts der reinen Heizänderung

20 identische Startversätze je ADC-Profil wie in der [früheren Messung](https://github.com/Nibbels/Repetier-Firmware/blob/b4b14f2928d380cada12c73cc06bf72578991c6c/coordination/tasks/Task0032-rx-g1.md#heizfreigabe-im-knappsten-empfangsfenster). Repetier-Baum a7a5e0d36936950c5225d1b1bc46a794f60db101, lokales ZIP e549b2da3e93f35b40777c24f8efda9ef44e0c850bb7546662969d0627553662. RF2000, B64, L20, je 10.108 vollständig gelesene und verarbeitete Bytes, 3.072 X, 384 netto E, keine inneren Stopps. Für die Rampe bei 15.360 die abgeschlossene Spur nach Speicherabbruch mit `g1_rx_ring.py run grant ramp 64 on 60 15360 --verify-only` geprüft. Die unterbrochenen Starts bei 32.000 vollständig wiederholt. Alle Minima auf den Rohdaten mit `g1_rx_mask_phase.py` nachgerechnet.

| Fall | Minimum in Takten | Median in Takten | Größter Rückstand in Byte | Zeitreserve größer / kleiner |
|---|---:|---:|---:|---:|
| 75 fest | 199 → 256 | 276,5 → 275,5 | 149 → 153 | 10 / 10 |
| 60 Rampe | 156 → 263 | 286 → 338,5 | 104 → 105 | 14 / 6 |

Beide neuen Minima liegen bei Versatz 1.280. Kein dort betrachtetes Minimum beginnt in einer Sperre des Vordergrunds. Größeres kleinstes Zeitfenster, jedoch vier bzw. ein Byte weniger Spielraum im Ring. Keine durchgängige Verbesserung.

## CI-Bezüge

- #292, Kopf 26e59328ca1fb3d2da9a4a16b4805d2d6bad3b88, Testmerge 62115e89f74edacb18c2c168c252a8ee9bed7c9c. [#2919](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49672934530), [#1355](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49672934253), [#1875](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49672934310).
- #291, Kopf 6fec1dd52e0e3131100502e8aa64f8198190ffa6, Testmerge a79df89e04cb2239486d5febfd16a43492e442b1. [#2920](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49673534168), [#1356](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49673534166), [#1876](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49673534163).
- [Zusatzlauf #13](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49674006943) verwendet für #291 einen eigenen Viererbau mit unverändertem Recovery-Verfahren auf demselben Testmerge. Artefakt 16941464103, 37.755.633 Byte, SHA-256 5cb6def830b86f9671df33b1e21a636d443e286afff34cbfc0e250af548b06cf. Der verknüpfte Heiztest auf diesen vier Bildern umfasst 96 / 288 / 288 / 96 Fälle. Bei Kanal 0 allein 347 / 352 / 352 / 347 gesperrte Takte, in der geprüften Menge mit allen Kanälen aktiv und Timer3-Umlauf maximal 462 / 518 / 518 / 478 Takte. Gegenüber dem lokalen Achsenversuch im Text je ein Byte Unterschied beim M115-Kompiliertag. Vergleich mit dem Pflichtbau vor Übernahme erforderlich.

## Gekoppelte Befunde auf #291

[Zusatzlauf 13](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49674006943) grün, 26 Jobs. Sammelbericht 16942988837, SHA-256 c5857d77ae40d627918ea3cc92737ed81d99ef4f146dc9e2982bdc63b9e465f3. Vier ELF, 16 Programme und vier Recovery-Texte des unabhängigen Laufs und des roten [Pflichtlaufs 2920](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49673534168) stimmen überein. Pflichtartefakt 16943329702, SHA-256 29a273ca400ba4f97c1da22fe9402f735bcd65f3806e877e0781785ec723942d. Der RF1000 hatte bei Kredit 63 die 200 Bytes vor dem ersten DMS-Start verbraucht. Der verlangte Überlapp fehlt. Native und Supplemental grün.

Je B64, L20, 20 Starts. Bei festen Werten steigt die kleinste UART-Reserve von 199 auf 301 Takte und der Median von 276,5 auf 367. Der größte Rückstand steigt von 149 auf 167 bei Versatz 480. Bei der Rampe steigt das Minimum von 156 auf 407 und der Median von 286 auf 444, die Spitze bleibt 104. 18 bzw. 20 Starts mit besserer Reserve. Alle 40 vollständig. Kein Minimum beginnt in einer Vordergrundsperre. Bei den 20 festen Phasen beginnt der fünfte Heizabschnitt nach einer Entleerung. Beim Versatz 480 zwischen zwei Freigaben des Lesers 132.370 Takte, davon 20.941 Vordergrund einschließlich 18.250 thermisch, 85.712 Timer1 exklusiv mit 52 Schritten, 13.530 RX, 10.007 PWM, 1.540 E und 640 Überlauf. Die Spitze liegt kurz nach der ersten Freigabe. 88 Ringplätze bleiben frei. Das 127-Byte-Limit erklärt den Engpass nicht.

[21 gepaarte Fahrten mit Advance-Nachrechnung](https://github.com/Nibbels/Repetier-Firmware/commit/cda6d966123370d17c32a6301960babc56acc353). Geschwindigkeit aus realen X-Flanken im Modell in mm/s. Variation als Summe der absoluten Änderungen der 24-Schritt-Geschwindigkeiten in der Mitte. Vorhalt als Summe der Beträge aller Vorhaltänderungen in E-Schritten. Minima der Zeitreserve in CPU-Takten. Hostkredit 127, maximal 126 Bytes belegt, kein innerer Halt. Je Start ein gleiches Gewicht.

| Board, G1, Vorschub, Starts | Ganze Fahrt #289 → #291 | Mitte | Variation | Vorhalt | RX-Minimum |
|---|---:|---:|---:|---:|---:|
| RF2000, 128, 75, 6 | 26,123 → 26,778 | 29,011 → 28,773 | 90,80 → 40,14 | 99,33 → 56 | 401 → 392 |
| RF2000, 96, 60, 6 | 30,752 → 33,226 | 38,432 → 39,446 | 69,47 → 69,88 | 54,33 → 78,67 | 357 → 178 |
| RF2000v2, 96, 60, 6 | 31,827 → 34,426 | 38,398 → 38,010 | 71,59 → 71,52 | 80 → 62,67 | 399 → 434 |
| RF2000, 12, 60, 1 | 39,169 → 39,194 | 42,592 → 42,614 | 26,84 → 26,69 | 44 → 44 | 918 → 908 |
| RF2000, 48, 60, 1 | 37,149 → 37,133 | 42,379 → 42,360 | 47,37 → 45,69 | 44 → 44 | 623 → 646 |
| RF2000, 256, 75, 1 | 26,052 → 26,893 | 25,616 → 26,466 | 142,55 → 86,30 | 164 → 134 | 416 → 412 |

Alle 65.348 inneren Übergaben und 2.236 Segmentenden je Bild mit ganzzahligem Sollvorhalt und Bilanz aus ausgeführten und offenen Schritten geprüft. Alle Basis-E-Positionen, Vorzeichenfolgen und DIR identisch. Auf v2 bei 16.000 liegt der zweite der sieben abschließenden Rückpulse 543 Takte vor statt 304 nach X3056, innerhalb desselben Timer1-Aufrufs. Bei gleicher X-Position bis zu 13 Schritte Differenz der E-Ausgabe, nach Abzug der geänderten Vorhalte höchstens einer.

**178 Takte.** RF2000, 96 G1, Versatz 12.000, Byte 1.268 vollständig bei 5.242.858. Timer1 hat bei 5.242.822 begonnen. PWM belegt 564, E 145, Überlauf 80 Takte im ersten Fenster. E beendet die Sperrzeit des vorigen Pulses. UDR gelesen bei 5.243.960, drittes Zeichen bei 5.244.138. [Archivtransfer 49677569125](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49677569125), Job 153017935407, Originalteil 0 einschließlich doppelter Strecke aus Testmerge a79df89e. Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/pr291-13-p0-a79df89e-artifact-16941414984.zip`, 26.145.864 Byte, SHA-256 fa4752a0e0e018120e86463bd97dbb29afc59d423d3e6786a9ce5c90021cc5f4, Upload und Rücklesen PASS.

108 Heizfahrten ohne RX-Verlust, 274.984 innere Perioden, 748 + 648 abgewiesene Änderungen. UART-Minima für RF1000, RF2000, v2 und X44 432/183/462/259 → 320/194/401/327, Spitzen 126/139/126/126. Alle 16 gemischten Folgen und acht Stillstände bestanden. Bei 64 G1 mit je X8 E2 und 40 auf allen vier Bildern 137 vorwärts und neun rückwärts → 138 und zehn. DIR dreht nur am Ende um, bei X504 statt X507. Maximaler Vorhalt auf RF2000 11 → 12, sonst 13 → 13. Deshalb die Rückpulse auch bei identischer Nettoextrusion separat führen.

## #292 und seine getrennten Gegenproben

[Zusatzlauf 14](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49676316568) rot auf 62115e89, [Eingabe](https://github.com/Nibbels/Repetier-Firmware/commit/2c1ed39f2a779f8b5da5e0869c7178b11b69019d) mit dem gleichen Messstand wie 13. Artefakt 16942614409, 37.719.844 Byte, SHA-256 8bcda73196f3eb0cb155a06a962a6f66f074bda0468a05bc5d0924e5d166686a. 24/24 ELF, Bilder und Recovery-Texte gleich dem roten Pflichtlauf 2919, Artefakt 16944338069, SHA-256 10f3c89c302591b42a88c3999dee26c7a833d905273206df9ae84dbaf2709f09. Native und Supplemental grün.

Die 40 Phasen bestätigen die lokalen Werte oben. 108/108 Heizfahrten vollständig, Zeitminima 256/167/305/312, größte Rückstände je 126. Minimum bei 39 ohne Advance. Kein veränderter Rückpulszähler dieser 108 Fälle. Die 21 Kreditpaare erhalten die Basispositionen, Vorzeichenfolgen und Richtungswechsel. Bei zwei v2-Starts verschiebt sich ein Rückpuls. 128 G1 RF2000 26,123 → 26,093 mm/s, 96 G1 RF2000 30,752 → 30,566 und v2 31,827 → 31,953. Doppelte Strecke 26,052 → 25,690 mit Variation 142,55 → 186,72 und Summen der Vorhaltänderungen 164 → 180. Damit fehlt der angestrebte Gewinn. Berechnung mit [596c10c2](https://github.com/Nibbels/Repetier-Firmware/commit/596c10c22bdb24d37ab49e27abaa3279db7d18cd), nach abgebrochenem ersten Auswertungsprozess alle 21 Rohdatenpaare neu gelesen. Sammelbericht 16943589475 enthält sieben bestätigte Stillstände, eine offene Spur und keine abgeschlossene Mischfolgenprüfung. Mehrdeutige Belegung bei G1 79 getrennt nachrechnen.

**X44, 150.** Vier echte Registerlesungen ab PC 0xc0d2 und Takt 4.829.355. Beim Zählerlesen drei Ticks übrig, Heizpin bei 4.829.390 niedrig, 562 Takte vor OCR5A. Der ursprüngliche Test verlangt ein gesetztes Ablauf-Flag. [Separater Lauf 16](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49678992585) mit [4fdb7c27](https://github.com/Nibbels/Repetier-Firmware/commit/4fdb7c27207f241b00f3429e52928bfac48c170a) reproduziert die originale Spur aus 16943848126, verwirft 13 Manipulationen und verlangt das echte gesetzte Flag und sieben Gegenproben bei einem um 640 Takte verschobenen Start. Der Bericht entspricht der lokalen Wiederholung. Artefakt 16945915002, SHA-256 2bba7c8d7eee3f0b409cd9401df9d1303bb84b380e7e487793990b45c315b888. Keine Änderung an der Firmware oder dem ursprünglichen Lauf.

## Vier nützliche Takte und getrennte Bremsentscheidung

[Timer1 c85a75fa](https://github.com/Nibbels/Repetier-Firmware/commit/c85a75fa0889f762e56b5e4c800eefcb4153e9f2) prüft die vier Bytes der lokalen Restzeit während der vier möglichen Interruptannahmen. Zwischen SEI und CLI nur MOV und drei OR. Kein gemeinsam genutzter Speicher. E-Nachprüfung direkt anschließend. Auf allen vier lokalen Recovery-Bildern vier Byte weniger Flash und zwei eigene Takte weniger als bei #291 mit drei NOP, SRAM gleich. Bis einschließlich Warteentscheidung für CMP/normal ab SEI 14/15 bei gesperrtem E, 16/17 bei freiem E ohne Anforderung und 18/19 bei anstehendem E. Gleiche eigenen Takte wie #289. Aufgerufene Vektoren kosten zusätzlich Zeit.

**[PR 293](https://github.com/Nibbels/Repetier-Firmware/pull/293).** [6baeafc1](https://github.com/Nibbels/Repetier-Firmware/commit/6baeafc1aef9742a56eeec2cad0bb5dbb9d5f1d4) lässt auf der bereits erzwungenen Bremsrampe die Zielrechnung weg. Bei n positiven Restschritten unterhalb des Horizonts ist die Energie gleich Austrittsenergie plus n mal Bremsbetrag. Der nächste Grenzwert ist auch die kleinste erreichbare Energie. 20 Profile und 9.768 Stop-, Pause- und Direktschnitte bestanden. Trotzdem [Native 1357](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49678232502) rot bei elf statt sieben Rückpulsen. Kopf 24516a0ee2e7a47ce2dc6f74be19fc66c52f5d69, Testmerge 73893bfdf0d890838d36dcae11f41e2af8a7e45b. [Archivtransfer 49679938884](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49679938884), Job 153026234899. Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/pr293-native1357-73893bfd-artifact-16944398692.zip` für den negativen Langfall. 31.110.257 Byte und SHA-256 e5250db91052947c400d9d94b51fe309801820611d6581a69d79fd8da3d59d25, Upload und Rücklesen PASS. [Zusatzlauf 15](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49678515461) meldet außerdem den fehlenden Ablaufmarker bei X44. Keine Übernahme.

Mit unveränderter Bremsrechnung lokaler RF1000-Einzellauf auf b56f2fdb, identischer Git-Baum wie c85a75fa. Diagonale mit 1.000 G1, L30 und 20 vorgefüllt 287,336 G1/s, 14,089 mm/s und sieben Rückpulse. [Zusatzlauf 17](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49680554214) und die Pflichtläufe entscheiden über diese Variante.

**Isolierter Temperaturversuch [62f156de](https://github.com/Nibbels/Repetier-Firmware/commit/62f156de4ce6b02ce544d31e9f0d3df2d27d2ee2).** Nur die reine Umrechnung wird bei neu erfasstem, identischem, gültigem Rohwert und gültigem Messpaar übersprungen. Ganze Sensor-Replays für beide Kalibrierungen, Wechsel bei gleichem Rohwert, Stale-, Regelungs- und Altersprüfungen bestanden lokal. Der lokale RF1000-Link wurde durch SIGKILL beendet. Kein vollständiger Viererbau, keine belegte Zeitersparnis bei wechselnden Werten. Außerhalb der Integrationskandidaten.

## Ergänzende Nachweise für 14 und 15

Bei 14 liegt die Frage an G1 79 im Beobachter. Zwischen Extrusionsberechnung und Geometrie geht die Belegung von sieben auf sechs zurück. RF1000 ohne Advance liest die Belegung bei 14.578.572, RF2000v2 mit Advance bei 14.586.698 Takten. In beiden Fällen war Timer1 bereits zurückgekehrt. Die Grenze bei sechs Einträgen beträgt 825 Schritte/s. Die Rekonstruktion hatte auch 875 zugelassen. Der [unabhängige Nachweis](https://github.com/Nibbels/Repetier-Firmware/commit/ff3ecf20328af22dcbc85f11429c5a5e16618315) verlangt auf beiden ELF den vollständigen Befehlspfad vom LDS bis zur Geometrie, alle 128 Beobachtungen je Lauf und die unveränderten Gesamtdaten. Wiederholung mit vier verifizierten Originalteilen und den beiden gespeicherten Beobachtungen ergibt denselben Bericht wie die erste Auswertung. 16/16 Fälle und 384/384 Gegenproben, SHA-256 820ccd915ac858b323254aa380ae2f233c9c22358ca3e5179410205fee501962. Keine Umwertung des roten CI-Laufs.

Für 15 reproduziert der Vergleich mit #1348 die elf Rückpulse im [Originalbild #1357](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49678232502). Zweite Regelung erst ab G1 666. G1 503/X2704 und G1 544/X2925 erhalten je zwei zusätzliche Rückpulse, sieben statt drei Richtungswechsel. An gleicher X-Position bis zu zwei Schritte Unterschied. [Pflichtlauf #2921](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49678232584) rot im gekoppelten 1.600-Byte-Test. Die DMS-Wandlung endet 51 Takte nach Beginn des ersten SCL-Intervalls im dritten Statusbyte, 2.079.949 bis 2.081.389. Der strikte Prüfer weist diese ungeklärte Reihenfolge zurück. Beide Statuswerte separat prüfen, wenn der Konflikt wiederkehrt. Alle 24 Bauteile aus ELF, Programmen und Recovery-Texten des Pflichtlaufs entsprechen der Eingabe aus 15.

## Vier nützliche Takte auf der bisherigen Bremsrampe

[PR 291](https://github.com/Nibbels/Repetier-Firmware/pull/291), Kopf 30e53d36e7dd388df16f455600e3b7b66437855d, Testmerge 598be186f144accda8489b6bfa89b75f2640860b. [Canonical 2922](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023567), [Native 1358](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023555), [Supplemental 1878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023503). Die zusätzlichen EEPROM- und DMS-Prüfungen bestehen lokal auf den vier Bildern aus 17, einschließlich X44 M112, sticky-FE und RF1000 Kredit 63/127.

[Zusatzlauf 17](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49680554214) auf c85a75fa vor den beiden Teständerungen, 26/26 grün. Eingabe 16946096258, SHA-256 1a3d5bf65142d13fd0d795528724abf3a8b87657aaa4bc4b9624ab33dc322290. Sammelbericht 16947706371, SHA-256 4a880582a4048ab170151c70640398678b0d09a2d6b19049aa003321fd4eb060. Boardreihenfolge RF1000, RF2000, RF2000v2, X44. Gegen #289 Flash +444/+434/+434/+434 Byte, statisches SRAM unverändert. Die lokale Wiederholung von current-z-compare-linked mit allen drei Optionen ergibt in allen 264 Fällen die gleichen logischen Profile, Schritte, Z-Endpunkte und verstrichenen Takte. Die bedingte Obergrenze aus dem gelinkten Kontrollfluss für Timer1 bei Gruppengröße eins ist wie auf #289 12.975/13.297/13.297/12.927 eigene Takte. Aufgerufene andere Vektoren sind darin nicht enthalten.

Der isolierte Heiztest mit stillstehenden Uhren umfasst 768 Fälle und 472 Freigaben. Bei Kanal 0 allein sinkt die Sperre von 359/370/370/365 auf 347/352/352/347 Takte. Mit aktiven Kanälen und Timer3-Umlauf liegen die höchsten Beobachtungen bei 462/518/518/478 Takten. Keine allgemeine obere Schranke. Die [Wiederholung der Rampenspur](https://github.com/Nibbels/Repetier-Firmware/commit/5e3ed369e0dc16746d0c615e8e16eaf28aaf3be7) mit zusätzlichem PC-Beobachter stimmt nach Dekompression vollständig mit dem Original überein. Versatz 320, CLI bei 0x1207c, Wiederherstellung bei 0x12098, 213 Befehle, 4.849.175 bis 4.849.527. Byte 3.729 ist 81 Takte nach Sperrbeginn vollständig. Vom Ende des Bytes bis zum Ende des UDR-Lesens 271 Takte Rest der Heizfreigabe, 143 eigene Timer1, 561 PWM, 80 Überlauf und 33 RX. 192 Takte Reserve. Auch die Startlage 32.000 hat eine 352-Takte-Sperre am Minimum, dort 411 Takte Reserve.

**40 Starts bei 20.000 Kommentarbytes/s.** Je 10.108 Bytes vollständig und ohne inneren Stopp. Fest 75 steigt das Minimum 199 → 282 und der Median 276,5 → 364. 17/20 Gewinne, Rückstand 149 → 154. Rampe 60 steigt das Minimum 156 → 192 und der Median 286 → 427. 19/20 Gewinne, Rückstand 104 → 104. Der Rückstand schließt die kurze Übergabe von UDR an den Ring ein. Bei Versatz 15.360 fest belegt der fünfte Temperaturdienst 18.250 eigene von 106.405 verstrichenen Takten. Rückstand 17 → 151, dann 154 vor dem nächsten Leseabschluss.

**21 Kreditfahrten.** Gleiche Definitionen wie bei 13. Die folgende Tabelle stellt #289 und 17 gegenüber. Bei 128 und beiden 96er-Serien je sechs Starts. Andere Serien je einmal.

| Board, G1, Vorschub | Ganze Fahrt, mm/s | Mitte, mm/s | Variation | Vorhalt | RX-Minimum, Takte |
|---|---:|---:|---:|---:|---:|
| RF2000, 128, 75 | 26,123 → 26,826 | 29,011 → 28,486 | 90,80 → 37,29 | 99,33 → 52 | 401 → 277 |
| RF2000, 96, 60 | 30,752 → 33,462 | 38,432 → 39,072 | 69,47 → 67,38 | 54,33 → 83 | 357 → 358 |
| RF2000v2, 96, 60 | 31,827 → 34,087 | 38,398 → 37,585 | 71,59 → 70,20 | 80 → 66 | 399 → 339 |
| RF2000, 12, 60 | 39,169 → 39,215 | 42,592 → 42,629 | 26,84 → 28,36 | 44 → 44 | 918 → 865 |
| RF2000, 48, 60 | 37,149 → 37,136 | 42,379 → 42,371 | 47,37 → 52,48 | 44 → 44 | 623 → 720 |
| RF2000, 256, 75 | 26,052 → 25,991 | 25,616 → 25,111 | 142,55 → 78,44 | 164 → 100 | 416 → 277 |

Kein innerer Stopp, 126 Byte Spitze, alle 65.348 inneren Vorhalte und 2.236 Übergaben pro Seite korrekt. Gleiche E-Basispositionen, Puls- und DIR-Folgen, bis zu 14 Schritte Unterschied an gleicher X-Position, nach Abzug des Vorhalts höchstens einer. Beim v2-Start 16.000 liegt der zweite Rückpuls 698 Takte vor statt 304 nach X3056. Keine zusätzliche Umkehr.

**108 Heizfahrten, 16 Mischfolgen und acht Stillstände.** Alle bestanden, 274.984 geprüfte innere Perioden, 748 + 648 + 384 verworfene Manipulationen. Der Heizpin wird in den Stillständen 1.228 bis 520.195 Takte nach OCR5A niedrig. Zeitminima 432/183/462/259 → 404/303/173/395, Spitzen 126/149/126/126 → 126/133/126/126. Bei 64 G1 zu X8 E2 mit 40 auf allen vier Bildern 138 vorwärts und zehn rückwärts statt 137 und neun. Richtungswechsel einmalig am Ende bei X504 statt X507. Höchster Vorhalt RF2000 11 → 12, sonst unverändert 13. Keine Änderung der Nettoextrusion, der Mehrpuls bleibt ausgewiesen.

**[Gleichzeitiger Dienst](https://github.com/Nibbels/Repetier-Firmware/commit/2fed7a2e51615d2fd4cf124f3513b3410bf06e44).** Bei den 128 und 256 G1 mit Versatz 320 ist Byte 1.912 bei 7.733.289 vollständig. Timer1 läuft schon. Bis zur UDR-Übernahme 89 Takte Timer1, 561 PWM, 240 E, 80 Überlauf und 33 RX. Rest 277. Bei RF2000v2, long/30, Byte 8.317 um 8.519.656 dieselbe Folge mit 193 eigenen Timer1-Takten und 173 Takten Rest. Jeweils fällt die PWM-Veröffentlichung eines vollständigen ADC-Batches mit weiteren fälligen Vektoren zusammen. Der Aufschub hat seinen Ursprung innerhalb von Timer1. Kürzen der Vordergrundsperre allein beseitigt ihn nicht. 17 bleibt wegen des RX-Rückgangs separat.

## Aufbewahrte Rohspuren

Nur die für Wiederholung und Ablehnung benötigten Originalteile. Jeweils Upload und Rücklesen PASS unter Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/`.

| Datei | Zweck | Byte | SHA-256 | Transfer und Job |
|---|---|---:|---|---|
| pr291-17-v2-c85a75fa-artifact-16946756745.zip | 173 Takte auf v2 | 30.929.050 | 75b487ca9c9837e5226a0dbea1cd99d632b33ef5d8a114fb49a6108b12447811 | [49684913437](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49684913437), 153043613843 |
| pr291-17-p4-c85a75fa-artifact-16947085609.zip | PC-Nachweis und 154 Byte | 20.081.030 | 6601269f82152a6be0945e1c77c4e7332d76a03e96e96bde1f6cfe164e6642c2 | [49685024237](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49685024237), 153043998447 |
| pr291-17-p0-c85a75fa-artifact-16946611845.zip | 277 Takte doppelte Strecke und 96 G1 bei 12.000 | 26.082.613 | 90b5b9122d500c6e08f4505d2bad0bbcdde8f681c88ef7e1edd64b2d29da4fe6 | [49685151440](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49685151440), 153044429479 |
| adc-18-p5-18cb87a2-artifact-16946789326.zip | Zusätzliche Umkehr bei X1776 | 20.158.830 | f6038681647743df7640921d58d50c544b6aa728702bb5c6cc18079c732a9084 | [49685795836](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49685795836), 153046633471 |

## Gleicher Rohwert bei neuer Messung

[18cb87a2](https://github.com/Nibbels/Repetier-Firmware/commit/18cb87a247fac7ec1d61fa593e50e5f334db1164) fügt bei gültiger, erneut gelesener Probe und unverändertem Sensor die reine Wiederverwendung der Umrechnung zu 17 hinzu. Quelltests beider Sensorkalibrierungen mit jeweils 1.048.576 Umrechnungen pro Lesepfad, 612 Reglerfälle, Kadenz und Fresh-Runtime grün. [Zusatzlauf 18](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49683043260), Eingabe 16947697062, SHA-256 f7ecee5859ccad444bc21f95a3f60964933f914e76629d124799eacfa726239e. Zusätzlich zu 17 +50/+118/+118/+118 Byte Flash, kein statisches SRAM. Gleiche beobachtete Heizsperren in 768 Fällen. Bei 264 Z-Profilen lokal identische Schritte, Zeit und logische Profile zu #289.

Bei Versatz 15.360 im fünften Temperaturdienst fest 18.250 → 11.437 eigene Takte, 106.405 → 67.165 verstrichen. Bei der Rampe 23.607 → 23.775 eigene, 74.629 → 76.077 verstrichen. Die 20 festen Starts erreichen mindestens 254 Takte, Median 407, höchstens 122 Bytes Rückstand. Die 20 Rampenstarts erreichen mindestens 253 Takte, Median 427, höchstens 105 Bytes. Gegen #289 gewinnen 19 bzw. 16 Starts Zeitreserve.

128 G1 im Mittel 26,933 mm/s bei Variation 50,56 und mindestens 381 Takten Reserve. 96 G1 auf RF2000 bei 33,429 und auf v2 bei 33,952 mm/s, Minima 359 und 310. Auf doppelter Strecke fallen Abschluss des vorigen TX-Frames und Speicherung zusammen. Beide Ordnungen vollständig geprüft. Beide ergeben 26,723 mm/s über die ganze Strecke, 26,962 in der Mitte, Variation 135,27 und 504 Takte Minimum. Der [Vergleich](https://github.com/Nibbels/Repetier-Firmware/commit/836991d19c397cd9148f5292b5cccdf8dc70715b) liest die zwei Spuren aus demselben geprüften Datenblock nacheinander, nachdem der gleichzeitige Aufbau beider Objekte am Speicherlimit abbrach.

**Ausschluss.** Bei 128 G1, RF2000, 75, Versatz 16.000 liegt X1776 bei 7.909.275 Takten. Abbau des Vorhalts um einen Schritt bei 7.910.772, DIR zurück bei 7.911.114, Rückpuls bei 7.914.141. Der nächste positive Basisschritt folgt 320 Takte später. Vorwärtsausrichtung erst bei X1801. Die Folge wechselt von 391 vor und sieben zurück auf 234 vor, einen zurück, 158 vor und sieben zurück. Auf beiden Bildern 384 netto und ausgeglichene Ausgabe. Trotzdem zusätzliche Rückwärts- und Vorwärtsausrichtung innerhalb der Fahrt. Der neue Schalter `--require-same-e` in g1_rx_credit_pairs.py verwirft genau einen von 22 Paarvergleichen bei 18 und akzeptiert alle 21 auf 17. Er fordert gleiche Basispositionen, Vorzeichenfolge und DIR über alle erfassten TX-Ordnungen. Die Lage der Rückpulse wird gesondert verglichen.

## Versetzte PWM beim gleichen Programm

[Messwerkzeug](https://github.com/Nibbels/Repetier-Firmware/commit/9c1bd447869d9d0edee296be3bd0929ce0618842), [Versuch 19](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49684632273). Eingabe 16946096258 unverändert, nur das Anfangsregister OCR0B des warmen Modells auf 159 statt 64. Der Überlauf bleibt alle 16.384 Takte fällig. Im Modell ist das Compare-Flag einen Timer0-Tick nach dem Vergleich sichtbar. Damit stehen der erste PWM-Termin bei 10.240 statt 4.160 und die weiteren Termine jeweils 4.096 Takte auseinander. Idealer Mindestabstand zum Überlauf 2.048 statt 64 Takte. Keine Änderung der Heiz-, Lüfter-, Tasten- oder ADC-Frequenz. Kein Nachweis über den tatsächlichen Eintritt nach einer laufenden Sperre. [Frühere 127er-Ringtests](https://github.com/Nibbels/Repetier-Firmware/blob/b4b14f2928d380cada12c73cc06bf72578991c6c/coordination/tasks/Task0032-rx-takt.md#startphase-und-frequenz) zeigten trotz dieses Abstands zusätzliche Ringverluste. Die neuen Spuren werden wieder auf beide Kriterien geprüft. Für die Übernahme wären Kaltstart, Overflow, beide PWM-Startlagen und vollständige CI separat nötig.

**Auswertung 19.** [Kredit- und Dauermessungen](https://github.com/Nibbels/Repetier-Firmware/blob/1417f4e50a197a2b9ddadae6fcb09b07dc6a538b/coordination/tasks/Task0032-rx-g1.md#versetzte-pwm-und-heizfreigabe). Strenger E-Vergleich 21/21, 65.348 innere Intervalle und 2.236 Übergänge, die zweite negative Flanke bei v2/96/16.000 wechselt von +304 auf −265 Takte relativ zu X3056. Auf der langen Geraden mit sechs X/E-Befehlen bei 30 auf den vier Boards mindestens 699/607/388/542 Takte Reserve bei sieben Rückpulsen pro Fahrt. Gegen 17 sinkt das mittlere Tempo dort um 0,016 bis 0,036 mm/s.

**64 × X8/E2 bei 40.** g1_rx_load_pairs.py bindet die Originalarchive, Berichte und vier Spuren jeder Seite. Der Modellstart auf einem B64-Bild muss explizit gekennzeichnet werden. Alle 4.096 Vorhaltberechnungen und Bilanzen nachgerechnet. Gegen #289 auf allen vier Boards +138/−10 statt +137/−9, dieselbe einzige Umkehr bei X504 statt X507, vier letzte Rückschritte ab X512, netto 128. Bei X501 steigt der Vorhalt durch die höhere Rate von elf auf zwölf. Beim gleichen Sollwert bei X503 verbleibt ein zusätzlicher Schritt bis zum Abbau. Im zeitgewichteten Mittel sinkt der absolute Fehler gegenüber Basis plus Rate × 327/65536 auf allen vier Boards, der Höchstwert über die gesamte Strecke bleibt 4,3131 Schritte. Die Zeit über einem Schritt Fehler nimmt bei RF1000, v2 und X44 zu. Nachlauf zwischen letzter X-Steigflanke und letzter E-Fallflanke 8.677/8.837/9.774/8.722 → 8.669/8.904/9.984/8.730 Takte. Kein Modell des Düsendrucks. Das Ergebnis allein genügt nicht zur Integration.

## Nachprüfung von #291

Kopf 30e53d36e7dd388df16f455600e3b7b66437855d, Testmerge 598be186f144accda8489b6bfa89b75f2640860b. [Canonical #2922](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023567), Artefakt 16948157164, SHA-256 8473156fe5e7a16d2c2986d52402d9874a23a16fa6710bfbfc8cd0a8ecedfeab. [Native #1358](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023555), 16949995607, SHA-256 d465f432f7b7073d294f1d763c7af6561ac8909bc12794bdfe944b040621f0d2. [Supplemental #1878](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49681023503), zwei aktive Jobs. Alle erfolgreich. Vier Textabbilder gegen 17 je ein Datumsbyte anders. 768 Freigabefälle einschließlich 472 positiver Fälle und dieselben beobachteten Maxima wie 17. 264 Z-Fälle wie #289. RF1000 L30 auf 1.000 G1 mit gleicher Folge und gleichen Positionen aller Umkehrungen und sieben Rückpulse wie #1348. 66 von 526 Pulsen auf andere X-Positionen verschoben, maximale Nettodifferenz zwei Schritte.

## Neue Phase im Firmwarebild

[20](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49688209076), Eingabe 16948364935 auf 1417f4e50a197a2b9ddadae6fcb09b07dc6a538b, SHA-256 662b9b81235c43468575fc65485afdcb0902f49660c88f8e92c93168bfd45a93. Vier Textabbilder gegen #2922 mit genau einer anderen LDI-Instruktion je Board, 0xE480 → 0xE98F. Flash gegenüber #289 +444/+434/+434/+434 Byte, statisches SRAM unverändert. Die separate Prüfung g1_rx_stop_pairs.py verknüpft die 108 Heizläufe mit den acht Stillständen, darunter den alten X44-Sonderfall vor der Timer5-Frist. Für Zähler null und bereits laufende regelmäßige Nachstellung unterstützt g1_rx_ring.py zusätzlich die unmittelbar bevorstehenden Ziele 0 bzw. 31. Diese Startzustände getrennt vom Firmware-Startwert messen.

## Auswertung 20

[26 grüne Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49688209076) auf 7fc95bdaf3bbf92b49c2b42c715f3cbf3b7158dc, Messwerkzeug e6720d050005166d7c7ecf6dfca509c0f70f26f7. RF1000, RF2000, RF2000v2, RF2000-X44 in dieser Reihenfolge. In 768 Freigaben, davon 472 positiv, dieselben Ergebnisse wie #2922. Beim Einschalten von Kanal null 359/370/370/365 → 347/352/352/347 Takte. Über alle geprüften Pfade einschließlich Umlauf maximal 462/518/518/478 Takte beobachtet. Keine allgemeine Obergrenze.

108 gekoppelte Läufe mit Heizfreigabe ohne DOR oder Halt. Minima der RX-Reserve in Takten 432/183/462/259 → 493/215/388/466. Auf RF2000 höchster Rückstand 149 → 132 Byte. 16 gemischte Läufe und acht Hauptprogrammstillstände ebenfalls bestanden. 846 thermische Durchgänge, späteste PWM-Nachstellung 789 → 591 Takte bei Grenze 4.032, späteste Overflow-Annahme 1.506 → 640 bei 16.384. Kleinste Reserve bei Timer3 5.061 → 5.080 Timer-Ticks und bei Timer5 1.038.380 → 1.034.377 CPU-Takte. In den acht Stillständen von OCR5A bis LOW −563…520.908 → 1.164…520.121 bei Grenze 544.000, bisher früher X44-Abbruch eigens berücksichtigt. Vom letzten WDR bis LOW maximal 3.720.819 → 3.719.979 Takte, Timer3-Rest mindestens 4.196 → 4.211 Ticks.

RF2000 mit 20 festen und 20 ansteigenden ADC-Starts reproduziert die Modellmessung von 19. Minima 199 → 345 und 156 → 456, Median 276,5 → 463 und 286 → 515,5, Rückstand maximal 149 → 136 und 104 → 103. In 39 Fällen mehr Reserve. Bei festem ADC und Start 1.280 sinkt sie von 395 auf 345 an Byte 3.901 ohne gleichzeitigen thermischen Durchgang. Lokal getrennt mit Zähler null und nächstem Vergleich bei 0 bzw. 31 für fest/75 zusätzlich Start 640 mit 270 → 564 und Start 15.920 mit 269 → 422. Im X44-Stillstand bei diesen PWM-Lagen von OCR5A bis LOW für 75 und 150 jeweils 4.301 → 7.309 und 4.532 → 1.442 Takte.

### E-Bewegung und Sollverfolgung

[Tempo und Variation](https://github.com/Nibbels/Repetier-Firmware/blob/1417f4e50a197a2b9ddadae6fcb09b07dc6a538b/coordination/tasks/Task0032-rx-g1.md#versetzte-pwm-und-heizfreigabe) wie 19. Bei 21 Kreditfahrten gleiche Basispositionen, Vorzeichenfolgen und Richtungen, 20-mal alle Rückimpulse am gleichen X. Ausnahme v2/96/16.000 wie 19. Pro Bild 65.348 innere Intervalle und 2.236 Übergänge gegen die jeweilige tatsächliche Zielrate geprüft. Größte Differenz der E-Bilanz bei gleichem X zwischen den Bildern 13, nach Abzug des jeweiligen ganzzahligen Vorhalts zwei Schritte.

`g1_rx_credit_pairs.py --require-same-e` und `g1_rx_load_pairs.py` verwenden `g1_rx_tracking.py`. Ab dem ersten Setzen bis zur letzten E-Steigflanke wird die physische Bilanz minus veröffentlichte Basis minus letzte Rate × Verstärkung / 65.536 über CPU-Takte integriert, auch zwischen X-Flanken. Verstärkung 163 im Kreditlauf, 327 bei X8/E2. Betrag über die summierte Dauer gemittelt. Nachlauf vom letzten X-Anstieg bis zum letzten E-Abfall. Die Werte enthalten die gewollte Quantisierung, sind also kein isoliertes Maß der Bedienverzögerung. Kein Druckmodell.

| #289 → 20 | mittlerer Betrag in E-Schritten | Zeitanteil über einem Schritt | längster Nachlauf in Takten |
|---|---:|---:|---:|
| RF2000 128 × 75, sechs Starts | 0,572 → 0,476 | 6,15 → 3,16 % | 3.612 → 3.925 |
| RF2000 96 × 60, sechs Starts | 0,562 → 0,615 | 4,45 → 7,47 % | 4.025 → 3.617 |
| v2 96 × 60, sechs Starts | 0,578 → 0,651 | 6,48 → 5,98 % | 3.895 → 4.182 |
| RF2000 12 × 60 | 0,678 → 0,680 | 5,08 → 5,10 % | 3.601 → 3.923 |
| RF2000 48 × 60 | 0,678 → 0,679 | 4,87 → 4,87 % | 3.565 → 3.567 |
| RF2000 256 × 75 | 0,537 → 0,456 | 5,36 → 3,82 % | 3.599 → 3.573 |

In allen sechs Gruppen bleibt die absolute Spitze bei 2,681 Schritten. X8/E2 mit 64 Sätzen bei 40 mm/s auf allen Boards 137 vor und neun zurück → 138 vor und zehn zurück. Eine Umkehr bei X504 statt X507, weiter vier Rückimpulse nach X512. Spitze unverändert 4,313. Mittlerer Betrag 0,324/0,454/0,340/0,343 → 0,300/0,356/0,310/0,299. Zeitanteil über einem Schritt auf drei Boards größer. Nachlauf 8.677/8.837/9.774/8.722 → 8.669/8.904/9.984/8.730. Größte Zunahme 210 Takte oder 13,125 µs. Die geänderte Bewegungsfolge außerhalb der Kreditreihe bleibt ausdrücklich sichtbar.

### Archiv 20

Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/`, jeweils vollständiger Rücklesevergleich mit SHA-256 bestanden.

- [Eingabebilder](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49692237225), `pwm-20-inputs-1417f4e5-artifact-16948364935.zip`, 37.756.296 Byte, SHA-256 662b9b81235c43468575fc65485afdcb0902f49660c88f8e92c93168bfd45a93. Eindeutige vier Eingaben für 20 und 21.
- [Prüfdaten](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49692115789), `pwm-20-checks-1417f4e5-artifact-16949784516.zip`, 43.973 Byte, SHA-256 ec9fc73905d79998a2dcc7b34e76d5ca0b1b29199e9ebc256e01e0175920580d. Messwerte und Manifest der 132 Spuren.

## Empfangsreserve auf v2

[21](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49692422667) auf 13adbd0625609dd9849357eeb20dff547e16c184, [Messwerkzeug](https://github.com/Nibbels/Repetier-Firmware/commit/4d956f61242a5b643412b2d9a27eb7c8c32835d8). Die Originalbilder von #289 und 20 auf je 20 Startversätzen bei zwei Anfangslagen. Sechs X512/E64 mit 30 mm/s, 10.108 Zeichen, fester ADC. Warmes Modell bei Zählerstand null. B64 und B159 entsprechen den Anfangswerten der Firmware. B0 und B31 modellieren den nächsten Termin bei laufendem Raster. Kein Kaltstartnachweis. 80/80 mit 391 Vorwärts- und sieben Rückpulsen, 384 E netto, maximal zwei offen, maximal 72 Byte Rückstand. Keine Verluste. Alle UDR-Leseenden gegen das jeweils dritte vollständige Zeichen geprüft.

| #289 → 20 | Minimum | Median der Minima | Fenster unter 640 / unter 320 Takten | bessere / schlechtere Starts | späteste Nachstellung | Tempo mm/s |
|---|---:|---:|---:|---:|---:|---:|
| B64 → 159 | 193 → 321 | 377 → 481,5 | 162 / 13 → 76 / 0 | 15 / 5 | 606 → 528 | 23,7475 → 23,7255 |
| B0 → 31 | 189 → 317 | 397 → 494,5 | 147 / 7 → 65 / 1 | 17 / 3 | 598 → 516 | 23,7486 → 23,7249 |

Je Zelle für Fenster 202.120 Abstände. An den ersten Minima der 20 Läufe ist der Overflow 20 → 0 bzw. 18 → 0 Mal beteiligt. Die ADC-Publikation im PWM-Dienst bleibt jeweils 17 → 8 Mal beteiligt. Größter Einzelverlust bei 1.280 von 486 auf 385 bzw. bei 32.000 von 599 auf 388. Der Anstoß bei Versatz null, 476 → 388, ist reproduziert. Der Abstand betrifft Byteindex 3.901. Nach dessen Abschluss bis zum UDR-Leseende vergehen 58 Takte Timer1, 240 E, 561 PWM mit dem 38. ADC-Abschluss und 33 RX. Die Heizfreigabe liegt außerhalb. Am neuen Minimum bei 4.800, Index 8.816, teilen sich 959 Takte auf 162 Timer1, 200 E, 564 PWM und 33 RX auf. Bei B31, Versatz 8.000 und Index 2.416 sind es 168, 201, 561 und 33. Die Ergebnisse sprechen gegen eine zweite UDR-Lesestelle oder eine verzögerte Tastenprüfung.

`python3 -B tools/task0032/g1_rx_v2_windows.py v2part{0..9}.zip` nach Prüfung der GitHub-Digests. SHA-256 der zehn hexadezimalen ZIP-Prüfsummen in Reihenfolge 0 bis 9 mit je einem LF 475688ff35c4bdefeb2192889c525001c2d8e21797a207cc283acb5d6ae2c2ab. Bericht SHA-256 4dacb5c4df0e90ea3b496142568663296ca8883cc95067b6c3ab7fb424abe0fa. Für B0 liegt der erste Dienst vor dem ersten fertigen ADC-Wert, bei den anderen Lagen zählt er mit.

## Geschwindigkeit und gerundeter Vorhalt

Erweiterung auf denselben 50 Kredit- und X8-Spuren von #289 und 20. Alle bisherigen Ergebnisfelder gleich. `fullVariation24` summiert die absoluten Differenzen aufeinanderfolgender Geschwindigkeiten in disjunkten 24er-Fenstern vom jeweiligen ersten vollständigen bis zum letzten vollständigen Flankenabstand. Alle 24 möglichen Anfänge gemittelt, dann über die Starts gemittelt. Nur gleich lange Fahrten vergleichen. Die bisherige Mitte bleibt separat. `meanAbsoluteVsLead` verwendet am selben Setzzeitpunkt das tatsächliche ganzzahlige Soll mit Hysterese. Die Zeitmittel der Beträge enthalten alle Intervalle bis zur letzten physischen E-Steigflanke.

| #289 → 20 | Variation gesamt in mm/s | Summe der Vorhaltänderungen in Schritten | mittlere absolute Differenz zum ganzzahligen Soll |
|---|---:|---:|---:|
| RF2000 128 | 162,54 → 89,33 | 99,33 → 55,33 | 0,06728 → 0,04043 |
| RF2000 96 | 131,56 → 177,49 | 54,33 → 87,00 | 0,05002 → 0,07825 |
| v2 96 | 166,41 → 156,35 | 80,00 → 69,33 | 0,07062 → 0,06339 |
| RF2000 256 | 270,08 → 180,38 | 164 → 104 | 0,05902 → 0,04672 |
| RF2000 12 | 99,70 → 102,87 | 44 → 44 | 0,05265 → 0,05283 |
| RF2000 48 | 128,82 → 135,36 | 44 → 44 | 0,05041 → 0,05037 |

Spitze jeweils zwei Schritte. In X8 bei vier Boards geringerer mittlerer Betrag mit gleichbleibender Spitze vier. v2/96 erhöht den mittleren reinen Rundungsbetrag 0,51167 → 0,59076, die Nachführung des ganzzahligen Vorhalts wird dort besser. RF2000/96 ist anders. Die Bereiche der Variation über sechs Starts 127,39…137,89 und 172,54…186,83 überlappen nicht. Bei gleichen physischen Rückpulsen werden 109 → 207 negative Einzelschritte vor der Ausgabe mit positiven Basisschritten verrechnet.

`g1_rx_credit_supply.py CHECKED.json OUTPUTS --experiments EXPS --rxdata RX` auf dem vollständigen Vergleich von 20, 38 Einzelspuren, 4.352 Übergaben. Für diese zwei konkreten Gitter reproduzieren beobachtete Zeitabfragen und Füllstände alle Obergrenzen bei Veröffentlichung und Aktivierung. RF2000/96 ohne Versatz, G1 52 bis 60 von 235 bis 290 ms, 256 Schritte in 55 ms. G1 61 bis 63 auf 4.654 statt 9.142 Schritte/s. Bei G1 63 liegen bis zur Vorbereitung sieben, bis zur Erfassung zehn Millisekunden seit der letzten Erfassung. G1 64 wieder 9.142. G1 77 allein 4.680, G1 88 allein 6.048, danach jeweils 9.142. Die beiden Zeitentscheidungen sind verschieden. Die zusätzliche Unruhe liegt überwiegend nach X2305. Eine Dämpfung der allerersten Absenkung bei Füllstand 10 bis 26 vom bisherigen Maximum um ein Viertel der Differenz führt im Hostvergleich bei gemischten Abständen zu 56 statt sieben Rückpulsen. Diese Variante ist verworfen.

[22](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49694754871) hat die zehn Archive aus 21 jeweils auf ihren eigenen GitHub-Digest geprüft, die 808.480 Zeitfenster neu ausgewertet und einen bytegleichen Bericht erzeugt. Das [Nextcloud-Archiv](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49694996201) enthält nur diesen Bericht, die zehn Eingabeidentitäten und 80 Messprotokolle. `Repetier-Firmware-Archive/new-evidence/Task0032/v2-22-windows-13b62f13-artifact-16952403810.zip`, 67.956 Byte, SHA-256 b29164ecd42aa135c297427e868d4b3b8b026c0b4a8542dcd09d5d123a574646. Vollständiger Rücklesevergleich bestanden.

## Erstmalige Nachschubsenkung

[2d0519c1](https://github.com/Nibbels/Repetier-Firmware/commit/2d0519c1dc420c6420869186a1454108c41f602b) beschränkt den Versuch auf die erste Senkung nach mehr als 48 ms für acht gültige Abstände, Füllung 10…26 und Stichprobe ab der abgerundeten Hälfte des aktuellen Maximums. RF2000/96 in der Quellprüfung bei 55 ms und 256 Schritten 9.142 → 8.020 statt sofort 4.654. Grenzwerte und 8-ms-Rücksetzung geprüft. In der Vorauswahl 468 Bestandsfälle und 434 Diagonalen unverändert. 480 zusätzliche regelmäßige und unterbrochene Folgen ohne zusätzliche Rückpulse.

**Gegenprobe.** `python3 -B tools/task0032/refill_compare/onset.py PR294 ONSET` auf 253f7106 und 2d0519c1. Hostmodell mit gleichem Zeitplan und 40 Plätzen. 504 Eingaben mit Faktor 1,5 / 1,75 / 2 gegenüber dem nominellen Nachschub vor der periodischen Verzögerung, L20 und L32. Von 380 geänderten Fahrten 224 schneller und 156 langsamer, 120 mit weniger und 194 mit mehr Tälern. Je 137 mit weniger und mehr Rückpulsen, davon 61 Verschlechterungen bei L20 und 76 bei L32. Bei 1.000 × 20 X und 2.500 E netto zwei feste Regressionen im Prüfer. Alle 16 G1 ein Abstand von 11 ms bei sonst 6.750 µs, F1750 L20 mit 5 → 46 Rückpulsen. Alle 26 G1 derselbe lange Abstand bei sonst 6.250 µs, F2520 L32 mit 87 → 155. Kein geänderter Leerstand oder Stopp erforderlich. Keine Übernahme und keine weiteren Sondergrenzen.

## Identische Vektoren

[0f8ac32c](https://github.com/Nibbels/Repetier-Firmware/commit/0f8ac32cd52b52998bd0e13bfa983a2b27639865) basiert direkt auf 253f7106. Nur X oder Y mit optionalem E. Bei identischen gespeicherten X-, Y- und E-Komponenten und identischem Kehrwert mit Beträgen unter 2^63 sind die gerundeten Produkte jeweils endlich und gleich. Beide Differenzen sind null. Die bisherige Prüfung der positiven Rundungsbudgets bleibt auch dann erhalten. Hostreferenz mit 20.000 Paaren, 1.440 gemeinsamen Projektionen, elf Grenzfällen, drei Veröffentlichungs- und sieben Projektionsfehlern sowie der bisherige Nachschubnachweis bestanden. Die Rechenzeit und ihre Auswirkungen auf die Stichproben brauchen eigene gelinkte Läufe.

[Getrennte Kontrolle be693f4d](https://github.com/Nibbels/Repetier-Firmware/commit/be693f4dd5bfadd77ed0720012dcbe956ced3b1f) enthält gegenüber Main nur Produktionsänderungen in FirmwareMain.cpp und HAL.cpp. Der Planer und die numerischen Hilfsfunktionen sind bytegleich mit #289. Damit lässt sich die Kombination aus kürzerer Freigabe, vier Eintrittsmöglichkeiten und neuem PWM-Termin ohne geänderte Übergangsrechnung beurteilen. Vergleiche die 21 Kreditfahrten und 40 Dauereingaben getrennt. Keine Übertragung der 108+16+8 oder der Pflichtprüfungen.

## Lauf 23 und 24 am 16. Dezember

[23](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49695702083), 0f8ac32cd52b52998bd0e13bfa983a2b27639865, bleibt rot. [24](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49696391819), be693f4dd5bfadd77ed0720012dcbe956ced3b1f, 11/11 Jobs grün, ohne die Stillstandsreihe. Eingabearchive und je zehn Phasenarchive jeweils gegen GitHub-SHA-256 geprüft. Alle 21 Kreditfahrten je Stand mit `g1_rx_credit_pairs.read` und dem zugehörigen Eingabearchiv, Start 159, erneut geprüft. Alle beobachteten X-Schritte und E-Nettomengen stimmen. Über je sechs Startzeiten Mittel über die ganze Fahrt in mm/s und Summe der Geschwindigkeitsänderungen über alle 24 Ausrichtungen. Die lange Fahrt hat nur einen Start.

| Folge | Tempo 23 / 24 | Variation 23 / 24 | kleinste RX-Reserve 23 / 24 |
|---|---:|---:|---:|
| RF2000 128 | 27,135 / 26,101 | 87,40 / 154,27 | 505 / 501 |
| RF2000 96 | 33,784 / 30,657 | 177,72 / 136,03 | 482 / 334 |
| RF2000v2 96 | 33,227 / 31,791 | 166,29 / 165,19 | 483 / 521 |
| RF2000 256 | 26,910 / 26,110 | 265,70 / 266,78 | 496 / 592 |

23 behält sieben Rückpulse je Fahrt. Die RF2000-Variation der 96er übersteigt den Referenzwert von 131,56 weiterhin deutlich. Bei 24, RF2000 128 × 75 mit Versatz 16000, kommen Rückschritte an X2200 und X2206 hinzu. Die physische Folge lautet +286, −2, +107, −7. Der 127-Byte-Kredit und die Nettomenge 384 allein decken diesen Wechsel nicht auf. **Keine der beiden Varianten integrieren.**

### X44 bei 150 in Lauf 23

Die zwei roten Jobs betreffen dieselbe Aufnahme. Lokale Nachprüfung von `stall-RF2000-X44-150.z` aus 16953597734, komprimierte SHA-256 38aabfb472151a615d228da9cf3607e9064d21a0693275be2d9b573aec3bf7e6. `g1_rx_guard_cut.py` reproduziert diese Aufnahme bytegleich und trennt die Timer1-Verschachtelung vom Abstand zur Timer5-Gleichheit. Der festgehaltene frühere Fall mit Gleichheit ohne Timer1 bleibt eigenständig.

- Vergleich bei 4835328, gelesener TCNT5 = OCR5A = 18888 bei 4835445, PB4 LOW bei 4835476. Die Abschaltung liegt 148 CPU-Takte nach Gleichheit und 108 vor Sichtbarkeit des Flags. Die 20 Gegenproben umfassen geänderte Verschachtelung, eine fehlende Timer1-Elternebene und die falsche Vektornummer.
- Derselbe ELF, um 640 Takte versetzter Eingang. OCR5A = 18883, Flagbyte 14 statt 12, PB4 LOW bei 4835476. Die unveränderte Flag-Prüfung mit sieben Gegenproben und die fünf Zusatzprüfungen bestehen. Die Originalprüfung ist weiterhin Voraussetzung für den zweiten Start. Kontrollbericht SHA-256 d9a9f37f8fdefac2c740098328027a41e95bda158ac7ab6dbb44dd185cbdff2c. Lokaler Befund am simulierten GPIO. Keine Freigabe und keine Aussage über den Leistungsschalter.

Die beiden exakten Eingaben sind für die gehashten X44-Spuren und die Kostenaufteilung von COMPB nötig. Nextcloud `Repetier-Firmware-Archive/new-evidence/Task0032/`, jeweils mit überprüftem Rücklesen.

- [pwm-23-inputs-0f8ac32c-artifact-16951948269.zip](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49778593552), 37776566 Byte, SHA-256 `1b1532cba8ddfe4c213a7f2939004dffdfbbcb4d24264f7a1c039a5a779face3`.
- [pwm-24-inputs-be693f4d-artifact-16953191436.zip](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/49778269817), 37721392 Byte, SHA-256 `ef9b841184078687670e99dc609ae9abd1653886b885f5d490ecc3988c70c3ea`.
