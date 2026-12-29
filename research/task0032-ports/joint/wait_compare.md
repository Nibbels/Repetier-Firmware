# X44 · Welche alten E-Vergleiche treffen die Heiz-CLI?

**17 aufeinanderfolgende OCR0A-Werte ergeben denselben Verlust
des vierten N21-Bytes im vorbereiteten Modell.** Bei bereits
negativer Z-Richtung sind es von 184 bis 200 jeweils 22 von 40
Zeitlagen je E-Richtung und lokaler Auswahlregel. Bei 173 bis 183
und bei 201 bleibt das Byte erhalten.

Der [frühere Ausschluss](wait_span.md) behandelt die spezielle
Folge mit neuem OCR0A = 225 nach dem ersten Puls. Die weiteren
Treffer zeigen, warum dieser Ausschluss allein den Empfang bei
anderen Phasen noch nicht entscheidet.

## Gleicher Beginn und unterschiedliche E-Phase

Der [Prüfer](wait_compare.py) übernimmt den [durchlaufenden
Regler](wait_prior.md) ab −3.090 mit vorbereitetem CR von ACK16.
Die Queue bleibt leer. Die Z-Stufe ist 15, anfänglich fehlen
322 negative Schritte. Der erste Timer1 wartet und der zweite
erreicht nach dem Puls noch 321. PL1 steht bereits negativ.
E hat zwei offene Schritte bei I = 36 in der bereits eingestellten
Richtung, wahlweise positiv oder negativ. Für den laufenden Timer0
mit Zähler 213 bei null wird nur der alte A-Vergleich verschoben.
Der erste hier beobachtete E-Puls kann in einer längeren Vorgeschichte
bereits der zweite Puls nach der Freigabe sein.

| Alter OCR0A | Erste A-Auswahl | Nächstes A-Flag | Auswirkung |
|---|---:|---:|---|
| 173 bis 182 | −1.891 | +704 | A vor TX |
| 183 | −1.808 | +768 | A vor TX |
| 184 | −1.733 | +832 | TX bei +794 |
| 185 bis 199 | −1.650 bis −787 | +960 bis +1.792 | TX bei +794 |
| 200 | −768 oder −763 | +1.792 | TX bei +794 |
| 201 | −704 oder −703 | +1.856 | RX vor A nach Rückkehr |

Die TCNT0-Probe nach 184 Takten liefert den nächsten Flagtermin
64 × (⌊(Auswahl + 184) / 64⌋ + 38). Von 184 bis 200 unterbricht
Timer1 bei +40 genau vor `0xe438`. TX gewinnt die letzte Öffnung
`0xec26`. A wird bei +1.845 oder +1.847 gewählt. Erst bei +2.111
oder +2.113 ist das zweite N21-Byte gelesen. Der erkannte Start
von Byte fünf entscheidet über das vierte Byte im Schieberegister.
Die [FIFO-Kontrolle](wait_suffix.md) prüft den Verlust und die
Ordnung bei Gleichheit. Alle Fälle enden vor Abschluss von Byte fünf.

## Gleichzeitige Ereignisse

Zehn Bytephasen, zwei Annahmen nach SREG und beide RX-Reihenfolgen
ergeben die 40 Zeitlagen. Trifft eine auswählbare Timer0-Quelle
genau an einer freien Befehlsgrenze ein, verzweigt das lokale Modell.
Es wählt sofort und quittiert einen Takt später im Eintritt oder
lässt noch einen Befehl zu. Bei 189 und 192 bis 199 entstehen zwei,
bei 200 und 201 vier Pfade. Bei den übrigen Werten genügt einer.
Die Zahlen beschreiben **3.520 Modellläufe je Programm** und keine
Verteilung von Druckaufträgen. Der erforderliche Vorlauf, die
physische Reihenfolge und Werte außerhalb des Rasters bleiben offen.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_compare_test
python3 -B joint/wait_compare.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_compare_test.py) prüfen Raster und beide Grenzen.
Alle vier Programme stimmen an 3.182 abgerufenen Befehlsadressen
und im Bericht überein. SHA-256 der sortierten JSON-Zeile mit LF
`83d114089cde00ef4868df876e3dbf258adcf03790e7219b3daf2f6990818828`.

`conditional=True`, `prepared=True`, `simultaneousOrderProved=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
