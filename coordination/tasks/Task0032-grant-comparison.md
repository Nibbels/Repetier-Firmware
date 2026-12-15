# Task0032/0039/0044 – Freigabe und Diagonalverhalten

1. **Frage.** Kann die kürzere Freigabe gemeinsam mit der schnelleren Planung die bisherige Empfangsreserve und das Extrusionsverhalten halten?
2. **Referenz.** [Main 68265bd8 und #289](https://github.com/Nibbels/Repetier-Firmware/blob/b4b14f2928d380cada12c73cc06bf72578991c6c/coordination/tasks/Task0032-rx-g1.md#integration-von-289), Entwicklung, keine Hardwarefreigabe.
3. **Versuche.** [#292](https://github.com/Nibbels/Repetier-Firmware/pull/292) prüft die kurze Heizfreigabe mit dem verschärften Rückpulstest. [#291](https://github.com/Nibbels/Repetier-Firmware/pull/291) ergänzt die beiden NOPs bei bereits gesperrtem Timer1 und die auf einzelne X- oder Y-Achsen begrenzte Ratenberechnung. E bleibt in beiden Fällen möglich. [Messbindung d13cdf7a](https://github.com/Nibbels/Repetier-Firmware/commit/d13cdf7a6df0fbdc19d27302f64af105cf30e918) und [Richtungsprüfung b313e128](https://github.com/Nibbels/Repetier-Firmware/commit/b313e12831d8a59c68bd4ef11fc3475a752a97c2). Kein Integrationsbeleg.
4. **Weiter.** Die drei verpflichtenden CI-Läufe je Kandidat und die gekoppelten Messungen auswerten. Nur den erfolgreichen Kandidaten auf Main übernehmen. #284 und #290 separat.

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
