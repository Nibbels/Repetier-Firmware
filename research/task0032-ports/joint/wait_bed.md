# X44 · Die vorbereitete Wartegrenze mit aktiver Bettanforderung

**Eine bestehende Bettanforderung verlängert die geprüfte
Hotend-Erneuerung um 13 Takte.** Bei 321 offenen Schritten
bleiben die ersten vier N21-Bytes in allen 1.933 Fällen je
Programm erhalten. Bei 322 fallen im Grundraster für jede
Kombination aus E-Richtung und Entspannungszähler 40 von
80 Fällen aus. Mit Bettanforderung null waren es [22 von 80](wait_crossing.md).
Die Zahlen beziehen sich auf einen vorbereiteten Ausschnitt
und sagen nichts über die Häufigkeit auf dem Drucker aus.

## Vorbereitung und Ablauf

Der [Prüfer](wait_bed.py) übernimmt den [durchlaufenden Regler](wait_prior.md)
ab −3.090 mit Stufe 15 und einer leeren Queue. Beim Herstellen
der Register und des Stapels bleiben zusätzlich Bettziel 60 °C,
Bettgrenzen `0x7878`, beide Freigabebits und der vorherige
Vergleich 7.000 des Bettkanals gesetzt. Das Hotend steht auf
210 °C. Beide bisherigen Anforderungen im Grundraster sind 91.
Die gespeicherten PWM-Werte sind 90. Die beiden Ausgangspegel
sind hoch. Erst bei Abschluss der Erneuerung erhält das Hotend
die Anforderung 250. Das Bett behält seinen Wert.

Mit bereits negativer Z-Richtung und OCR0A = 184 gewinnt TX
wie zuvor bei +794 an `0xec26`. Nach RETI läuft die Heizfunktion
an `0xe438` weiter. Die Prüfung der zweiten Heizfrist erhöht die
Zeit bis zur sicheren Öffnung von 368 auf [381 Takte](wait_hotonly.md).
Bei der früheren Wiederannahme nach SREG spart der Ablauf jeweils
zwei Takte.

| Vor dem Puls | Zähler | Späteste Lesung von Byte zwei | Kleinste Reserve vor Start fünf |
|---|---:|---:|---:|
| 321 | 0 | +2.101 | 6 |
| 321 | 1 oder 70 | +2.100 | 7 |
| 322 | alle drei | +2.126 | −19 |

Beim Wechsel von positiver auf negative Z-Richtung wird Byte zwei
schon innerhalb von Timer1 gelesen. Bei 322 liegen sämtliche 40
Verluste des Grundrasters im Zweig ohne Richtungswechsel. Die
Aussage zu 321 ist zugleich eine Gegenprobe der Obergrenze von
1.307 Takten ab TX mit Restbetrag mindestens 16 und TX-Dauer 74.
Die strengere Frist vor Abschluss des vierten Bytes wird im
knappen Zweig weiterhin verfehlt.

## Die fallende Bettflanke

Maßgeblich für COMPB ist bei Zählerstand 12 der gespeicherte
Bett-PWM-Wert. Bei unveränderter Anforderung liefern die Werte
12 und 13 nach Ausblenden des unteren Bits beide den Wert 12.
Dann schaltet der Ausgang ab. COMPB dauert 336 statt 333 Takte.
Der Heizbeginn verschiebt sich auf +3. Timer1 trifft bei +40
die Adresse `0xe432`. Nach der Rückkehr können der E-Puls und
der Empfang vor der CLI gewinnen. Byte zwei wird spätestens bei
+1.746 gelesen. Alle 162 Kontrollen mit fallender Flanke behalten
die vier Bytes. Ein innerhalb einer PWM-Periode geänderter
Anforderungswert muss separat vom gespeicherten Wert betrachtet werden.

## Raster je Programm

| Gruppe | Ausführungen | Verluste bei 321 | Verluste bei 322 |
|---|---:|---:|---:|
| Grundraster, zwei E-Richtungen und drei Zählerstände | 960 | 0 | 240 |
| Weitere positive Bettwerte bei einer festen Phase, ohne fallende Flanke | 504 | 0 | 252 |
| Mit fallender Flanke, Wert 12 bei 80 Zeitlagen und 13 bei einer | 162 | 0 | 0 |
| Weitere OCR0A-Werte 185 bis 200 mit positiver E-Richtung und PL1 negativ | 2.240 | 0 | 1.120 |

Der letzte Teil umfasst die [lokalen Timer0-Reihenfolgen](wait_compare.md).
Die Gruppen sind keine Vollkombination aller Variablen. Zusammen
erfassen sie alle 255 positiven Bettwerte und 17 OCR0A-Werte.
Vor und nach dem erkannten fünften Start werden FIFO und
Schieberegister geprüft. Der fünfte Abschluss liegt außerhalb der
Probe. Weder der gemeinsame Vorlauf bis −3.090 noch die tatsächliche
Ordnung gleichzeitiger Ereignisse auf dem Gerät ist damit belegt.
Die [Rechnung für ACK16](wait_outlay.md) erfordert weiterhin ihre
eigenen Bedingungen an Regler, Dienste und Ausgabe.

Mit [gebundenen Eingaben](../solo_auto.md#wiederholen) und aktiven
Assertions ab `research/task0032-ports` ausführen.

```sh
python3 -B -m unittest joint.wait_bed_test
python3 -B joint/wait_bed.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_bed_test.py) prüfen alle Zählerstände in der
Zeitrechnung. Vier Programme und 3.227 übereinstimmende
Befehlsadressen. SHA-256 der sortierten JSON-Zeile mit LF
`18bb42b8f708404fcc07eb6a88d2036da9177dd4f9dbbf257d9d18dcebb1446b`.

`conditional=True`, `prepared=True`, `simultaneousOrderProved=False`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
